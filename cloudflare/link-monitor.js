/**
 * Low-frequency, persistent whole-site external-link monitor.
 *
 * At most two URLs are requested sequentially per one-minute Cron invocation,
 * with a 30-second gap. Requests are never parallelized or retried in the same invocation. HTTP 2xx is the only
 * successful result counted toward the daily target.
 */
const MAX_DAILY_SUCCESSES_PER_URL = 8;
const CRON_INTERVAL_MINUTES = 3;
const DEFAULT_TASK_CONFIG = Object.freeze({
  enabled: true,
  requests_per_invocation: 1,
  gap_between_requests_seconds: 30,
  request_timeout_seconds: 10
});
const LOCK_LEASE_MS = 58000;
const USER_AGENT = "ArticlesLinkMonitor/1.0 (+https://alanchanchn.github.io/articles/)";

function beijingDay(value) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit"
  }).format(new Date(value));
}

function beijingDateParts(value) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit"
  }).formatToParts(new Date(value));
  return Object.fromEntries(parts.map(part => [part.type, part.value]));
}

function iso(value) {
  return new Date(value).toISOString();
}

function allowedArticleUrl(value) {
  if (typeof value !== "string" || value.length > 2048) return null;
  try {
    const url = new URL(value);
    const host = url.hostname.toLowerCase();
    if (url.protocol !== "https:" || url.username || url.password) return null;

    let rateKey = null;
    let validPath = false;

    if (host === "blog.csdn.net" || host.endsWith(".blog.csdn.net")) {
      rateKey = "csdn.net";
      validPath = /^\/(?:[^/]+\/)?article\/details\/\d+\/?$/.test(url.pathname);
    } else if (host === "download.csdn.net") {
      rateKey = "csdn.net";
      validPath = /^\/download\/[^/]+\/\d+\/?$/.test(url.pathname);
    } else if (host === "cloud.tencent.com") {
      rateKey = "cloud.tencent.com";
      validPath = /^\/developer\/article\/\d+\/?$/.test(url.pathname);
    } else if (host === "developer.aliyun.com") {
      rateKey = "aliyun.com";
      validPath = /^\/article\/\d+\/?$/.test(url.pathname);
    }

    if (!rateKey || !validPath) return null;
    return {
      url: url.origin + url.pathname,
      host: rateKey
    };
  } catch {
    return null;
  }
}

async function ensureSchema(db) {
  const statements = [
    "CREATE TABLE IF NOT EXISTS link_monitor_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS link_monitor_urls (url TEXT PRIMARY KEY, host TEXT NOT NULL, title TEXT NOT NULL, category TEXT, published_at TEXT, active INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS link_monitor_daily (day_utc TEXT NOT NULL, url TEXT NOT NULL, success_count INTEGER NOT NULL DEFAULT 0, attempt_count INTEGER NOT NULL DEFAULT 0, last_checked_at TEXT, last_success_at TEXT, last_status INTEGER, classification TEXT, last_error TEXT, next_check_at TEXT, PRIMARY KEY(day_utc, url))",
    "CREATE TABLE IF NOT EXISTS link_monitor_host_state (host TEXT PRIMARY KEY, blocked_until TEXT, block_reason TEXT, updated_at TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS link_monitor_lock (lock_key TEXT PRIMARY KEY, owner TEXT NOT NULL, locked_until TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS link_monitor_events (id INTEGER PRIMARY KEY AUTOINCREMENT, day_utc TEXT NOT NULL, checked_at TEXT NOT NULL, url TEXT NOT NULL, http_status INTEGER, success INTEGER NOT NULL, classification TEXT NOT NULL, elapsed_ms INTEGER NOT NULL, error TEXT)",
    "CREATE TABLE IF NOT EXISTS link_monitor_task_config (config_key TEXT PRIMARY KEY, config_json TEXT NOT NULL, updated_at TEXT NOT NULL, updated_by TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS link_monitor_task_runs (id INTEGER PRIMARY KEY AUTOINCREMENT, started_at TEXT NOT NULL, finished_at TEXT, status TEXT NOT NULL, trigger_type TEXT NOT NULL, checked_count INTEGER NOT NULL DEFAULT 0, success_count INTEGER NOT NULL DEFAULT 0, error TEXT)",
    "CREATE INDEX IF NOT EXISTS idx_link_monitor_task_runs_started ON link_monitor_task_runs(started_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_link_monitor_daily_day_success ON link_monitor_daily(day_utc, success_count)",
    "CREATE INDEX IF NOT EXISTS idx_link_monitor_events_day_checked ON link_monitor_events(day_utc, checked_at)"
  ];
  for (const sql of statements) await db.prepare(sql).run();
  const columns = await db.prepare("PRAGMA table_info(link_monitor_urls)").all();
  if (!(columns.results || []).some(column => column.name === "published_at")) {
    await db.prepare("ALTER TABLE link_monitor_urls ADD COLUMN published_at TEXT").run();
  }
  if (!(columns.results || []).some(column => column.name === "category")) {
    await db.prepare("ALTER TABLE link_monitor_urls ADD COLUMN category TEXT").run();
  }
}

async function loadTaskConfig(db) {
  const row = await db.prepare(
    "SELECT config_json, updated_at FROM link_monitor_task_config WHERE config_key = ?"
  ).bind("link-monitor").first();
  if (!row) return { ...DEFAULT_TASK_CONFIG, updated_at: null };
  try {
    const saved = JSON.parse(row.config_json);
    return {
      enabled: saved.enabled !== false,
      requests_per_invocation: saved.requests_per_invocation === 2 ? 2 : 1,
      gap_between_requests_seconds: Math.min(30, Math.max(10, Number(saved.gap_between_requests_seconds) || 30)),
      request_timeout_seconds: Math.min(10, Math.max(5, Number(saved.request_timeout_seconds) || 10)),
      updated_at: row.updated_at || null
    };
  } catch {
    return { ...DEFAULT_TASK_CONFIG, updated_at: row.updated_at || null };
  }
}

export async function getLinkMonitorTaskManagement(env) {
  if (!env.DB) throw new Error("缺少 D1 数据库绑定 DB。");
  await ensureSchema(env.DB);
  const config = await loadTaskConfig(env.DB);
  const runs = await env.DB.prepare(
    "SELECT id, started_at, finished_at, status, trigger_type, checked_count, success_count, error " +
    "FROM link_monitor_task_runs ORDER BY id DESC LIMIT 100"
  ).all();
  const latest = (runs.results || [])[0] || null;
  const latestManualRun = await env.DB.prepare(
    "SELECT id, started_at, finished_at, status, trigger_type, checked_count, success_count, error " +
    "FROM link_monitor_task_runs WHERE trigger_type = 'manual' ORDER BY id DESC LIMIT 1"
  ).first();
  return {
    task: {
      id: "article-link-monitor",
      name: "文章外链监控",
      enabled: config.enabled,
      schedule: "*/3 * * * *",
      schedule_description: "每 3 分钟执行一次；每日统计按北京时间（UTC+8）切分", 
      requests_per_invocation: config.requests_per_invocation,
      gap_between_requests_seconds: config.gap_between_requests_seconds,
      request_timeout_seconds: config.request_timeout_seconds,
      max_requests_per_day: 480 * config.requests_per_invocation,
      updated_at: config.updated_at
    },
    latest_run: latest,
    latest_manual_run: latestManualRun || null,
    runs: runs.results || []
  };
}

export async function updateLinkMonitorTaskConfig(env, input, updatedBy) {
  if (!env.DB) throw new Error("缺少 D1 数据库绑定 DB。");
  await ensureSchema(env.DB);
  if (!input || typeof input !== "object" || Array.isArray(input)) throw new Error("任务配置格式错误。");
  if (typeof input.enabled !== "boolean") throw new Error("启用状态必须是布尔值。");
  if (![1, 2].includes(Number(input.requests_per_invocation))) throw new Error("每次执行请求数只能设置为 1 或 2。");
  const gap = Number(input.gap_between_requests_seconds);
  const timeout = Number(input.request_timeout_seconds);
  if (!Number.isInteger(gap) || gap < 10 || gap > 30) throw new Error("请求间隔必须为 10–30 秒的整数。");
  if (!Number.isInteger(timeout) || timeout < 5 || timeout > 10) throw new Error("单次请求超时必须为 5–10 秒的整数。");
  if (Number(input.requests_per_invocation) * timeout + (Number(input.requests_per_invocation) - 1) * gap > 55)
    throw new Error("当前请求数、超时时间和间隔可能超过调度锁的安全窗口，请降低参数。");
  const config = {
    enabled: input.enabled,
    requests_per_invocation: Number(input.requests_per_invocation),
    gap_between_requests_seconds: gap,
    request_timeout_seconds: timeout
  };
  await env.DB.prepare(
    "INSERT INTO link_monitor_task_config (config_key, config_json, updated_at, updated_by) VALUES (?, ?, ?, ?) " +
    "ON CONFLICT(config_key) DO UPDATE SET config_json = excluded.config_json, updated_at = excluded.updated_at, updated_by = excluded.updated_by"
  ).bind("link-monitor", JSON.stringify(config), iso(Date.now()), String(updatedBy || "admin").slice(0, 100)).run();
  return config;
}

async function syncUrlsOncePerDay(env, loadCatalog, day) {
  const db = env.DB;
  const meta = await db.prepare(
    "SELECT value FROM link_monitor_meta WHERE key = ?"
  ).bind("catalog_sync_day_all_links_v4").first();

  if (meta && meta.value === day) return;

  const loaded = await loadCatalog();
  const articles = loaded && loaded.catalog && loaded.catalog.articles;
  if (!Array.isArray(articles)) throw new Error("文章目录缺少 articles 数组。");

  const records = [];
  const seen = new Set();
  for (const article of articles) {
    if (!article || !["article", "download", "external"].includes(article.type)) continue;
    const parsed = allowedArticleUrl(article.url);
    if (!parsed || seen.has(parsed.url)) continue;
    seen.add(parsed.url);
    records.push({
      url: parsed.url,
      host: parsed.host,
      title: String(article.title || parsed.url).trim().slice(0, 500),
      category: typeof article.category === "string" ? article.category.trim().slice(0, 100) : null,
      published_at: typeof article.published_at === "string" && Number.isFinite(Date.parse(article.published_at)) ? article.published_at : null
    });
  }

  if (records.length === 0) throw new Error("没有同步到受支持域名的有效文章、下载或外部链接；为避免误停用清单，本次不更新 URL 清单。");

  await db.prepare("UPDATE link_monitor_urls SET active = 0").run();
  const now = iso(Date.now());
  const upserts = records.map(item => db.prepare(
    "INSERT INTO link_monitor_urls (url, host, title, category, published_at, active, updated_at) VALUES (?, ?, ?, ?, ?, 1, ?) " +
    "ON CONFLICT(url) DO UPDATE SET host = excluded.host, title = excluded.title, category = excluded.category, published_at = excluded.published_at, active = 1, updated_at = excluded.updated_at"
  ).bind(item.url, item.host, item.title, item.category, item.published_at, now));
  for (let index = 0; index < upserts.length; index += 50) {
    await db.batch(upserts.slice(index, index + 50));
  }

  await db.prepare(
    "INSERT INTO link_monitor_meta (key, value) VALUES (?, ?) " +
    "ON CONFLICT(key) DO UPDATE SET value = excluded.value"
  ).bind("catalog_sync_day_all_links_v4", day).run();

  await db.prepare(
    "DELETE FROM link_monitor_daily WHERE day_utc < ?"
  ).bind(beijingDay(Date.now() - 30 * 86400000)).run();
  await db.prepare(
    "DELETE FROM link_monitor_events WHERE checked_at < ?"
  ).bind(iso(Date.now() - 30 * 86400000)).run();

  console.log("External link monitor URL sync: " + records.length + " active URLs for " + day);
}

function retryAfterTime(response, nowMs) {
  const value = response.headers.get("Retry-After");
  if (!value) return null;
  const seconds = Number(value);
  if (Number.isFinite(seconds) && seconds >= 0) {
    return new Date(Math.max(nowMs + CRON_INTERVAL_MINUTES * 60000, nowMs + seconds * 1000)).toISOString();
  }
  const date = Date.parse(value);
  if (Number.isFinite(date)) {
    return new Date(Math.max(nowMs + CRON_INTERVAL_MINUTES * 60000, date)).toISOString();
  }
  return null;
}

function classify(status, error) {
  if (error) return "network_error";
  if (status >= 200 && status < 300) return "available";
  if (status === 404 || status === 410) return "unavailable";
  if (status === 403) return "access_restricted";
  if (status === 429) return "rate_limited";
  if (status === 521) return "origin_unavailable";
  if (status >= 500) return "upstream_error";
  return "http_error";
}

function hostCooldown(status, response, nowMs) {
  if (status === 403) return new Date(nowMs + 24 * 60 * 60000).toISOString();
  if (status === 429) {
    const retryAt = retryAfterTime(response, nowMs);
    const conservativeFloor = nowMs + 6 * 60 * 60000;
    return new Date(Math.max(retryAt ? Date.parse(retryAt) : conservativeFloor, conservativeFloor)).toISOString();
  }
  if (status === 521) return new Date(nowMs + 6 * 60 * 60000).toISOString();
  if (status >= 500) return new Date(nowMs + 2 * 60 * 60000).toISOString();
  return null;
}

function ageInCalendarMonths(publishedAt, nowMs) {
  if (typeof publishedAt !== "string" || !Number.isFinite(Date.parse(publishedAt))) return null;
  // Calculate article age using the Asia/Shanghai calendar date.
  const match = publishedAt.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!match) return null;
  const publishedYear = Number(match[1]);
  const publishedMonth = Number(match[2]);
  const publishedDay = Number(match[3]);
  const now = beijingDateParts(nowMs);
  let months = (Number(now.year) - publishedYear) * 12 +
    (Number(now.month) - publishedMonth);
  if (Number(now.day) < publishedDay) months -= 1;
  return Math.max(0, months);
}

function ageInCalendarDays(publishedAt, nowMs) {
  if (typeof publishedAt !== "string" || !Number.isFinite(Date.parse(publishedAt))) return null;
  const match = publishedAt.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!match) return null;
  const publishedDate = Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
  const today = beijingDateParts(nowMs);
  const todayDate = Date.UTC(Number(today.year), Number(today.month) - 1, Number(today.day));
  return Math.max(0, Math.floor((todayDate - publishedDate) / 86400000));
}

function dailySuccessTarget(publishedAt, nowMs) {
  const ageDays = ageInCalendarDays(publishedAt, nowMs);
  if (ageDays === null) return 0;
  if (ageDays <= 30) return 8;

  // After the initial 30-day period, reduce the daily target by one
  // at each completed calendar-month anniversary. Stop at zero.
  const ageMonths = ageInCalendarMonths(publishedAt, nowMs);
  if (ageMonths === null) return 0;
  return Math.max(0, 8 - ageMonths);
}

async function selectNextUrl(db, day, now) {
  const result = await db.prepare(
    "SELECT u.url, u.host, u.title, u.published_at, " +
    "COALESCE(d.success_count, 0) AS success_count, " +
    "COALESCE(d.attempt_count, 0) AS attempt_count, d.last_checked_at " +
    "FROM link_monitor_urls u " +
    "LEFT JOIN link_monitor_daily d ON d.url = u.url AND d.day_utc = ? " +
    "LEFT JOIN link_monitor_host_state h ON h.host = u.host " +
    "WHERE u.active = 1 " +
    "AND (d.next_check_at IS NULL OR d.next_check_at <= ?) " +
    "AND (h.blocked_until IS NULL OR h.blocked_until <= ?) " +
    "AND NOT (COALESCE(d.classification, '') = 'unavailable' AND COALESCE(d.attempt_count, 0) >= 2)"
  ).bind(day, now, now).all();

  const nowMs = Date.parse(now);
  const candidates = (result.results || []).filter(item =>
    Number(item.success_count || 0) < dailySuccessTarget(item.published_at, nowMs)
  );
  candidates.sort((a, b) => {
    const targetA = dailySuccessTarget(a.published_at, nowMs);
    const targetB = dailySuccessTarget(b.published_at, nowMs);
    const progressA = Number(a.success_count || 0) / targetA;
    const progressB = Number(b.success_count || 0) / targetB;
    if (progressA !== progressB) return progressA - progressB;
    return String(a.last_checked_at || "").localeCompare(String(b.last_checked_at || "")) ||
      a.url.localeCompare(b.url);
  });
  return candidates[0] || null;
}

async function getNoCandidateReason(db, day, now) {
  const result = await db.prepare(
    "SELECT u.url, u.host, u.published_at, COALESCE(d.success_count, 0) AS success_count, " +
    "COALESCE(d.attempt_count, 0) AS attempt_count, d.classification, d.next_check_at, " +
    "h.blocked_until, h.block_reason " +
    "FROM link_monitor_urls u " +
    "LEFT JOIN link_monitor_daily d ON d.url = u.url AND d.day_utc = ? " +
    "LEFT JOIN link_monitor_host_state h ON h.host = u.host " +
    "WHERE u.active = 1"
  ).bind(day).all();
  const nowMs = Date.parse(now);
  const rows = (result.results || []).filter(item => {
    const target = dailySuccessTarget(item.published_at, nowMs);
    return target > 0 &&
      Number(item.success_count || 0) < target &&
      !(item.classification === "unavailable" && Number(item.attempt_count || 0) >= 2);
  });
  if (!rows.length) return { code: "all_targets_met", message: "所有有效监控链接均已达到当日目标，或已达到停止监控条件。" };

  const blocked = rows.filter(item => item.blocked_until && item.blocked_until > now);
  const blockedHosts = [...new Map(blocked.map(item => [item.host, {
    host: item.host, blocked_until: item.blocked_until, block_reason: item.block_reason
  }])).values()].sort((a, b) => a.blocked_until.localeCompare(b.blocked_until));
  if (blocked.length === rows.length) {
    return {
      code: "all_hosts_blocked",
      message: "所有未达标链接均因所属域名处于冷却期而暂不可检查。",
      blocked_url_count: blocked.length,
      blocked_hosts: blockedHosts,
      next_retry_at: blockedHosts[0] ? blockedHosts[0].blocked_until : null
    };
  }
  const deferred = rows.filter(item => item.next_check_at && item.next_check_at > now);
  if (deferred.length === rows.length) {
    const nextRetryAt = deferred.map(item => item.next_check_at).sort()[0];
    return {
      code: "waiting_next_check",
      message: "未达标链接均未到下一次允许检查时间。",
      waiting_url_count: deferred.length,
      next_retry_at: nextRetryAt
    };
  }
  return {
    code: "no_eligible_urls",
    message: "当前没有符合检查条件的链接，请检查链接状态和调度条件。",
    unmet_url_count: rows.length,
    blocked_url_count: blocked.length
  };
}

async function requestOne(item, timeoutSeconds) {
  const started = Date.now();
  let response = null;
  let error = null;
  try {
    response = await fetch(item.url, {
      method: "GET",
      redirect: "follow",
      signal: AbortSignal.timeout(timeoutSeconds * 1000),
      headers: {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Cache-Control": "no-cache"
      }
    });
    if (response.body) {
      const reader = response.body.getReader();
      try {
        await reader.read();
      } finally {
        await reader.cancel().catch(() => {});
      }
    }
  } catch (caught) {
    error = String(caught && caught.message ? caught.message : caught).slice(0, 500);
  }

  const status = response ? response.status : null;
  const classification = classify(status, error);
  const success = classification === "available";
  const nowMs = Date.now();
  let nextCheckAt = null;

  if (classification === "unavailable") {
    nextCheckAt = new Date(nowMs + 6 * 60 * 60000).toISOString();
  } else if (classification === "network_error") {
    nextCheckAt = new Date(nowMs + 60 * 60000).toISOString();
  } else if (!success && status !== 403 && status !== 429 && status !== 521 && !(status >= 500)) {
    nextCheckAt = new Date(nowMs + 6 * 60 * 60000).toISOString();
  }

  return {
    checkedAt: iso(nowMs),
    status: status,
    finalUrl: response ? response.url : null,
    classification: classification,
    success: success,
    error: error || (success ? null : "HTTP " + status),
    elapsedMs: Date.now() - started,
    nextCheckAt: nextCheckAt,
    hostBlockedUntil: response
      ? hostCooldown(status, response, nowMs)
      : (error ? new Date(nowMs + 60 * 60000).toISOString() : null)
  };
}

async function persistResult(db, day, item, result) {
  const successIncrement = result.success ? 1 : 0;
  const checkedAt = result.checkedAt;
  await db.batch([
    db.prepare(
      "INSERT INTO link_monitor_daily (day_utc, url, success_count, attempt_count, last_checked_at, last_success_at, last_status, classification, last_error, next_check_at) " +
      "VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?) " +
      "ON CONFLICT(day_utc, url) DO UPDATE SET " +
      "success_count = link_monitor_daily.success_count + excluded.success_count, " +
      "attempt_count = link_monitor_daily.attempt_count + 1, " +
      "last_checked_at = excluded.last_checked_at, " +
      "last_success_at = CASE WHEN excluded.success_count = 1 THEN excluded.last_success_at ELSE link_monitor_daily.last_success_at END, " +
      "last_status = excluded.last_status, classification = excluded.classification, " +
      "last_error = excluded.last_error, next_check_at = excluded.next_check_at"
    ).bind(day, item.url, successIncrement, checkedAt, result.success ? checkedAt : null,
      result.status, result.classification, result.error, result.nextCheckAt),
    db.prepare(
      "INSERT INTO link_monitor_events (day_utc, checked_at, url, http_status, success, classification, elapsed_ms, error) " +
      "VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
    ).bind(day, checkedAt, item.url, result.status, successIncrement,
      result.classification, result.elapsedMs, result.error)
  ]);

  if (result.hostBlockedUntil) {
    await db.prepare(
      "INSERT INTO link_monitor_host_state (host, blocked_until, block_reason, updated_at) VALUES (?, ?, ?, ?) " +
      "ON CONFLICT(host) DO UPDATE SET blocked_until = excluded.blocked_until, block_reason = excluded.block_reason, updated_at = excluded.updated_at"
    ).bind(item.host, result.hostBlockedUntil, result.classification, checkedAt).run();
  } else if (result.success) {
    await db.prepare("DELETE FROM link_monitor_host_state WHERE host = ?").bind(item.host).run();
  }
}

export async function runLinkMonitor(env, loadCatalog, controller) {
  if (!env.DB) throw new Error("缺少 D1 数据库绑定 DB。");
  const db = env.DB;
  await ensureSchema(db);
  const config = await loadTaskConfig(db);
  const triggerType = controller && controller.manual ? "manual" : "scheduled";
  const startedAt = iso(Date.now());
  const runInsert = await db.prepare(
    "INSERT INTO link_monitor_task_runs (started_at, status, trigger_type) VALUES (?, 'running', ?)"
  ).bind(startedAt, triggerType).run();
  const runId = runInsert.meta && runInsert.meta.last_row_id;

  async function finish(status, checkedCount = 0, successCount = 0, error = null) {
    if (runId) await db.prepare(
      "UPDATE link_monitor_task_runs SET finished_at = ?, status = ?, checked_count = ?, success_count = ?, error = ? WHERE id = ?"
    ).bind(iso(Date.now()), status, checkedCount, successCount, error, runId).run();
  }

  if (!config.enabled) {
    await finish("paused");
    return { status: "paused", checked_count: 0, success_count: 0 };
  }

  const lockOwner = crypto.randomUUID();
  const lockNow = iso(Date.now());
  const lockUntil = iso(Date.now() + LOCK_LEASE_MS);
  await db.prepare(
    "INSERT INTO link_monitor_lock (lock_key, owner, locked_until) VALUES (?, ?, ?) " +
    "ON CONFLICT(lock_key) DO UPDATE SET owner = excluded.owner, locked_until = excluded.locked_until " +
    "WHERE link_monitor_lock.locked_until <= ?"
  ).bind("global", lockOwner, lockUntil, lockNow).run();
  const lock = await db.prepare(
    "SELECT owner FROM link_monitor_lock WHERE lock_key = ?"
  ).bind("global").first();

  if (!lock || lock.owner !== lockOwner) {
    await finish("skipped");
    console.log("Article link monitor: previous invocation still holds the lock; skipping this tick.");
    return { status: "skipped", checked_count: 0, success_count: 0 };
  }

  try {
    const scheduledAt = controller && controller.scheduledTime ? controller.scheduledTime : Date.now();
    const day = beijingDay(scheduledAt);
    await syncUrlsOncePerDay(env, loadCatalog, day);

    const checked = [];
    const maxRequestsThisRun = controller && controller.manual ? 1 : config.requests_per_invocation;
    for (let index = 0; index < maxRequestsThisRun; index++) {
      const now = iso(Date.now());
      const item = await selectNextUrl(db, day, now);
      if (!item) break;

      const result = await requestOne(item, config.request_timeout_seconds);
      await persistResult(db, day, item, result);
      checked.push({
        url: item.url,
        status: result.status,
        classification: result.classification,
        success: result.success,
        elapsed_ms: result.elapsedMs,
        host_blocked_until: result.hostBlockedUntil
      });

      if (result.hostBlockedUntil) break;
      if (index + 1 < maxRequestsThisRun) {
        await new Promise(resolve => setTimeout(resolve, config.gap_between_requests_seconds * 1000));
      }
    }

    const successes = checked.filter(item => item.success).length;
    const noCandidate = checked.length === 0
      ? await getNoCandidateReason(db, day, iso(Date.now()))
      : null;
    const runStatus = checked.length > 0 ? "success" : "waiting";
    const runReason = noCandidate
      ? JSON.stringify(noCandidate)
      : null;
    await finish(runStatus, checked.length, successes, runReason);
    console.log(JSON.stringify({
      monitor: "article-url",
      day: day,
      checked_this_tick: checked.length,
      max_per_tick: maxRequestsThisRun,
      gap_between_requests_seconds: config.gap_between_requests_seconds,
      no_candidate_reason: noCandidate,
      results: checked
    }));
    return {
      status: runStatus,
      checked_count: checked.length,
      success_count: successes,
      reason: noCandidate
    };
  } catch (error) {
    await finish("failed", 0, 0, String(error && error.message ? error.message : error).slice(0, 1000));
    throw error;
  } finally {
    await db.prepare(
      "DELETE FROM link_monitor_lock WHERE lock_key = ? AND owner = ?"
    ).bind("global", lockOwner).run();
  }
}

export async function getLinkMonitorReport(env, requestedDay) {
  if (!env.DB) throw new Error("缺少 D1 数据库绑定 DB。");
  await ensureSchema(env.DB);
  const taskConfig = await loadTaskConfig(env.DB);
  const maxDailyRequests = 480 * taskConfig.requests_per_invocation;
  const day = /^\d{4}-\d{2}-\d{2}$/.test(requestedDay || "")
    ? requestedDay
    : beijingDay(Date.now());
  // 统计日期是北京时间自然日；北京时间日末对应 UTC 15:59:59.999。
  const nowMs = Date.parse(day + "T15:59:59.999Z");

  const rowsResult = await env.DB.prepare(
    "SELECT u.url, u.title, u.category, u.published_at, COALESCE(d.success_count, 0) AS success_count, " +
    "COALESCE(d.attempt_count, 0) AS attempt_count, d.last_checked_at, d.last_success_at, " +
    "d.last_status, d.classification, d.last_error, d.next_check_at " +
    "FROM link_monitor_urls u LEFT JOIN link_monitor_daily d ON d.url = u.url AND d.day_utc = ? " +
    "WHERE u.active = 1 ORDER BY CASE WHEN datetime(u.published_at) IS NULL THEN 1 ELSE 0 END, datetime(u.published_at) DESC, u.title, u.url"
  ).bind(day).all();

  // 监控报告仅展示在所选统计日期仍有每日检查目标的链接。
  // 无有效发布日期或检查周期已结束（每日目标为 0）的链接不进入统计和明细。
  const rows = (rowsResult.results || []).map(row => {
    const ageMonths = ageInCalendarMonths(row.published_at, nowMs);
    const target = dailySuccessTarget(row.published_at, nowMs);
    const successes = Number(row.success_count || 0);
    return {
      ...row,
      age_months: ageMonths,
      daily_success_target: target,
      remaining_successes: Math.max(0, target - successes),
      target_met: successes >= target
    };
  }).filter(row => row.daily_success_target > 0);
  const hostStatesResult = await env.DB.prepare(
    "SELECT h.host, h.blocked_until, h.block_reason, h.updated_at, COUNT(u.url) AS affected_urls " +
    "FROM link_monitor_host_state h LEFT JOIN link_monitor_urls u ON u.host = h.host AND u.active = 1 " +
    "GROUP BY h.host, h.blocked_until, h.block_reason, h.updated_at ORDER BY h.blocked_until DESC"
  ).all();
  const hostStates = (hostStatesResult.results || []).map(item => ({
    ...item,
    is_blocked: Boolean(item.blocked_until && Date.parse(item.blocked_until) > Date.now())
  }));
  const total = rows.length;
  const completed = rows.filter(row => row.target_met).length;
  const successTotal = rows.reduce((sum, row) => sum + Number(row.success_count || 0), 0);
  const attemptsTotal = rows.reduce((sum, row) => sum + Number(row.attempt_count || 0), 0);
  const required = rows.reduce((sum, row) => sum + row.daily_success_target, 0);

  return {
    day_utc: day,
    timezone: "Asia/Shanghai",
    target_policy: "北京时间：发布后 0–30 天每天成功 8 次；此后每满 1 个日历月减少 1 次，降至 0 次停止；无有效发布日期不检查", 
    total_urls: total,
    completed_urls: completed,
    incomplete_urls: total - completed,
    total_successes: successTotal,
    total_attempts: attemptsTotal,
    required_successes: required,
    maximum_scheduled_requests_per_day: maxDailyRequests,
    capacity_feasible: required <= maxDailyRequests,
    host_states: hostStates,
    blocked_host_count: hostStates.filter(item => item.is_blocked).length,
    blocked_url_count: hostStates.filter(item => item.is_blocked).reduce((sum, item) => sum + Number(item.affected_urls || 0), 0),
    urls: rows
  };
}
