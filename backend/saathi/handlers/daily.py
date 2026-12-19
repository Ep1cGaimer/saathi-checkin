"""EventBridge Scheduler entry point: start the daily check-in for every elder."""
from saathi import api, store


def handler(event, _context):
    started = []
    for elder in store.repo().list_elders():
        status, body = api.dispatch("POST", f"/elders/{elder['id']}/checkins",
                                    {"slot": (event or {}).get("slot")} if (event or {}).get("slot") else {},
                                    headers={"x-saathi-token": api.config.settings.api_token})
        if status == 200:
            started.append(body["id"])
    return {"started": started}
