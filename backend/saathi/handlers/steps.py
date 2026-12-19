"""Step Functions task entry point: {"step": name, "state": {...}, "task_token"?: str}."""
from saathi import steps


def handler(event, _context):
    name = event["step"]
    state = event["state"]
    if name == "ring":
        return steps.ring(state, event.get("task_token"))
    if name == "alert" and event.get("reason"):
        state = {**state, "alert_reason": event["reason"]}
    return steps.STEPS[name](state)
