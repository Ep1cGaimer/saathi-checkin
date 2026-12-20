"""HTTP API, written once and served two ways: by API Gateway + Lambda
(saathi.handlers.api) and by the local FastAPI server (local/server.py)."""
from __future__ import annotations

from datetime import datetime
import re
import uuid

from . import blobs, clock, config, languages, orchestrator, prescription, steps, store

ALLOWED_IMAGE = {"image/jpeg": "jpg", "image/png": "png"}
ALLOWED_AUDIO = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "m4a", "audio/mpeg": "mp3",
                 "audio/wav": "wav"}


class HttpError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


ROUTES: list[tuple[str, re.Pattern, callable]] = []


def route(method: str, pattern: str):
    regex = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[A-Za-z0-9_-]+)", pattern) + "$")

    def deco(fn):
        ROUTES.append((method, regex, fn))
        return fn
    return deco


def dispatch(method: str, path: str, body: dict | None, headers: dict | None = None) -> tuple[int, dict]:
    token = config.settings.api_token
    if token and method != "OPTIONS":
        got = {k.lower(): v for k, v in (headers or {}).items()}.get("x-saathi-token")
        if got != token:
            return 401, {"error": "missing or wrong x-saathi-token"}
    for m, regex, fn in ROUTES:
        match = regex.match(path)
        if m == method and match:
            try:
                return 200, fn(body or {}, **match.groupdict())
            except HttpError as e:
                return e.status, {"error": e.message}
    return 404, {"error": f"no route for {method} {path}"}


def _elder_or_404(elder_id: str) -> dict:
    elder = store.repo().get_elder(elder_id)
    if elder is None:
        raise HttpError(404, "elder not found")
    return elder


def _checkin_or_404(checkin_id: str) -> dict:
    c = store.repo().get_checkin(checkin_id)
    if c is None:
        raise HttpError(404, "check-in not found")
    return c


def _public_checkin(c: dict) -> dict:
    out = {k: v for k, v in c.items() if k != "task_token"}
    out["greeting_url"] = steps.greeting_url(c)
    if c.get("reply_key"):
        out["reply_url"] = blobs.download_url(c["reply_key"])
    return out


@route("GET", "/health")
def health(_body):
    return {"ok": True, "mode": config.settings.mode}


@route("GET", "/languages")
def list_languages(_body):
    return {"languages": [{"code": k, "label": v["label"]} for k, v in languages.LANGUAGES.items()]}


@route("GET", "/elders")
def list_elders(_body):
    return {"elders": store.repo().list_elders()}


@route("POST", "/elders")
def create_elder(body):
    name = (body.get("name") or "").strip()
    if not name:
        raise HttpError(400, "name is required")
    lang = body.get("language") or languages.DEFAULT_LANGUAGE
    if lang not in languages.LANGUAGES:
        raise HttpError(400, f"language must be one of {list(languages.LANGUAGES)}")
    elder = {
        "id": uuid.uuid4().hex[:10],
        "name": name,
        "call_name": (body.get("call_name") or name).strip(),
        "language": lang,
        "family_name": (body.get("family_name") or "").strip(),
        "checkin_time": body.get("checkin_time") or "09:30",
        "created_at": clock.now_iso(),
    }
    store.repo().put_elder(elder)
    return elder


@route("GET", "/elders/{elder_id}")
def get_elder(_body, elder_id):
    repo = store.repo()
    elder = _elder_or_404(elder_id)
    return {
        "elder": elder,
        "schedule": repo.get_schedule(elder_id),
        "checkins": [_public_checkin(c) for c in repo.list_checkins(elder_id, 10)],
        "alerts": repo.list_alerts(elder_id, 10),
    }


@route("POST", "/elders/{elder_id}/prescription-upload")
def prescription_upload(body, elder_id):
    _elder_or_404(elder_id)
    ctype = body.get("content_type", "image/jpeg")
    if ctype not in ALLOWED_IMAGE:
        raise HttpError(400, "upload a JPEG or PNG photo")
    key = f"prescriptions/{elder_id}/{uuid.uuid4().hex[:8]}.{ALLOWED_IMAGE[ctype]}"
    return {"key": key, "upload_url": blobs.upload_url(key, ctype), "content_type": ctype}


@route("POST", "/elders/{elder_id}/prescription")
def read_prescription(body, elder_id):
    _elder_or_404(elder_id)
    key = body.get("key", "")
    if not key.startswith(f"prescriptions/{elder_id}/"):
        raise HttpError(400, "unknown prescription key")
    if not blobs.exists(key):
        raise HttpError(400, "the photo hasn't finished uploading")
    schedule = prescription.build_schedule(blobs.get_bytes(key), key)
    store.repo().put_schedule(elder_id, schedule)
    return schedule


@route("PUT", "/elders/{elder_id}/schedule")
def save_schedule(body, elder_id):
    _elder_or_404(elder_id)
    meds = body.get("medicines")
    if not isinstance(meds, list):
        raise HttpError(400, "medicines must be a list")
    current = store.repo().get_schedule(elder_id) or {}
    clean = []
    for m in meds:
        name = str(m.get("name", "")).strip()
        if not name:
            continue
        times = [t for t in m.get("times", []) if t in prescription.SLOTS] or ["morning"]
        clean.append({"name": name, "strength": str(m.get("strength", "")), "form": m.get("form", "tablet"),
                      "times": times, "weekly_on": m.get("weekly_on") or None, "food": m.get("food", ""),
                      "duration_days": m.get("duration_days"), "needs_review": False})
    schedule = {**current, "medicines": clean, "confirmed": True, "updated_at": clock.now_iso()}
    store.repo().put_schedule(elder_id, schedule)
    return schedule


@route("POST", "/elders/{elder_id}/checkins")
def start_checkin(body, elder_id):
    _elder_or_404(elder_id)
    slot = body.get("slot")
    if slot and slot not in prescription.SLOTS:
        raise HttpError(400, "slot must be morning, afternoon or night")
    checkin = {"id": "c" + uuid.uuid4().hex[:11], "elder_id": elder_id, "created_at": clock.now_iso(),
               "status": "starting", "attempt": 1}
    store.repo().put_checkin(checkin)
    orchestrator.start(checkin, slot)
    return checkin


@route("GET", "/elders/{elder_id}/ringing")
def ringing(_body, elder_id):
    """What the elder's phone page polls: the call that is ringing right now, if any."""
    _elder_or_404(elder_id)
    for c in store.repo().list_checkins(elder_id, 3):
        if (c.get("status") == "ringing" and
                (clock.now_utc() - datetime.fromisoformat(c["ringing_at"])).total_seconds() < config.settings.ring_timeout_seconds):
            return {"checkin": _public_checkin(c)}
    return {"checkin": None}


@route("GET", "/checkins/{checkin_id}")
def get_checkin(_body, checkin_id):
    return _public_checkin(_checkin_or_404(checkin_id))


@route("POST", "/checkins/{checkin_id}/reply-upload")
def reply_upload(body, checkin_id):
    c = _checkin_or_404(checkin_id)
    ctype = (body.get("content_type") or "audio/webm").split(";")[0]
    if ctype not in ALLOWED_AUDIO:
        raise HttpError(400, f"unsupported audio type {ctype}")
    key = f"replies/{c['elder_id']}/{checkin_id}-{c.get('attempt', 1)}.{ALLOWED_AUDIO[ctype]}"
    return {"key": key, "upload_url": blobs.upload_url(key, ctype), "content_type": ctype}


@route("POST", "/checkins/{checkin_id}/reply")
def reply(body, checkin_id):
    c = _checkin_or_404(checkin_id)
    if c.get("status") != "ringing":
        raise HttpError(409, f"this call is no longer ringing (status {c.get('status')})")
    payload: dict = {}
    if body.get("audio_key"):
        if config.settings.is_mock:
            raise HttpError(400, "mock mode can't transcribe audio; send text instead")
        if not str(body["audio_key"]).startswith(f"replies/{c['elder_id']}/"):
            raise HttpError(400, "unknown audio key")
        payload["audio_key"] = body["audio_key"]
    elif isinstance(body.get("text"), str):
        payload["text"] = body["text"][:2000]
    else:
        raise HttpError(400, "send audio_key or text")
    if not orchestrator.deliver_reply(c, payload):
        raise HttpError(409, "the call stopped waiting for a reply")
    return {"ok": True}
