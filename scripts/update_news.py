#!/usr/bin/env python3
"""Collect RSS headline metadata and optionally create AI-assisted summaries."""
import json, os, re, time, urllib.request, urllib.error, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "news.json"
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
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
    return re.sub(r"\\s+", " ", unescape(value)).strip()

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
                "summary_type": "publisher_excerpt", "ai_assisted": False,
                "category": category, "source": source, "source_url": link,
                "published_at": parse_date(published)
            })
    return results

def ai_summary(item):
    if not GEMINI_KEY:
        return None
    prompt = (
        "Write a neutral, concise 2-sentence English news brief using ONLY the supplied "
        "headline and RSS excerpt. Do not add facts, causes, names, numbers, quotes, or "
        "claims not explicitly present. If the excerpt lacks enough detail, say only what "
        "the headline supports. Do not claim independent verification. Return plain text only.\n\n"
        f"Publisher: {item['source']}\nCategory: {item['category']}\n"
        f"Headline: {item['title']}\nRSS excerpt: {item['summary']}"
    )
    body = json.dumps({"contents":[{"parts":[{"text":prompt}]}],
                       "generationConfig":{"temperature":0.2,"maxOutputTokens":180}}).encode()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    req = urllib.request.Request(url, data=body, headers={
        "Content-Type":"application/json", "x-goog-api-key":GEMINI_KEY
    }, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            data = json.loads(response.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        text = clean(text)
        return text[:700] if text else None
    except Exception as exc:
        print(f"Gemini summary unavailable for one story: {type(exc).__name__}")
        return None

def main():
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
    if not unique:
        raise SystemExit("No RSS items collected; refusing to replace the existing feed.")
    selected = unique[:80]
    if GEMINI_KEY:
        ai_count = 0
        # Limit calls per run to protect the free quota; remaining stories retain publisher excerpts.
        for item in selected[:20]:
            rewritten = ai_summary(item)
            if rewritten:
                item["summary"] = rewritten
                item["summary_type"] = "ai_assisted"
                item["ai_assisted"] = True
                ai_count += 1
            time.sleep(1)
        print(f"Gemini summaries created: {ai_count}/20 attempted using {GEMINI_MODEL}.")
    else:
        print("GEMINI_API_KEY not configured; keeping publisher RSS excerpts.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(selected, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(f"Saved {len(selected)} unique headlines from {len(FEEDS)-len(failures)}/{len(FEEDS)} feeds.")
    if failures: print("Feed warnings: " + "; ".join(failures))

if __name__ == "__main__":
    main()
