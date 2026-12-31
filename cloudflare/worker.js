import { getLinkMonitorReport, getLinkMonitorTaskManagement, updateLinkMonitorTaskConfig, runLinkMonitor } from "./link-monitor.js";
const ALLOWED_ORIGINS = new Set(["https://alanchanchn.github.io"]);
const ALLOWED_HOSTS = new Set([
  "blog.csdn.net", "download.csdn.net", "alanchan2win.blog.csdn.net", "cloud.tencent.com", "developer.aliyun.com"
]);
const GITHUB_REPO = "alanchanchn/articles";
const CATALOG_PATH = "data/catalog.json";
const ADMIN_PAGE = "https://alanchanchn.github.io/articles/admin/";

function corsHeaders(origin) {
  return {
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Methods": "GET, POST, PUT, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization",
    "Vary": "Origin"
  };
}
function json(data, status, origin, extra = {}) {
  return new Response(JSON.stringify(data), {
    status: status || 200,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      ...corsHeaders(origin),
      ...extra
    }
  });
}
function b64url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}
function fromB64url(value) {
  const normalized = value.replace(/-/g, "+").replace(/_/g, "/");
  const binary = atob(normalized + "=".repeat((4 - normalized.length % 4) % 4));
  return Uint8Array.from(binary, char => char.charCodeAt(0));
}
function randomToken() {
  return b64url(crypto.getRandomValues(new Uint8Array(32)));
}
function cookieValue(request, name) {
  const cookie = request.headers.get("Cookie") || "";
  const match = cookie.match(new RegExp("(?:^|;\\s*)" + name + "=([^;]*)"));
  return match ? decodeURIComponent(match[1]) : "";
}
function clearStateCookie() {
  return "oauth_state=; Max-Age=0; Path=/admin-api; Secure; HttpOnly; SameSite=Lax";
}
async function hmacKey(secret) {
  return crypto.subtle.importKey("raw", new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
}
async function createSession(login, secret) {
  const payload = b64url(new TextEncoder().encode(JSON.stringify({
    login: login, exp: Math.floor(Date.now() / 1000) + 4 * 60 * 60
  })));
  const signature = await crypto.subtle.sign("HMAC", await hmacKey(secret), new TextEncoder().encode(payload));
  return payload + "." + b64url(new Uint8Array(signature));
}
async function verifySession(request, env) {
  const authorization = request.headers.get("Authorization") || "";
  const match = authorization.match(/^Bearer ([A-Za-z0-9._-]+)$/);
  if (!match || !env.SESSION_SECRET) return null;
  const parts = match[1].split(".");
  if (parts.length !== 2) return null;
  try {
    const valid = await crypto.subtle.verify("HMAC", await hmacKey(env.SESSION_SECRET),
      fromB64url(parts[1]), new TextEncoder().encode(parts[0]));
    if (!valid) return null;
    const payload = JSON.parse(new TextDecoder().decode(fromB64url(parts[0])));
    if (String(payload.login || "").toLowerCase() !== String(env.ADMIN_GITHUB_LOGIN || "").toLowerCase() ||
        !Number.isInteger(payload.exp) || payload.exp <= Math.floor(Date.now() / 1000)) return null;
    return payload;
  } catch {
    return null;
  }
}
function normalizeArticleUrl(value) {
  if (typeof value !== "string" || value.length > 2048) return null;
  let url;
  try { url = new URL(value); } catch { return null; }
  if (url.protocol !== "https:" || !ALLOWED_HOSTS.has(url.hostname)) return null;
  if (url.username || url.password || !url.pathname || url.pathname === "/") return null;
  return url.origin + url.pathname;
}
function canonicalCatalogUrl(value) {
  if (typeof value !== "string" || value.length > 2048) return null;
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" || url.username || url.password || !url.hostname) return null;
    return url.origin + url.pathname;
  } catch {
    return null;
  }
}
function validateCatalog(catalog) {
  if (!catalog || typeof catalog !== "object" || catalog.schema_version !== 1 ||
      !Array.isArray(catalog.articles) || !catalog.topics || typeof catalog.topics !== "object" ||
      Array.isArray(catalog.topics)) return "数据结构不正确：需要 schema_version=1、articles 数组和 topics 对象。";
  if (catalog.articles.length > 10000) return "文章数量超过上限。";
  const seen = new Set();
  const byUrl = new Map();
  const categories = new Set();
  for (let i = 0; i < catalog.articles.length; i++) {
    const item = catalog.articles[i], n = i + 1;
    if (!item || typeof item !== "object" || Array.isArray(item)) return "第 " + n + " 条记录不是对象。";
    for (const field of ["url", "title", "category", "type", "published_at"]) {
      if (!Object.prototype.hasOwnProperty.call(item, field)) return "第 " + n + " 条记录缺少字段：" + field;
    }
    if (typeof item.title !== "string" || !item.title.trim() || item.title.length > 500)
      return "第 " + n + " 条记录的标题为空或过长。";
    if (typeof item.category !== "string" || !item.category.trim() || item.category.length > 80)
      return "第 " + n + " 条记录的分类为空或过长。";
    if (!["article", "download", "external"].includes(item.type))
      return "第 " + n + " 条记录的类型无效。";
    const normalized = canonicalCatalogUrl(item.url);
    if (!normalized) return "第 " + n + " 条记录的 URL 必须是有效的 HTTPS 地址。";
    if (seen.has(item.url)) return "发现重复 URL：" + item.url;
    seen.add(item.url);
    byUrl.set(item.url, item);
    categories.add(item.category);
    if (item.date_status === "legacy_unknown") {
      if (item.published_at !== null) return "第 " + n + " 条记录的 legacy_unknown 日期必须保持 null。";
    } else if (typeof item.published_at !== "string" || !item.published_at.trim() ||
        Number.isNaN(Date.parse(item.published_at))) {
      return "第 " + n + " 条记录的发布时间必须是有效 ISO 8601 日期，未知日期请使用 legacy_unknown。";
    }
  }
  const topicNames = new Set(Object.keys(catalog.topics));
  for (const category of categories) if (!topicNames.has(category))
    return "分类缺少对应专题配置：" + category;
  for (const topicName of topicNames) if (!categories.has(topicName))
    return "专题配置没有对应文章分类：" + topicName;

  for (const [topicName, config] of Object.entries(catalog.topics)) {
    if (!config || typeof config !== "object" || Array.isArray(config))
      return "专题 " + topicName + " 的配置必须是对象。";
    const sections = config.sections === undefined ? [] : config.sections;
    if (!Array.isArray(sections)) return "专题 " + topicName + " 的 sections 必须是数组。";
    const allowedCross = new Set(Array.isArray(config.cross_category_urls) ? config.cross_category_urls : []);
    const used = new Set(), sectionIds = new Set();
    for (let si = 0; si < sections.length; si++) {
      const section = sections[si], sn = si + 1;
      if (!section || typeof section !== "object" || Array.isArray(section))
        return "专题 " + topicName + " 第 " + sn + " 个板块必须是对象。";
      if (section.id) {
        if (sectionIds.has(section.id)) return "专题 " + topicName + " 存在重复板块 ID：" + section.id;
        sectionIds.add(section.id);
      }
      const urls = section.article_urls === undefined ? [] : section.article_urls;
      if (!Array.isArray(urls)) return "专题 " + topicName + " 第 " + sn + " 个板块的 article_urls 必须是数组。";
      const sectionUrls = new Set();
      for (const articleUrl of urls) {
        if (!byUrl.has(articleUrl)) return "专题 " + topicName + " 引用了不存在的文章：" + articleUrl;
        if (sectionUrls.has(articleUrl)) return "专题 " + topicName + " 的板块中存在重复文章：" + articleUrl;
        sectionUrls.add(articleUrl);
        if (byUrl.get(articleUrl).category !== topicName && !allowedCross.has(articleUrl))
          return "专题 " + topicName + " 的跨分类文章未登记在 cross_category_urls：" + articleUrl;
        if (used.has(articleUrl)) return "专题 " + topicName + " 的文章重复出现在多个板块：" + articleUrl;
        used.add(articleUrl);
      }
      const entries = section.catalog_entries === undefined ? [] : section.catalog_entries;
      if (!Array.isArray(entries)) return "专题 " + topicName + " 的 catalog_entries 必须是数组。";
      for (const entry of entries) {
        if (!entry || typeof entry !== "object" || !String(entry.title || "").trim())
          return "专题 " + topicName + " 的目录补充条目必须有标题。";
        for (const anchor of ["before_url", "after_url"]) {
          if (entry[anchor] && !sectionUrls.has(entry[anchor]))
            return "专题 " + topicName + " 的目录补充条目锚点不属于当前板块：" + entry[anchor];
        }
      }
    }
    for (const crossUrl of allowedCross) {
      if (!byUrl.has(crossUrl)) return "专题 " + topicName + " 的 cross_category_urls 包含不存在的 URL：" + crossUrl;
      if (!used.has(crossUrl)) return "专题 " + topicName + " 的 cross_category_urls 存在未使用的 URL：" + crossUrl;
    }
    const guides = config.source_guides === undefined ? [] : config.source_guides;
    if (!Array.isArray(guides)) return "专题 " + topicName + " 的 source_guides 必须是数组。";
    for (const guide of guides) if (!guide || typeof guide !== "object" || !guide.url)
      return "专题 " + topicName + " 的 source_guides 中存在缺少 URL 的记录。";
  }
  return null;
}
async function githubRequest(path, env, options = {}) {
  const response = await fetch("https://api.github.com" + path, {
    ...options,
    headers: {
      "Accept": "application/vnd.github+json",
      "Authorization": "Bearer " + env.GITHUB_TOKEN,
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "articles-catalog-admin",
      ...(options.headers || {})
    }
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.message || "GitHub API error (" + response.status + ")");
    error.status = response.status;
    throw error;
  }
  return data;
}
async function readCatalog(env) {
  const data = await githubRequest("/repos/" + GITHUB_REPO + "/contents/" + CATALOG_PATH + "?ref=main", env);
  const bytes = Uint8Array.from(atob(data.content.replace(/\s/g, "")), c => c.charCodeAt(0));
  return {
    catalog: JSON.parse(new TextDecoder().decode(bytes)),
    sha: data.sha,
    html_url: data.html_url
  };
}
function encodeBase64(text) {
  const bytes = new TextEncoder().encode(text);
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary);
}
async function oauthCallback(request, env, url) {
  const state = url.searchParams.get("state") || "";
  const expected = cookieValue(request, "oauth_state");
  if (!state || !expected || state !== expected) {
    return new Response("OAuth state 校验失败，请返回管理页面重新登录。", {
      status: 400, headers: { "Content-Type": "text/plain; charset=utf-8", "Set-Cookie": clearStateCookie() }
    });
  }
  if (url.searchParams.get("error")) {
    return new Response("GitHub 登录未完成，请返回管理页面重试。", {
      status: 400, headers: { "Content-Type": "text/plain; charset=utf-8", "Set-Cookie": clearStateCookie() }
    });
  }
  const code = url.searchParams.get("code");
  if (!code) return new Response("缺少 OAuth code。", { status: 400 });
  const tokenResponse = await fetch("https://github.com/login/oauth/access_token", {
    method: "POST",
    headers: { "Accept": "application/json", "Content-Type": "application/json" },
    body: JSON.stringify({
      client_id: env.GITHUB_CLIENT_ID,
      client_secret: env.GITHUB_CLIENT_SECRET,
      code: code,
      redirect_uri: new URL("/admin-api/callback", request.url).toString()
    })
  });
  const tokenData = await tokenResponse.json();
  if (!tokenResponse.ok || !tokenData.access_token)
    return new Response("无法取得 GitHub 登录授权。", { status: 502 });
  const userResponse = await fetch("https://api.github.com/user", {
    headers: {
      "Authorization": "Bearer " + tokenData.access_token,
      "Accept": "application/vnd.github+json",
      "User-Agent": "articles-catalog-admin"
    }
  });
  const user = await userResponse.json();
  if (!userResponse.ok ||
      String(user.login || "").toLowerCase() !== String(env.ADMIN_GITHUB_LOGIN || "").toLowerCase()) {
    return new Response("当前 GitHub 账号没有管理权限。", {
      status: 403, headers: { "Content-Type": "text/plain; charset=utf-8", "Set-Cookie": clearStateCookie() }
    });
  }
  const session = await createSession(user.login, env.SESSION_SECRET);
  return new Response(null, {
    status: 302,
    headers: {
      "Location": ADMIN_PAGE + "#session=" + encodeURIComponent(session),
      "Cache-Control": "no-store",
      "Set-Cookie": clearStateCookie()
    }
  });
}
export default {
  async scheduled(controller, env) {
    await runLinkMonitor(env, () => readCatalog(env), controller);
  },
  async fetch(request, env) {
    const url = new URL(request.url);
    const origin = request.headers.get("Origin") || "";

    if (url.pathname === "/admin-api/login" && request.method === "GET") {
      if (!env.GITHUB_CLIENT_ID || !env.ADMIN_GITHUB_LOGIN)
        return new Response("OAuth 尚未配置。", { status: 503 });
      const state = randomToken();
      const authorize = new URL("https://github.com/login/oauth/authorize");
      authorize.searchParams.set("client_id", env.GITHUB_CLIENT_ID);
      authorize.searchParams.set("redirect_uri", new URL("/admin-api/callback", request.url).toString());
      authorize.searchParams.set("scope", "read:user");
      authorize.searchParams.set("state", state);
      return new Response(null, {
        status: 302,
        headers: {
          "Location": authorize.toString(),
          "Cache-Control": "no-store",
          "Set-Cookie": "oauth_state=" + encodeURIComponent(state) +
            "; Max-Age=600; Path=/admin-api; Secure; HttpOnly; SameSite=Lax"
        }
      });
    }
    if (url.pathname === "/admin-api/callback" && request.method === "GET") {
      try { return await oauthCallback(request, env, url); }
      catch { return new Response("GitHub OAuth 处理失败，请稍后重试。", { status: 502 }); }
    }

    if (!ALLOWED_ORIGINS.has(origin)) return new Response("Forbidden", { status: 403 });
    if (request.method === "OPTIONS") {
      return new Response(null, {
        status: 204,
        headers: { ...corsHeaders(origin), "Access-Control-Max-Age": "86400" }
      });
    }

    if (url.pathname.startsWith("/admin-api/")) {
      const session = await verifySession(request, env);
      if (!session) return json({ error: "登录已失效，请重新登录。" }, 401, origin);

      if (url.pathname === "/admin-api/me" && request.method === "GET")
        return json({ login: session.login, expires_at: session.exp }, 200, origin);

      if (url.pathname === "/admin-api/link-monitor" && request.method === "GET") {
        try {
          return json(await getLinkMonitorReport(env, url.searchParams.get("day")), 200, origin);
        } catch (error) {
          return json({ error: error.message || "读取链接监控报告失败。" }, 500, origin);
        }
      }

      if (url.pathname === "/admin-api/tasks" && request.method === "GET") {
        try {
          return json(await getLinkMonitorTaskManagement(env), 200, origin);
        } catch (error) {
          return json({ error: error.message || "读取任务管理信息失败。" }, 500, origin);
        }
      }

      if (url.pathname === "/admin-api/tasks/config" && request.method === "PUT") {
        let body;
        try { body = await request.json(); }
        catch { return json({ error: "请求 JSON 格式错误。" }, 400, origin); }
        try {
          const config = await updateLinkMonitorTaskConfig(env, body && body.config, session.login);
          return json({ ok: true, config }, 200, origin);
        } catch (error) {
          return json({ error: error.message || "保存任务配置失败。" }, 400, origin);
        }
      }

      if (url.pathname === "/admin-api/tasks/run" && request.method === "POST") {
        try {
          const result = await runLinkMonitor(env, () => readCatalog(env), { scheduledTime: Date.now(), manual: true });
          return json({ ok: true, result }, 200, origin);
        } catch (error) {
          return json({ error: error.message || "手动执行任务失败。" }, 500, origin);
        }
      }

      if (url.pathname === "/admin-api/catalog" && request.method === "GET") {
        try { return json(await readCatalog(env), 200, origin); }
        catch (error) { return json({ error: error.message || "读取 catalog 失败。" }, error.status || 502, origin); }
      }

      if (url.pathname === "/admin-api/catalog" && request.method === "PUT") {
        let body;
        try { body = await request.json(); }
        catch { return json({ error: "请求 JSON 格式错误。" }, 400, origin); }
        const validationError = validateCatalog(body && body.catalog);
        if (validationError) return json({ error: validationError }, 400, origin);
        if (typeof body.sha !== "string" || !body.sha)
          return json({ error: "缺少版本 SHA，请刷新后重试。" }, 400, origin);
        try {
          const updated = await githubRequest("/repos/" + GITHUB_REPO + "/contents/" + CATALOG_PATH, env, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              message: "管理后台：维护文章目录数据",
              content: encodeBase64(JSON.stringify(body.catalog, null, 2) + "\n"),
              sha: body.sha,
              branch: "main"
            })
          });
          return json({
            ok: true,
            commit_sha: updated.commit && updated.commit.sha,
            commit_url: updated.commit && updated.commit.html_url
          }, 200, origin);
        } catch (error) {
          const status = error.status === 409 || error.status === 422 ? 409 : (error.status || 502);
          return json({
            error: status === 409 ? "数据已被其他提交更新。请重新加载最新数据，再重新编辑。" : (error.message || "保存失败。")
          }, status, origin);
        }
      }
      return json({ error: "Not found" }, 404, origin);
    }

    if (url.pathname === "/click" && request.method === "POST") {
      let body;
      try { body = await request.json(); }
      catch { return json({ error: "Invalid JSON" }, 400, origin); }
      const articleUrl = normalizeArticleUrl(body && body.url);
      if (!articleUrl) return json({ error: "Unsupported article URL" }, 400, origin);
      const today = new Date().toISOString().slice(0, 10);
      try {
        await env.DB.prepare(
          "INSERT INTO article_clicks (article_url, visit_date, clicks) VALUES (?, ?, 1) " +
          "ON CONFLICT(article_url, visit_date) DO UPDATE SET clicks = clicks + 1"
        ).bind(articleUrl, today).run();
      } catch {
        return json({ error: "Unable to record click" }, 500, origin);
      }
      return json({ ok: true }, 202, origin);
    }

    if (url.pathname === "/popular" && request.method === "GET") {
      const daysValue = Number(url.searchParams.get("days") || 30);
      const limitValue = Number(url.searchParams.get("limit") || 8);
      const days = Number.isInteger(daysValue) ? Math.min(90, Math.max(1, daysValue)) : 30;
      const limit = Number.isInteger(limitValue) ? Math.min(20, Math.max(1, limitValue)) : 8;
      const since = new Date(Date.now() - (days - 1) * 86400000).toISOString().slice(0, 10);
      try {
        const result = await env.DB.prepare(
          "SELECT article_url, " +
          "SUM(CASE WHEN visit_date >= ? THEN clicks ELSE 0 END) AS recent_clicks, " +
          "SUM(clicks) AS total_clicks FROM article_clicks GROUP BY article_url " +
          "HAVING recent_clicks > 0 ORDER BY recent_clicks DESC, total_clicks DESC LIMIT ?"
        ).bind(since, limit).all();
        return json({
          days: days, updated_at: new Date().toISOString(), articles: result.results || []
        }, 200, origin, { "Cache-Control": "public, max-age=60" });
      } catch {
        return json({ error: "Unable to load popular articles" }, 500, origin);
      }
    }
    return json({ error: "Not found" }, 404, origin);
  }
};
