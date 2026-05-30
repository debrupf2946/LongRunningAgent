"""SOW Copilot — iteration 2 integration tests.

Covers the NEW real-Recall.ai code paths added in iteration 2:
- POST /api/clients/honda/meetings/start with a Google Meet URL should now
  return simulated:false and a real Recall.ai bot_id (UUID-shaped).
- The background _watch_and_process polling task should mark a meeting
  dispatched to a fake meet URL as stage='error' / status='error' within
  ~60-90s (since the test URL doesn't exist, Recall reports fatal/call_ended).
- POST /api/webhook/recall accepts a bot.done payload and returns 200.
- POST /api/clients/{name}/meetings/{id}/reprocess returns 200 for an
  existing meeting.
"""
from __future__ import annotations

import os
import re
import time

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    try:
        with open("/app/frontend/.env") as fh:
            for line in fh:
                if line.startswith("REACT_APP_BACKEND_URL="):
                    BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
                    break
    except Exception:
        pass
assert BASE_URL, "REACT_APP_BACKEND_URL must be set"


UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


@pytest.fixture(scope="module")
def s():
    return requests.Session()


@pytest.fixture(scope="module")
def real_meeting(s):
    """Dispatch a real Recall.ai bot once and reuse the meeting id across tests.

    Use a unique meeting_url per test run because Recall.ai rejects (HTTP 400)
    a second create-bot call for a URL that already has an active bot — which
    would silently flip the server to the simulated fallback path.
    """
    unique_url = f"https://meet.google.com/test-real-{int(time.time())}"
    r = s.post(
        f"{BASE_URL}/api/clients/honda/meetings/start",
        json={"meeting_url": unique_url},
        timeout=30,
    )
    assert r.status_code == 200, r.text
    return r.json()


# --- Real Recall.ai create-bot --------------------------------------------
def test_start_meeting_returns_real_bot(real_meeting):
    j = real_meeting
    # simulated flag should be False because Recall key is valid
    assert j.get("simulated") is False, (
        f"Expected simulated=false (real Recall path), got {j}"
    )
    assert j.get("stage") == "joining"
    assert j.get("status") == "in_progress"
    bot_id = j.get("bot_id")
    assert bot_id, "bot_id missing from start_meeting response"
    assert not bot_id.startswith("sim_"), (
        f"bot_id looks like a simulated id: {bot_id}"
    )
    assert UUID_RE.match(bot_id), f"bot_id is not UUID-shaped: {bot_id}"


# --- Watch-and-process polling marks fake URL as error -------------------
def test_watch_and_process_marks_fake_url_as_error(s, real_meeting):
    """The asyncio watcher should observe Recall reporting 'fatal' or
    'call_ended' for a non-existent Google Meet URL within ~90s and
    flip the meeting to stage=error / status=error.
    """
    mid = real_meeting["id"]
    deadline = time.time() + 300  # 5 minutes max (Recall takes ~1-3 min to give up on a fake URL)
    last_payload = None
    while time.time() < deadline:
        r = s.get(
            f"{BASE_URL}/api/clients/honda/meetings/{mid}/status", timeout=15
        )
        assert r.status_code == 200
        body = r.json()
        last_payload = body
        if body.get("stage") == "error" or body.get("status") == "error":
            break
        time.sleep(8)
    assert last_payload is not None
    assert last_payload.get("stage") == "error" or last_payload.get(
        "status"
    ) == "error", (
        f"Expected meeting to be marked error within 120s; last status: {last_payload}"
    )
    meta = last_payload.get("meta") or {}
    # Should also have an error message attached
    assert meta.get("error"), f"Expected meta.error to be set, got: {meta}"


# --- Webhook handler ------------------------------------------------------
def test_webhook_recall_returns_200(s):
    payload = {
        "event": "bot.done",
        "data": {"bot": {"id": "fake-bot-id-does-not-exist"}},
    }
    r = s.post(f"{BASE_URL}/api/webhook/recall", json=payload, timeout=15)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j.get("ok") is True


def test_webhook_recall_accepts_empty_payload(s):
    """Webhook should gracefully accept arbitrary payloads (no 500)."""
    r = s.post(f"{BASE_URL}/api/webhook/recall", json={}, timeout=15)
    assert r.status_code == 200
    assert r.json().get("ok") is True


# --- Reprocess existing meeting ------------------------------------------
def test_reprocess_existing_meeting(s):
    # Use the existing seed meeting which has all assets on disk
    mid = "2026-01-19__design-review"
    r = s.post(
        f"{BASE_URL}/api/clients/honda/meetings/{mid}/reprocess", timeout=15
    )
    assert r.status_code == 200, r.text
    j = r.json()
    assert j.get("ok") is True
    assert mid in (j.get("processing") or "")


def test_reprocess_unknown_meeting_returns_404(s):
    r = s.post(
        f"{BASE_URL}/api/clients/honda/meetings/does-not-exist/reprocess",
        timeout=15,
    )
    assert r.status_code == 404


# --- Regression: chat + SOW still work with real Emergent LLM key --------
def test_chat_pricing_question_regression(s):
    r = s.post(
        f"{BASE_URL}/api/clients/honda/chat",
        json={"message": "What did we decide about pricing?"},
        timeout=120,
    )
    assert r.status_code == 200
    j = r.json()
    assert isinstance(j.get("reply"), str) and len(j["reply"]) > 20
    assert "citations" in j


def test_chat_generate_sow_regression(s):
    r = s.post(
        f"{BASE_URL}/api/clients/honda/chat",
        json={"message": "Generate SOW"},
        timeout=240,
    )
    assert r.status_code == 200
    j = r.json()
    assert j.get("sow_generated") is True
    url = j["sow"]["download_url"]
    full = BASE_URL + url if url.startswith("/") else url
    r2 = s.get(full, timeout=30)
    assert r2.status_code == 200
    assert r2.headers.get("content-type", "").startswith("application/pdf")
    assert r2.content[:4] == b"%PDF"
    assert len(r2.content) > 1024
