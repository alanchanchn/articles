const ALLOWED_ORIGINS = new Set([
  "https://alanchanchn.github.io"
]);

const ALLOWED_HOSTS = new Set([
  "blog.csdn.net",
  "alanchan2win.blog.csdn.net",
  "cloud.tencent.com",
  "developer.aliyun.com"
]);

function corsHeaders(origin) {
  return {
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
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

function normalizeArticleUrl(value) {
  if (typeof value !== "string" || value.length > 2048) return null;

  let url;
  try {
    url = new URL(value);
  } catch {
    return null;
  }

  if (url.protocol !== "https:" || !ALLOWED_HOSTS.has(url.hostname)) return null;
  if (url.username || url.password) return null;
  if (!url.pathname || url.pathname === "/") return null;

  // Do not store tracking parameters or fragments.
  return url.origin + url.pathname;
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin") || "";

    if (!ALLOWED_ORIGINS.has(origin)) {
      return new Response("Forbidden", { status: 403 });
    }

    if (request.method === "OPTIONS") {
      return new Response(null, {
        status: 204,
        headers: {
          ...corsHeaders(origin),
          "Access-Control-Max-Age": "86400"
        }
      });
    }

    const url = new URL(request.url);

    if (url.pathname === "/click" && request.method === "POST") {
      let body;
      try {
        body = await request.json();
      } catch {
        return json({ error: "Invalid JSON" }, 400, origin);
      }

      const articleUrl = normalizeArticleUrl(body && body.url);
      if (!articleUrl) {
        return json({ error: "Unsupported article URL" }, 400, origin);
      }

      const today = new Date().toISOString().slice(0, 10);
      try {
        await env.DB.prepare(
          "INSERT INTO article_clicks (article_url, visit_date, clicks) VALUES (?, ?, 1) " +
          "ON CONFLICT(article_url, visit_date) DO UPDATE SET clicks = clicks + 1"
        ).bind(articleUrl, today).run();
      } catch (error) {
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
          "SUM(clicks) AS total_clicks " +
          "FROM article_clicks " +
          "GROUP BY article_url " +
          "HAVING recent_clicks > 0 " +
          "ORDER BY recent_clicks DESC, total_clicks DESC " +
          "LIMIT ?"
        ).bind(since, limit).all();

        return json({
          days,
          updated_at: new Date().toISOString(),
          articles: result.results || []
        }, 200, origin, { "Cache-Control": "public, max-age=60" });
      } catch (error) {
        return json({ error: "Unable to load popular articles" }, 500, origin);
      }
    }

    return json({ error: "Not found" }, 404, origin);
  }
};
