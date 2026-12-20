"""End-to-end check-in in mock mode: the same steps Step Functions runs in AWS."""
import time

import pytest

from saathi import api, config, store
from saathi.prescription import SAMPLE_LINES


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setenv("RING_TIMEOUT_SECONDS", "2")
    monkeypatch.setenv("MAX_ATTEMPTS", "2")
    config.reload()
    store.set_repo(None)
    yield
    store.set_repo(None)


def call(method, path, body=None):
    status, payload = api.dispatch(method, path, body)
    assert status == 200, payload
    return payload


def wait_for(checkin_id, statuses, timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        c = call("GET", f"/checkins/{checkin_id}")
        if c["status"] in statuses:
            return c
        time.sleep(0.1)
    raise AssertionError(f"still {c['status']}")


def setup_elder(confirm=True):
    elder = call("POST", "/elders", {"name": "Kamala Devi", "call_name": "Kamala ji", "language": "hi-IN"})
    up = call("POST", f"/elders/{elder['id']}/prescription-upload", {"content_type": "image/png"})
    from saathi import blobs
    blobs.put_bytes(up["key"], b"fake-png", "image/png")
    schedule = call("POST", f"/elders/{elder['id']}/prescription", {"key": up["key"]})
    assert schedule["ocr_lines"] == SAMPLE_LINES and len(schedule["medicines"]) == 4
    if confirm:
        call("PUT", f"/elders/{elder['id']}/schedule", {"medicines": schedule["medicines"]})
    return elder


def test_draft_is_never_spoken():
    elder = setup_elder(confirm=False)
    c = call("POST", f"/elders/{elder['id']}/checkins", {"slot": "night"})
    ringing = wait_for(c["id"], {"ringing"})
    assert "Metformin" not in ringing["greeting_text"]
    call("POST", f"/checkins/{c['id']}/reply", {"text": "I am fine"})
    wait_for(c["id"], {"ok", "family_alerted"})


def test_answered_and_fine():
    elder = setup_elder()
    c = call("POST", f"/elders/{elder['id']}/checkins", {"slot": "night"})
    ringing = wait_for(c["id"], {"ringing"})
    assert "Metformin" in ringing["greeting_text"] and "रात" in ringing["greeting_text"]
    assert call("GET", f"/elders/{elder['id']}/ringing")["checkin"]["id"] == c["id"]
    call("POST", f"/checkins/{c['id']}/reply", {"text": "मैं ठीक हूँ, दवा ले ली"})
    done = wait_for(c["id"], {"ok", "family_alerted"})
    assert done["status"] == "ok"
    assert call("GET", f"/elders/{elder['id']}")["alerts"] == []


def test_unwell_reply_alerts_family():
    elder = setup_elder()
    c = call("POST", f"/elders/{elder['id']}/checkins", {"slot": "morning"})
    wait_for(c["id"], {"ringing"})
    call("POST", f"/checkins/{c['id']}/reply", {"text": "bahut chakkar aa raha hai, dawai nahi li"})
    done = wait_for(c["id"], {"ok", "family_alerted"})
    assert done["status"] == "family_alerted"
    alerts = call("GET", f"/elders/{elder['id']}")["alerts"]
    assert alerts[0]["reason"] == "concern" and "chakkar" in alerts[0]["message"]


def test_no_answer_calls_twice_then_alerts():
    elder = setup_elder()
    c = call("POST", f"/elders/{elder['id']}/checkins", {"slot": "morning"})
    done = wait_for(c["id"], {"family_alerted"}, timeout=20)
    assert done["attempt"] == 2 and "फिर से" in done["greeting_text"]
    alerts = call("GET", f"/elders/{elder['id']}")["alerts"]
    assert alerts[0]["reason"] == "no_answer"


def test_late_reply_is_refused():
    elder = setup_elder()
    c = call("POST", f"/elders/{elder['id']}/checkins", {"slot": "morning"})
    wait_for(c["id"], {"family_alerted"}, timeout=20)
    status, body = api.dispatch("POST", f"/checkins/{c['id']}/reply", {"text": "hello"})
    assert status == 409


def test_unavailable_transcription_preserves_recording(monkeypatch):
    from botocore.exceptions import ClientError
    from saathi import steps

    def unavailable(*args):
        raise ClientError({"Error": {"Code": "SubscriptionRequiredException"}}, "StartTranscriptionJob")

    monkeypatch.setattr(steps.voice, "start_transcription", unavailable)
    store.repo().put_checkin({"id": "demo", "elder_id": "e", "created_at": "now"})
    state = steps.start_transcribe({"checkin_id": "demo", "reply": {"audio_key": "demo.webm"}})
    assert state["transcript_ready"]
    result = steps.assess(state)["assessment"]
    assert result["source"] == "audio_review" and result["level"] == "concern"
    assert store.repo().get_checkin("demo")["reply_key"] == "demo.webm"
