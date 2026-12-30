#!/usr/bin/env python3
"""Migrate the legacy compressed article index to a human-maintained JSON file.

The migration is deliberately one-way and non-destructive: it creates
 data/articles.json only when that file does not already exist.
"""
import base64
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEGACY = ROOT / "data" / "articles.json.gz.b64"
TARGET = ROOT / "data" / "articles.json"


def main():
    if TARGET.exists():
        print(f"[SKIP] {TARGET.relative_to(ROOT)} already exists; refusing to overwrite it.")
        return

    packed = base64.b64decode(LEGACY.read_text(encoding="ascii").strip())
    document = json.loads(gzip.decompress(packed).decode("utf-8"))
    articles = []
    for number, row in enumerate(document.get("articles", []), start=1):
        if len(row) < 5:
            raise ValueError(f"Article row {number} has fewer than 5 fields")
        item = {
            "url": row[0],
            "title": row[1],
            "category": row[2],
            "type": row[3],
            "title_status": row[4],
        }
        if len(row) > 5 and row[5]:
            item["published_at"] = row[5]
        articles.append(item)

    output = {
        "schema_version": 1,
        "description": "Human-maintained source of truth for the article navigation site.",
        "counts": document.get("counts", {}),
        "articles": articles,
    }
    TARGET.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] Migrated {len(articles)} records to {TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
