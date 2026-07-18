"""
Stitch page renderers — Option D.

Each function builds a complete, self-contained HTML page from the Stitch
code.html exports and injects real DB data, then renders it via
st.components.v1.html() so it runs in an isolated iframe that is 100%
independent of Streamlit's own CSS/widget system.

Navigation bridge: clicks inside the iframe call
    window.parent.location.search = '?page=X&vid=Y'
which triggers a Streamlit page reload and st.query_params picks up the
new state.
"""

from __future__ import annotations

import hashlib
import html as _html
import json
import os

import streamlit.components.v1 as components

import db
from usage_tracker import get_last_run, get_lifetime, parse_usage


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _e(text) -> str:
    return _html.escape(str(text or ""))


def _fmt_ts(seconds) -> str:
    if seconds is None:
        return ""
    s = int(seconds)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _yt_url(video_id: str, seconds=None) -> str:
    base = f"https://www.youtube.com/watch?v={video_id}"
    return f"{base}&t={int(seconds)}s" if seconds is not None else base


# ---------------------------------------------------------------------------
# Shared HTML fragments
# ---------------------------------------------------------------------------

_TAILWIND_CONFIG = """
tailwind.config = {
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        "background":"#111221","surface":"#1A1A2E","surface-hover":"#22223A",
        "surface-container-low":"#191a2a","surface-container":"#1d1e2e",
        "surface-container-lowest":"#0c0d1c","surface-container-high":"#282939",
        "surface-variant":"#323344","surface-bright":"#373849",
        "primary-container":"#0f0f1a",
        "on-secondary-fixed-variant":"#4029ba","secondary":"#c6bfff",
        "secondary-container":"#4029ba","on-secondary":"#2900a0",
        "border":"#2A2A42","border-hover":"#3A3A5C",
        "text-primary":"#E8E8F0","text-muted":"#5C5C70",
        "accent-soft":"rgba(108,92,231,0.1)",
        "status-done":"#2ECC71","status-processing":"#F5A623",
        "status-pending":"#5C5C70","status-failed":"#E74C3C",
        "elevated":"#24243D",
        "outline-variant":"#47464c","on-surface-variant":"#c8c5cc",
      },
      fontFamily: {
        "body-md":["Inter","system-ui","sans-serif"],
        "headline-lg":["Inter","system-ui","sans-serif"],
        "card-title":["Inter","system-ui","sans-serif"],
        "tab-label":["Inter","system-ui","sans-serif"],
        "label-caps":["Inter","system-ui","sans-serif"],
        "metadata-mono":["JetBrains Mono","ui-monospace","monospace"],
      },
      fontSize: {
        "body-md":["13px",{"lineHeight":"1.5","fontWeight":"400","letterSpacing":"-0.01em"}],
        "headline-lg":["20px",{"lineHeight":"28px","letterSpacing":"-0.02em","fontWeight":"600"}],
        "card-title":["14px",{"lineHeight":"18px","fontWeight":"600","letterSpacing":"-0.01em"}],
        "tab-label":["13px",{"lineHeight":"18px","fontWeight":"500","letterSpacing":"-0.005em"}],
        "label-caps":["10px",{"lineHeight":"14px","letterSpacing":"0.06em","fontWeight":"600"}],
        "metadata-mono":["11px",{"lineHeight":"14px","fontWeight":"400"}],
      },
      borderRadius: {"DEFAULT":"0.125rem","lg":"0.25rem","xl":"0.5rem","full":"0.75rem"},
      spacing: {
        "rail-width":"56px","sidebar-width":"340px",
        "container-padding":"1.5rem","gutter":"1px",
        "element-spacing-md":"1rem","element-spacing-sm":"0.5rem","card-gap":"0.75rem",
      },
    },
  },
}
"""

_COMMON_HEAD = """
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
<link href="https://fonts.googleapis.com/css2?family=Inter:opsz,wght@14..32,300;14..32,400;14..32,500;14..32,600;14..32,700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet"/>
<link href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=swap" rel="stylesheet"/>
<script id="tailwind-config">__TAILWIND_CONFIG__</script>
<style>
  * { -webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale; }
  .material-symbols-outlined {
    font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24;
    display: inline-block; line-height: 1; text-transform: none;
    letter-spacing: normal; word-wrap: normal; white-space: nowrap; direction: ltr;
  }
  ::-webkit-scrollbar { width: 3px; height: 3px; }
  ::-webkit-scrollbar-track { background: transparent; }
  ::-webkit-scrollbar-thumb { background: #2A2A42; border-radius: 2px; }
  ::-webkit-scrollbar-thumb:hover { background: #3A3A5C; }
  .scrollbar-hide::-webkit-scrollbar { display: none; }
  .scrollbar-hide { -ms-overflow-style: none; scrollbar-width: none; }
  .custom-border-violet { border-left: 2px solid #6C5CE7; }
  .glass-panel {
    background: rgba(26,26,46,0.6);
    backdrop-filter: blur(12px);
    border: 1px solid #2A2A42;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  .animate-spin { animation: spin 1s linear infinite; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.5} }
  .animate-pulse { animation: pulse 2s cubic-bezier(.4,0,.6,1) infinite; }
</style>
""".replace("__TAILWIND_CONFIG__", _TAILWIND_CONFIG)

_NAV_BRIDGE = """
<script>
function _nav(params) {
  try { window.parent.location.search = '?' + new URLSearchParams(params).toString(); }
  catch(e) { window.location.search = '?' + new URLSearchParams(params).toString(); }
}
function selectVideo(vid) { _nav({page:'library', vid: vid}); }
function goPage(p)        { _nav({page: p}); }
</script>
"""


# ---------------------------------------------------------------------------
# Sidebar rail
# ---------------------------------------------------------------------------

def _rail_html(active: str) -> str:
    icons = [
        ("library",  "home",           "Library"),
        ("queue",    "hourglass_empty", "Queue"),
        ("search",   "search",          "Search"),
        ("settings", "settings",        "Settings"),
    ]
    items = ""
    for page_id, icon, tip in icons:
        if page_id == active:
            cls = "text-secondary bg-accent-soft rounded-lg p-2"
        else:
            cls = "text-text-muted hover:bg-surface-hover rounded-lg p-2 transition-colors"
        items += (
            f'<button class="{cls} active:scale-95 duration-150" '
            f'title="{tip}" onclick="goPage(\'{page_id}\')">'
            f'<span class="material-symbols-outlined">{icon}</span>'
            f'</button>'
        )
    return f"""
<nav class="fixed left-0 top-0 h-full w-[56px] bg-background border-r border-border
            flex flex-col items-center py-4 space-y-6 z-50">
  <div class="font-headline-lg text-[18px] text-text-primary font-semibold tracking-tight">IE</div>
  <div class="flex flex-col items-center space-y-4 flex-1">{items}</div>
</nav>"""


# ---------------------------------------------------------------------------
# Top app bars
# ---------------------------------------------------------------------------

def _topbar_library_html(active_tab: str) -> str:
    tabs = ["queue", "library", "playlists"]
    nav_items = ""
    for t in tabs:
        label = t.capitalize()
        if t == active_tab:
            cls = "text-text-primary font-tab-label text-tab-label border-b-2 border-secondary pb-[18px] mt-px"
        else:
            cls = "text-text-muted font-tab-label text-tab-label hover:text-text-primary transition-colors cursor-pointer"
        nav_items += f'<a class="{cls}" onclick="goPage(\'{t}\')" href="#">{label}</a>'
    return f"""
<header class="fixed top-0 right-0 left-[56px] h-14 border-b border-border
               bg-surface-container-low flex justify-between items-center px-5 z-40">
  <div class="flex items-center space-x-3">
    <h1 class="font-headline-lg text-headline-lg font-semibold text-text-primary">Knowledge Dashboard</h1>
    <nav class="hidden md:flex items-center space-x-5 ml-6">{nav_items}</nav>
  </div>
  <div class="flex items-center space-x-3">
    <div class="relative hidden sm:block">
      <span class="material-symbols-outlined absolute left-2.5 top-1/2 -translate-y-1/2 text-text-muted text-[16px]">search</span>
      <input class="bg-surface border border-border rounded-lg pl-8 pr-3 py-1 text-[12px]
                    focus:outline-none focus:border-on-secondary-fixed-variant transition-all w-52
                    text-text-primary placeholder:text-text-muted tracking-tight"
             placeholder="Search library..." type="text"/>
    </div>
    <button class="text-text-primary hover:text-secondary transition-colors">
      <span class="material-symbols-outlined text-[20px]">notifications</span>
    </button>
    <button class="text-text-primary hover:text-secondary transition-colors">
      <span class="material-symbols-outlined text-[20px]">help_outline</span>
    </button>
    <div class="w-7 h-7 rounded-full bg-gradient-to-br from-[#6C5CE7] to-[#4029ba]
                border border-border flex items-center justify-center select-none">
      <span class="text-white text-[10px] font-semibold tracking-wide">IE</span>
    </div>
  </div>
</header>"""


def _topbar_settings_html() -> str:
    return f"""
<header class="fixed top-0 right-0 left-[56px] z-40 bg-surface-container-low border-b border-border
               flex justify-between items-center h-14 px-5">
  <h1 class="font-headline-lg text-headline-lg font-semibold text-text-primary">Settings</h1>
  <div class="flex items-center space-x-6">
    <nav class="hidden md:flex space-x-5">
      <span class="font-tab-label text-tab-label text-text-muted cursor-pointer hover:text-text-primary transition-colors" onclick="goPage('queue')">Queue</span>
      <span class="font-tab-label text-tab-label text-text-muted cursor-pointer hover:text-text-primary transition-colors" onclick="goPage('library')">Library</span>
      <span class="font-tab-label text-tab-label text-text-muted cursor-pointer hover:text-text-primary transition-colors" onclick="goPage('playlists')">Playlists</span>
    </nav>
    <div class="flex items-center space-x-3">
      <span class="material-symbols-outlined text-text-muted cursor-pointer hover:text-text-primary transition-colors text-[20px]">notifications</span>
      <span class="material-symbols-outlined text-text-muted cursor-pointer hover:text-text-primary transition-colors text-[20px]">help_outline</span>
    </div>
  </div>
</header>"""


# ---------------------------------------------------------------------------
# Status badge
# ---------------------------------------------------------------------------

def _status_badge(status: str) -> str:
    cfg = {
        db.STATUS_DONE:       ("#2ECC71", "check_circle", "Done",        "FILL"),
        db.STATUS_PROCESSING: ("#F5A623", "sync",         "Researching...",""),
        db.STATUS_PENDING:    ("#5C5C70", "schedule",     "Pending",      ""),
        db.STATUS_FAILED:     ("#E74C3C", "error",        "Failed",       ""),
    }
    color, icon, label, fill = cfg.get(status, ("#5C5C70", "schedule", status.capitalize(), ""))
    spin = ' style="animation:spin 1s linear infinite"' if status == db.STATUS_PROCESSING else ""
    fill_var = f' style="font-variation-settings:\'FILL\' 1"' if fill else ""
    return (
        f'<span class="font-label-caps text-[9px] uppercase flex items-center px-1.5 py-0.5 rounded"'
        f' style="color:{color};background:{color}1a">'
        f'<span class="material-symbols-outlined text-[11px] mr-0.5"{fill_var}{spin}>{icon}</span>'
        f'{_e(label)}</span>'
    )


# ---------------------------------------------------------------------------
# Library page
# ---------------------------------------------------------------------------

def _video_list_item(video: dict, selected: bool) -> str:
    thumb = _e(video.get("thumbnail_url") or "")
    title = _e(video.get("title", "Untitled"))
    channel = _e(video.get("channel_name") or "")
    vid_id = _e(video["video_id"])
    status = video.get("status", db.STATUS_PENDING)

    if thumb:
        img_html = f'<img class="w-full h-full object-cover" src="{thumb}" alt=""/>'
    else:
        img_html = '<div class="w-full h-full bg-gradient-to-br from-[#4029ba] to-[#1A1A2E]"></div>'

    processing_bar = ""
    img_opacity = ""
    if status == db.STATUS_PROCESSING:
        processing_bar = '<div class="absolute bottom-0 left-0 w-full h-[2px] bg-status-processing"></div>'
    elif status == db.STATUS_PENDING:
        img_opacity = ' style="opacity:0.5"'

    row_cls = "bg-accent-soft custom-border-violet" if selected else "hover:bg-surface-hover"

    return f"""
<div class="group relative flex p-2.5 mx-1.5 my-0.5 rounded {row_cls} cursor-pointer transition-all"
     data-vid="{vid_id}" onclick="selectVideoLocal('{vid_id}')">
  <div class="w-14 h-14 bg-surface-variant rounded-lg overflow-hidden shrink-0 relative"{img_opacity}>
    {img_html}{processing_bar}
  </div>
  <div class="ml-2.5 flex flex-col justify-center min-w-0">
    <h3 class="font-card-title text-card-title text-text-primary truncate">{title}</h3>
    <p class="text-[11px] text-text-muted truncate mt-0.5">{channel}</p>
    <div class="mt-1.5 flex items-center">{_status_badge(status)}</div>
  </div>
</div>"""


def _insight_card(idx: int, cluster: dict, video_id: str) -> str:
    topic = _e(cluster.get("topic") or cluster.get("title") or "Insight")
    points = [str(p) for p in (cluster.get("points") or []) if str(p).strip()]
    body = _e(" ".join(points[:3])) if points else topic
    tags = cluster.get("tags") or []
    ts = cluster.get("timestamp_seconds")
    ts_label = _fmt_ts(ts)
    ts_url = _yt_url(video_id, ts) if ts is not None else ""

    ts_html = ""
    if ts_label and ts_url:
        ts_html = (
            f'<a href="{_e(ts_url)}" target="_blank" rel="noopener" '
            f'class="font-metadata-mono text-on-secondary-fixed-variant bg-accent-soft '
            f'px-1.5 py-0.5 rounded hover:underline text-[11px]">{_e(ts_label)}</a>'
        )

    tags_html = "".join(
        f'<span class="text-[10px] font-medium bg-on-secondary-fixed-variant/20 text-secondary '
        f'px-1.5 py-0.5 rounded uppercase tracking-wider">{_e(t)}</span>'
        for t in tags[:4]
    )

    return f"""
<div class="bg-surface border border-border p-4 rounded-lg group hover:border-border-hover transition-all">
  <div class="flex justify-between items-start mb-2">
    <span class="font-metadata-mono text-on-secondary-fixed-variant font-bold text-[15px] opacity-40">
      {idx:02d}
    </span>
    {ts_html}
  </div>
  <h4 class="font-card-title text-[15px] text-text-primary mb-1.5">{topic}</h4>
  <p class="text-text-muted mb-3 leading-relaxed text-[13px]">{body}</p>
  <div class="flex flex-wrap gap-1.5">{tags_html}</div>
</div>"""


def _key_point_cards(points: list[str]) -> str:
    html = ""
    idx = 0
    for pt in points:
        if pt.startswith("==") or pt.startswith("--"):
            label = _e(pt[3:].strip() if len(pt) > 3 else pt.strip())
            is_pri = pt.startswith("==")
            accent = "#6C5CE7" if is_pri else "#5C5C70"
            html += (
                f'<div class="text-[10px] uppercase tracking-widest font-bold mt-3 mb-1.5"'
                f' style="color:{accent}">{label}</div>'
            )
        else:
            idx += 1
            html += f"""
<div class="bg-surface border border-border p-4 rounded-lg hover:border-border-hover transition-all">
  <div class="flex items-start mb-2">
    <span class="font-metadata-mono text-on-secondary-fixed-variant font-bold text-[15px] opacity-40 mr-2.5">
      {idx:02d}
    </span>
  </div>
  <p class="text-text-muted leading-relaxed text-[13px]">{_e(pt)}</p>
</div>"""
    return html


def _token_panel(video: dict) -> str:
    usage = parse_usage(video.get("usage_data", ""))
    summary = usage.get("summary", {})
    cost = summary.get("cost_usd_est", 0) or 0
    cost_str = f"${cost:.4f}"
    gemini = summary.get("gemini_calls", 0)
    groq = summary.get("groq_calls", 0)
    anthropic = summary.get("anthropic_calls", 0)
    tavily = summary.get("tavily_searches", 0)

    rows_html = ""
    if gemini:
        rows_html += _token_row("Transcription / Extraction", f"{gemini} Gemini calls")
    if groq:
        rows_html += _token_row("Fast extraction", f"{groq} Groq calls")
    if anthropic:
        rows_html += _token_row("Insight Generation", f"{anthropic} Anthropic calls")
    if tavily:
        rows_html += _token_row("Web Research", f"{tavily} Tavily searches")
    if not rows_html:
        rows_html = _token_row("Pipeline", "Re-process to see usage")

    return f"""
<details class="group bg-surface-container-low border border-border rounded-lg overflow-hidden mb-4">
  <summary class="flex items-center justify-between p-2.5 cursor-pointer hover:bg-surface-hover
                  transition-colors list-none">
    <div class="flex items-center space-x-2">
      <span class="material-symbols-outlined text-text-muted text-[16px]">database</span>
      <span class="font-label-caps text-text-muted uppercase">Token Usage &amp; Cost</span>
    </div>
    <div class="flex items-center space-x-2">
      <span class="text-secondary font-metadata-mono">{_e(cost_str)}</span>
      <span class="material-symbols-outlined text-text-muted text-[18px] group-open:rotate-180 transition-transform">expand_more</span>
    </div>
  </summary>
  <div class="px-3 pb-3 pt-0 space-y-1.5 border-t border-border/50">
    {rows_html}
    <div class="mt-1.5 pt-1.5 border-t border-border flex justify-between items-center">
      <span class="font-bold text-[10px] uppercase text-text-primary">Total Video Cost</span>
      <span class="font-metadata-mono text-secondary font-bold">{_e(cost_str)}</span>
    </div>
  </div>
</details>"""


def _token_row(label: str, value: str) -> str:
    return (
        f'<div class="flex justify-between items-center py-0.5">'
        f'<span class="text-text-muted text-[11px]">{_e(label)}</span>'
        f'<span class="font-metadata-mono text-text-primary">{_e(value)}</span>'
        f'</div>'
    )


def _detail_pane(video: dict) -> str:
    vid_id = video["video_id"]
    title = _e(video.get("title", "Untitled"))
    url = _e(video.get("url") or _yt_url(vid_id))
    channel = _e(video.get("channel_name") or "")
    status = video.get("status", db.STATUS_PENDING)
    eyebrow = channel or "InsightEngine"

    structured = db.parse_structured_insights(video.get("structured_insights", "{}"))
    insights_list = structured.get("insights") or []
    key_points = db.parse_key_points(video.get("key_points", "[]"))

    if status == db.STATUS_DONE:
        if insights_list:
            insight_count = len(insights_list)
            insight_html = "".join(
                _insight_card(i + 1, c, vid_id) for i, c in enumerate(insights_list)
            )
        elif key_points:
            insight_count = len([p for p in key_points if not p.startswith(("==", "--"))])
            insight_html = _key_point_cards(key_points)
        else:
            insight_count = 0
            insight_html = '<p class="text-text-muted text-[12px]">No insights extracted yet.</p>'
        token_html = _token_panel(video)
        summary = _e(video.get("summary") or structured.get("summary") or "")
        summary_html = (
            f'<div class="bg-surface-container-low border border-border rounded-lg p-3 mb-4 text-[13px] '
            f'text-text-muted leading-relaxed">{summary}</div>'
            if summary else ""
        )
    else:
        insight_count = 0
        insight_html = f'<p class="text-text-muted mt-3">{_status_badge(status)} Processing queued.</p>'
        token_html = ""
        summary_html = ""

    tabs = ["Insights", "Timeline", "Research", "Resources", "Chat"]
    tabs_nav = ""
    for i, t in enumerate(tabs):
        label = t
        if t == "Insights" and insight_count:
            label = f'{t} <span class="bg-on-secondary-fixed-variant text-[9px] text-white px-1.5 py-0.5 rounded-full ml-1">{insight_count}</span>'
        if i == 0:
            cls = "text-text-primary border-b-2 border-on-secondary-fixed-variant pb-3 px-0.5"
        else:
            cls = "text-text-muted hover:text-text-primary transition-colors pb-3 px-0.5"
        tabs_nav += f'<button class="{cls} font-tab-label" onclick="switchTab(this,\'tab-{t.lower()}\')">{label}</button>'

    return f"""
<section class="flex-1 flex flex-col h-full bg-background overflow-hidden">
  <div class="px-5 pt-4 pb-0 border-b border-border bg-surface-container-lowest">
    <div class="flex justify-between items-start mb-4">
      <div class="min-w-0 flex-1 mr-4">
        <div class="text-text-muted text-[11px] mb-0.5">
          <span class="font-label-caps uppercase tracking-widest">{eyebrow}</span>
        </div>
        <h2 class="font-headline-lg text-[20px] font-semibold text-text-primary leading-tight truncate">{title}</h2>
      </div>
      <div class="flex space-x-2 shrink-0">
        <a href="{url}" target="_blank" rel="noopener"
           class="bg-surface border border-border rounded-lg hover:bg-surface-hover
                  text-text-primary transition-all flex items-center space-x-1.5 px-3 py-1.5 no-underline text-[12px]">
          <span class="material-symbols-outlined text-[18px] text-red-500">play_circle</span>
          <span class="font-medium">Watch on YouTube</span>
        </a>
        <button class="bg-on-secondary-fixed-variant text-white px-3 py-1.5 rounded-lg font-medium
                        hover:opacity-90 transition-all flex items-center space-x-1.5 shadow-lg text-[12px]">
          <span class="material-symbols-outlined text-[18px]">share</span>
          <span>Export</span>
        </button>
      </div>
    </div>
    {token_html}
    <nav class="flex space-x-6 border-b border-border -mb-px">
      {tabs_nav}
    </nav>
  </div>
  <div class="flex-1 overflow-y-auto px-5 py-4 space-y-3 scrollbar-hide" id="tab-content">
    <div id="tab-insights">{summary_html}{insight_html}</div>
    <div id="tab-timeline" class="hidden"><p class="text-text-muted text-[12px]">Timeline available after processing.</p></div>
    <div id="tab-research" class="hidden"><p class="text-text-muted text-[12px]">Research data not available.</p></div>
    <div id="tab-resources" class="hidden"><p class="text-text-muted text-[12px]">No resources extracted.</p></div>
    <div id="tab-chat" class="hidden"><p class="text-text-muted text-[12px]">Chat coming soon.</p></div>
  </div>
  <div class="px-4 py-3 border-t border-border bg-surface-container-low">
    <div class="relative max-w-4xl mx-auto">
      <textarea class="w-full bg-surface border border-border rounded-xl pl-3.5 pr-10 py-2.5
                       focus:outline-none focus:border-on-secondary-fixed-variant transition-all
                       resize-none text-[12px] placeholder:text-text-muted scrollbar-hide
                       text-text-primary"
                placeholder="Ask anything about this video..." rows="1"
                oninput='this.style.height="";this.style.height=Math.min(this.scrollHeight,100)+"px"'></textarea>
      <button class="absolute right-2.5 top-2.5 text-on-secondary-fixed-variant hover:text-white transition-colors">
        <span class="material-symbols-outlined text-[18px]" style="font-variation-settings:'FILL' 1">send</span>
      </button>
    </div>
  </div>
</section>"""


def _empty_detail() -> str:
    return """
<section class="flex-1 flex flex-col items-center justify-center h-full bg-background">
  <span class="material-symbols-outlined text-[40px] text-text-muted mb-3">video_library</span>
  <h3 class="text-text-primary font-semibold text-[15px] mb-1">No video selected</h3>
  <p class="text-text-muted text-[12px]">Select a video from the library to see its insights.</p>
</section>"""


def render_library_page(
    videos: list[dict],
    selected_id: str | None,
    active_tab: str = "library",
) -> None:
    selected = None
    if selected_id:
        selected = next((v for v in videos if v["video_id"] == selected_id), None)
    if selected is None and videos:
        selected = videos[0]
        selected_id = selected["video_id"] if selected else None

    list_items = ""
    if videos:
        for v in videos:
            list_items += _video_list_item(v, v["video_id"] == selected_id)
    else:
        list_items = '<p class="text-text-muted text-[12px] p-4">No videos yet. Add a playlist and poll.</p>'

    count = len(videos)
    initial_detail = _detail_pane(selected) if selected else _empty_detail()

    all_details: dict[str, str] = {}
    for v in videos:
        all_details[v["video_id"]] = _detail_pane(v)
    details_json = json.dumps(all_details, ensure_ascii=False).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html class="dark" lang="en">
<head>
<title>InsightEngine | Knowledge Dashboard</title>
{_COMMON_HEAD}
</head>
<body class="font-body-md text-body-md overflow-hidden" style="background:#111221;color:#E8E8F0">
{_rail_html(active_tab)}
{_topbar_library_html(active_tab)}
<main class="pt-14 pl-[56px] h-screen flex overflow-hidden">
  <aside class="w-[340px] border-r border-border bg-background flex flex-col h-full shrink-0">
    <div class="px-3 py-2.5 border-b border-border bg-surface-container-low flex justify-between items-center">
      <span class="font-label-caps text-label-caps text-text-muted uppercase">Library ({count})</span>
      <button class="text-text-muted hover:text-text-primary">
        <span class="material-symbols-outlined text-[18px]">filter_list</span>
      </button>
    </div>
    <div class="flex-1 overflow-y-auto scrollbar-hide py-1">
      {list_items}
    </div>
  </aside>
  <div id="detail-container" class="flex-1 flex overflow-hidden">
    {initial_detail}
  </div>
</main>
{_NAV_BRIDGE}
<script>
const _vd = {details_json};

function selectVideoLocal(vid) {{
  const html = _vd[vid];
  if (html == null) return;
  const c = document.getElementById('detail-container');
  if (c) c.innerHTML = html;
  document.querySelectorAll('[data-vid]').forEach(function(el) {{
    const sel = el.dataset.vid === vid;
    if (sel) {{
      el.classList.add('bg-accent-soft', 'custom-border-violet');
      el.classList.remove('hover:bg-surface-hover');
    }} else {{
      el.classList.remove('bg-accent-soft', 'custom-border-violet');
      el.classList.add('hover:bg-surface-hover');
    }}
  }});
  try {{ window.parent.history.pushState(null, '', '?page=library&vid=' + encodeURIComponent(vid)); }} catch(e) {{}}
}}

function switchTab(btn, tabId) {{
  document.querySelectorAll('#tab-content > div').forEach(el => el.classList.add('hidden'));
  document.getElementById(tabId).classList.remove('hidden');
  btn.closest('nav').querySelectorAll('button').forEach(b => {{
    b.className = b.className.replace('text-text-primary border-b-2 border-on-secondary-fixed-variant', 'text-text-muted');
  }});
  btn.className = btn.className.replace('text-text-muted', 'text-text-primary border-b-2 border-on-secondary-fixed-variant');
}}
</script>
</body></html>"""

    components.html(html, height=900, scrolling=False)


# ---------------------------------------------------------------------------
# Playlists page
# ---------------------------------------------------------------------------

def _playlist_card(pl: dict, video_count: int, is_first: bool) -> str:
    name = _e(pl.get("name") or pl["playlist_id"])
    focus = pl.get("extraction_focus") or ""
    focus_text = _e(focus) if focus.strip() else ""

    if is_first:
        card_cls = "bg-surface border-2 border-[#6C5CE7] rounded-xl overflow-hidden flex flex-col group transition-all"
        active_badge = '<span class="bg-secondary/20 text-secondary text-[9px] font-bold px-2 py-0.5 rounded uppercase tracking-wider backdrop-blur-md">Active</span>'
        focus_label_cls = "font-label-caps text-label-caps text-secondary mb-1.5 block uppercase tracking-widest"
        focus_box_cls = "bg-[#0F0F1A] border border-border p-3 rounded-lg min-h-[60px]"
        focus_text_cls = "text-body-md text-text-primary"
    else:
        card_cls = "bg-surface border border-border rounded-xl overflow-hidden flex flex-col group hover:border-border-hover transition-all"
        active_badge = ""
        focus_label_cls = "font-label-caps text-label-caps text-text-muted mb-1.5 block uppercase tracking-widest"
        focus_box_cls = "bg-[#0F0F1A] border border-border p-3 rounded-lg hover:border-secondary/30 transition-colors cursor-pointer min-h-[60px]"
        focus_text_cls = "text-body-md text-text-muted italic"

    focus_content = f'<p class="{focus_text_cls}">{focus_text}</p>' if focus_text else f'<p class="{focus_text_cls} opacity-50">No instructions set.</p>'

    gradients = [
        "linear-gradient(135deg,#4029ba 0%,#1A1A2E 100%)",
        "linear-gradient(135deg,#2ECC71 0%,#22223A 100%)",
        "linear-gradient(135deg,#6C5CE7 0%,#1A1A2E 100%)",
        "linear-gradient(135deg,#F5A623 0%,#22223A 100%)",
    ]
    gi = int(hashlib.md5(pl["playlist_id"].encode()).hexdigest(), 16) % len(gradients)

    return f"""
<div class="{card_cls}">
  <div class="relative h-40 overflow-hidden">
    <div class="w-full h-full group-hover:scale-105 transition-transform duration-500"
         style="background:{gradients[gi]}"></div>
    <div class="absolute inset-0 bg-gradient-to-t from-surface via-transparent to-transparent"></div>
    <div class="absolute bottom-3 left-3 flex items-center space-x-2">
      {active_badge}
      <span class="bg-black/40 text-white/80 text-[9px] font-mono px-1.5 py-0.5 rounded backdrop-blur-md">
        {video_count} Videos
      </span>
    </div>
  </div>
  <div class="p-4 flex-1 flex flex-col">
    <div class="flex justify-between items-start mb-3">
      <h3 class="font-card-title text-card-title text-text-primary">{name}</h3>
      <button class="text-text-muted hover:text-secondary transition-colors">
        <span class="material-symbols-outlined text-[18px]">expand_circle_down</span>
      </button>
    </div>
    <div class="mt-auto">
      <label class="{focus_label_cls}">Extraction Focus</label>
      <div class="{focus_box_cls}">{focus_content}</div>
    </div>
  </div>
</div>"""


def render_playlists_page(playlists: list[dict], all_videos: list[dict]) -> None:
    def count(pid):
        return sum(1 for v in all_videos if v.get("playlist_id") == pid)

    cards_html = ""
    for i, pl in enumerate(playlists):
        cards_html += _playlist_card(pl, count(pl["playlist_id"]), i == 0)

    cards_html += """
<div class="border-2 border-dashed border-border rounded-xl flex flex-col items-center justify-center
            p-6 group hover:border-secondary hover:bg-accent-soft transition-all cursor-pointer"
     onclick="goPage('settings')">
  <div class="w-14 h-14 rounded-full bg-surface-container flex items-center justify-center
              mb-3 group-hover:scale-110 transition-transform">
    <span class="material-symbols-outlined text-text-muted text-[28px] group-hover:text-secondary">
      create_new_folder
    </span>
  </div>
  <span class="font-card-title text-card-title text-text-muted group-hover:text-text-primary">
    Create New Playlist
  </span>
  <span class="text-[11px] text-text-muted mt-1 text-center">
    Group related videos and set shared extraction rules.
  </span>
</div>"""

    topbar = f"""
<header class="fixed top-0 right-0 left-[56px] h-14 border-b border-border
               bg-surface-container-low flex justify-between items-center px-5 z-40">
  <div class="flex items-center space-x-6">
    <h1 class="font-headline-lg text-headline-lg font-semibold text-text-primary">Knowledge Dashboard</h1>
    <nav class="hidden md:flex items-center space-x-5 h-full mt-px">
      <a class="font-tab-label text-tab-label text-text-muted hover:text-text-primary transition-colors cursor-pointer"
         onclick="goPage('queue')">Queue</a>
      <a class="font-tab-label text-tab-label text-text-muted hover:text-text-primary transition-colors cursor-pointer"
         onclick="goPage('library')">Library</a>
      <a class="font-tab-label text-tab-label text-text-primary border-b-2 border-secondary pb-[16px]">
         Playlists</a>
    </nav>
  </div>
  <div class="flex items-center space-x-3">
    <button class="bg-[#6C5CE7] hover:bg-[#5b4bc4] text-white px-3 py-1.5 rounded-lg
                   font-tab-label text-tab-label flex items-center space-x-1.5 transition-all active:scale-95 text-[12px]">
      <span class="material-symbols-outlined text-[16px]">add</span>
      <span>Add Playlist</span>
    </button>
    <button class="text-text-muted hover:text-secondary transition-colors">
      <span class="material-symbols-outlined text-[20px]">notifications</span>
    </button>
    <button class="text-text-muted hover:text-secondary transition-colors">
      <span class="material-symbols-outlined text-[20px]">help_outline</span>
    </button>
  </div>
</header>"""

    html = f"""<!DOCTYPE html>
<html class="dark" lang="en">
<head><title>InsightEngine | Playlists</title>{_COMMON_HEAD}</head>
<body class="bg-background text-text-primary font-body-md" style="background:#111221;color:#E8E8F0">
{_rail_html("playlists")}
{topbar}
<main class="ml-[56px] pt-14 min-h-screen bg-background">
  <div class="p-6 max-w-[1600px] mx-auto">
    <div class="mb-6 flex justify-between items-end">
      <div>
        <h2 class="font-headline-lg text-headline-lg text-text-primary mb-0.5">Curation Engine</h2>
        <p class="text-text-muted text-[13px]">Manage your video collections and customize extraction logic per-playlist.</p>
      </div>
      <div class="flex items-center space-x-1 bg-surface p-0.5 rounded-lg border border-border">
        <button class="bg-surface-hover text-text-primary px-2.5 py-1 rounded text-[11px] font-semibold">Grid</button>
        <button class="text-text-muted hover:text-text-primary px-2.5 py-1 rounded text-[11px] font-semibold">List</button>
      </div>
    </div>
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">{cards_html}</div>
  </div>
</main>
<div class="fixed inset-0 pointer-events-none -z-10 opacity-30">
  <div class="absolute top-0 right-0 w-[800px] h-[800px] bg-[#6C5CE7] blur-[160px] opacity-10 rounded-full translate-x-1/2 -translate-y-1/2 animate-pulse"></div>
</div>
{_NAV_BRIDGE}
</body></html>"""

    components.html(html, height=900, scrolling=True)


# ---------------------------------------------------------------------------
# Settings page
# ---------------------------------------------------------------------------

def render_settings_page() -> None:
    profile = db.get_profile()
    lt = get_lifetime().get("summary", {})
    last_run = get_last_run()

    display_name = _e(profile.get("display_name") or "InsightEngine User")
    email = _e(profile.get("email") or "")
    bio = _e(profile.get("about_me") or profile.get("interests") or "")
    personalize = profile.get("personalize_extractions", False)
    toggle_checked = "checked" if personalize else ""

    gemini = lt.get("gemini_calls", 0)
    groq = lt.get("groq_calls", 0)
    anthropic_calls = lt.get("anthropic_calls", 0) + lt.get("anthropic_batch_calls", 0)
    total_tokens = gemini * 8000 + anthropic_calls * 12000 + groq * 4000
    used_k = total_tokens // 1000
    used_label = f"{used_k}k" if used_k >= 1 else str(total_tokens)
    cap = 2_500_000
    pct = min(int(total_tokens / cap * 100), 100)
    cost = lt.get("cost_usd_est", 0) or last_run.get("summary", {}).get("cost_usd_est", 0) or 0
    cost_str = _e(f"${cost:.2f}")

    api_rows = [
        ("token",      "Groq API",      os.environ.get("GROQ_API_KEY", "").strip()),
        ("psychology", "Anthropic API", os.environ.get("ANTHROPIC_API_KEY", "").strip()),
        ("hub",        "Gemini API",    os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GOOGLE_API_KEY", "").strip()),
        ("search",     "Tavily API",    os.environ.get("TAVILY_API_KEY", "").strip()),
        ("smart_toy",  "YouTube API",   os.environ.get("YOUTUBE_API_KEY", "").strip()),
    ]

    api_html = ""
    for icon, name, key in api_rows:
        if key:
            badge = '<span class="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider" style="background:rgba(46,204,113,0.15);color:#2ECC71">Connected</span>'
            key_field = f"""
<div class="relative mt-2">
  <input class="w-full px-3 py-1.5 rounded font-metadata-mono text-text-muted text-[11px]
                focus:border-secondary focus:ring-0 focus:outline-none"
         style="background:#0f0f1a;border:1px solid #2A2A42" type="password" value="{'•'*28}"/>
  <button class="absolute right-2 top-1.5 text-text-muted hover:text-text-primary">
    <span class="material-symbols-outlined text-[14px]">visibility</span>
  </button>
</div>"""
        else:
            badge = '<span class="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider" style="background:rgba(92,92,112,0.2);color:#5C5C70">Not Set</span>'
            key_field = f"""
<input class="w-full mt-2 px-3 py-1.5 rounded font-metadata-mono text-text-muted text-[11px]
              focus:border-secondary focus:ring-0 focus:outline-none"
       style="background:#0f0f1a;border:1px solid #2A2A42" placeholder="Enter key..." type="password"/>"""

        api_html += f"""
<div class="p-3 bg-surface border border-border rounded-lg">
  <div class="flex items-center justify-between">
    <div class="flex items-center space-x-2">
      <span class="material-symbols-outlined text-secondary text-[18px]">{icon}</span>
      <span class="font-card-title text-card-title text-text-primary">{_e(name)}</span>
    </div>
    {badge}
  </div>
  {key_field}
</div>"""

    all_videos = db.list_videos()
    done_videos = [v for v in all_videos if v.get("status") == db.STATUS_DONE][:8]
    log_rows = ""
    for v in done_videos:
        vid_usage = parse_usage(v.get("usage_data", ""))
        vid_summary = vid_usage.get("summary", {})
        vid_tokens = (
            vid_summary.get("gemini_calls", 0) * 8000
            + vid_summary.get("anthropic_calls", 0) * 12000
            + vid_summary.get("groq_calls", 0) * 4000
        )
        vid_cost = vid_summary.get("cost_usd_est", 0) or 0
        short_id = _e(v["video_id"][:12].upper())
        log_rows += f"""
<div class="grid grid-cols-12 gap-2 px-3 py-2 border-b border-border/50 hover:bg-surface-hover transition-colors items-center">
  <div class="col-span-4 font-metadata-mono text-text-muted">{_e(v.get("created_at","")[:19] if v.get("created_at") else "—")}</div>
  <div class="col-span-4 font-metadata-mono text-text-primary text-[11px] flex items-center space-x-1.5">
    <span class="material-symbols-outlined text-[13px] text-status-done" style="font-variation-settings:'FILL' 1">check_circle</span>
    <span>{short_id}</span>
  </div>
  <div class="col-span-2 font-metadata-mono text-text-muted">{vid_tokens // 1000}k</div>
  <div class="col-span-2 text-right font-metadata-mono text-text-primary">${vid_cost:.2f}</div>
</div>"""

    if not log_rows:
        log_rows = '<div class="p-3 text-text-muted text-[12px]">No activity yet.</div>'

    html = f"""<!DOCTYPE html>
<html class="dark" lang="en">
<head><title>Settings | InsightEngine</title>{_COMMON_HEAD}</head>
<body class="bg-background text-text-primary font-body-md overflow-hidden h-screen flex"
      style="background:#111221;color:#E8E8F0">
{_rail_html("settings")}
<main class="ml-[56px] flex-1 flex flex-col h-screen">
  {_topbar_settings_html()}
  <div class="mt-14 p-5 grid grid-cols-12 gap-[1px] flex-1 overflow-hidden" style="background:#2A2A42">
    <!-- Left: Profile + API -->
    <div class="col-span-12 lg:col-span-5 bg-background flex flex-col overflow-y-auto pr-5 space-y-6 scrollbar-hide pt-1">
      <section class="space-y-4">
        <h2 class="font-headline-lg text-headline-lg text-text-primary border-b border-border pb-2 mb-3">Profile</h2>
        <div class="flex items-center space-x-4 p-3 rounded-lg bg-surface border border-border">
          <div class="w-16 h-16 rounded-lg overflow-hidden border border-border shrink-0 flex items-center justify-center"
               style="background:linear-gradient(135deg,#4029ba,#1A1A2E)">
            <span class="material-symbols-outlined text-[28px] text-secondary">person</span>
          </div>
          <div class="space-y-0.5">
            <p class="font-card-title text-card-title text-text-primary">{display_name}</p>
            <p class="text-text-muted text-[12px]">Researcher &bull; Free Tier</p>
            <button class="mt-1.5 px-2.5 py-1 bg-surface-hover border border-border rounded
                           font-tab-label text-[11px] text-text-primary hover:border-secondary transition-all">Change Avatar</button>
          </div>
        </div>
        <div class="space-y-3">
          <div>
            <label class="font-label-caps text-label-caps text-text-muted block mb-1.5 uppercase">Full Name</label>
            <input id="inp-name" class="w-full bg-surface border border-border px-3 py-2 rounded text-text-primary text-[13px] focus:border-secondary focus:ring-0 focus:outline-none transition-colors" type="text" value="{display_name}"/>
          </div>
          <div>
            <label class="font-label-caps text-label-caps text-text-muted block mb-1.5 uppercase">Email Address</label>
            <input id="inp-email" class="w-full bg-surface border border-border px-3 py-2 rounded text-text-primary text-[13px] focus:border-secondary focus:ring-0 focus:outline-none transition-colors" type="email" value="{email}"/>
          </div>
          <div>
            <label class="font-label-caps text-label-caps text-text-muted block mb-1.5 uppercase">User Bio &amp; Global Extraction Interests</label>
            <textarea id="inp-bio" class="w-full bg-surface border border-border px-3 py-2 rounded text-text-primary text-[13px] focus:border-secondary focus:ring-0 focus:outline-none transition-colors min-h-[80px] font-body-md resize-none" placeholder="e.g., Focus on market trends...">{bio}</textarea>
          </div>
          <div class="flex items-center justify-between p-2.5 bg-surface-container-low border border-border rounded-lg">
            <div>
              <span class="text-card-title font-card-title text-text-primary text-[13px]">Personalize extractions using Profile Bio</span>
              <p class="text-[10px] text-text-muted mt-0.5">AI insights will prioritize topics matching these interests.</p>
            </div>
            <label class="relative inline-flex items-center cursor-pointer ml-3">
              <input {toggle_checked} class="sr-only peer" type="checkbox" id="inp-personalize"/>
              <div class="w-10 h-5 rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:start-[2px] after:bg-white after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-secondary" style="background:#0f0f1a"></div>
            </label>
          </div>
        </div>
      </section>
      <section class="space-y-4">
        <h2 class="font-headline-lg text-headline-lg text-text-primary border-b border-border pb-2 mb-3">API Configuration</h2>
        <p class="text-text-muted text-[12px] mb-3">Connect your own provider keys to enable higher processing limits.</p>
        <div class="space-y-3">{api_html}</div>
        <div class="pt-3 flex space-x-2">
          <button onclick="doSave()" class="px-4 py-1.5 rounded font-tab-label text-[12px] font-bold hover:opacity-90 transition-opacity" style="background:#c6bfff;color:#2900a0">Save Changes</button>
          <button class="px-4 py-1.5 border border-border text-text-muted rounded font-tab-label text-[12px] hover:bg-surface-hover transition-colors">Discard</button>
        </div>
      </section>
    </div>
    <!-- Right: Usage + Activity -->
    <div class="col-span-12 lg:col-span-7 bg-background flex flex-col overflow-y-auto pl-5 space-y-6 scrollbar-hide pt-1">
      <section class="space-y-4">
        <h2 class="font-headline-lg text-headline-lg text-text-primary border-b border-border pb-2 mb-3">Usage &amp; Tokens</h2>
        <div class="glass-panel p-5 rounded-xl relative overflow-hidden">
          <div class="absolute top-0 right-0 p-3">
            <span class="font-metadata-mono text-text-muted">Lifetime usage</span>
          </div>
          <div class="mb-6">
            <p class="font-label-caps text-label-caps text-text-muted uppercase mb-1">Current Month Usage</p>
            <div class="flex items-end space-x-2">
              <span class="text-3xl font-bold text-text-primary tracking-tight">{_e(used_label)}</span>
              <span class="text-lg text-text-muted mb-0.5">/ 2.5M Tokens</span>
            </div>
          </div>
          <div class="space-y-1.5">
            <div class="w-full h-1.5 rounded-full overflow-hidden" style="background:#0f0f1a">
              <div class="h-full rounded-full" style="background:#c6bfff;width:{pct}%"></div>
            </div>
            <div class="flex justify-between font-metadata-mono text-text-muted">
              <span>{pct}% Consumed</span>
              <span>{max(0,2500 - used_k)}k Remaining</span>
            </div>
          </div>
          <div class="mt-4 flex items-center justify-between border-t border-border pt-3">
            <div class="flex items-center space-x-1.5">
              <span class="material-symbols-outlined text-secondary text-[16px]">payments</span>
              <span class="font-tab-label text-tab-label text-text-muted">Estimated Month-to-Date Cost:</span>
            </div>
            <span class="px-2.5 py-0.5 font-bold font-metadata-mono rounded" style="background:rgba(108,92,231,0.1);color:#c6bfff;border:1px solid rgba(198,191,255,0.2)">{cost_str}</span>
          </div>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div class="p-3 bg-surface border border-border rounded-lg">
            <p class="font-label-caps text-label-caps text-text-muted uppercase mb-2">Gemini Calls</p>
            <div class="flex items-center justify-between">
              <span class="font-metadata-mono text-xl font-medium text-text-primary">{gemini}</span>
              <span class="text-[9px] text-status-done">Transcription</span>
            </div>
          </div>
          <div class="p-3 bg-surface border border-border rounded-lg">
            <p class="font-label-caps text-label-caps text-text-muted uppercase mb-2">Groq Calls</p>
            <div class="flex items-center justify-between">
              <span class="font-metadata-mono text-xl font-medium text-text-primary">{groq}</span>
              <span class="text-[9px] text-text-muted">Extraction</span>
            </div>
          </div>
        </div>
      </section>
      <section class="flex-1 min-h-[250px] flex flex-col space-y-3 pb-6">
        <div class="flex justify-between items-center border-b border-border pb-1.5 mb-1">
          <h2 class="font-headline-lg text-headline-lg text-text-primary">Recent Activity Log</h2>
          <button class="text-secondary text-[11px] hover:underline flex items-center space-x-1">
            <span class="material-symbols-outlined text-[14px]">download</span>
            <span>Export CSV</span>
          </button>
        </div>
        <div class="flex-1 border border-border rounded-lg overflow-hidden flex flex-col" style="background:#0f0f1a">
          <div class="grid grid-cols-12 gap-2 px-3 py-2 bg-surface border-b border-border font-label-caps text-label-caps text-text-muted uppercase">
            <div class="col-span-4">Timestamp</div>
            <div class="col-span-4">Batch ID</div>
            <div class="col-span-2">Tokens</div>
            <div class="col-span-2 text-right">Cost</div>
          </div>
          <div class="flex-1 overflow-y-auto scrollbar-hide">{log_rows}</div>
        </div>
      </section>
    </div>
  </div>
</main>
<div class="fixed bottom-6 right-6 z-50 pointer-events-none opacity-40">
  <div class="w-64 h-64 rounded-full blur-[120px] absolute -bottom-32 -right-32 animate-pulse" style="background:#c6bfff"></div>
</div>
{_NAV_BRIDGE}
<script>
function doSave() {{
  const name = document.getElementById('inp-name').value;
  const email = document.getElementById('inp-email').value;
  const bio = document.getElementById('inp-bio').value;
  const personalize = document.getElementById('inp-personalize').checked;
  _nav({{page:'settings', action:'save', display_name:name, email:email, bio:bio, personalize: personalize ? '1' : '0'}});
}}
</script>
</body></html>"""

    components.html(html, height=900, scrolling=False)
