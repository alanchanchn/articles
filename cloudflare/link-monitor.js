/**
 * Low-frequency, persistent ChatBI URL monitor.
 *
 * One URL is requested per five-minute Cron invocation. Requests are never
 * parallelized or retried in the same invocation. HTTP 2xx is the only
 * successful result counted toward the daily target.
 */
const TARGET_SUCCESSES_PER_URL_PER_DAY = 5;
const CRON_INTERVAL_MINUTES = 5;
const MAX_DAILY_REQUESTS = (24 * 60) / CRON_INTERVAL_MINUTES;
const REQUEST_TIMEOUT_MS = 15000;
const USER_AGENT = "ArticlesLinkMonitor/1.0 (+https://alanchanchn.github.io/articles/)";

function utcDay(value) {
  return new Date(value).toISOString().slice(0, 10);
}

function iso(value) {
  return new Date(value).toISOString();
}

function allowedArticleUrl(value) {
  if (typeof value !== "string" || value.length > 2048) return null;
  try {
    const url = new URL(value);
    const host = url.hostname.toLowerCase();
    const allowedHost = host === "blog.csdn.net" || host.endsWith(".blog.csdn.net");
    if (url.protocol !== "https:" || !allowedHost ||
        url.username || url.password ||
        !/^\/article\/details\/\d+\/?$/.test(url.pathname)) return null;
    return {
      url: url.origin + url.pathname,
      host: host
    };
  } catch {
    return null;
  }
}

async function ensureSchema(db) {
  const statements = [
    "CREATE TABLE IF NOT EXISTS link_monitor_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS link_monitor_urls (url TEXT PRIMARY KEY, host TEXT NOT NULL, title TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS link_monitor_daily (day_utc TEXT NOT NULL, url TEXT NOT NULL, success_count INTEGER NOT NULL DEFAULT 0, attempt_count INTEGER NOT NULL DEFAULT 0, last_checked_at TEXT, last_success_at TEXT, last_status INTEGER, classification TEXT, last_error TEXT, next_check_at TEXT, PRIMARY KEY(day_utc, url))",
    "CREATE TABLE IF NOT EXISTS link_monitor_host_state (host TEXT PRIMARY KEY, blocked_until TEXT, block_reason TEXT, updated_at TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS link_monitor_events (id INTEGER PRIMARY KEY AUTOINCREMENT, day_utc TEXT NOT NULL, checked_at TEXT NOT NULL, url TEXT NOT NULL, http_status INTEGER, success INTEGER NOT NULL, classification TEXT NOT NULL, elapsed_ms INTEGER NOT NULL, error TEXT)",
    "CREATE INDEX IF NOT EXISTS idx_link_monitor_daily_day_success ON link_monitor_daily(day_utc, success_count)",
    "CREATE INDEX IF NOT EXISTS idx_link_monitor_events_day_checked ON link_monitor_events(day_utc, checked_at)"
  ];
  for (const sql of statements) await db.prepare(sql).run();
}

async function syncUrlsOncePerDay(env, loadCatalog, day) {
  const db = env.DB;
  const meta = await db.prepare(
    "SELECT value FROM link_monitor_meta WHERE key = ?"
  ).bind("catalog_sync_day").first();

  if (meta && meta.value === day) return;

  const loaded = await loadCatalog();
  const articles = loaded && loaded.catalog && loaded.catalog.articles;
  if (!Array.isArray(articles)) throw new Error("文章目录缺少 articles 数组。");

  const records = [];
  const seen = new Set();
  for (const article of articles) {
    if (!article || article.category !== "ChatBI" || article.type !== "article") continue;
    const parsed = allowedArticleUrl(article.url);
    if (!parsed || seen.has(parsed.url)) continue;
    seen.add(parsed.url);
    records.push({
      url: parsed.url,
      host: parsed.host,
      title: String(article.title || parsed.url).trim().slice(0, 500)
    });
  }

  if (records.length === 0) throw new Error("没有同步到有效的 ChatBI CSDN 文章链接；为避免误停用清单，本次不更新 URL 清单。");

  await db.prepare("UPDATE link_monitor_urls SET active = 0").run();
  const now = iso(Date.now());
  const upserts = records.map(item => db.prepare(
    "INSERT INTO link_monitor_urls (url, host, title, active, updated_at) VALUES (?, ?, ?, 1, ?) " +
    "ON CONFLICT(url) DO UPDATE SET host = excluded.host, title = excluded.title, active = 1, updated_at = excluded.updated_at"
  ).bind(item.url, item.host, item.title, now));
  await db.batch(upserts);

  await db.prepare(
    "INSERT INTO link_monitor_meta (key, value) VALUES (?, ?) " +
    "ON CONFLICT(key) DO UPDATE SET value = excluded.value"
  ).bind("catalog_sync_day", day).run();

  await db.prepare(
    "DELETE FROM link_monitor_daily WHERE day_utc < ?"
  ).bind(utcDay(Date.now() - 30 * 86400000)).run();
  await db.prepare(
    "DELETE FROM link_monitor_events WHERE checked_at < ?"
  ).bind(iso(Date.now() - 30 * 86400000)).run();

  console.log("ChatBI monitor URL sync: " + records.length + " active URLs for " + day);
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

async function selectNextUrl(db, day, now) {
  return db.prepare(
    "SELECT u.url, u.host, u.title, COALESCE(d.success_count, 0) AS success_count, " +
    "COALESCE(d.attempt_count, 0) AS attempt_count " +
    "FROM link_monitor_urls u " +
    "LEFT JOIN link_monitor_daily d ON d.url = u.url AND d.day_utc = ? " +
    "LEFT JOIN link_monitor_host_state h ON h.host = u.host " +
    "WHERE u.active = 1 " +
    "AND COALESCE(d.success_count, 0) < ? " +
    "AND (d.next_check_at IS NULL OR d.next_check_at <= ?) " +
    "AND (h.blocked_until IS NULL OR h.blocked_until <= ?) " +
    "AND NOT (COALESCE(d.classification, '') = 'unavailable' AND COALESCE(d.attempt_count, 0) >= 2) " +
    "ORDER BY COALESCE(d.success_count, 0) ASC, COALESCE(d.last_checked_at, '') ASC, u.url ASC " +
    "LIMIT 1"
  ).bind(day, TARGET_SUCCESSES_PER_URL_PER_DAY, now, now).first();
}

async function requestOne(item) {
  const started = Date.now();
  let response = null;
  let error = null;
  try {
    response = await fetch(item.url, {
      method: "GET",
      redirect: "follow",
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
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
  await ensureSchema(env.DB);

  const scheduledAt = controller && controller.scheduledTime ? controller.scheduledTime : Date.now();
  const day = utcDay(scheduledAt);
  await syncUrlsOncePerDay(env, loadCatalog, day);

  const now = iso(Date.now());
  const item = await selectNextUrl(env.DB, day, now);
  if (!item) {
    console.log("ChatBI monitor: no eligible URL; all targets met, a URL is cooling down, or the host is paused.");
    return;
  }

  const result = await requestOne(item);
  await persistResult(env.DB, day, item, result);

  console.log(JSON.stringify({
    monitor: "chatbi-url",
    day: day,
    url: item.url,
    status: result.status,
    classification: result.classification,
    success_count_increment: result.success ? 1 : 0,
    elapsed_ms: result.elapsedMs,
    host_blocked_until: result.hostBlockedUntil
  }));
}

export async function getLinkMonitorReport(env, requestedDay) {
  if (!env.DB) throw new Error("缺少 D1 数据库绑定 DB。");
  await ensureSchema(env.DB);
  const day = /^\d{4}-\d{2}-\d{2}$/.test(requestedDay || "")
    ? requestedDay
    : utcDay(Date.now());

  const totalRow = await env.DB.prepare(
    "SELECT COUNT(*) AS total FROM link_monitor_urls WHERE active = 1"
  ).first();
  const rowsResult = await env.DB.prepare(
    "SELECT u.url, u.title, COALESCE(d.success_count, 0) AS success_count, " +
    "COALESCE(d.attempt_count, 0) AS attempt_count, d.last_checked_at, d.last_success_at, " +
    "d.last_status, d.classification, d.last_error, d.next_check_at " +
    "FROM link_monitor_urls u LEFT JOIN link_monitor_daily d ON d.url = u.url AND d.day_utc = ? " +
    "WHERE u.active = 1 ORDER BY u.title, u.url"
  ).bind(day).all();

  const rows = rowsResult.results || [];
  const total = Number(totalRow && totalRow.total || 0);
  const completed = rows.filter(row => Number(row.success_count) >= TARGET_SUCCESSES_PER_URL_PER_DAY).length;
  const successTotal = rows.reduce((sum, row) => sum + Number(row.success_count || 0), 0);
  const attemptsTotal = rows.reduce((sum, row) => sum + Number(row.attempt_count || 0), 0);

  return {
    day_utc: day,
    target_successes_per_url: TARGET_SUCCESSES_PER_URL_PER_DAY,
    total_urls: total,
    completed_urls: completed,
    incomplete_urls: total - completed,
    total_successes: successTotal,
    total_attempts: attemptsTotal,
    required_successes: total * TARGET_SUCCESSES_PER_URL_PER_DAY,
    maximum_scheduled_requests_per_day: MAX_DAILY_REQUESTS,
    capacity_feasible: total * TARGET_SUCCESSES_PER_URL_PER_DAY <= MAX_DAILY_REQUESTS,
    urls: rows
  };
}
