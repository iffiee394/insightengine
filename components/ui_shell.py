"""InsightEngine shell — routes to Stitch iframe pages (Option D)."""

from __future__ import annotations

import streamlit as st

import config
import db
from background_jobs import is_worker_running
from components.stitch_pages import (
    render_library_page,
    render_playlists_page,
    render_settings_page,
)


def _read_query_params() -> None:
    """Sync Streamlit session state from URL query params written by the iframe."""
    params = st.query_params
    valid_pages = {"library", "queue", "playlists", "settings", "search"}

    page = params.get("page", "")
    if page in valid_pages:
        st.session_state.active_page = page

    vid = params.get("vid", "")
    if vid:
        st.session_state.selected_id = vid

    # Settings save action
    if params.get("action") == "save" and page == "settings":
        profile = db.get_profile()
        if params.get("display_name"):
            profile["display_name"] = params["display_name"]
        if params.get("email"):
            profile["email"] = params["email"]
        if "bio" in params:
            profile["about_me"] = params["bio"]
        if "personalize" in params:
            profile["personalize_extractions"] = params["personalize"] == "1"
        db.set_profile(profile)
        # Clear the action param so it doesn't re-fire on next rerun
        st.query_params.clear()
        st.toast("Settings saved")


def render_app(ctx: dict) -> None:
    # ── Apply query param navigation from iframe clicks ──
    _read_query_params()

    # ── Session state defaults ──
    defaults = {
        "active_page": "library",
        "selected_id": None,
        "selected_playlist_id": None,
        "was_worker_running": False,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

    all_videos = db.list_videos()
    if st.session_state.selected_id is None and all_videos:
        st.session_state.selected_id = all_videos[0]["video_id"]

    page = st.session_state.active_page

    # ── Background queue tick (hidden fragment, runs every 3s) ──
    @st.fragment(run_every=3)
    def _queue_tick() -> None:
        running = is_worker_running()
        if running:
            st.session_state.was_worker_running = True
        elif st.session_state.was_worker_running:
            st.session_state.was_worker_running = False
            st.rerun()

    _queue_tick()

    # ── Route to the correct Stitch page ──
    if page == "settings":
        render_settings_page()

    elif page == "playlists":
        playlists = db.list_playlists()
        render_playlists_page(playlists, all_videos)

    elif page == "queue":
        render_library_page(
            all_videos,
            selected_id=st.session_state.get("selected_id"),
            active_tab="queue",
        )

    else:  # library (default)
        render_library_page(
            all_videos,
            selected_id=st.session_state.get("selected_id"),
            active_tab="library",
        )
