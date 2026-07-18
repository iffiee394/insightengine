# Implementation History — InsightEngine

> **Purpose:** Single source of truth for everything built in this repo, with file references.  
> **Last updated:** July 2026  
> **Product name in UI:** InsightEngine (backend/repo may still say “YouTube Insight Agent”)

---

## 1. What this project is

**InsightEngine** polls YouTube playlists, transcribes videos, runs a multi-pass AI pipeline (Gemini → Anthropic fallback), optionally runs Tavily web research for podcasts, and presents timestamped insights in a Streamlit dashboard.

| Layer | Role |
|-------|------|
| **UI** | Streamlit (`app.py` + `components/`) |
| **Orchestration** | `poll.py`, `background_jobs.py`, `batch_process.py` |
| **AI pipeline** | `pipeline.py`, `llm.py`, `researcher.py`, `transcriber.py` |
| **Storage** | SQLite via `db.py` (`data/insights.db`) |
| **Config** | `config.py`, `.env` (from `config.example.env`) |

---

## 2. Phase map (high level)

| Phase | Scope | Status |
|-------|--------|--------|
| **V4 pipeline** | Multi-pass extraction, podcast vs general, batch, chat | ✅ Done (pre-UI) |
| **Tasks 0–8** | Config, timestamps, timeline, export, search, demo seed, errors, logging | ✅ Done |
| **UI Phase 1** | Stitch-inspired shell, library/queue/settings/playlists | ⚠️ Partial — hybrid Streamlit; not pixel-perfect vs Stitch |
| **UI Option D** | Full-page HTML iframe renderers | 📦 Built in `stitch_pages.py`, **not wired** to `app.py` |
| **Phase 2** | Auth, BYO keys, processing queue table | 🔜 Not started |
| **Phase 3** | Docker, Railway, public deploy | 🔜 Not started |

---

## 3. Backend & platform changes (Tasks 0–8)

Documented in [BUILD_SPEC.md](BUILD_SPEC.md) and [docs/README.md](README.md).

| Task | What changed | Key files |
|------|----------------|-----------|
| **0 — Config** | Centralized env loading, OS-agnostic paths | `config.py`, `config.example.env` |
| **1 — Timestamps** | Insight clusters store `timestamp_seconds`; YouTube deep links | `pipeline.py`, `db.py`, `app.py` |
| **2 — Timeline** | Visual density bar for insight distribution | `components/timeline.py` |
| **3 — Export** | Per-video Markdown export | `export.py`, `app.py` |
| **4 — Search** | Semantic search over insight chunks | `search.py`, `db.py` (embeddings) |
| **5 — Demo seed** | Fixture-based demo data | `seed_demo.py`, `data/fixtures/demo_example.json`, `export_fixtures.py` |
| **6 — Config validator** | Startup UI for missing keys | `config.py`, `app.py` |
| **7 — Smart errors** | User-facing error classification | `errors.py`, `app.py` |
| **8 — Logging** | Structured logging helper | `logutil.py` |

**Pipeline unchanged in spirit** — all tasks are additive wrappers around V4 behavior.

---

## 4. UI overhaul attempts (chronological)

### 4.1 First handoff — `stitch_handoff/`

- **Input:** `stitch_insight_agent_ui_system_handoff.zip` → `docs/stitch_handoff/`
- **Files:** `DESIGN.md`, `insightengine_handoff_spec.md`, `TOKENS.md`
- **Work:** Tasks UI-1…UI-9 in [UI_BUILD_SPEC.md](UI_BUILD_SPEC.md)
- **Result:** User rejected — “didn't like how u built”

### 4.2 Second handoff — `dev_handoff/`

- **Input:** `dev_handoff.zip` → `docs/dev_handoff/`
- **Files:** `developer_handoff.md`, `DESIGN.md`
- **Work:** 64px rail, handoff HTML patterns for cards/timeline
- **Files touched:** `components/ui_styles.py`, `components/ui_shell.py`, `app.py`
- **Result:** Closer, still not matching mockups

### 4.3 Third handoff — three Stitch screen zips

Extracted to `docs/stitch_screens/`:

| Screen | Path | Stitch export |
|--------|------|----------------|
| Settings / Profile | `docs/stitch_screens/bio/` | `code.html`, `DESIGN.md`, `screen.png` |
| Playlists grid | `docs/stitch_screens/playlists/` | `code.html`, `DESIGN.md`, `screen.png` |
| Library + detail + tokens | `docs/stitch_screens/token_and_usage/` | `code.html`, `DESIGN.md`, `screen.png` |

**Implementation approach:** HTML fragment builders + Streamlit widget shell (hybrid).

| Component | File | Purpose |
|-----------|------|---------|
| Global CSS / tokens | `components/ui_styles.py` | Stitch colors, rail, library rows, insight cards, settings |
| App shell | `components/ui_shell.py` | 56px rail, top bar, Queue/Library/Playlists routing, two-pane layout |
| HTML builders | `components/stitch_components.py` | `library_row`, `insight_card_stitch`, `playlist_card`, `token_usage_panel`, `usage_meter` |
| Timeline | `components/timeline.py` | 8px flex density bar |
| Theme | `.streamlit/config.toml` | `#6C5CE7`, `#0F0F1A`, `#1A1A2E`, `#E8E8F0` |
| Page logic | `app.py` | Settings, playlists, library detail, search, renderers |

**Page-level changes in `app.py`:**

- `_render_settings_page()` — two-column Profile + API + Usage + activity log (bio screen)
- `_render_playlists_page()` — Curation Engine bento grid + extraction focus editor
- `_render_video_list_card()` — Stitch library rows + click overlay
- `_render_video_detail()` — detail header, collapsible token panel, tabs including Timeline, tagged insight cards
- Helpers: `_stitch_token_panel_html`, `_render_detail_header`, `_playlist_display_name`, `_insight_tab_count`

### 4.4 UI bug fixes (same hybrid approach)

| Bug | Cause | Fix |
|-----|--------|-----|
| Vertical sidebar text | Material icon *names* (`hourglass_empty`) wrapped in 56px rail | Single-glyph codepoints in `ui_shell.py` |
| Vertical detail text | `st.columns([360, 1])` — ratio not pixels | `[0.32, 0.68]` + CSS max-width on library pane |
| Giant “select” button | HTML `<div>` cannot wrap Streamlit widgets | Zero-width button + CSS sibling overlay |
| Deploy toolbar visible | Default Streamlit chrome | `config.toml` `toolbarMode = viewer` + CSS hide header |

### 4.5 Option D — iframe pages (prepared, not active)

| File | Purpose |
|------|---------|
| `components/stitch_pages.py` | Full self-contained HTML pages via `st.components.v1.html()`; Tailwind from Stitch; navigation via query params |

**Important:** `app.py` still imports `components.ui_shell.render_app`, **not** `stitch_pages`. To get a pixel-perfect clone, wire Option D or move to Flask (see [HANDOFF.md](HANDOFF.md)).

---

## 5. Design source-of-truth files

| Document | Use |
|----------|-----|
| [STITCH_DESIGN_BRIEF.md](STITCH_DESIGN_BRIEF.md) | Prompts + layout rules for Stitch |
| [UI_BUILD_SPEC.md](UI_BUILD_SPEC.md) | UI-1…UI-9 task list |
| [FINAL_SHIP_PLAN.md](FINAL_SHIP_PLAN.md) | Phases: UI → auth → deploy |
| [docs/stitch_screens/*/code.html](stitch_screens/) | **Visual source of truth** for three main screens |
| [docs/stitch_handoff/TOKENS.md](stitch_handoff/TOKENS.md) | Color/spacing tokens |
| [PROJECT_GUIDE.md](../PROJECT_GUIDE.md) | Full backend + feature reference |

---

## 6. Complete source file map

### Core application

| File | Responsibility |
|------|----------------|
| `app.py` | Streamlit entry, page renderers, session state, `render_app()` wiring |
| `poll.py` | CLI poll + single-video process |
| `pipeline.py` | Multi-pass extraction orchestration |
| `db.py` | SQLite schema, CRUD, parsers |
| `llm.py` | Gemini / Anthropic / Groq calls |
| `transcriber.py` | Captions, Whisper, chunking |
| `researcher.py` | Tavily + description research |
| `youtube_monitor.py` | Playlist fetch |
| `video_metadata.py` | YouTube metadata |
| `usage_tracker.py` | Per-call usage + cost estimates |
| `background_jobs.py` | Subprocess poll worker |
| `batch_process.py` | Overnight batch queue |
| `config.py` | Env validation + paths |
| `errors.py` | Error classification |
| `export.py` | Markdown export |
| `search.py` | Semantic insight search |
| `seed_demo.py` | Demo DB seed |
| `logutil.py` | Logging helper |

### UI components

| File | Responsibility |
|------|----------------|
| `components/ui_shell.py` | Shell layout, routing, two-pane split |
| `components/ui_styles.py` | Injected global CSS |
| `components/stitch_components.py` | Stitch HTML fragment builders |
| `components/stitch_pages.py` | Full iframe pages (Option D, unused) |
| `components/timeline.py` | Timeline density visualization |

### Config & docs

| File | Responsibility |
|------|----------------|
| `.streamlit/config.toml` | Streamlit theme |
| `config.example.env` | Env template |
| `requirements.txt` | Python dependencies |
| `README.md` | Quick start (root) |
| `PROJECT_GUIDE.md` | Comprehensive guide |

---

## 7. Known limitations (honest)

1. **UI is hybrid Streamlit** — nav, filters, tabs, inputs are Streamlit widgets; only cards/headers use raw HTML. Will not match Stitch pixel-for-pixel.
2. **`stitch_pages.py` exists but is not the active UI** — switching to it is the fastest path to visual fidelity without leaving Streamlit.
3. **Tags on insight cards** — latest Stitch `token_and_usage` mock includes tags; older spec said no tags. Current code shows tags via `infer_tags()`.
4. **No auth / multi-user / encrypted BYO keys** — Phase 2 in [FINAL_SHIP_PLAN.md](FINAL_SHIP_PLAN.md).
5. **No Docker/Railway** — Phase 3.

---

## 8. How to run (reference)

```powershell
cd "D:\Cursor Projects\CursorP1"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy config.example.env .env
# Edit .env with API keys
python -m streamlit run app.py
```

---

## 9. Related planning docs (historical)

These predate the Stitch UI work but contain useful context:

- `IMPLEMENTATION_PLAN.md` … `IMPLEMENTATION_PLAN_V4.md`
- `PLAN.md`, `PLAN-*.md`
- `DESIGN_SYSTEM.md`
- `PRODUCTION_PLAN.md`

Prefer **this file + [HANDOFF.md](HANDOFF.md) + [PROJECT_GUIDE.md](../PROJECT_GUIDE.md)** for current state.
