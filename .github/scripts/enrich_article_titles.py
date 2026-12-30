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
from urllib.error import HTTPError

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
        payload = None
        for attempt in range(2):
            try:
                payload = json.loads(get(url).decode("utf-8", "replace"))
                break
            except HTTPError as exc:
                if exc.code == 521 and attempt == 0:
                    # Respect the upstream throttle: wait before one retry.
                    print(f"[WARN] CSDN API {username} page {page}: HTTP 521; retrying after backoff")
                    time.sleep(20)
                    continue
                print(f"[WARN] CSDN API {username} page {page}: {exc}")
                break
            except Exception as exc:
                print(f"[WARN] CSDN API {username} page {page}: {exc}")
                break
        if payload is None:
            break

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
        if total is None and data.get("noMore") is True:
            break

        # Keep requests deliberately spaced to avoid stressing the public API.
        time.sleep(5)

    print(f"[INFO] {username}: fetched {len(found)} article titles")
    return found
