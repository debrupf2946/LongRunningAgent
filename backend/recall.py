"""Recall.ai async client wrapping the v1 API.

Docs:
- POST   /api/v1/bot                 create bot
- GET    /api/v1/bot/{bot_id}        retrieve bot
- DELETE /api/v1/bot/{bot_id}        leave call early

Presigned download URLs from recordings[0].media_shortcuts.{video_mixed,
audio_mixed}.data.download_url expire after ~5 hours — always fetch fresh.
"""

from __future__ import annotations

import os
from typing import Any, Optional

import httpx


def _api_key() -> str:
    return os.environ.get("RECALL_API_KEY", "")


def _region() -> str:
    return os.environ.get("RECALL_REGION", "us-west-2")


def _base_url() -> str:
    return f"https://{_region()}.recall.ai/api/v1"


def _headers() -> dict[str, str]:
    return {
        "accept": "application/json",
        "content-type": "application/json",
        "authorization": _api_key(),
    }


async def create_bot(meeting_url: str, webhook_base_url: Optional[str] = None) -> dict[str, Any]:
    """Create a recording bot that captures mixed mp4 + mp3 + a transcript."""
    payload: dict[str, Any] = {
        "meeting_url": meeting_url,
        "bot_name": "SOW Copilot Bot",
        "recording_config": {
            "video_mixed_mp4": {},
            "audio_mixed_mp3": {},
            "transcript": {
                "provider": {"meeting_captions": {}},
            },
        },
    }
    async with httpx.AsyncClient(base_url=_base_url(), headers=_headers(), timeout=30.0) as client:
        resp = await client.post("/bot/", json=payload)
        resp.raise_for_status()
        return resp.json()


async def retrieve_bot(bot_id: str) -> dict[str, Any]:
    async with httpx.AsyncClient(base_url=_base_url(), headers=_headers(), timeout=30.0) as client:
        resp = await client.get(f"/bot/{bot_id}/")
        resp.raise_for_status()
        return resp.json()


def extract_media_urls(bot_payload: dict[str, Any]) -> tuple[Optional[str], Optional[str]]:
    """Return (video_url, audio_url) — both are presigned, fetch-once URLs."""
    recordings = bot_payload.get("recordings") or []
    if not recordings:
        return None, None
    rec0 = recordings[0]
    shortcuts = rec0.get("media_shortcuts") or {}
    video = (shortcuts.get("video_mixed") or {}).get("data", {}).get("download_url")
    audio = (shortcuts.get("audio_mixed") or {}).get("data", {}).get("download_url")
    return video, audio


async def download_to_file(url: str, dest_path) -> None:
    """Stream a presigned media URL to disk."""
    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream("GET", url) as resp:
            resp.raise_for_status()
            with open(dest_path, "wb") as f:
                async for chunk in resp.aiter_bytes(chunk_size=1 << 20):
                    f.write(chunk)
