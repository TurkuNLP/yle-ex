import html
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

import feedparser

# In-memory TTL so we don't hammer Yle on every dashboard refresh.
_cache = {"at": 0, "items": []}
TTL_SECONDS = 120


def _item_id(entry):
    guid = (entry.get("id") or entry.get("link") or "").strip()
    guid = guid.split("?")[0]
    slug = guid.rstrip("/").rsplit("/", 1)[-1]
    if slug:
        return slug
    path = urlparse(entry.get("link") or "").path
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", path.strip("/")) or "item"


def _published_iso(entry):
    parsed = entry.get("published_parsed")
    if parsed:
        return datetime(*parsed[:6], tzinfo=timezone.utc).isoformat()
    return entry.get("published") or ""


def _categories(entry):
    tags = []
    for tag in entry.get("tags") or []:
        term = (tag.get("term") or "").strip()
        if term and term not in tags:
            tags.append(term)
    return tags[:6]


def fetch_news(url, limit=20, force=False):
    now = time.time()
    if not force and _cache["items"] and now - _cache["at"] < TTL_SECONDS:
        return _cache["items"][:limit]

    parsed = feedparser.parse(url)
    items = []
    for entry in parsed.entries[:limit]:
        items.append(
            {
                "id": _item_id(entry),
                "title": html.unescape((entry.get("title") or "").strip()),
                "link": (entry.get("link") or "").strip(),
                "summary": html.unescape(re.sub(r"<[^>]+>", "", entry.get("summary") or "")).strip(),
                "categories": _categories(entry),
                "published": _published_iso(entry),
            }
        )
    if items:
        _cache["at"] = now
        _cache["items"] = items
    return items
