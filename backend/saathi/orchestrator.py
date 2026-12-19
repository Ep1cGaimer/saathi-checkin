"""Runs a check-in: AWS Step Functions in AWS mode, a background thread locally.

Both follow the same path:
  prepare_call -> ring (wait for reply, or time out)
     timeout -> no_answer -> retry? prepare_call : alert(no_answer)
     reply   -> start_transcribe -> check_transcribe (loop) -> assess
                -> ok? finish : alert(concern|urgent)
"""
from __future__ import annotations

import json
import threading
import time

from . import config, steps, store

_waiters: dict[str, tuple[threading.Event, dict]] = {}
_lock = threading.Lock()


def start(checkin: dict, slot: str | None = None) -> None:
    state = {"elder_id": checkin["elder_id"], "checkin_id": checkin["id"], "attempt": 1}
    if slot:
        state["slot"] = slot
    s = config.settings
    if s.is_mock or not s.state_machine_arn:
        threading.Thread(target=run_local, args=(state,), daemon=True).start()
        return
    import boto3
    res = boto3.client("stepfunctions", region_name=s.region).start_execution(
        stateMachineArn=s.state_machine_arn, name=checkin["id"], input=json.dumps(state))
    store.repo().update_checkin(checkin["id"], execution_arn=res["executionArn"])


def deliver_reply(checkin: dict, reply: dict) -> bool:
    """Hand the elder's reply to the waiting call. Returns False if nothing was waiting."""
    s = config.settings
    if s.is_mock or not s.state_machine_arn:
        with _lock:
            waiter = _waiters.get(checkin["id"])
        if not waiter:
            return False
        waiter[1].update(reply)
        waiter[0].set()
        return True
    token = checkin.get("task_token")
    if not token:
        return False
    import boto3
    sfn = boto3.client("stepfunctions", region_name=s.region)
    try:
        sfn.send_task_success(taskToken=token, output=json.dumps(reply))
    except (sfn.exceptions.TaskTimedOut, sfn.exceptions.InvalidToken, sfn.exceptions.TaskDoesNotExist):
        return False
    return True


def run_local(state: dict, poll_seconds: float = 3.0) -> dict:
    try:
        while True:
            state = steps.prepare_call(state)
            # Register the waiter before marking the call as ringing, so a fast reply is never lost.
            ev, box = threading.Event(), {}
            with _lock:
                _waiters[state["checkin_id"]] = (ev, box)
            steps.ring(state)
            got = ev.wait(state["ring_timeout"])
            with _lock:
                _waiters.pop(state["checkin_id"], None)
            if got:
                state["reply"] = dict(box)
                break
            state = steps.no_answer(state)
            if not state["retry"]:
                return steps.alert({**state, "alert_reason": "no_answer"})
        state = steps.start_transcribe(state)
        while not state["transcript_ready"]:
            time.sleep(poll_seconds)
            state = steps.check_transcribe(state)
        state = steps.assess(state)
        if state["assessment"]["level"] == "ok":
            return steps.finish(state)
        return steps.alert(state)
    except Exception as exc:  # surface failures on the dashboard instead of dying silently
        store.repo().update_checkin(state["checkin_id"], status="error", error=repr(exc))
        raise
