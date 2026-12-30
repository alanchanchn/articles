#!/usr/bin/env python3
"""Validate the human-maintained article index."""
import json
import sys
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "articles.json"
ALLOWED_TYPES = {"article", "download", "external"}
REQUIRED = ("url", "title", "category", "type")


def main():
    document = json.loads(DATA.read_text(encoding="utf-8"))
    if document.get("schema_version") != 1:
        raise ValueError("schema_version must be 1")
    articles = document.get("articles")
    if not isinstance(articles, list):
        raise ValueError("articles must be a JSON array")

    seen = set()
    errors = []
    for index, item in enumerate(articles, start=1):
        if not isinstance(item, dict):
            errors.append(f"Record {index}: expected an object")
            continue
        for field in REQUIRED:
            if not isinstance(item.get(field), str) or not item[field].strip():
                errors.append(f"Record {index}: {field} is required")
        url = item.get("url", "")
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            errors.append(f"Record {index}: url must be an absolute HTTPS URL")
        if url in seen:
            errors.append(f"Record {index}: duplicate URL {url}")
        seen.add(url)
        if item.get("type") not in ALLOWED_TYPES:
            errors.append(f"Record {index}: type must be one of {sorted(ALLOWED_TYPES)}")
        published_at = item.get("published_at")
        if published_at:
            try:
                date.fromisoformat(published_at)
            except (TypeError, ValueError):
                try:
                    datetime.fromisoformat(published_at.replace("Z", "+00:00"))
                except (AttributeError, TypeError, ValueError):
                    errors.append(f"Record {index}: published_at must be ISO 8601")

    if errors:
        for error in errors:
            print(f"[ERROR] {error}")
        sys.exit(1)
    print(f"[OK] Validated {len(articles)} article records; no duplicate URLs.")


if __name__ == "__main__":
    main()
