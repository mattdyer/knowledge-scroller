# Pipeline

`fetch_items.py` — daily generator for Knowledge Scroller.

- Facts: random Wikipedia articles (API + REST summary) rewritten by the local LLM as punchy 1-2 sentence facts, with topic tags.
- Definitions: rare/uncommon English words fetched from Wiktionary, rewritten as concise definitions by the same LLM.
- Images: Wikipedia article images downloaded to `public/images/` (Wikimedia Commons). Definitions skip images.
- Output: appends to `src/data/items.json`, deduped by source_url. Feed keeps growing.

## Running

```bash
python3 pipeline/fetch_items.py
```

Environment variables (optional):
- `ITEMS_PER_DAY` (default 20)
- `LLM_URL` (default `http://127.0.0.1:8080/v1/chat/completions`)
- `LLM_MODEL` (default: first model from `/v1/models`)
