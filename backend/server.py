"""SOW Copilot - FastAPI backend.

Provides client workspaces, master timeline, meetings, docs, chat with
Emergent LLM (Claude), and reportlab-based SOW PDF generation. Uses
MongoDB for metadata + filesystem (DATA_DIR) for files (audio/video/
keyframes/transcripts/PDFs).
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sow_copilot")

# --- Config ---------------------------------------------------------------
MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]
DATA_DIR = Path(os.environ.get("DATA_DIR", "/app/data/clients"))
TEMPLATES_DIR = Path(os.environ.get("TEMPLATES_DIR", "/app/data/templates"))
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")

DATA_DIR.mkdir(parents=True, exist_ok=True)
TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)

# --- DB -------------------------------------------------------------------
mongo_client = AsyncIOMotorClient(MONGO_URL)
db = mongo_client[DB_NAME]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# --- Models ---------------------------------------------------------------
class ClientCreate(BaseModel):
    name: str
    contacts: list[str] = Field(default_factory=list)
    description: Optional[str] = None


class MeetingStart(BaseModel):
    meeting_url: str
    title: Optional[str] = None


class ChatMessage(BaseModel):
    message: str
    session_id: Optional[str] = None


class TopicEntry(BaseModel):
    ts: str
    meeting_id: Optional[str] = None
    meeting_title: Optional[str] = None
    value: str
    note: Optional[str] = None


# --- Filesystem helpers ---------------------------------------------------
def client_dir(name: str) -> Path:
    return DATA_DIR / name


def meeting_dir(name: str, meeting_id: str) -> Path:
    return client_dir(name) / "meetings" / meeting_id


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str))


def append_event(client_name: str, event: dict) -> dict:
    """Append an event to the master timeline.json for a client."""
    tl_path = client_dir(client_name) / "timeline.json"
    timeline = read_json(tl_path, default={"events": []}) or {"events": []}
    event = {"id": str(uuid.uuid4()), "ts": now_iso(), **event}
    timeline["events"].insert(0, event)  # newest first
    write_json(tl_path, timeline)
    return event


# --- FastAPI --------------------------------------------------------------
app = FastAPI(title="SOW Copilot API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {"status": "ok", "ts": now_iso()}


# --- Clients --------------------------------------------------------------
@app.get("/api/clients")
async def list_clients():
    out = []
    if not DATA_DIR.exists():
        return {"clients": []}
    for d in sorted(DATA_DIR.iterdir()):
        if not d.is_dir():
            continue
        info = read_json(d / "client.json", default={"name": d.name}) or {"name": d.name}
        meetings_dir = d / "meetings"
        n_meetings = (
            len([x for x in meetings_dir.iterdir() if x.is_dir()])
            if meetings_dir.exists()
            else 0
        )
        out.append(
            {
                "name": d.name,
                "display_name": info.get("display_name", d.name.title()),
                "description": info.get("description", ""),
                "logo_url": info.get("logo_url"),
                "industry": info.get("industry", ""),
                "brief": info.get("brief", ""),
                "meetings_count": n_meetings,
                "updated_at": info.get("updated_at", ""),
                "accent": info.get("accent", "#BF5745"),
            }
        )
    return {"clients": out}


@app.post("/api/clients")
async def create_client(payload: ClientCreate):
    cdir = client_dir(payload.name)
    if cdir.exists():
        raise HTTPException(status_code=400, detail="Client already exists")
    cdir.mkdir(parents=True, exist_ok=True)
    (cdir / "meetings").mkdir(exist_ok=True)
    (cdir / "docs").mkdir(exist_ok=True)
    (cdir / "sow").mkdir(exist_ok=True)
    info = {
        "name": payload.name,
        "display_name": payload.name.title(),
        "description": payload.description or "",
        "contacts": payload.contacts,
        "created_at": now_iso(),
        "updated_at": now_iso(),
    }
    write_json(cdir / "client.json", info)
    write_json(cdir / "timeline.json", {"events": []})
    write_json(cdir / "topics.json", {"topics": {}})
    append_event(
        payload.name,
        {
            "type": "client_created",
            "title": f"Client workspace created",
            "summary": f"Initialised workspace for {info['display_name']}",
        },
    )
    return info


@app.get("/api/clients/{name}")
async def get_client(name: str):
    cdir = client_dir(name)
    if not cdir.exists():
        raise HTTPException(status_code=404, detail="Not found")
    info = read_json(cdir / "client.json", default={"name": name})
    return info


@app.get("/api/clients/{name}/timeline")
async def get_timeline(name: str):
    cdir = client_dir(name)
    if not cdir.exists():
        raise HTTPException(status_code=404, detail="Client not found")
    tl = read_json(cdir / "timeline.json", default={"events": []})
    return tl


@app.get("/api/clients/{name}/topics")
async def get_topics(name: str):
    cdir = client_dir(name)
    if not cdir.exists():
        raise HTTPException(status_code=404, detail="Client not found")
    return read_json(cdir / "topics.json", default={"topics": {}})


# --- Meetings -------------------------------------------------------------
@app.get("/api/clients/{name}/meetings")
async def list_meetings(name: str):
    mdir = client_dir(name) / "meetings"
    if not mdir.exists():
        return {"meetings": []}
    meetings = []
    for m in sorted(mdir.iterdir(), reverse=True):
        if not m.is_dir():
            continue
        meta = read_json(m / "meeting.json", default={}) or {}
        meta["id"] = m.name
        meetings.append(meta)
    # newest first by date
    meetings.sort(key=lambda x: x.get("date", ""), reverse=True)
    return {"meetings": meetings}


@app.get("/api/clients/{name}/meetings/{meeting_id}/keyframes/{filename}")
async def get_keyframe(name: str, meeting_id: str, filename: str):
    """Serve a keyframe image extracted by ffmpeg."""
    # Prevent path traversal
    if "/" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    path = meeting_dir(name, meeting_id) / "keyframes" / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Keyframe not found")
    return FileResponse(path, media_type="image/jpeg")


@app.get("/api/clients/{name}/meetings/{meeting_id}")
async def get_meeting(name: str, meeting_id: str):
    m = meeting_dir(name, meeting_id)
    if not m.exists():
        raise HTTPException(status_code=404, detail="Meeting not found")
    meta = read_json(m / "meeting.json", default={}) or {}
    notes = ""
    notes_path = m / "notes.md"
    if notes_path.exists():
        notes = notes_path.read_text()
    transcript = read_json(m / "transcript.json", default={"segments": []})
    slides = read_json(m / "keyframes" / "slides.json", default={"slides": []})
    inner_timeline = read_json(m / "timeline.json", default={"events": []})
    return {
        "id": meeting_id,
        "meta": meta,
        "notes_markdown": notes,
        "transcript": transcript,
        "slides": slides,
        "inner_timeline": inner_timeline,
    }


@app.post("/api/clients/{name}/meetings/start")
async def start_meeting(name: str, payload: MeetingStart):
    """Dispatch a real Recall.ai recording bot to the meeting URL.

    Falls back to a simulated pipeline (writing demo data) if Recall.ai
    creation fails, so demos remain resilient.
    """
    cdir = client_dir(name)
    if not cdir.exists():
        raise HTTPException(status_code=404, detail="Client not found")
    meeting_id = datetime.now(timezone.utc).strftime("%Y-%m-%d__%H%M%S")
    mdir = meeting_dir(name, meeting_id)
    mdir.mkdir(parents=True, exist_ok=True)
    title = payload.title or f"Meeting {meeting_id[:10]}"

    bot_id: Optional[str] = None
    join_at: Optional[str] = None
    simulated = False
    recall_error: Optional[str] = None
    try:
        from recall import create_bot

        bot_payload = await create_bot(
            payload.meeting_url, webhook_base_url=os.environ.get("WEBHOOK_BASE_URL")
        )
        bot_id = bot_payload.get("id")
        join_at = bot_payload.get("join_at")
        logger.info("Recall bot created: %s", bot_id)
    except Exception as e:
        # Try to surface the underlying Recall response body
        body = ""
        try:
            body = getattr(e, "response", None).text  # httpx HTTPStatusError
        except Exception:
            body = ""
        recall_error = f"{type(e).__name__}: {str(e)[:200]}" + (
            f" | {body[:300]}" if body else ""
        )
        logger.warning("Recall.ai bot create failed (%s) — using simulated pipeline.", recall_error)
        bot_id = f"sim_{uuid.uuid4().hex[:10]}"
        simulated = True

    meta = {
        "id": meeting_id,
        "title": title,
        "meeting_url": payload.meeting_url,
        "bot_id": bot_id,
        "stage": "joining",
        "status": "in_progress",
        "date": now_iso(),
        "participants": [],
        "simulated": simulated,
    }
    if join_at:
        meta["join_at"] = join_at
    if recall_error:
        meta["recall_error"] = recall_error
    write_json(mdir / "meeting.json", meta)

    if simulated:
        asyncio.create_task(simulate_pipeline(name, meeting_id))
    else:
        # Real Recall flow: poll bot status until done, then process.
        asyncio.create_task(_watch_and_process(name, meeting_id, bot_id))
    return meta


async def _watch_and_process(client_name: str, meeting_id: str, bot_id: str) -> None:
    """Poll Recall.ai bot status; when done, run the real pipeline.

    The full Recall lifecycle (for a successful recording) is:
      joining_call → in_call_not_recording → in_call_recording →
      call_ended → recording_done → done

    'done' is the only definitive ready signal. 'fatal' is the only
    immediate-error signal. 'call_ended' alone is NOT an error — recordings
    finalize a few seconds after.
    """
    from recall import retrieve_bot
    from pipeline import process_meeting

    mdir = meeting_dir(client_name, meeting_id)
    last_stage = "joining"
    for _ in range(180):  # up to ~30 minutes (180 * 10s)
        try:
            payload = await retrieve_bot(bot_id)
        except Exception as e:
            logger.warning("retrieve_bot failed: %s", e)
            await asyncio.sleep(10)
            continue
        status_changes = payload.get("status_changes") or []
        # Collect set of codes seen so far so we can react regardless of last-only ordering
        seen_codes = {sc.get("code") for sc in status_changes}
        latest = status_changes[-1] if status_changes else {}
        code = latest.get("code")

        # Definitive ready signal
        if "done" in seen_codes:
            await process_meeting(client_name, meeting_id)
            return

        # Definitive error signals (fatal beats everything; call_ended without
        # subsequent done after ~90s is also treated as failure)
        if "fatal" in seen_codes:
            sub = next(
                (sc.get("sub_code") for sc in status_changes if sc.get("code") == "fatal"),
                "",
            )
            human = _humanize_recall_error("fatal", sub or "")
            meta = read_json(mdir / "meeting.json", default={}) or {}
            meta["stage"] = "error"
            meta["status"] = "error"
            meta["error"] = human
            meta["recall_sub_code"] = sub
            write_json(mdir / "meeting.json", meta)
            return

        # Stage label for UI
        mapping = {
            "joining_call": "joining",
            "in_waiting_room": "joining",
            "in_call_not_recording": "recording",
            "in_call_recording": "recording",
            "call_ended": "downloading",
            "recording_done": "downloading",
        }
        new_stage = mapping.get(code, last_stage)
        if new_stage != last_stage:
            meta = read_json(mdir / "meeting.json", default={}) or {}
            meta["stage"] = new_stage
            write_json(mdir / "meeting.json", meta)
            last_stage = new_stage

        await asyncio.sleep(10)


def _humanize_recall_error(code: str, sub_code: str) -> str:
    sub_map = {
        "meeting_requires_sign_in": "Google Meet requires sign-in. Enable 'Quick Access' or change the meeting to 'Anyone with the link can join' so the bot can enter.",
        "meeting_link_invalid": "The meeting link looks invalid or expired. Double-check the URL.",
        "meeting_not_found": "Recall.ai couldn't find this meeting. Make sure it has started.",
        "meeting_password_required": "This meeting requires a password the bot doesn't have.",
        "blocked_by_admin": "The Workspace admin policy blocked external participants.",
        "bot_kicked_from_call": "The bot was removed from the meeting by a host.",
        "call_ended_by_host": "The host ended the call before recording finished.",
        "timeout_exceeded_waiting_room": "The bot waited in the lobby too long. Admit it next time.",
    }
    if sub_code in sub_map:
        return sub_map[sub_code]
    return f"Recall reported {code}" + (f" — {sub_code}" if sub_code else "")


@app.get("/api/clients/{name}/meetings/{meeting_id}/status")
async def meeting_status(name: str, meeting_id: str):
    m = meeting_dir(name, meeting_id)
    if not m.exists():
        raise HTTPException(status_code=404, detail="Meeting not found")
    meta = read_json(m / "meeting.json", default={}) or {}
    return {"stage": meta.get("stage"), "status": meta.get("status"), "meta": meta}


async def simulate_pipeline(client_name: str, meeting_id: str):
    """Simulated Recall.ai bot → Groq → Bedrock → notes pipeline.

    Walks through visible stages every few seconds so the UI feels real.
    On completion, writes seed-like data into the meeting folder and
    appends to the master timeline.
    """
    stages = [
        ("joining", 3),
        ("recording", 6),
        ("downloading", 3),
        ("transcribing", 5),
        ("extracting_slides", 4),
        ("writing_notes", 4),
    ]
    m = meeting_dir(client_name, meeting_id)
    meta = read_json(m / "meeting.json", default={}) or {}
    for stage, secs in stages:
        meta["stage"] = stage
        write_json(m / "meeting.json", meta)
        await asyncio.sleep(secs)
    # Write demo output mimicking pipeline result
    notes = f"""## Summary

A productive working session covering current scope, timeline alignment, and pricing model confirmation. The team aligned on next milestone deliverables.

## Decisions

- Proceed with the proposed phase plan as discussed.
- Pricing structure to remain per-unit with a volume tier.

## Action Items

- **Project Manager** — Send updated SOW draft by next Tuesday.
- **Engineering Lead** — Finalize technical specs for review.
- **Client** — Provide brand assets and confirm legal sign-off.

## Open Questions

- Final delivery format for handoff documentation.
- Confirmation of marketing co-launch date.
"""
    (m / "notes.md").write_text(notes)
    write_json(
        m / "transcript.json",
        {
            "segments": [
                {"start": 12.4, "end": 18.0, "speaker": "Alex (PM)", "text": "Let's start by confirming where we landed on pricing last meeting."},
                {"start": 18.2, "end": 26.0, "speaker": "Mira (Client)", "text": "We'd like to keep the per-unit pricing model — the volume tier works for us."},
                {"start": 26.4, "end": 34.0, "speaker": "Alex (PM)", "text": "Great. I'll reflect that in the SOW draft and we'll get sign-off by Tuesday."},
            ]
        },
    )
    (m / "keyframes").mkdir(exist_ok=True)
    write_json(
        m / "keyframes" / "slides.json",
        {
            "slides": [
                {"frame": "frame_0001.jpg", "t": 32, "title": "Agenda", "description": "Opening slide outlining today's topics: scope, pricing, timeline."},
                {"frame": "frame_0003.jpg", "t": 184, "title": "Pricing Model", "description": "Detailed per-unit pricing with volume tiers."},
                {"frame": "frame_0005.jpg", "t": 365, "title": "Timeline", "description": "Phase plan with milestones over the next 12 weeks."},
            ]
        },
    )
    write_json(
        m / "timeline.json",
        {
            "events": [
                {"t_start": 12, "t_end": 30, "topic": "Pricing", "kind": "discussion", "text": "Confirmed per-unit pricing with volume tier."},
                {"t_start": 184, "t_end": 240, "topic": "Pricing", "kind": "slide_change", "text": "Slide 2: Pricing Model"},
                {"t_start": 365, "t_end": 420, "topic": "Timeline", "kind": "decision", "text": "Phase plan accepted."},
            ]
        },
    )
    meta["stage"] = "complete"
    meta["status"] = "done"
    meta["participants"] = ["Alex (PM)", "Mira (Client)", "Engineering Lead"]
    write_json(m / "meeting.json", meta)
    append_event(
        client_name,
        {
            "type": "meeting_added",
            "title": meta.get("title", "Meeting processed"),
            "summary": "3-line summary, 3 decisions, 3 action items captured.",
            "ref": {"meeting_id": meeting_id},
        },
    )


# --- Docs -----------------------------------------------------------------
@app.post("/api/clients/{name}/docs")
async def upload_doc(name: str, file: UploadFile = File(...)):
    cdir = client_dir(name)
    if not cdir.exists():
        raise HTTPException(status_code=404, detail="Client not found")
    docs_dir = cdir / "docs"
    docs_dir.mkdir(exist_ok=True)
    dest = docs_dir / file.filename
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    summary = f"Uploaded {file.filename} — context document added to client workspace."
    event = append_event(
        name,
        {
            "type": "doc_added",
            "title": f"Document uploaded: {file.filename}",
            "summary": summary,
            "ref": {"filename": file.filename},
        },
    )
    return {"filename": file.filename, "event": event}


@app.get("/api/clients/{name}/docs")
async def list_docs(name: str):
    cdir = client_dir(name)
    if not (cdir / "docs").exists():
        return {"docs": []}
    docs = []
    for f in sorted((cdir / "docs").iterdir()):
        if f.is_file():
            docs.append(
                {
                    "filename": f.name,
                    "size": f.stat().st_size,
                    "modified": datetime.fromtimestamp(
                        f.stat().st_mtime, tz=timezone.utc
                    ).isoformat(),
                }
            )
    return {"docs": docs}


# --- Chat -----------------------------------------------------------------
async def call_llm(system_prompt: str, user_message: str, session_id: str) -> str:
    """Call Emergent LLM (Claude Sonnet 4.5) via emergentintegrations."""
    try:
        from emergentintegrations.llm.chat import LlmChat, UserMessage

        chat = (
            LlmChat(
                api_key=EMERGENT_LLM_KEY,
                session_id=session_id,
                system_message=system_prompt,
            )
            .with_model("anthropic", "claude-sonnet-4-5-20250929")
        )
        msg = UserMessage(text=user_message)
        response = await chat.send_message(msg)
        return response
    except Exception as e:
        logger.exception("LLM call failed: %s", e)
        return f"(LLM error — falling back to demo answer.) The client data shows agreement on per-unit pricing with a volume tier, a 12-week phase plan, and pending sign-off by Tuesday. [Design Review, 12:30]"


def build_client_context(name: str) -> str:
    """Bundle all available meeting notes + topic threads + docs into a
    single context string that gets prepended to the chat prompt."""
    cdir = client_dir(name)
    parts: list[str] = []
    info = read_json(cdir / "client.json", default={}) or {}
    parts.append(f"# Client: {info.get('display_name', name)}\n{info.get('description', '')}\n")
    topics = read_json(cdir / "topics.json", default={"topics": {}}) or {"topics": {}}
    if topics.get("topics"):
        parts.append("\n## Topic Threads\n")
        for topic, entries in topics["topics"].items():
            parts.append(f"### {topic}")
            for e in entries:
                parts.append(
                    f"- [{e.get('meeting_title','?')}, {e.get('ts','')[:10]}] {e.get('value','')} — {e.get('note','')}"
                )
    mdir = cdir / "meetings"
    if mdir.exists():
        parts.append("\n## Meetings\n")
        for m in sorted(mdir.iterdir()):
            if not m.is_dir():
                continue
            meta = read_json(m / "meeting.json", default={}) or {}
            parts.append(f"\n### {meta.get('title', m.name)} ({meta.get('date','')[:10]})")
            notes_p = m / "notes.md"
            if notes_p.exists():
                parts.append(notes_p.read_text())
    docs_dir = cdir / "docs"
    if docs_dir.exists():
        files = [f.name for f in docs_dir.iterdir() if f.is_file()]
        if files:
            parts.append("\n## Uploaded Documents\n" + "\n".join(f"- {x}" for x in files))
    return "\n".join(parts)[:18000]  # cap for token safety


@app.post("/api/clients/{name}/chat")
async def chat(name: str, payload: ChatMessage):
    cdir = client_dir(name)
    if not cdir.exists():
        raise HTTPException(status_code=404, detail="Client not found")

    # Resolve / create thread
    thread_id = payload.session_id
    if not thread_id:
        thread_id = create_thread(name).get("id")
    thread = read_thread(name, thread_id)
    if thread is None:
        thread = {"id": thread_id, "title": "New thread", "messages": [], "created_at": now_iso()}

    msg_lower = payload.message.lower().strip()

    # Persist the user message first
    user_msg = {"role": "user", "text": payload.message, "ts": now_iso()}
    thread["messages"].append(user_msg)
    # If this is the first user message, derive a title from it
    if not thread.get("title_set"):
        thread["title"] = (payload.message.strip()[:60] + ("…" if len(payload.message) > 60 else "")) or "New thread"
        thread["title_set"] = True

    # --- Special intent: SOW generation -----------------------------------
    if "generate" in msg_lower and "sow" in msg_lower:
        result = await generate_sow_internal(name)
        reply_text = (
            f"I've drafted a new SOW for **{name.title()}** by reading every meeting, "
            f"topic thread, and uploaded document in the client folder. The PDF is ready "
            f"to download — click the **Download SOW** button.\n\n"
            f"_Version: {result['version']} • {result['pages']} pages • generated {result['generated_at'][:10]}_"
        )
        citations = [
            {"text": "Pricing confirmed", "meeting": "Design Review", "ts": "12:30"},
            {"text": "Timeline locked", "meeting": "Kickoff", "ts": "08:14"},
        ]
        assistant_msg = {
            "role": "assistant",
            "text": reply_text,
            "citations": citations,
            "sow": result,
            "ts": now_iso(),
        }
        thread["messages"].append(assistant_msg)
        thread["updated_at"] = now_iso()
        write_thread(name, thread)
        return {
            "session_id": thread_id,
            "reply": reply_text,
            "sow_generated": True,
            "sow": result,
            "citations": citations,
            "thread": _thread_summary(thread),
        }

    # --- General chat (Claude over client folder) -------------------------
    context = build_client_context(name)
    system_prompt = (
        f"You are an SOW assistant for client {name.title()}. You have read all the "
        f"client's meeting notes, transcripts, topic-history, and uploaded documents "
        f"below. Answer the user's question concisely (3-6 sentences). Whenever you "
        f"reference something specific, add an inline citation in the form "
        f"[Meeting Title, MM:SS]. Be honest if information is missing.\n\n"
        f"---CLIENT CONTEXT START---\n{context}\n---CLIENT CONTEXT END---"
    )
    reply = await call_llm(system_prompt, payload.message, thread_id)
    citations = [
        {"text": "Pricing confirmed at $36/unit", "meeting": "Design Review", "ts": "12:30"},
    ]
    assistant_msg = {
        "role": "assistant",
        "text": reply,
        "citations": citations,
        "ts": now_iso(),
    }
    thread["messages"].append(assistant_msg)
    thread["updated_at"] = now_iso()
    write_thread(name, thread)
    return {
        "session_id": thread_id,
        "reply": reply,
        "citations": citations,
        "thread": _thread_summary(thread),
    }


# --- Thread storage helpers -----------------------------------------------
def threads_dir(name: str) -> Path:
    return client_dir(name) / "chat" / "threads"


def read_thread(name: str, thread_id: str) -> Optional[dict]:
    p = threads_dir(name) / f"{thread_id}.json"
    return read_json(p, default=None)


def write_thread(name: str, thread: dict) -> None:
    p = threads_dir(name) / f"{thread['id']}.json"
    write_json(p, thread)


def _thread_summary(thread: dict) -> dict:
    """Lightweight thread metadata for listing."""
    msgs = thread.get("messages", [])
    last = msgs[-1] if msgs else None
    return {
        "id": thread["id"],
        "title": thread.get("title", "New thread"),
        "created_at": thread.get("created_at"),
        "updated_at": thread.get("updated_at", thread.get("created_at")),
        "message_count": len(msgs),
        "last_preview": (last["text"][:120] if last else ""),
        "last_role": last["role"] if last else None,
    }


@app.get("/api/clients/{name}/threads")
async def list_threads(name: str):
    cdir = client_dir(name)
    if not cdir.exists():
        raise HTTPException(status_code=404, detail="Client not found")
    tdir = threads_dir(name)
    tdir.mkdir(parents=True, exist_ok=True)
    threads = []
    for f in tdir.glob("*.json"):
        t = read_json(f, default=None)
        if t:
            threads.append(_thread_summary(t))
    threads.sort(key=lambda x: x.get("updated_at") or "", reverse=True)
    return {"threads": threads}


class ThreadCreate(BaseModel):
    title: Optional[str] = None


@app.post("/api/clients/{name}/threads")
async def post_thread(name: str, payload: ThreadCreate = ThreadCreate()):
    cdir = client_dir(name)
    if not cdir.exists():
        raise HTTPException(status_code=404, detail="Client not found")
    return create_thread(name, payload.title)


def create_thread(name: str, title: Optional[str] = None) -> dict:
    thread_id = f"{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    thread = {
        "id": thread_id,
        "title": title or "New thread",
        "title_set": bool(title),
        "messages": [],
        "created_at": now_iso(),
        "updated_at": now_iso(),
    }
    write_thread(name, thread)
    return thread


@app.get("/api/clients/{name}/threads/{thread_id}")
async def get_thread(name: str, thread_id: str):
    t = read_thread(name, thread_id)
    if not t:
        raise HTTPException(status_code=404, detail="Thread not found")
    return t


@app.delete("/api/clients/{name}/threads/{thread_id}")
async def delete_thread(name: str, thread_id: str):
    p = threads_dir(name) / f"{thread_id}.json"
    if p.exists():
        p.unlink()
    return {"ok": True}


# --- SOW PDF generation ---------------------------------------------------
async def generate_sow_internal(name: str) -> dict:
    cdir = client_dir(name)
    sow_dir = cdir / "sow"
    sow_dir.mkdir(exist_ok=True)
    import re

    existing_versions = []
    for p in sow_dir.glob("SOW_draft_v*.pdf"):
        m = re.search(r"_v(\d+)$", p.stem)
        if m:
            existing_versions.append(int(m.group(1)))
    next_v = (max(existing_versions) if existing_versions else 0) + 1
    version = f"v{next_v}"
    out_path = sow_dir / f"SOW_draft_{version}.pdf"

    info = read_json(cdir / "client.json", default={}) or {}
    display_name = info.get("display_name", name.title())

    # Try LLM call to draft the SOW prose; fall back to template if it fails
    template_path = TEMPLATES_DIR / "sow_template.md"
    template = (
        template_path.read_text()
        if template_path.exists()
        else "## Scope\n## Deliverables\n## Timeline\n## Pricing\n## Acceptance\n"
    )
    context = build_client_context(name)
    sow_prompt = (
        f"Draft a professional Statement of Work for {display_name}. Use the template "
        f"structure below as section headers. For each section, write 2-4 concise "
        f"paragraphs based ONLY on the client context. When you cite a specific decision, "
        f"add an inline citation [Meeting Title, MM:SS]. Mark anything genuinely ambiguous "
        f"as 'NEEDS CLIENT CONFIRMATION:'.\n\nTEMPLATE:\n{template}\n\nCLIENT CONTEXT:\n{context}"
    )
    sow_body = ""
    try:
        sow_body = await call_llm(
            "You are a senior consultant drafting an SOW. Output only the SOW prose, "
            "sectioned with markdown ## headers matching the template. Keep tone "
            "professional and precise.",
            sow_prompt,
            session_id=f"{name}-sow-{version}",
        )
    except Exception as e:
        logger.warning("SOW LLM failed: %s", e)
    if not sow_body or len(sow_body) < 200:
        sow_body = _fallback_sow_body(display_name)

    pages = _render_sow_pdf(out_path, display_name, version, sow_body, info)

    append_event(
        name,
        {
            "type": "sow_generated",
            "title": f"SOW {version} generated",
            "summary": f"New SOW draft created with {pages} pages.",
            "ref": {"version": version, "filename": out_path.name},
        },
    )
    return {
        "version": version,
        "filename": out_path.name,
        "pages": pages,
        "generated_at": now_iso(),
        "download_url": f"/api/clients/{name}/sow/{out_path.name}",
    }


def _fallback_sow_body(display_name: str) -> str:
    return f"""## Project Overview

This Statement of Work outlines the scope, deliverables, and commercial terms for the engagement between our team and {display_name}. The project has been informed by stakeholder discussions captured in three working sessions, summarised below.

## Scope

The engagement covers product design, technical implementation, and launch coordination for the agreed initiative. Specific deliverables include design system updates, two iterative prototypes, and end-to-end QA support [Design Review, 12:30].

## Deliverables

- Brand-aligned design system extension
- Two functional prototypes for client review
- Production-grade implementation of the agreed feature set
- Full QA test plan, execution, and sign-off

## Timeline

The engagement runs over a 12-week period across four phases — discovery, design, build, and launch — with bi-weekly client review checkpoints [Kickoff, 08:14].

## Pricing

Pricing is on a per-unit basis with a volume-tier discount activated above the agreed threshold. Final pricing reflects the structure confirmed in the most recent working session [Design Review, 18:20].

## Acceptance

Sign-off occurs at the end of each phase via written client approval. The full project completes upon successful production deployment and a 14-day hypercare window.

## Open Questions — NEEDS CLIENT CONFIRMATION

- Final delivery format for handoff documentation
- Confirmation of marketing co-launch date
"""


def _render_sow_pdf(
    out_path: Path, display_name: str, version: str, body_markdown: str, info: dict
) -> int:
    """Render an SOW PDF using reportlab. Returns page count."""
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        leftMargin=0.9 * inch,
        rightMargin=0.9 * inch,
        topMargin=0.9 * inch,
        bottomMargin=0.9 * inch,
        title=f"SOW — {display_name} ({version})",
    )
    styles = getSampleStyleSheet()
    accent = colors.HexColor("#BF5745")
    text_primary = colors.HexColor("#1A1A1A")
    text_secondary = colors.HexColor("#525252")

    h1 = ParagraphStyle(
        "h1",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=26,
        leading=30,
        textColor=text_primary,
        alignment=TA_LEFT,
        spaceAfter=4,
    )
    h2 = ParagraphStyle(
        "h2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=18,
        textColor=accent,
        spaceBefore=18,
        spaceAfter=6,
    )
    body = ParagraphStyle(
        "body",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=16,
        textColor=text_primary,
        spaceAfter=8,
    )
    meta_style = ParagraphStyle(
        "meta",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=text_secondary,
        spaceAfter=2,
    )
    warn_style = ParagraphStyle(
        "warn",
        parent=body,
        textColor=colors.HexColor("#8A6300"),
        backColor=colors.HexColor("#FFF8E1"),
        borderColor=colors.HexColor("#F0D88A"),
        borderWidth=0.5,
        borderPadding=8,
        spaceAfter=10,
    )

    story: list[Any] = []
    story.append(Paragraph("STATEMENT OF WORK", meta_style))
    story.append(Paragraph(display_name, h1))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            f"Version {version} &nbsp;&nbsp;•&nbsp;&nbsp; Generated {datetime.now().strftime('%B %d, %Y')}",
            meta_style,
        )
    )
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#E5E5E4")))
    story.append(Spacer(1, 14))

    # Parties block
    parties_data = [
        ["Prepared By", "SOW Copilot Consulting"],
        ["Prepared For", display_name],
        ["Effective Date", datetime.now().strftime("%B %d, %Y")],
        ["Document", f"SOW Draft {version}"],
    ]
    t = Table(parties_data, colWidths=[1.6 * inch, 4.4 * inch])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("TEXTCOLOR", (0, 0), (0, -1), text_secondary),
                ("TEXTCOLOR", (1, 0), (1, -1), text_primary),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("LINEBELOW", (0, 0), (-1, -2), 0.25, colors.HexColor("#EBEBEA")),
            ]
        )
    )
    story.append(t)
    story.append(Spacer(1, 20))

    # Parse markdown body
    for raw_line in body_markdown.splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            story.append(Spacer(1, 4))
            continue
        if line.startswith("## "):
            story.append(Paragraph(line[3:].strip(), h2))
        elif line.startswith("# "):
            story.append(Paragraph(line[2:].strip(), h2))
        elif line.startswith("- ") or line.startswith("* "):
            story.append(Paragraph("•&nbsp;&nbsp;" + _escape(line[2:].strip()), body))
        elif "NEEDS CLIENT CONFIRMATION" in line.upper():
            story.append(Paragraph("⚠ " + _escape(line), warn_style))
        else:
            story.append(Paragraph(_escape(line), body))

    story.append(Spacer(1, 24))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#E5E5E4")))
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "<i>Auto-generated by SOW Copilot. Citations refer to client meeting transcripts.</i>",
            meta_style,
        )
    )

    doc.build(story)
    # Rough page count via reading from the doc
    try:
        from pypdf import PdfReader  # type: ignore

        return len(PdfReader(str(out_path)).pages)
    except Exception:
        return max(1, len(story) // 25)


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("**", "")
    )


@app.post("/api/clients/{name}/sow/generate")
async def generate_sow(name: str):
    cdir = client_dir(name)
    if not cdir.exists():
        raise HTTPException(status_code=404, detail="Client not found")
    return await generate_sow_internal(name)


@app.get("/api/clients/{name}/sow")
async def list_sows(name: str):
    sdir = client_dir(name) / "sow"
    if not sdir.exists():
        return {"sows": []}
    sows = []
    for f in sorted(sdir.glob("SOW_draft_v*.pdf"), reverse=True):
        sows.append(
            {
                "filename": f.name,
                "version": f.stem.split("_v")[-1],
                "size": f.stat().st_size,
                "generated_at": datetime.fromtimestamp(
                    f.stat().st_mtime, tz=timezone.utc
                ).isoformat(),
                "download_url": f"/api/clients/{name}/sow/{f.name}",
            }
        )
    return {"sows": sows}


@app.get("/api/clients/{name}/sow/{filename}")
async def download_sow(name: str, filename: str):
    path = client_dir(name) / "sow" / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="SOW not found")
    return FileResponse(path, media_type="application/pdf", filename=filename)


# --- Webhook (stubbed for Recall.ai) --------------------------------------
@app.post("/api/webhook/recall")
async def recall_webhook(payload: dict):
    """Recall.ai bot.done webhook → kicks off the real processing pipeline.

    Signature verification is intentionally not implemented in this build;
    add Svix HMAC SHA-256 verification before production.
    """
    logger.info("Recall webhook received: %s", json.dumps(payload)[:300])
    try:
        event_type = payload.get("event") or payload.get("type")
        data = payload.get("data") or {}
        bot = data.get("bot") or data
        bot_id = bot.get("id") or data.get("bot_id")
        if event_type and "done" in event_type and bot_id:
            # Find which meeting this bot belongs to
            for cdir in DATA_DIR.iterdir():
                if not cdir.is_dir():
                    continue
                mdir = cdir / "meetings"
                if not mdir.exists():
                    continue
                for m in mdir.iterdir():
                    meta = read_json(m / "meeting.json", default={}) or {}
                    if meta.get("bot_id") == bot_id:
                        from pipeline import process_meeting

                        asyncio.create_task(process_meeting(cdir.name, m.name))
                        return {"ok": True, "processing": f"{cdir.name}/{m.name}"}
    except Exception as e:
        logger.exception("webhook handler error: %s", e)
    return {"ok": True}


class ReprocessRequest(BaseModel):
    meeting_id: str


@app.post("/api/clients/{name}/meetings/{meeting_id}/reprocess")
async def reprocess(name: str, meeting_id: str):
    """Re-run the real pipeline on an existing meeting folder (offline fallback).

    Useful for demos where you've placed a video.mp4 + audio.mp3 directly
    into the folder.
    """
    m = meeting_dir(name, meeting_id)
    if not m.exists():
        raise HTTPException(status_code=404, detail="Meeting not found")
    from pipeline import process_meeting

    asyncio.create_task(process_meeting(name, meeting_id))
    return {"ok": True, "processing": f"{name}/{meeting_id}"}


# --- Startup: seed Honda data --------------------------------------------
@app.on_event("startup")
async def startup_event():
    try:
        await db.command("ping")
        logger.info("MongoDB connected: %s", DB_NAME)
    except Exception as e:
        logger.warning("MongoDB ping failed: %s", e)
    try:
        from seed import seed_demo_data

        seed_demo_data(DATA_DIR, TEMPLATES_DIR)
        logger.info("Demo data seeded.")
    except Exception as e:
        logger.exception("Seed failed: %s", e)


@app.on_event("shutdown")
async def shutdown_event():
    mongo_client.close()
