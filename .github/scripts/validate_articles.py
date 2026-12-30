#!/usr/bin/env python3
"""Validate the human-maintained article index and publication dates."""
import json
import sys
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "articles.json"
ALLOWED_TYPES = {"article", "download", "external"}
REQUIRED = ("url", "title", "category", "type", "published_at")


def valid_iso_datetime(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
            return True
        except ValueError:
            return False


def main():
    document = json.loads(DATA.read_text(encoding="utf-8"))
    if document.get("schema_version") != 1:
        raise ValueError("schema_version must be 1")
    articles = document.get("articles")
    if not isinstance(articles, list):
        raise ValueError("articles must be a JSON array")

    seen = set()
    errors = []
    legacy_dates = 0
    for index, item in enumerate(articles, start=1):
        if not isinstance(item, dict):
            errors.append(f"Record {index}: expected an object")
            continue
        for field in REQUIRED:
            if field not in item:
                errors.append(f"Record {index}: {field} field is required")
        for field in ("url", "title", "category", "type"):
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
        if item.get("date_status") == "legacy_unknown":
            if published_at is not None:
                errors.append(
                    f"Record {index}: legacy_unknown dates must keep published_at null"
                )
            legacy_dates += 1
        elif not valid_iso_datetime(published_at):
            errors.append(
                f"Record {index}: published_at is required and must be an ISO 8601 date/time"
            )

    if errors:
        for error in errors:
            print(f"[ERROR] {error}")
        sys.exit(1)
    print(
        f"[OK] Validated {len(articles)} records; no duplicate URLs; "
        f"{legacy_dates} legacy records have unknown publication dates."
    )


if __name__ == "__main__":
    main()
