"""The steps of one check-in call.

Each function takes the running state (a dict) and returns the new state.
In AWS, the Step Functions state machine (statemachine/checkin.asl.json)
calls these through one Lambda; locally, saathi.orchestrator runs the same
functions in the same order.
"""
from __future__ import annotations

from . import assess as assess_mod
from . import blobs, clock, config, notify, prescription, store, voice

MAX_TRANSCRIBE_POLLS = 40


def prepare_call(state: dict) -> dict:
    repo = store.repo()
    elder = repo.get_elder(state["elder_id"])
    if elder is None:
        raise ValueError(f"unknown elder {state['elder_id']}")
    attempt = int(state.get("attempt", 1))
    ist = clock.now_ist()
    slot = state.get("slot") or prescription.slot_for_hour(ist.hour)
    schedule = repo.get_schedule(elder["id"]) or {}
    meds_due = prescription.due_now(schedule, slot, ist.strftime("%A")) if schedule.get("confirmed") else []
    text = voice.greeting_text(elder, meds_due, slot, attempt)
    lang = elder.get("language", "hi-IN")
    audio_key = voice.synthesize(text, lang, f"audio/{state['checkin_id']}/greeting-{attempt}.mp3")
    repo.update_checkin(state["checkin_id"], status="dialing", attempt=attempt, slot=slot,
                        meds_due=meds_due, greeting_text=text, greeting_key=audio_key, language=lang)
    return {**state, "attempt": attempt, "slot": slot, "language": lang,
            "ring_timeout": config.settings.ring_timeout_seconds}


def ring(state: dict, task_token: str | None = None) -> dict:
    """The phone page polls for a ringing check-in; the call waits here for a reply."""
    store.repo().update_checkin(state["checkin_id"], status="ringing", ringing_at=clock.now_iso(),
                                task_token=task_token)
    return state


def no_answer(state: dict) -> dict:
    attempt = int(state.get("attempt", 1))
    retry = attempt < config.settings.max_attempts
    store.repo().update_checkin(state["checkin_id"], status="no_answer", task_token=None)
    return {**state, "attempt": attempt + 1 if retry else attempt, "retry": retry}


def start_transcribe(state: dict) -> dict:
    reply = state.get("reply") or {}
    repo = store.repo()
    if reply.get("text") is not None and not reply.get("audio_key"):
        repo.update_checkin(state["checkin_id"], status="listening", task_token=None,
                            reply_text=reply["text"], answered_at=clock.now_iso())
        return {**state, "transcript": reply["text"], "transcript_ready": True}
    audio_key = reply["audio_key"]
    job = f"saathi-{state['checkin_id']}-{state.get('attempt', 1)}"
    out_key = f"transcripts/{state['checkin_id']}.json"
    repo.update_checkin(state["checkin_id"], status="listening", task_token=None,
                        reply_key=audio_key, answered_at=clock.now_iso())
    from botocore.exceptions import ClientError
    try:
        voice.start_transcription(job, audio_key, state.get("language", "hi-IN"), out_key)
    except ClientError as exc:
        return {**state, "transcribe_error": exc.response["Error"]["Code"],
                "transcript": "", "transcript_ready": True}
    return {**state, "transcribe_job": job, "transcript_key": out_key, "transcript_ready": False,
            "polls": 0}


def check_transcribe(state: dict) -> dict:
    res = voice.check_transcription(state["transcribe_job"], state["transcript_key"])
    polls = int(state.get("polls", 0)) + 1
    if res["status"] == "COMPLETED":
        return {**state, "transcript": res["text"], "transcript_ready": True, "polls": polls}
    if res["status"] == "FAILED" or polls >= MAX_TRANSCRIBE_POLLS:
        return {**state, "transcript": "", "transcript_ready": True, "polls": polls,
                "transcribe_error": res.get("error") or "timed out"}
    return {**state, "polls": polls}


def assess(state: dict) -> dict:
    checkin = store.repo().get_checkin(state["checkin_id"]) or {}
    if state.get("transcribe_error") or (checkin.get("reply_key") and not state.get("transcript", "").strip()):
        result = {"level": "concern", "source": "audio_review", "took_medicine": "unclear",
                  "summary": "No transcript available. Listen to the voice message and call back."}
    else:
        result = assess_mod.assess(state.get("transcript", ""), checkin.get("meds_due", []))
    store.repo().update_checkin(state["checkin_id"], transcript=state.get("transcript", ""),
                                assessment=result, status="assessed")
    return {**state, "assessment": result}


def alert(state: dict) -> dict:
    repo = store.repo()
    elder = repo.get_elder(state["elder_id"])
    reason = state.get("alert_reason") or state.get("assessment", {}).get("level", "concern")
    checkin = repo.get_checkin(state["checkin_id"])
    detail = state.get("assessment", {}).get("summary", "")
    if reason == "no_answer":
        detail = f"Saathi called {checkin.get('attempt', 1)} time(s) with no reply."
    a = notify.alert_family(elder, checkin, reason, detail)
    repo.update_checkin(state["checkin_id"], status="family_alerted", alert_id=a["id"],
                        finished_at=clock.now_iso())
    return {**state, "alert_id": a["id"]}


def finish(state: dict) -> dict:
    store.repo().update_checkin(state["checkin_id"], status="ok", finished_at=clock.now_iso())
    return state


STEPS = {
    "prepare_call": prepare_call,
    "no_answer": no_answer,
    "start_transcribe": start_transcribe,
    "check_transcribe": check_transcribe,
    "assess": assess,
    "alert": alert,
    "finish": finish,
}


def greeting_url(checkin: dict) -> str | None:
    key = checkin.get("greeting_key")
    return blobs.download_url(key) if key else None
