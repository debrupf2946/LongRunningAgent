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
