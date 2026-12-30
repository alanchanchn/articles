#!/usr/bin/env python3
"""Enrich article titles from CSDN's public author-list API and page metadata.

This script never guesses titles. It only replaces placeholders when a title
is returned by the public API or the linked page's title metadata.
"""
import base64, gzip, html, json, re, time
from collections import Counter
from urllib.parse import urlparse, parse_qs, urlencode
from urllib.request import Request, urlopen

DATA = "data/articles.json.gz.b64"
API = "https://blog.csdn.net/community/home-api/v1/get-business-list"
UA = "Mozilla/5.0 (compatible; ArticleIndexBot/1.0; +https://github.com/alanchanchn/articles)"

def get(url, referer="https://blog.csdn.net/"):
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json,text/html,*/*", "Referer": referer})
    with urlopen(req, timeout=25) as r:
        return r.read()

def clean_title(value):
    if not value:
        return ""
    value = html.unescape(re.sub(r"<[^>]+>", "", str(value)))
    value = re.sub(r"\\s+", " ", value).strip()
    value = re.sub(r"\\s*[-_|]\\s*CSDN(?:博客|下载)?\\s*$", "", value, flags=re.I)
    return value

def account_for(url):
    p = urlparse(url)
    host = p.hostname or ""
    if host.endswith(".blog.csdn.net"):
        return host.split(".")[0]
    parts = [x for x in p.path.split("/") if x]
    return parts[0] if parts else ""

def fetch_account_titles(username):
    found = {}
    for page in range(1, 31):
        params = {"page": page, "size": 100, "businessType": "blog", "orderby": "",
                  "noMore": "false", "year": "", "month": "", "username": username}
        url = API + "?" + urlencode(params)
        try:
            payload = json.loads(get(url).decode("utf-8", "replace"))
            data = payload.get("data") or {}
            items = data.get("list") or []
            if not items:
                break
            for item in items:
                aid = str(item.get("articleId") or item.get("id") or "")
                title = clean_title(item.get("title"))
                if aid and title:
                    found[aid] = title
            if len(items) < 20 and data.get("noMore") is True:
                break
        except Exception as exc:
            print(f"[WARN] CSDN API {username} page {page}: {exc}")
            break
        time.sleep(0.6)
    print(f"[INFO] {username}: fetched {len(found)} article titles")
    return found

def page_title(url):
    try:
        raw = get(url, referer="https://download.csdn.net/" if "download.csdn.net" in url else urlparse(url).scheme + "://" + urlparse(url).netloc + "/")
        doc = raw.decode("utf-8", "replace")
        for pattern in (r'<meta[^>]+property=["\\']og:title["\\'][^>]+content=["\\']([^"\\']+)',
                        r'<meta[^>]+content=["\\']([^"\\']+)["\\'][^>]+property=["\\']og:title["\\']',
                        r'<title[^>]*>(.*?)</title>'):
            m = re.search(pattern, doc, re.I | re.S)
            if m:
                title = clean_title(m.group(1))
                if title:
                    return title
    except Exception as exc:
        print(f"[WARN] page metadata {url}: {exc}")
    return ""

def main():
    packed = open(DATA, "rb").read().strip()
    doc = json.loads(gzip.decompress(base64.b64decode(packed)).decode("utf-8"))
    rows = doc["articles"]
    accounts = sorted({account_for(a[0]) for a in rows if a[3] == "article"})
    title_maps = {u: fetch_account_titles(u) for u in accounts}
    updated_api = updated_page = 0
    unresolved = []
    for row in rows:
        url, old_title, category, kind, status = row[:5]
        current = old_title or ""
        is_placeholder = status == "needs_verification" or "标题待核实" in current or current.startswith(("文章 ", "下载资源 ", "外部文章 "))
        if kind == "article":
            aid = re.search(r"/(?:article/details/|article/)(\\d+)", url)
            username = account_for(url)
            title = title_maps.get(username, {}).get(aid.group(1)) if aid else ""
            if title and (is_placeholder or not current):
                row[1] = title
                row[4] = "from_csdn_api"
                updated_api += 1
        elif is_placeholder:
            title = page_title(url)
            if title:
                row[1] = title
                row[4] = "from_page"
                updated_page += 1
        if row[4] == "needs_verification":
            unresolved.append({"url": url, "title": row[1], "type": kind})
        if len(row) > 5:
            del row[5:]
    counts = Counter(row[3] for row in rows)
    doc["counts"] = {"total_unique_urls": len(rows), "articles": counts["article"],
                     "downloads": counts["download"], "external": counts["external"]}
    encoded = base64.b64encode(gzip.compress(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), mtime=0))
    open(DATA, "wb").write(encoded + b"\\n")
    with open("data/title_enrichment_report.json", "w", encoding="utf-8") as f:
        json.dump({"updated_from_csdn_api": updated_api, "updated_from_page": updated_page,
                   "unresolved_count": len(unresolved), "unresolved": unresolved}, f, ensure_ascii=False, indent=2)
    print(f"[DONE] total={len(rows)} api={updated_api} page={updated_page} unresolved={len(unresolved)}")
if __name__ == "__main__":
    main()
