"""Fetch videos from a YouTube playlist via Data API v3."""

from __future__ import annotations

from dataclasses import dataclass

import requests

import config

YOUTUBE_API = "https://www.googleapis.com/youtube/v3/playlistItems"


@dataclass
class PlaylistVideo:
    video_id: str
    title: str
    url: str


def fetch_playlist_videos(playlist_id: str | None = None) -> list[PlaylistVideo]:
    api_key = config.YOUTUBE_API_KEY
    if not api_key:
        raise RuntimeError("YOUTUBE_API_KEY is not set.")

    playlist_id = playlist_id or config.PLAYLIST_ID
    if not playlist_id:
        raise RuntimeError("PLAYLIST_ID is not set.")

    videos: list[PlaylistVideo] = []
    page_token: str | None = None

    while True:
        params = {
            "part": "snippet,contentDetails",
            "playlistId": playlist_id,
            "maxResults": 50,
            "key": api_key,
        }
        if page_token:
            params["pageToken"] = page_token

        response = requests.get(YOUTUBE_API, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()

        for item in data.get("items", []):
            snippet = item.get("snippet", {})
            content = item.get("contentDetails", {})
            video_id = content.get("videoId") or snippet.get("resourceId", {}).get("videoId")
            if not video_id:
                continue
            if snippet.get("title") == "Deleted video":
                continue

            videos.append(
                PlaylistVideo(
                    video_id=video_id,
                    title=snippet.get("title", "Untitled"),
                    url=f"https://www.youtube.com/watch?v={video_id}",
                )
            )

        page_token = data.get("nextPageToken")
        if not page_token:
            break

    return videos
