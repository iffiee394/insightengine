# InsightEngine

YouTube playlist → timestamped AI insights. Dark dashboard built with Streamlit + Python.

## Quick start

```powershell
git clone https://github.com/iffiee394/insightengine.git
cd insightengine
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy config.example.env .env
# Edit .env — see config.example.env
python -m streamlit run app.py
```

Requires **Python 3.10+** and **ffmpeg** on PATH.

## Documentation

| Doc | Purpose |
|-----|---------|
| [**docs/HANDOFF.md**](docs/HANDOFF.md) | **Start here** — Codex / agent handover (product, architecture, next steps) |
| [**docs/IMPLEMENTATION_HISTORY.md**](docs/IMPLEMENTATION_HISTORY.md) | Full changelog with file references |
| [PROJECT_GUIDE.md](PROJECT_GUIDE.md) | Backend features, pipeline, API keys, troubleshooting |
| [docs/FINAL_SHIP_PLAN.md](docs/FINAL_SHIP_PLAN.md) | Roadmap: UI → auth → deploy |
| [docs/stitch_screens/](docs/stitch_screens/) | Stitch UI exports (`code.html` + screenshots) |

## Stack

- **UI:** Streamlit (`app.py`, `components/`)
- **AI:** Gemini (primary), Anthropic (fallback), Groq (transcription/chat)
- **Research:** Tavily (podcast playlists)
- **DB:** SQLite (`data/insights.db`, created at runtime)

## Status

- ✅ Processing pipeline, search, export, timeline, demo seed
- ⚠️ UI: Stitch-inspired Streamlit shell — **not pixel-perfect** vs design exports
- 📦 `components/stitch_pages.py` — full iframe UI prepared, not wired to `app.py`
- 🔜 Auth, BYO keys, Docker deploy (see FINAL_SHIP_PLAN)

## License

Add your license here before public release.
