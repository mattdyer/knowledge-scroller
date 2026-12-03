#!/usr/bin/env python3
"""Daily pipeline: fetch ~20 new items (facts + rare-word definitions) for Knowledge Scroller.

Sources:
  - facts:      random Wikipedia articles (via API + REST summary + LLM)
  - definitions: rare/uncommon English words (via Wiktionary API + LLM)

Output:
  - Appends new items to ../src/data/items.json (dedup by source_url)
  - Downloads article images to ../public/images/

Config via environment variables (all optional):
  LLM_URL        (default http://127.0.0.1:8080/v1/chat/completions)
  LLM_MODEL      (default: first model from /v1/models)
  ITEMS_PER_DAY  (default 20)
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "src" / "data" / "items.json"
IMAGES = ROOT / "public" / "images"
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
WIKTIONARY_API = "https://en.wiktionary.org/w/api.php"
USER_AGENT = "KnowledgeScroller/0.1 (+https://github.com/knowledge-scroller; contact: matt)"

ITEMS_PER_DAY = int(os.environ.get("ITEMS_PER_DAY", "20"))
LLM_URL = os.environ.get("LLM_URL", "http://127.0.0.1:8080/v1/chat/completions")
LLM_MODEL_ENV = os.environ.get("LLM_MODEL", "")
LLM_TIMEOUT = int(os.environ.get("LLM_TIMEOUT", "300"))

RARE_WORDS = [
    "obsolescent", "sesquipedalian", "plangent", "obstreperous",
    "limerence", "equanimity", "perspicacious", "surreptitious",
    "effable", "quotidian", "obtuse", "limerick", "quixotic",
    "mellifluous", "obfuscation", "ephemeral", "quotidian",
    "loquacious", "circumspect", "obloquy", "ineffable",
    "perorate", "limerence", "ineptitude", "mellifluous",
]
# dedupe preserving order
seen = set()
RARE_WORDS = [w for w in RARE_WORDS if not (w in seen or seen.add(w))]


def log(msg):
    print(f"[fetch] {msg}", flush=True)


def fetch_json(url, params=None, timeout=30):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def llm_model():
    if LLM_MODEL_ENV:
        return LLM_MODEL_ENV
    try:
        base = LLM_URL.rsplit("/chat/completions", 1)[0].rstrip("/")
        data = fetch_json(base + "/models")
        return data["data"][0]["id"]
    except Exception as e:
        log(f"model lookup failed ({e}), using 'unknown'")
        return "unknown"


def llm_chat(messages, timeout=None):
    timeout = timeout or LLM_TIMEOUT
    payload = {"model": llm_model(), "messages": messages, "temperature": 0.7}
    req = urllib.request.Request(
        LLM_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]
    except Exception as e:
        log(f"LLM call failed: {e}")
        return None


def random_articles(n):
    try:
        data = fetch_json(WIKIPEDIA_API, {
            "action": "query", "list": "random", "rnlimit": str(n), "format": "json",
        })
        titles = []
        for p in data.get("query", {}).get("random", []):
            t = p["title"]
            if ":" in t or "/" in t or t.startswith("Wikipedia"):
                continue
            titles.append(t)
        return titles
    except Exception as e:
        log(f"random articles failed: {e}")
        return []


def fetch_summary(title):
    try:
        data = fetch_json(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(title)}"
        )
    except Exception as e:
        log(f"summary failed for {title!r}: {e}")
        return None
    extract = (data.get("extract") or "").strip()
    if not extract:
        return None
    image_url = None
    if data.get("originalimage", {}).get("source"):
        image_url = data["originalimage"]["source"]
    elif data.get("thumbnail", {}).get("source"):
        image_url = data["thumbnail"]["source"]
    return {
        "title": title,
        "extract": extract,
        "description": data.get("description", ""),
        "image_url": image_url,
        "source_url": data.get("content_urls", {}).get("desktop", {}).get("page")
        or f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title)}",
    }


def strip_html(html):
    text = re.sub(r"<br\s*/?>", "\n", html)
    text = re.sub(r"<[^>]+>", " ", text)
    text = urllib.parse.unquote(text)  # no-op safety
    text = re.sub(r"&[a-z]+;", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def fetch_wiktionary_extract(word):
    try:
        data = fetch_json(WIKTIONARY_API, {
            "action": "query", "prop": "extracts",
            "exlimit": "1", "titles": word, "format": "json",
        })
    except Exception as e:
        log(f"wiktionary failed for {word!r}: {e}")
        return None
    for page in data.get("query", {}).get("pages", {}).values():
        extract = (page.get("extract") or "").strip()
        if extract:
            plain = strip_html(extract)
            if len(plain) > 40:
                return {
                    "title": word,
                    "extract": plain,
                    "description": "",
                    "image_url": None,
                    "source_url": f"https://en.wiktionary.org/wiki/{word}",
                }
        # not found
        continue
    return None


def parse_llm_response(raw):
    if not raw:
        return None, None
    raw = raw.strip()
    m = re.search(r"topics?\s*:\s*(.+)$", raw, re.IGNORECASE | re.DOTALL)
    topics = None
    if m:
        topics_raw = m.group(1).strip().split("\n")[0]
        topics = [t.strip().lower().strip("#. ,;") for t in re.split(r"[,;]", topics_raw)]
        topics = [t for t in topics if t][:5]
        raw = raw[:m.start()].strip()
    raw = re.sub(r"^['\"]+|['\"]+$", "", raw).strip()
    raw = re.sub(r"^(fact|definition|summary)\s*:\s*", "", raw, flags=re.IGNORECASE).strip()
    if not raw:
        return None, None
    return raw, topics


def fallback_text(extract):
    sentences = re.split(r"(?<=[.!?])\s+", extract)
    numeric = [s for s in sentences if re.search(r"\d", s)]
    return (numeric[0] if numeric else sentences[0]).strip()


def tag_fallback(extract):
    words = re.findall(r"[A-Za-z][A-Za-z'-]{4,}", extract.lower())
    stop = {"about", "would", "could", "their", "there", "which", "these",
            "those", "wikipedia", "article", "word", "words", "term"}
    freq = {}
    for w in words:
        if w in stop:
            continue
        freq[w] = freq.get(w, 0) + 1
    return [w for w, _ in sorted(freq.items(), key=lambda x: -x[1])[:3]]


def download_image(image_url, target_name):
    try:
        req = urllib.request.Request(image_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=45) as resp:
            content = resp.read()
            content_type = resp.headers.get("Content-Type", "")
        if len(content) > 6 * 1024 * 1024 or len(content) < 1000:
            log("image too large/small, skipping")
            return None
        ext = ".jpg"
        if "png" in content_type:
            ext = ".png"
        elif "gif" in content_type:
            ext = ".gif"
        elif "svg" in content_type:
            ext = ".svg"
        elif "webp" in content_type:
            ext = ".webp"
        IMAGES.mkdir(parents=True, exist_ok=True)
        path = IMAGES / (target_name + ext)
        path.write_bytes(content)
        return f"/images/{path.name}"
    except Exception as e:
        log(f"image download failed: {e}")
        return None


def process_item(kind, summary, is_definition, existing_urls, today, idx, force_image=True):
    if summary["source_url"] in existing_urls:
        return None
    prompt = (
        "Write a single surprising, factual 1-2 sentence fact about the topic below. "
        "Do not invent facts not in the text. Make it vivid but accurate. "
        "Then on the last line write exactly: Topics: <1-4 comma-separated topic tags, lowercase>.\n\n"
    ) if not is_definition else (
        "Write a concise definition/explanation (1-2 sentences) of this rare word or term based on the text below. "
        "Do not invent content not in the text. "
        "Then on the last line write exactly: Topics: <1-4 comma-separated topic tags, lowercase>.\n\n"
    )
    user = f"Word/Topic: {summary['title']}\nText: {summary['extract'][:2500]}"
    raw = llm_chat([
        {"role": "system", "content": "You write short, accurate, interesting items for a trivia feed. Never fabricate."},
        {"role": "user", "content": prompt + user},
    ])
    text, topics = parse_llm_response(raw)
    if not text:
        if is_definition:
            return None  # definitions are only usable when the LLM writes them well
        text = fallback_text(summary["extract"])
        topics = tag_fallback(summary["extract"])
    if not topics:
        topics = ["wikipedia"]
    item = {
        "id": f"{today}-{kind}-{idx:03d}",
        "type": "definition" if is_definition else "fact",
        "text": text,
        "source_url": summary["source_url"],
        "image_url": None,
        "image_license": None,
        "topics": topics,
        "date": today,
        "title": summary["title"],
    }
    if summary["image_url"] and force_image:
        img = download_image(summary["image_url"], item["id"])
        if img:
            item["image_url"] = img
            item["image_license"] = "Wikimedia Commons (see source)"
    return item


def main():
    today = date.today().isoformat()
    DATA.parent.mkdir(parents=True, exist_ok=True)
    if DATA.exists():
        try:
            existing = json.loads(DATA.read_text(encoding="utf-8"))
        except Exception:
            existing = []
    else:
        existing = []
    existing_urls = {i.get("source_url") for i in existing}

    n_defs = max(ITEMS_PER_DAY // 4, 1)
    n_facts = ITEMS_PER_DAY - n_defs

    log("fetching random articles...")
    fact_titles = random_articles(n_facts * 3)
    def_words = RARE_WORDS[: n_defs * 2]

    items = []
    idx = 1
    for title in fact_titles:
        if sum(1 for i in items if i["type"] == "fact") >= n_facts:
            break
        summary = fetch_summary(title)
        if not summary:
            continue
        it = process_item("fact", summary, False, existing_urls, today, idx)
        if it:
            items.append(it)
            idx += 1
            time.sleep(0.2)
    for w in def_words:
        if sum(1 for i in items if i["type"] == "definition") >= n_defs:
            break
        summary = fetch_wiktionary_extract(w)
        if not summary:
            continue
        it = process_item("def", summary, True, existing_urls, today, idx, force_image=False)
        if it:
            items.append(it)
            idx += 1
            time.sleep(0.2)

    log(f"generated {len(items)} new items")
    if not items:
        log("no new items generated")
        return

    merged = existing + items
    merged.sort(key=lambda i: (i.get("date", ""), i.get("id", "")))
    DATA.write_text(json.dumps(merged, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"total items now: {len(merged)} (added {len(items)})")


if __name__ == "__main__":
    main()
