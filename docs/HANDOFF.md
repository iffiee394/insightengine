# Codex Handoff — InsightEngine

> **Read this first** if you are picking up this repo (Codex, Cursor, or another agent).  
> **Companion doc:** [IMPLEMENTATION_HISTORY.md](IMPLEMENTATION_HISTORY.md) — detailed changelog with file paths.

---

## 1. Product (what we’re building)

**InsightEngine** — a dark, queue-first dashboard that turns YouTube playlists into timestamped, searchable insight cards with optional web research (podcasts), resources, export, and per-video chat.

| | |
|--|--|
| **User** | Technical learner watching long YouTube content |
| **Core loop** | Poll playlists → process videos → browse library → click timestamp → jump to YouTube moment |
| **Two playlist modes** | **General** (holistic extraction, no Tavily) · **Podcast** (profile agenda + Tavily research) |
| **Deploy target (future)** | Railway + Docker, BYO API keys, auth — see [FINAL_SHIP_PLAN.md](FINAL_SHIP_PLAN.md) |

**UI brand:** “InsightEngine” in the interface. Repo/README may still say “YouTube Insight Agent.”

---

## 2. Current state (July 2026)

### ✅ Done and stable

- Full V4 AI pipeline (`pipeline.py`, `llm.py`, `researcher.py`, `transcriber.py`)
- SQLite persistence (`db.py`)
- Background polling (`poll.py`, `background_jobs.py`)
- Timestamp-linked insights, timeline bar, Markdown export, semantic search
- Demo seed (`seed_demo.py`)
- Config validation, classified errors, usage tracking
- Streamlit app with Queue / Library / Playlists / Settings pages
- Stitch **design assets** and **HTML exports** under `docs/stitch_screens/`

### ⚠️ Incomplete / contested

- **UI does not match Stitch mockups pixel-perfect.** Active UI uses Streamlit widgets + HTML fragments (`ui_shell.py`). User has rejected several UI iterations.
- **`components/stitch_pages.py`** implements Option D (iframe + full Tailwind pages) but **`app.py` does not use it yet**.
- Phase 2 (auth, BYO keys, queue table) and Phase 3 (Docker, deploy) not started.

### 🎯 User’s stated goal

Clone the three Stitch screens **exactly**:

| Screen | Source |
|--------|--------|
| Library + detail + token usage | `docs/stitch_screens/token_and_usage/code.html` |
| Settings / profile | `docs/stitch_screens/bio/code.html` |
| Playlists | `docs/stitch_screens/playlists/code.html` |

**Do not** spend more cycles only tweaking `ui_styles.py` on Streamlit widgets — that path is exhausted.

---

## 3. Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  app.py  →  components/ui_shell.py  (active UI shell)       │
│          →  components/stitch_components.py  (HTML snippets)  │
│          →  components/stitch_pages.py  (Option D, unused)    │
└───────────────────────────┬─────────────────────────────────┘
                            │
         background_jobs.py │ subprocess
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  poll.py  →  pipeline.py  →  llm / transcriber / researcher │
└───────────────────────────┬─────────────────────────────────┘
                            ▼
                      db.py  →  data/insights.db  (gitignored)
```

**Entry point:** `python -m streamlit run app.py`  
**Config:** `.env` from `config.example.env`  
**Theme:** `.streamlit/config.toml`

---

## 4. Environment variables (minimum)

| Variable | Required | Purpose |
|----------|----------|---------|
| `YOUTUBE_API_KEY` | Yes | Playlist fetch |
| `GROQ_API_KEY` | Yes | Whisper + chat fallback |
| `GEMINI_API_KEY` | Recommended | Primary LLM |
| `ANTHROPIC_API_KEY` | Optional | Fallback LLM |
| `TAVILY_API_KEY` | Podcast only | Web research |
| `PLAYLIST_ID` | Yes* | Default general playlist |
| `PODCASTS_PLAYLIST_ID` | Optional | Podcast playlist |

See `config.example.env` and [PROJECT_GUIDE.md](../PROJECT_GUIDE.md) §10 for full list.

---

## 5. Key files — where to edit what

| If you need to… | Edit |
|-----------------|------|
| Change page layout / routing | `components/ui_shell.py` |
| Change global look (CSS) | `components/ui_styles.py` |
| Change insight/library HTML cards | `components/stitch_components.py` |
| **Wire pixel-perfect Stitch UI** | `components/stitch_pages.py` + switch `app.py` to use it |
| Change video processing logic | `pipeline.py` |
| Change DB schema | `db.py` |
| Change API keys / paths | `config.py`, `.env` |
| Change extraction prompts | `pipeline.py`, `llm.py` |
| Add export format | `export.py` |
| Fix error messages | `errors.py` |

---

## 6. Recommended next steps (priority order)

### Option A — Wire Option D (fastest visual win, keep Streamlit)

1. In `app.py`, replace `render_app()` from `ui_shell` with routers that call `stitch_pages.render_library()`, `render_settings()`, `render_playlists()`.
2. Use `st.query_params` for page + selected video (pattern already documented in `stitch_pages.py` header).
3. Screenshot-compare against `docs/stitch_screens/*/screen.png`.

### Option B — Flask + Stitch HTML (true clone)

1. New `web/` or `server.py` serving Jinja templates copied from `code.html`.
2. Keep `db.py`, `pipeline.py`, `poll.py` unchanged.
3. Streamlit becomes optional admin UI or removed.

### Option C — Continue hybrid (not recommended)

Only if user explicitly accepts “Stitch-inspired Streamlit” — patch `ui_styles.py` + reduce Streamlit widget count.

---

## 7. UI design rules (locked)

From [STITCH_DESIGN_BRIEF.md](STITCH_DESIGN_BRIEF.md) and Stitch exports:

| Token | Value |
|-------|-------|
| Background | `#0F0F1A` / `#111221` |
| Surface / cards | `#1A1A2E` |
| Accent | `#6C5CE7` |
| Secondary | `#c6bfff` / `#4029ba` |
| Text | `#E8E8F0` |
| Muted | `#94A3B8` |
| Border | `#2A2A42` |
| Font | Inter + JetBrains Mono (metadata) |

**Layout:** 56px icon rail · top bar “Knowledge Dashboard” · tabs Queue | Library | Playlists · library pane ~360px · detail pane flex.

**Note:** Latest Stitch `token_and_usage` mock includes **insight tag chips** — implement if matching that export.

---

## 8. Session state (Streamlit)

Important keys in `ui_shell.py` / `app.py`:

| Key | Purpose |
|-----|---------|
| `active_page` | `library`, `queue`, `playlists`, `settings` |
| `top_nav` | Top tab sync |
| `selected_id` | Current video in library |
| `selected_playlist_id` | Playlists page selection |
| `view_filter` / `status_filter` | Library filters |
| `global_search` | Search query |
| `show_search` | Search panel toggle |

---

## 9. Testing checklist

```powershell
.\.venv\Scripts\Activate.ps1
python -m py_compile app.py components/*.py
python -m streamlit run app.py
```

Manual checks:

- [ ] Poll imports videos
- [ ] Process one video → insights with timestamps
- [ ] Library row selects video; detail pane readable (not crushed)
- [ ] Export Markdown downloads
- [ ] Search returns results
- [ ] Settings saves profile
- [ ] Playlists save extraction focus

---

## 10. Documentation index

| Doc | Audience |
|-----|----------|
| **[HANDOFF.md](HANDOFF.md)** (this file) | Next agent / Codex |
| **[IMPLEMENTATION_HISTORY.md](IMPLEMENTATION_HISTORY.md)** | What changed, file by file |
| [PROJECT_GUIDE.md](../PROJECT_GUIDE.md) | Full product + backend reference |
| [FINAL_SHIP_PLAN.md](FINAL_SHIP_PLAN.md) | Phases 1–3 roadmap |
| [UI_BUILD_SPEC.md](UI_BUILD_SPEC.md) | UI task breakdown |
| [BUILD_SPEC.md](BUILD_SPEC.md) | Backend tasks 0–8 |
| [docs/stitch_screens/*/code.html](stitch_screens/) | Visual source of truth |

---

## 11. Git / GitHub

- **Secrets:** Never commit `.env`, `data/`, `*.db`, `poll_worker.log`
- **Template:** `config.example.env` is committed
- **Ignore rules:** `.gitignore` at repo root

After clone:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy config.example.env .env
python -m streamlit run app.py
```

---

## 12. Explicit don’ts

1. Don’t rewrite the V4 pipeline unless a bug is proven — it works.
2. Don’t commit API keys or `data/insights.db`.
3. Don’t assume CSS-only changes will satisfy the Stitch clone requirement.
4. Don’t remove `docs/stitch_screens/` — they are the design contract.
5. Don’t start Phase 2 auth/deploy until UI is accepted.

---

## 13. One-paragraph summary for Codex

InsightEngine is a Streamlit + Python app that processes YouTube playlists into timestamped AI insights. Backend (pipeline, DB, search, export) is complete. UI is a **failed hybrid** of Streamlit widgets + Stitch HTML fragments; user wants **exact** clones of three Stitch `code.html` pages. **`stitch_pages.py` already implements iframe-based full pages but is not wired.** Best next move: wire Option D or rebuild frontend in Flask using the Stitch HTML. Read `IMPLEMENTATION_HISTORY.md` for every file touched and `PROJECT_GUIDE.md` for backend behavior.
