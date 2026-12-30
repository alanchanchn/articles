#!/usr/bin/env python3
"""Check public article links without treating anti-bot responses as dead links."""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "articles.json"
OUTPUT = ROOT / "link-check-report.json"
UA = "Mozilla/5.0 (compatible; ArticleIndexLinkChecker/1.0)"
TIMEOUT = 20
WORKERS = 4


def check(item):
    url = item["url"]
    request = Request(url, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            status = response.status
            final_url = response.geturl()
        result = "ok" if 200 <= status < 400 else "unknown"
        return {**item, "http_status": status, "result": result, "final_url": final_url}
    except HTTPError as exc:
        status = exc.code
        # 401/403/429 and server errors are not proof that a public article is gone.
        result = "broken" if status in (404, 410) else "unknown"
        return {**item, "http_status": status, "result": result, "detail": str(exc)}
    except (URLError, TimeoutError, OSError) as exc:
        return {**item, "http_status": None, "result": "unknown", "detail": str(exc)}


def main():
    document = json.loads(DATA.read_text(encoding="utf-8"))
    items = document["articles"]
    results = []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = [pool.submit(check, item) for item in items]
        for future in as_completed(futures):
            results.append(future.result())

    order = {item["url"]: index for index, item in enumerate(items)}
    results.sort(key=lambda row: order[row["url"]])
    counts = {
        key: sum(row["result"] == key for row in results)
        for key in ("ok", "broken", "unknown")
    }
    title_issues = [
        {"url": item["url"], "title": item["title"], "category": item["category"]}
        for item in items
        if item.get("title_status") == "needs_verification"
        or not item.get("title", "").strip()
        or re.match(r"^(文章|下载资源|外部文章)\\s+\\d+", item.get("title", ""))
    ]
    report = {
        "checked_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total": len(results),
        "counts": counts,
        "title_issue_count": len(title_issues),
        "title_issues": title_issues,
        "links": results,
        "interpretation": {
            "broken": "Only HTTP 404 and 410 are classified as broken.",
            "unknown": "Includes 401/403/429, server errors, network failures and timeouts; review manually.",
        },
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps({"total": len(results), "counts": counts, "title_issue_count": len(title_issues)}, ensure_ascii=False))
    if counts["broken"]:
        print(f"[WARN] {counts['broken']} links returned 404/410; inspect the report artifact.")


if __name__ == "__main__":
    main()
