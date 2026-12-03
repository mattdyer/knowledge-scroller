# Knowledge Scroller — Implementation Plan

**Goal:** A React web app that renders a scrolling feed of interesting facts (mostly from Wikipedia), with tagged topics, like-based personalization, and a daily cron job that adds ~20 new tagged items.

**Architecture:** A static React frontend (Vite + React) that reads a JSON data file (`src/data/items.json`) generated daily by a Python pipeline. Personal likes/tags live in `localStorage`. The Python pipeline runs via Hermes cron, pulls facts from Wikipedia (plus other sources), tags them via a small LLM or heuristic tagger, and emits new items into the JSON file (with images downloaded locally or generated via the local ComfyUI if available).

---

## Key decisions / assumptions

- **Frontend:** Vite + React (JavaScript, not TypeScript — keep it simple; can add TS later). No backend yet; data is a static JSON file rebuilt daily.
- **Data format:** `src/data/items.json` — an array of items:
  ```json
  {
    "id": "2026-12-02-001",
    "type": "fact" | "definition",
    "text": "...",
    "source_url": "https://en.wikipedia.org/wiki/...",
    "image_url": "/images/xxx.jpg" | null,
    "topics": ["science", "history"],
    "date": "2026-12-02"
  }
  ```
- **Images:** Prefer Wikipedia-sourced images (downloaded from Wikimedia Commons with their license noted). Fallback: generate via ComfyUI (project has a local instance + Python script in `.claude/skills`). User asked for images "whenever possible" — not every item will have one.
- **Personalization:** On like, store item id + its tags in localStorage. Feed weights/sorts items matching liked tags higher. User can unlike. All client-side, no account.
- **Cron:** Hermes `cronjob_manage` daily job running the Python fetch script, appending new items to `items.json` (dedup by source_url + text).
- **Hosting:** TBD — likely static hosting (GitHub Pages / Netlify) or just served locally via `vite preview`. Not decided; noted as open question.

## Sources for items

1. Wikipedia — random/curated articles: extract a surprising fact from the article (e.g. via article lead + infobox + notable-fact heuristics, or LLM-summarized "did you know" style one-liner). Use the REST API / `pageviews` or `list=random` to pick articles.
2. Wikipedia uncommon/rare words — extract definitions for rare words (e.g. from `wikt:` dictionary entries or "Rare words" categories).
3. Additional sources (later phases):
   - Wikipedia "Did you know?" (DYK) archive — a natural fact source.
   - Wikimedia Commons / simple geo facts, lists of curiosities.
   - Wiktionary for definitions.
   - Maybe space/science sites as fallback.

## Step-by-step plan

### Phase 0 — Scaffold
- Create git repo in the folder (git init, .gitignore for node_modules/.env).
- `npm create vite@latest . -- --template react` (or manual scaffold). Add dependencies: none heavy; use plain React + CSS (maybe a small CSS framework or hand-rolled CSS).
- Verify `npm run dev` serves the app.

### Phase 1 — Data pipeline (Python)
- Script `pipeline/fetch_items.py`:
  - Pick a batch of Wikipedia articles (random + DYK list + rare words category).
  - For each, extract a one-to-two-sentence fact (via Wikipedia REST summary + LLM prompt to rewrite as a punchy fact; fallback: extract sentences containing numbers/percentages).
  - Tag each item with topics (heuristics from article categories first; LLM tagging if a cheap local LLM is available, else category-based mapping).
  - Download or reference a Wikimedia Commons image (license attribution in item.source_url/notes).
  - Append ~20 items to `src/data/items.json` (dedupe by source_url/text).
- `pipeline/config.yaml` / `.env` for knobs: count, output path, image policy, model/endpoint.

### Phase 2 — Feed UI
- `src/App.jsx`: renders feed from `items.json`.
- `src/components/ItemCard.jsx`: shows text, image (with lazy loading), source link, topic tags, like/unlike button.
- `src/lib/store.js`: localStorage helpers — `likes: string[]`, `likedTopics: string[]`; load/save.
- Feed ordering: default = newest first; once user likes items, re-rank by weighted topic matches (liked-topic items float up, with a small "because you like X" badge).
- Simple header with total items + liking stats; no auth.

### Phase 3 — Cron job
- Use `cronjob_manage` to schedule the pipeline daily (e.g. 07:00 MDT) after user confirms time/timezone.
- Verify pipeline writes items and the frontend reloads.

### Phase 4 — Polish / extras
- Image generation via ComfyUI for gap-fill (optional).
- Optional: "more like this" view (liking an item narrows feed).
- Deployment instructions (TBD).

## File structure (planned)

```
knowledge-scroller/
  PLAN.md
  package.json
  vite.config.js
  index.html
  src/
    main.jsx
    App.jsx
    index.css
    data/items.json          # generated daily
    lib/store.js
    components/ItemCard.jsx
    components/Feed.jsx
  pipeline/
    fetch_items.py
    config.example.yaml
    README.md
```

## Validation

- `npm run dev` serves the feed; cards render; like button persists across reload (localStorage).
- Run the pipeline once manually; confirm ~20 new items appear and images load.
- Cron scheduled; next daily run adds items without dupes.

## Open questions (need user input)

1. Hosting / deployment target? (local-only? GitHub Pages? Vercel?)
    I have a hosting provider called SiteGround.  I will setup a site there and give ftp information later.  For now just run locally.
2. Timezone + daily run time for the cron job (MDT by default)?
    Run the cron job at 10:00 AM MDT
3. LLM for tagging: local llama.cpp (per memory of ComfyUI setup) vs. API?
    For tagging use model running here http://127.0.0.1:8080/  It is the same model running hermes
4. Are we OK with sourcing images from Wikimedia Commons (attribution) — yes?  Yes
5. Should items rotate out (feed size cap) or grow indefinitely?
    The feed should just keep growing
6. Wikipedia category/topic taxonomy — fixed list or free-form?
    The topics can be anything
