"""Real meeting-processing pipeline.

Stages:
1. retrieve_bot from Recall.ai
2. download mixed mp4 + mp3 (presigned URLs)
3. transcribe mp3 with Groq whisper-large-v3 → segments
4. ffmpeg keyframes every 10s + OpenCV cv2.absdiff dedup
5. describe kept frames with Claude vision (Emergent LLM key)
6. notes + structured events via Claude (Emergent LLM key)
7. write notes.md, slides.json, meeting timeline.json
8. append meeting_added + topic_update events to master timeline

All file IO is on the existing client folder layout under DATA_DIR.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import httpx
from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent

from recall import retrieve_bot, extract_media_urls, download_to_file

logger = logging.getLogger("pipeline")

DATA_DIR = Path(os.environ.get("DATA_DIR", "/app/data/clients"))


def _set_stage(meeting_dir: Path, stage: str, **extras) -> None:
    meta_path = meeting_dir / "meeting.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    meta["stage"] = stage
    meta.update(extras)
    meta_path.write_text(json.dumps(meta, indent=2, default=str))


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------- #
# Groq transcription                                                     #
# ---------------------------------------------------------------------- #
GROQ_TRANSCRIPTIONS_URL = "https://api.groq.com/openai/v1/audio/transcriptions"


async def groq_transcribe(audio_path: Path) -> dict[str, Any]:
    """Call Groq whisper-large-v3 with verbose_json."""
    api_key = os.environ.get("GROQ_API_KEY", "")
    headers = {"Authorization": f"Bearer {api_key}"}
    file_bytes = audio_path.read_bytes()
    files = {"file": (audio_path.name, file_bytes, "audio/mpeg")}
    data = {
        "model": "whisper-large-v3",
        "response_format": "verbose_json",
        "language": "en",
    }
    async with httpx.AsyncClient(timeout=180.0) as client:
        resp = await client.post(GROQ_TRANSCRIPTIONS_URL, headers=headers, data=data, files=files)
        resp.raise_for_status()
        return resp.json()


# ---------------------------------------------------------------------- #
# ffmpeg keyframes + OpenCV dedup                                        #
# ---------------------------------------------------------------------- #
def extract_keyframes(video_path: Path, out_dir: Path, every_seconds: int = 10) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = out_dir / "frame_%04d.jpg"
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-vf",
        f"fps=1/{every_seconds}",
        "-q:v",
        "3",
        str(pattern),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return sorted(out_dir.glob("frame_*.jpg"))


def dedup_frames(frames: list[Path], threshold: float = 18.0) -> list[Path]:
    """Drop near-duplicate consecutive frames (slide-change detection)."""
    if not frames:
        return []
    kept: list[Path] = [frames[0]]
    prev = cv2.imread(str(frames[0]), cv2.IMREAD_GRAYSCALE)
    if prev is None:
        return frames
    prev = cv2.resize(prev, (320, 180))
    for f in frames[1:]:
        cur = cv2.imread(str(f), cv2.IMREAD_GRAYSCALE)
        if cur is None:
            continue
        cur = cv2.resize(cur, (320, 180))
        diff = cv2.absdiff(prev, cur)
        score = float(diff.mean())
        if score > threshold:
            kept.append(f)
            prev = cur
    return kept


# ---------------------------------------------------------------------- #
# Claude (Emergent key) — vision for slides + notes generation           #
# ---------------------------------------------------------------------- #
def _emergent_key() -> str:
    return os.environ.get("EMERGENT_LLM_KEY", "")


async def describe_slide(frame_path: Path, session_id: str) -> dict[str, str]:
    """One slide → {title, description} using Claude vision."""
    try:
        img_b64 = base64.b64encode(frame_path.read_bytes()).decode()
        chat = LlmChat(
            api_key=_emergent_key(),
            session_id=session_id,
            system_message=(
                "You describe a single slide from a meeting recording in JSON. "
                'Reply with ONLY valid JSON of shape {"title":"...","description":"..."} '
                "where title is ≤5 words and description is ≤25 words."
            ),
        ).with_model("anthropic", "claude-sonnet-4-5-20250929")
        image = ImageContent(image_base64=img_b64)
        msg = UserMessage(text="Describe this slide.", file_contents=[image])
        out = await chat.send_message(msg)
        # Try to parse JSON
        out_clean = out.strip()
        if out_clean.startswith("```"):
            out_clean = "\n".join(
                line for line in out_clean.splitlines() if not line.startswith("```")
            )
        try:
            return json.loads(out_clean)
        except Exception:
            return {"title": "Slide", "description": out_clean[:200]}
    except Exception as e:
        logger.exception("describe_slide failed for %s: %s", frame_path.name, e)
        return {"title": "Slide", "description": ""}


async def generate_notes_and_events(
    transcript_text: str, slide_descriptions: list[dict], session_id: str
) -> dict:
    """Returns {notes_markdown, events: [...], topic_updates: [...]}."""
    slides_summary = "\n".join(
        f"- [{s.get('t', 0)}s] {s.get('title','')}: {s.get('description','')}"
        for s in slide_descriptions
    )
    prompt = f"""You are an expert meeting analyst. Given the transcript and slide descriptions
of a single working session, produce:

1. A markdown "notes.md" with these sections:
   ## Summary  (2-4 sentences)
   ## Decisions  (bullet list)
   ## Action Items  (bullets with **Owner** — task)
   ## Open Questions  (bullets, or "None outstanding.")

2. A JSON "events" array — chronological inner-timeline of the meeting:
   [{{"t_start": int_sec, "t_end": int_sec, "topic": str, "kind": "decision|discussion|action|slide_change", "text": str}}]
   Include 5-10 events. Use timestamps from the transcript where possible.

3. A JSON "topic_updates" array — any topic that materially changed in this meeting:
   [{{"topic": "Pricing", "value": "new value", "note": "context"}}]
   Common topics: Pricing, Scope, Timeline, QA. Empty array if nothing meaningful changed.

Output ONLY a JSON object: {{"notes_markdown": "...", "events": [...], "topic_updates": [...]}}

TRANSCRIPT:
{transcript_text[:12000]}

SLIDE DESCRIPTIONS:
{slides_summary}
"""
    chat = LlmChat(
        api_key=_emergent_key(),
        session_id=session_id,
        system_message="You output ONLY valid JSON. No prose, no code fences.",
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")
    out = await chat.send_message(UserMessage(text=prompt))
    out_clean = out.strip()
    if out_clean.startswith("```"):
        out_clean = "\n".join(l for l in out_clean.splitlines() if not l.startswith("```"))
    try:
        return json.loads(out_clean)
    except Exception:
        logger.warning("notes JSON parse failed; returning fallback. raw=%s", out_clean[:300])
        return {
            "notes_markdown": "## Summary\n\nMeeting processed (LLM JSON parse failed).\n",
            "events": [],
            "topic_updates": [],
        }


# ---------------------------------------------------------------------- #
# Master orchestrator                                                    #
# ---------------------------------------------------------------------- #
async def process_meeting(client_name: str, meeting_id: str) -> None:
    """Run the full pipeline for a single meeting folder."""
    cdir = DATA_DIR / client_name
    mdir = cdir / "meetings" / meeting_id
    meta_path = mdir / "meeting.json"
    meta = json.loads(meta_path.read_text())
    bot_id = meta.get("bot_id")

    try:
        # 1. Retrieve bot from Recall + download media
        _set_stage(mdir, "downloading")
        video_path = mdir / "video.mp4"
        audio_path = mdir / "audio.mp3"

        if not bot_id or bot_id.startswith("bot_seed_"):
            raise RuntimeError("No real bot_id; running in seed/simulation mode.")

        bot_payload = await retrieve_bot(bot_id)
        video_url, audio_url = extract_media_urls(bot_payload)
        if not (video_url and audio_url):
            raise RuntimeError("Recall recordings not yet available; webhook may have fired early.")

        await download_to_file(video_url, video_path)
        await download_to_file(audio_url, audio_path)
        meta["participants"] = [
            p.get("name") for p in (bot_payload.get("recordings") or [{}])[0].get("participants", [])
        ] or meta.get("participants", [])

        # 2. Transcribe with Groq
        _set_stage(mdir, "transcribing")
        tr = await groq_transcribe(audio_path)
        # Normalize segments to {start,end,speaker,text}
        segments = []
        for s in tr.get("segments", []):
            segments.append(
                {
                    "start": s.get("start", 0),
                    "end": s.get("end", 0),
                    "speaker": s.get("speaker", "Speaker"),
                    "text": (s.get("text") or "").strip(),
                }
            )
        (mdir / "transcript.json").write_text(
            json.dumps({"segments": segments, "language": tr.get("language", "en")}, indent=2)
        )
        transcript_text = "\n".join(f"[{int(s['start'])}s] {s['speaker']}: {s['text']}" for s in segments)

        # 3. ffmpeg keyframes + dedup
        _set_stage(mdir, "extracting_slides")
        frames_dir = mdir / "keyframes"
        all_frames = extract_keyframes(video_path, frames_dir, every_seconds=10)
        kept = dedup_frames(all_frames, threshold=18.0)
        # Cap at 8 frames to keep vision calls bounded
        kept = kept[:8]
        # Remove not-kept frames to clean dir
        keep_set = {p.name for p in kept}
        for f in all_frames:
            if f.name not in keep_set:
                try:
                    f.unlink()
                except Exception:
                    pass

        # 4. Slide descriptions
        slides_out = []
        for i, f in enumerate(kept):
            t = (i + 1) * 10
            desc = await describe_slide(f, session_id=f"{client_name}-{meeting_id}-slide-{i}")
            slides_out.append(
                {"frame": f.name, "t": t, "title": desc.get("title", "Slide"), "description": desc.get("description", "")}
            )
        (frames_dir / "slides.json").write_text(json.dumps({"slides": slides_out}, indent=2))

        # 5. Notes + events + topic_updates
        _set_stage(mdir, "writing_notes")
        result = await generate_notes_and_events(
            transcript_text, slides_out, session_id=f"{client_name}-{meeting_id}-notes"
        )
        notes_md = result.get("notes_markdown") or "## Summary\n\nProcessed.\n"
        (mdir / "notes.md").write_text(notes_md)
        inner_events = result.get("events") or []
        (mdir / "timeline.json").write_text(json.dumps({"events": inner_events}, indent=2))

        # 6. Append events to master timeline + merge topic threads
        from server import append_event, client_dir, read_json, write_json  # local import to avoid cycle

        # Master timeline: meeting_added
        append_event(
            client_name,
            {
                "type": "meeting_added",
                "title": meta.get("title", "Meeting processed"),
                "summary": _short_summary(notes_md),
                "ref": {"meeting_id": meeting_id},
            },
        )
        # Topic updates → append + merge into topics.json
        topics_path = cdir / "topics.json"
        topics = read_json(topics_path, default={"topics": {}}) or {"topics": {}}
        for tu in result.get("topic_updates") or []:
            topic = tu.get("topic")
            value = tu.get("value")
            note = tu.get("note", "")
            if not topic or not value:
                continue
            entry = {
                "ts": _now_iso(),
                "meeting_id": meeting_id,
                "meeting_title": meta.get("title", ""),
                "value": value,
                "note": note,
            }
            topics["topics"].setdefault(topic, []).append(entry)
            append_event(
                client_name,
                {
                    "type": "topic_update",
                    "title": f"{topic} changed: {value}",
                    "summary": note or f"Updated in {meta.get('title','meeting')}.",
                    "ref": {"meeting_id": meeting_id, "topic": topic},
                },
            )
        write_json(topics_path, topics)

        meta["stage"] = "complete"
        meta["status"] = "done"
        meta["processed_at"] = _now_iso()
        meta_path.write_text(json.dumps(meta, indent=2, default=str))
        logger.info("Meeting %s/%s processed.", client_name, meeting_id)
    except Exception as e:
        logger.exception("Pipeline failed for %s/%s: %s", client_name, meeting_id, e)
        meta["stage"] = "error"
        meta["status"] = "error"
        meta["error"] = str(e)[:500]
        meta_path.write_text(json.dumps(meta, indent=2, default=str))


def _short_summary(md: str) -> str:
    """Extract the first paragraph after ## Summary."""
    lines = md.splitlines()
    out: list[str] = []
    in_summary = False
    for line in lines:
        if line.lower().startswith("## summary"):
            in_summary = True
            continue
        if in_summary:
            if line.startswith("##"):
                break
            if line.strip():
                out.append(line.strip())
                if len(" ".join(out)) > 120:
                    break
    return (" ".join(out) or md[:200]).strip()
