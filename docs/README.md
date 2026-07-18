# Documentation index

| Document | Purpose |
|----------|---------|
| [**HANDOFF.md**](HANDOFF.md) | **Codex / agent handover** — product, architecture, priorities, don’ts |
| [**IMPLEMENTATION_HISTORY.md**](IMPLEMENTATION_HISTORY.md) | **All changes to date** with file references |
| [../PROJECT_GUIDE.md](../PROJECT_GUIDE.md) | Full reference — architecture, features, pricing, troubleshooting |
| [FINAL_SHIP_PLAN.md](FINAL_SHIP_PLAN.md) | Phases: UI → auth → deploy |
| [PRODUCTION_PLAN.md](PRODUCTION_PLAN.md) | Tiers, priorities, GitHub packaging |
| [BUILD_SPEC.md](BUILD_SPEC.md) | Backend tasks 0–8 (acceptance criteria) |
| [UI_BUILD_SPEC.md](UI_BUILD_SPEC.md) | UI tasks UI-1…UI-9 |
| [STITCH_DESIGN_BRIEF.md](STITCH_DESIGN_BRIEF.md) | Stitch prompts + design rules |
| [stitch_screens/](stitch_screens/) | **Visual source of truth** — `code.html` + PNG per screen |

## Build order (from PRODUCTION_PLAN)

| Status | Task |
|--------|------|
| ✅ Done | **Task 0** — `config.py` + OS-agnostic paths |
| ✅ Done | **Task 1** — Timestamp-linked insights |
| ✅ Done | **Task 2** — Visual timeline |
| ✅ Done | **Task 3** — Markdown export |
| ✅ Done | **Task 4** — Semantic search |
| ✅ Done | **Task 5** — Demo seed (`python seed_demo.py`) |
| ✅ Done | **Task 6** — Config validator UI |
| ✅ Done | **Task 7** — Smart error states |
| ✅ Done | **Task 8** — Logging cleanup (core modules) |
| 🔜 Now | **Phase 1 UI** — [UI_BUILD_SPEC.md](UI_BUILD_SPEC.md) + [STITCH_DESIGN_BRIEF.md](STITCH_DESIGN_BRIEF.md) |
| 🔜 Then | **Phase 2** — Auth, BYO keys, queue table |
| 🔜 Then | **Phase 3** — Docker, Railway, launch |

### New files

- `config.py`, `errors.py`, `export.py`, `search.py`, `logutil.py`
- `components/timeline.py`, `seed_demo.py`, `export_fixtures.py`
- `data/fixtures/demo_example.json`

V4 pipeline is **unchanged** — all work is additive.
