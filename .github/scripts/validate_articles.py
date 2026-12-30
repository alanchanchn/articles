#!/usr/bin/env python3
# Catalog validation is run against the complete single-source catalog, including topic relationships.
"""Validate the single maintained article catalog and its explicit topic relations."""
import json
import sys
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "catalog.json"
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
    topics = document.get("topics")
    if not isinstance(articles, list):
        raise ValueError("articles must be a JSON array")
    if not isinstance(topics, dict):
        raise ValueError("topics must be a JSON object")

    seen = set()
    by_url = {}
    categories = set()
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
        by_url[url] = item
        if isinstance(item.get("category"), str) and item["category"].strip():
            categories.add(item["category"])

        if item.get("type") not in ALLOWED_TYPES:
            errors.append(f"Record {index}: type must be one of {sorted(ALLOWED_TYPES)}")

        published_at = item.get("published_at")
        if item.get("date_status") == "legacy_unknown":
            if published_at is not None:
                errors.append(f"Record {index}: legacy_unknown dates must keep published_at null")
            legacy_dates += 1
        elif not valid_iso_datetime(published_at):
            errors.append(f"Record {index}: published_at is required and must be an ISO 8601 date/time")

    topic_names = set(topics)
    for category in sorted(categories - topic_names):
        errors.append(f"Category has no topic configuration: {category}")
    for category in sorted(topic_names - categories):
        errors.append(f"Topic configuration has no matching article category: {category}")

    for topic_name, config in topics.items():
        if not isinstance(config, dict):
            errors.append(f"Topic {topic_name}: configuration must be an object")
            continue
        sections = config.get("sections", [])
        if not isinstance(sections, list):
            errors.append(f"Topic {topic_name}: sections must be an array")
            continue
        allowed_cross = set(config.get("cross_category_urls", []))
        used_in_topic = set()
        section_ids = set()
        for section_index, section in enumerate(sections, start=1):
            if not isinstance(section, dict):
                errors.append(f"Topic {topic_name} section {section_index}: expected an object")
                continue
            section_id = section.get("id")
            if section_id:
                if section_id in section_ids:
                    errors.append(f"Topic {topic_name}: duplicate section id {section_id}")
                section_ids.add(section_id)
            urls = section.get("article_urls", [])
            if not isinstance(urls, list):
                errors.append(f"Topic {topic_name} section {section_index}: article_urls must be an array")
                continue
            section_urls = set()
            for url in urls:
                if url not in by_url:
                    errors.append(f"Topic {topic_name} section {section_index}: unknown article URL {url}")
                    continue
                if url in section_urls:
                    errors.append(f"Topic {topic_name} section {section_index}: duplicate article URL {url}")
                section_urls.add(url)
                article_category = by_url[url].get("category")
                if article_category != topic_name and url not in allowed_cross:
                    errors.append(
                        f"Topic {topic_name}: cross-category URL {url} ({article_category}) "
                        "must be explicitly listed in cross_category_urls"
                    )
                if url in used_in_topic:
                    errors.append(f"Topic {topic_name}: URL appears in more than one section: {url}")
                used_in_topic.add(url)

            for entry_index, entry in enumerate(section.get("catalog_entries", []), start=1):
                if not isinstance(entry, dict) or not str(entry.get("title", "")).strip():
                    errors.append(
                        f"Topic {topic_name} section {section_index} catalog entry {entry_index}: title is required"
                    )
                    continue
                for anchor in ("before_url", "after_url"):
                    anchor_url = entry.get(anchor)
                    if anchor_url and anchor_url not in section_urls:
                        errors.append(
                            f"Topic {topic_name} section {section_index} catalog entry {entry_index}: "
                            f"{anchor} must refer to an article in the same section"
                        )

        for url in allowed_cross:
            if url not in used_in_topic:
                errors.append(f"Topic {topic_name}: cross_category_urls entry is not used by any section: {url}")
            if url not in by_url:
                errors.append(f"Topic {topic_name}: cross_category_urls contains unknown URL: {url}")

        for guide in config.get("source_guides", []):
            if not isinstance(guide, dict) or not guide.get("url"):
                errors.append(f"Topic {topic_name}: each source guide must have a URL")

    if errors:
        for error in errors:
            print(f"[ERROR] {error}")
        sys.exit(1)

    counts = {}
    for item in articles:
        counts[item["type"]] = counts.get(item["type"], 0) + 1
    print(
        f"[OK] Validated {len(articles)} records across {len(categories)} categories and "
        f"{len(topics)} topic configurations; {sum(len(c.get('sections', [])) for c in topics.values())} "
        f"sections; {legacy_dates} legacy records have unknown publication dates; "
        f"{counts.get('article', 0)} articles, {counts.get('download', 0)} downloads, "
        f"{counts.get('external', 0)} external links."
    )



if __name__ == "__main__":
    main()
