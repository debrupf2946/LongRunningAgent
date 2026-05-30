"""SOW Copilot backend regression tests.

Covers: health, clients list/detail, timeline, topics, meetings list/detail,
meeting start (simulated pipeline) + status, docs upload, chat (Claude via
Emergent LLM key), SOW generation + PDF download.
"""
from __future__ import annotations

import io
import os
import time

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    # Fall back to public URL from frontend/.env (tests must use external)
    try:
        with open("/app/frontend/.env") as fh:
            for line in fh:
                if line.startswith("REACT_APP_BACKEND_URL="):
                    BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
                    break
    except Exception:
        pass
assert BASE_URL, "REACT_APP_BACKEND_URL must be set"


@pytest.fixture(scope="module")
def s():
    return requests.Session()


# --- Health ---------------------------------------------------------------
def test_health(s):
    r = s.get(f"{BASE_URL}/api/health", timeout=15)
    assert r.status_code == 200
    j = r.json()
    assert j["status"] == "ok"
    assert "ts" in j


# --- Clients list/detail --------------------------------------------------
def test_clients_list_has_honda_and_patagonia(s):
    r = s.get(f"{BASE_URL}/api/clients", timeout=15)
    assert r.status_code == 200
    names = {c["name"] for c in r.json()["clients"]}
    assert "honda" in names
    assert "patagonia" in names


def test_get_honda_client(s):
    r = s.get(f"{BASE_URL}/api/clients/honda", timeout=15)
    assert r.status_code == 200
    j = r.json()
    assert j["display_name"] == "Honda Motor Co."
    assert j.get("brief")
    assert j.get("accent") == "#BF5745"


# --- Timeline / Topics ----------------------------------------------------
def test_honda_timeline(s):
    r = s.get(f"{BASE_URL}/api/clients/honda/timeline", timeout=15)
    assert r.status_code == 200
    events = r.json()["events"]
    assert len(events) >= 7
    types = {e["type"] for e in events}
    assert {"meeting_added", "doc_added", "topic_update", "client_created"}.issubset(types)


def test_honda_topics(s):
    r = s.get(f"{BASE_URL}/api/clients/honda/topics", timeout=15)
    assert r.status_code == 200
    topics = r.json()["topics"]
    for key in ["Pricing", "Scope", "Timeline"]:
        assert key in topics
        assert len(topics[key]) >= 2


# --- Meetings -------------------------------------------------------------
def test_honda_meetings_list(s):
    r = s.get(f"{BASE_URL}/api/clients/honda/meetings", timeout=15)
    assert r.status_code == 200
    meetings = r.json()["meetings"]
    ids = {m["id"] for m in meetings}
    assert "2026-01-05__kickoff" in ids
    assert "2026-01-19__design-review" in ids
    assert "2026-02-02__pricing-alignment" in ids
    assert all(m.get("status") == "done" for m in meetings if m["id"].startswith("2026-"))


def test_design_review_detail(s):
    r = s.get(
        f"{BASE_URL}/api/clients/honda/meetings/2026-01-19__design-review", timeout=15
    )
    assert r.status_code == 200
    j = r.json()
    assert j["meta"]["title"].startswith("Design Review")
    assert "Pricing" in j["notes_markdown"] or "pricing" in j["notes_markdown"].lower()
    assert len(j["transcript"]["segments"]) >= 3
    assert len(j["slides"]["slides"]) >= 3
    assert len(j["inner_timeline"]["events"]) >= 3


# --- Chat (Claude via Emergent LLM) --------------------------------------
def test_chat_pricing_question(s):
    r = s.post(
        f"{BASE_URL}/api/clients/honda/chat",
        json={"message": "What did we decide about pricing?"},
        timeout=90,
    )
    assert r.status_code == 200
    j = r.json()
    assert isinstance(j.get("reply"), str) and len(j["reply"]) > 20
    assert "citations" in j


def test_chat_generate_sow(s):
    r = s.post(
        f"{BASE_URL}/api/clients/honda/chat",
        json={"message": "Generate SOW"},
        timeout=180,
    )
    assert r.status_code == 200
    j = r.json()
    assert j.get("sow_generated") is True
    assert "sow" in j and j["sow"].get("download_url")
    # Verify the download_url works
    url = j["sow"]["download_url"]
    full = BASE_URL + url if url.startswith("/") else url
    r2 = s.get(full, timeout=30)
    assert r2.status_code == 200
    assert r2.headers.get("content-type", "").startswith("application/pdf")
    assert len(r2.content) > 1024


# --- SOW list/download ----------------------------------------------------
def test_sow_list_contains_v1(s):
    r = s.get(f"{BASE_URL}/api/clients/honda/sow", timeout=15)
    assert r.status_code == 200
    filenames = {x["filename"] for x in r.json()["sows"]}
    # After test_chat_generate_sow at least one SOW exists; v1 expected if first run
    assert any(f.startswith("SOW_draft_v") for f in filenames)


def test_download_sow_v1(s):
    # Pick the first SOW listed
    r = s.get(f"{BASE_URL}/api/clients/honda/sow", timeout=15)
    sows = r.json()["sows"]
    assert sows, "Expected at least one SOW to exist"
    fname = sows[-1]["filename"]  # earliest (smallest version)
    r2 = s.get(f"{BASE_URL}/api/clients/honda/sow/{fname}", timeout=30)
    assert r2.status_code == 200
    assert r2.headers.get("content-type", "").startswith("application/pdf")
    assert len(r2.content) > 1024
    assert r2.content[:4] == b"%PDF"


# --- Meeting start (simulated pipeline) ----------------------------------
def test_meeting_start_and_status(s):
    r = s.post(
        f"{BASE_URL}/api/clients/honda/meetings/start",
        json={"meeting_url": "https://meet.google.com/abc-test-xyz"},
        timeout=15,
    )
    assert r.status_code == 200
    j = r.json()
    assert j["stage"] == "joining"
    mid = j["id"]
    # Poll status briefly to confirm stage transition happens
    seen_stages = {"joining"}
    deadline = time.time() + 14
    while time.time() < deadline:
        sr = s.get(
            f"{BASE_URL}/api/clients/honda/meetings/{mid}/status", timeout=10
        )
        assert sr.status_code == 200
        stage = sr.json().get("stage")
        if stage:
            seen_stages.add(stage)
        if stage and stage != "joining":
            break
        time.sleep(2)
    # Expect to progress past 'joining' within ~14s (joining is 3s, recording is 6s)
    assert len(seen_stages) >= 2, f"Stage did not advance: {seen_stages}"


# --- Threads (persistent chat) -------------------------------------------
def test_threads_create_empty(s):
    """POST /threads should create a new empty thread with UUID-style id."""
    r = s.post(f"{BASE_URL}/api/clients/honda/threads", json={}, timeout=15)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j.get("id") and isinstance(j["id"], str)
    assert len(j["id"]) >= 10  # date-time-hex
    assert j["title"] == "New thread"
    assert j["messages"] == []
    assert j.get("created_at")
    # Cleanup
    s.delete(f"{BASE_URL}/api/clients/honda/threads/{j['id']}", timeout=15)


def test_threads_list_sorted_by_updated_at(s):
    """GET /threads returns sorted-desc list with required fields."""
    # Seed two threads via chat (one will be older)
    r1 = s.post(
        f"{BASE_URL}/api/clients/honda/chat",
        json={"message": "What did we decide about pricing?"},
        timeout=120,
    )
    assert r1.status_code == 200
    tid1 = r1.json()["session_id"]
    time.sleep(1.5)
    r2 = s.post(
        f"{BASE_URL}/api/clients/honda/chat",
        json={"message": "Summarise the timeline so far"},
        timeout=120,
    )
    assert r2.status_code == 200
    tid2 = r2.json()["session_id"]

    lr = s.get(f"{BASE_URL}/api/clients/honda/threads", timeout=15)
    assert lr.status_code == 200
    threads = lr.json()["threads"]
    assert len(threads) >= 2
    ids = [t["id"] for t in threads]
    assert tid1 in ids and tid2 in ids
    # The newer thread (tid2) should appear before tid1
    assert ids.index(tid2) < ids.index(tid1)
    # Each thread carries required fields
    for t in threads:
        assert "title" in t
        assert "message_count" in t
        assert "last_preview" in t
        assert "updated_at" in t


def test_thread_auto_title_from_first_user_message(s):
    """Thread title should be derived from the first user message."""
    first_msg = "What did we decide about pricing?"
    r = s.post(
        f"{BASE_URL}/api/clients/honda/chat",
        json={"message": first_msg},
        timeout=120,
    )
    assert r.status_code == 200
    tid = r.json()["session_id"]
    assert r.json()["thread"]["title"].startswith("What did we decide about pricing")
    assert r.json()["thread"]["title"] != "New thread"

    # Get full thread
    gr = s.get(f"{BASE_URL}/api/clients/honda/threads/{tid}", timeout=15)
    assert gr.status_code == 200
    t = gr.json()
    assert t["title"].startswith("What did we decide about pricing")


def test_chat_continues_same_thread_when_session_id_provided(s):
    """Second message in same thread increments count + updates preview."""
    r1 = s.post(
        f"{BASE_URL}/api/clients/honda/chat",
        json={"message": "First question about scope"},
        timeout=120,
    )
    assert r1.status_code == 200
    tid = r1.json()["session_id"]
    summary1 = r1.json()["thread"]
    assert summary1["message_count"] == 2  # user + assistant

    r2 = s.post(
        f"{BASE_URL}/api/clients/honda/chat",
        json={"message": "Follow up about deliverables", "session_id": tid},
        timeout=120,
    )
    assert r2.status_code == 200
    j2 = r2.json()
    assert j2["session_id"] == tid
    summary2 = j2["thread"]
    assert summary2["message_count"] == 4
    # Preview should reflect the latest assistant reply
    assert summary2["last_preview"]
    assert summary2["last_role"] == "assistant"

    # Verify history is chronological user/assistant/user/assistant
    gr = s.get(f"{BASE_URL}/api/clients/honda/threads/{tid}", timeout=15)
    assert gr.status_code == 200
    msgs = gr.json()["messages"]
    assert len(msgs) == 4
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]


def test_thread_delete(s):
    """DELETE /threads/{id} removes the thread file."""
    r = s.post(f"{BASE_URL}/api/clients/honda/threads", json={}, timeout=15)
    tid = r.json()["id"]
    dr = s.delete(f"{BASE_URL}/api/clients/honda/threads/{tid}", timeout=15)
    assert dr.status_code == 200
    assert dr.json().get("ok") is True
    # Subsequent GET should 404
    gr = s.get(f"{BASE_URL}/api/clients/honda/threads/{tid}", timeout=15)
    assert gr.status_code == 404


# --- SOW versioning preserves history ------------------------------------
def test_sow_list_returns_all_versions_newest_first(s):
    """GET /sow should return ALL versions, sorted newest first."""
    r = s.get(f"{BASE_URL}/api/clients/honda/sow", timeout=15)
    assert r.status_code == 200
    sows = r.json()["sows"]
    # At least the pre-seeded v5 and v6 should be present
    filenames = [x["filename"] for x in sows]
    assert "SOW_draft_v5.pdf" in filenames
    assert "SOW_draft_v6.pdf" in filenames
    # Sorted newest first => highest version index first
    versions_int = [int(x["version"].lstrip("v")) for x in sows]
    assert versions_int == sorted(versions_int, reverse=True)
    # Each download_url works and returns a real PDF
    for x in sows[:2]:
        url = x["download_url"]
        full = BASE_URL + url if url.startswith("/") else url
        dr = s.get(full, timeout=30)
        assert dr.status_code == 200, f"download {url} -> {dr.status_code}"
        assert dr.headers.get("content-type", "").startswith("application/pdf")
        assert dr.content[:4] == b"%PDF"


def test_generate_sow_creates_new_version_and_persists_in_thread(s):
    """POST /chat 'Generate SOW' creates next version + attaches to thread."""
    # Snapshot current max version
    pre = s.get(f"{BASE_URL}/api/clients/honda/sow", timeout=15).json()["sows"]
    max_pre = max(int(x["version"].lstrip("v")) for x in pre) if pre else 0

    r = s.post(
        f"{BASE_URL}/api/clients/honda/chat",
        json={"message": "Generate SOW"},
        timeout=180,
    )
    assert r.status_code == 200
    j = r.json()
    assert j.get("sow_generated") is True
    new_version = j["sow"]["version"]
    new_filename = j["sow"]["filename"]
    new_version_int = int(new_version.lstrip("v"))
    assert new_version_int == max_pre + 1, (
        f"Expected v{max_pre + 1}, got {new_version}"
    )
    # Thread summary on the response
    tid = j["session_id"]
    assert j["thread"]["message_count"] == 2

    # Verify thread persistence: assistant msg carries the sow
    gr = s.get(f"{BASE_URL}/api/clients/honda/threads/{tid}", timeout=15)
    assert gr.status_code == 200
    msgs = gr.json()["messages"]
    assert len(msgs) == 2
    assistant_msg = msgs[1]
    assert assistant_msg["role"] == "assistant"
    assert assistant_msg.get("sow", {}).get("version") == new_version
    assert assistant_msg["sow"]["filename"] == new_filename

    # And the new file appears in the list (newest first)
    lr = s.get(f"{BASE_URL}/api/clients/honda/sow", timeout=15)
    listed = lr.json()["sows"]
    assert listed[0]["filename"] == new_filename
    # Old versions still preserved
    listed_names = {x["filename"] for x in listed}
    assert "SOW_draft_v5.pdf" in listed_names
    assert "SOW_draft_v6.pdf" in listed_names


def test_timeline_shows_multiple_sow_generated_events(s):
    """Regression: Honda timeline should show >= 2 sow_generated events."""
    r = s.get(f"{BASE_URL}/api/clients/honda/timeline", timeout=15)
    assert r.status_code == 200
    sow_events = [e for e in r.json()["events"] if e["type"] == "sow_generated"]
    assert len(sow_events) >= 2, f"Got only {len(sow_events)} sow_generated events"


# --- Create new client + docs upload -------------------------------------
def test_create_client_and_upload_doc(s):
    cname = f"acme-{int(time.time())}"
    r = s.post(f"{BASE_URL}/api/clients", json={"name": cname}, timeout=15)
    assert r.status_code == 200
    j = r.json()
    assert j["name"] == cname

    # Timeline should contain client_created
    tr = s.get(f"{BASE_URL}/api/clients/{cname}/timeline", timeout=15)
    assert tr.status_code == 200
    types = {e["type"] for e in tr.json()["events"]}
    assert "client_created" in types

    # Upload a doc
    files = {"file": ("test_brief.txt", io.BytesIO(b"hello world brief"), "text/plain")}
    ur = s.post(f"{BASE_URL}/api/clients/{cname}/docs", files=files, timeout=20)
    assert ur.status_code == 200
    assert ur.json()["filename"] == "test_brief.txt"

    tr2 = s.get(f"{BASE_URL}/api/clients/{cname}/timeline", timeout=15)
    types2 = [e["type"] for e in tr2.json()["events"]]
    assert "doc_added" in types2
