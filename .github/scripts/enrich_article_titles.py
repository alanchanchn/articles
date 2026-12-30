#!/usr/bin/env python3
"""Resolve article titles from CSDN's public author-list API and linked-page metadata.

No title is guessed: only titles returned by CSDN or by the linked page itself
replace a placeholder. Failed lookups remain explicitly marked for review.
"""
import base64
import gzip
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

DATA = "data/articles.json.gz.b64"
API = "https://blog.csdn.net/community/home-api/v1/get-business-list"
UA = "Mozilla/5.0 (compatible; ArticleIndexBot/1.0; +https://github.com/alanchanchn/articles)"


def get(url, referer="https://blog.csdn.net/"):
    request = Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/json,text/html,*/*",
        "Referer": referer,
    })
    with urlopen(request, timeout=10) as response:
        return response.read()


def clean_title(value):
    if not value:
        return ""
    value = html.unescape(re.sub(r"<[^>]+>", "", str(value)))
    value = re.sub(r"\s+", " ", value).strip()
    value = re.sub(r"\s*[-_|]\s*CSDN(?:博客|下载)?\s*$", "", value, flags=re.I)
    return value


def account_for(url):
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if host.endswith(".blog.csdn.net"):
        return host.split(".")[0]
    parts = [part for part in parsed.path.split("/") if part]
    return parts[0] if parts else ""


def fetch_account_titles(username):
    found = {}
    total = None
    for page in range(1, 11):
        params = {
            "page": page, "size": 100, "businessType": "blog", "orderby": "",
            "noMore": "false", "year": "", "month": "", "username": username,
        }
        url = API + "?" + urlencode(params)
        try:
            payload = json.loads(get(url).decode("utf-8", "replace"))
            data = payload.get("data") or {}
            items = data.get("list") or []
            if total is None and data.get("total") is not None:
                try:
                    total = int(data.get("total"))
                except (TypeError, ValueError):
                    total = None
            if not items:
                break
            for item in items:
                article_id = str(item.get("articleId") or item.get("id") or "")
                title = clean_title(item.get("title"))
                if article_id and title:
                    found[article_id] = title
            if total is not None and len(found) >= total:
                break
            if data.get("noMore") is True:
                break
        except Exception as exc:
            print(f"[WARN] CSDN API {username} page {page}: {exc}")
            break
        time.sleep(0.6)
    print(f"[INFO] {username}: fetched {len(found)} article titles")
    return found


def fetch_page_title(url):
    parsed = urlparse(url)
    referer = "https://download.csdn.net/" if "download.csdn.net" in url else f"{parsed.scheme}://{parsed.netloc}/"
    try:
        document = get(url, referer).decode("utf-8", "replace")
        patterns = (
            r'<meta[^>]+property="og:title"[^>]+content="([^"]+)',
            r'<meta[^>]+content="([^"]+)"[^>]+property="og:title"',
            r'<title[^>]*>(.*?)</title>',
        )
        for pattern in patterns:
            match = re.search(pattern, document, re.I | re.S)
            if match:
                title = clean_title(match.group(1))
                if title:
                    return title
    except Exception as exc:
        print(f"[WARN] page metadata {url}: {exc}")
    return ""


def main():
    packed = open(DATA, "rb").read().strip()
    document = json.loads(gzip.decompress(base64.b64decode(packed)).decode("utf-8"))
    rows = document["articles"]

    accounts = sorted({account_for(row[0]) for row in rows if row[3] == "article"})
    title_maps = {username: fetch_account_titles(username) for username in accounts}
    # CSDN subdomains can be legacy aliases of the same account; article IDs are globally unique.
    all_titles = {}
    for titles in title_maps.values():
        all_titles.update(titles)

    updated_api = 0
    updated_page = 0
    unresolved = []

    # Fetch non-article page titles concurrently; serial requests can take many minutes.
    page_candidates = [row for row in rows if row[3] == "external" and (row[4] == "needs_verification" or "标题待核实" in (row[1] or "") or (row[1] or "").startswith(("文章 ", "下载资源 ", "外部文章 ")))]
    page_titles = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch_page_title, row[0]): row[0] for row in page_candidates}
        for future in as_completed(futures):
            url = futures[future]
            try:
                page_titles[url] = future.result()
            except Exception as exc:
                print(f"[WARN] page title lookup {url}: {exc}")
                page_titles[url] = ""

    for row in rows:
        url, old_title, category, kind, status = row[:5]
        current = old_title or ""
        placeholder = (
            status == "needs_verification"
            or "标题待核实" in current
            or current.startswith(("文章 ", "下载资源 ", "外部文章 "))
        )

        if kind == "article":
            match = re.search(r"/(?:article/details/|article/)(\d+)", url)
            title = all_titles.get(match.group(1)) if match else ""
            if title and (placeholder or not current):
                row[1] = title
                row[4] = "from_csdn_api"
                updated_api += 1
        elif placeholder:
            title = page_titles.get(url, "")
            if title:
                row[1] = title
                row[4] = "from_page"
                updated_page += 1

        if row[4] == "needs_verification":
            unresolved.append({"url": url, "title": row[1], "type": kind})
        del row[5:]

    counts = Counter(row[3] for row in rows)
    document["counts"] = {
        "total_unique_urls": len(rows),
        "articles": counts["article"],
        "downloads": counts["download"],
        "external": counts["external"],
    }

    compressed = gzip.compress(
        json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        mtime=0,
    )
    with open(DATA, "wb") as output:
        output.write(base64.b64encode(compressed) + b"\n")

    report = {
        "updated_from_csdn_api": updated_api,
        "updated_from_page": updated_page,
        "unresolved_count": len(unresolved),
        "unresolved": unresolved,
    }
    with open("data/title_enrichment_report.json", "w", encoding="utf-8") as output:
        json.dump(report, output, ensure_ascii=False, indent=2)

    print(
        f"[DONE] total={len(rows)} api={updated_api} "
        f"page={updated_page} unresolved={len(unresolved)}"
    )


if __name__ == "__main__":
    main()
