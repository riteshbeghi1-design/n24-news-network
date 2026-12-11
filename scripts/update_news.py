#!/usr/bin/env python3
"""Fetch headline metadata from public RSS feeds; never republishes full articles."""
import json, re, time, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "news.json"
FEEDS = [
    ("Bangladesh", "The Daily Star", "https://www.thedailystar.net/frontpage/rss.xml"),
    ("World", "BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("World", "UN News", "https://news.un.org/feed/subscribe/en/news/all/rss.xml"),
    ("Politics", "BBC Politics", "https://feeds.bbci.co.uk/news/politics/rss.xml"),
    ("Business", "BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("Sports", "ESPN", "https://www.espn.com/espn/rss/news"),
    ("Technology", "BBC Technology", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
    ("Entertainment", "BBC Culture", "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml"),
]
HEADERS = {"User-Agent": "N24-NewsBot/1.0 (+https://n24-news-network.riteshbeghi1.workers.dev; headline metadata and source links only)"}

def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", unescape(value)).strip()

def child_text(node, names):
    for child in node:
        if child.tag.split("}")[-1] in names:
            return child.text or ""
    return ""

def parse_date(value):
    if not value:
        return datetime.now(timezone.utc).isoformat()
    try:
        return parsedate_to_datetime(value).astimezone(timezone.utc).isoformat()
    except Exception:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
        except Exception:
            return datetime.now(timezone.utc).isoformat()

def fetch_feed(category, source, url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as response:
        raw = response.read(2_000_000)
    root = ET.fromstring(raw)
    entries = [n for n in root.iter() if n.tag.split("}")[-1] in ("item", "entry")]
    results = []
    for item in entries[:20]:
        title = clean(child_text(item, {"title"}))
        link = child_text(item, {"link"}).strip()
        if not link:
            for node in item:
                if node.tag.split("}")[-1] == "link":
                    link = node.attrib.get("href", "")
                    if link: break
        description = child_text(item, {"description", "summary", "encoded", "content"})
        published = child_text(item, {"pubDate", "published", "updated", "date"})
        if title and link.startswith("http"):
            results.append({
                "title": title[:240], "summary": clean(description)[:420],
                "category": category, "source": source, "source_url": link,
                "published_at": parse_date(published)
            })
    return results

def main():
    now = datetime.now(timezone.utc)
    items, failures = [], []
    for category, source, url in FEEDS:
        try:
            items.extend(fetch_feed(category, source, url))
        except Exception as exc:
            failures.append(f"{source}: {type(exc).__name__}")
    unique, seen = [], set()
    for item in sorted(items, key=lambda x: x["published_at"], reverse=True):
        key = item["source_url"].split("#")[0].rstrip("/")
        if key in seen: continue
        seen.add(key)
        unique.append(item)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(unique[:80], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {min(len(unique), 80)} unique headlines from {len(FEEDS)-len(failures)}/{len(FEEDS)} feeds.")
    if failures: print("Feed warnings: " + "; ".join(failures))
    if not unique: raise SystemExit("No RSS items collected; refusing to replace the feed with an empty list.")

if __name__ == "__main__":
    main()
