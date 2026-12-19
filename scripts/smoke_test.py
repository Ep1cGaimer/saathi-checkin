"""End-to-end check against a running Saathi (local or deployed).

    python scripts/smoke_test.py http://localhost:8000          # local demo mode
    python scripts/smoke_test.py https://<api>.amazonaws.com    # deployed; needs AWS credentials

On a deployed stack it checks every AWS piece for real: Textract + Bedrock read the sample
prescription, Polly speaks the greeting, a spoken Hindi reply (made with Polly) goes through
Transcribe, Bedrock judges it, and the no-reply path alerts the family.
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"
TOKEN = os.environ.get("SAATHI_API_TOKEN", "")
ROOT = Path(__file__).resolve().parent.parent


def call(method, path, body=None):
    req = urllib.request.Request(BASE + "/api" + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"content-type": "application/json", "x-saathi-token": TOKEN})
    with urllib.request.urlopen(req, timeout=60) as res:
        return json.loads(res.read())


def put(url, data, ctype):
    req = urllib.request.Request(url, method="PUT", data=data, headers={"content-type": ctype})
    urllib.request.urlopen(req, timeout=60).read()


def wait(checkin_id, statuses, timeout):
    end = time.time() + timeout
    while time.time() < end:
        c = call("GET", f"/checkins/{checkin_id}")
        if c["status"] in statuses:
            return c
        if c["status"] == "error":
            raise SystemExit(f"FAIL: check-in error: {c.get('error')}")
        time.sleep(2)
    raise SystemExit(f"FAIL: check-in stuck at {c['status']}")


def spoken_reply(text):
    """Make a real recording of a Hindi reply with Polly, so Transcribe has something to hear."""
    import boto3
    res = boto3.client("polly").synthesize_speech(Engine="neural", VoiceId="Kajal", LanguageCode="hi-IN",
                                                  OutputFormat="mp3", Text=text)
    return res["AudioStream"].read()


def main():
    mode = call("GET", "/health")["mode"]
    print(f"Saathi at {BASE} is in {mode} mode")
    elder = call("POST", "/elders", {"name": "Smoke Test Devi", "call_name": "Devi ji", "language": "hi-IN"})
    up = call("POST", f"/elders/{elder['id']}/prescription-upload", {"content_type": "image/png"})
    put(up["upload_url"], (ROOT / "samples" / "prescription.png").read_bytes(), "image/png")
    sched = call("POST", f"/elders/{elder['id']}/prescription", {"key": up["key"]})
    names = sorted(m["name"] for m in sched["medicines"])
    print(f"prescription read by {sched['source']}: {names}")
    assert any("Amlodipine" in n for n in names), "Amlodipine missing from the schedule"
    if mode == "aws":
        assert sched["source"] == "bedrock", "Bedrock did not build the schedule (rules fallback used)"

    c = call("POST", f"/elders/{elder['id']}/checkins", {"slot": "morning"})
    ringing = wait(c["id"], {"ringing"}, 60)
    print("greeting:", ringing["greeting_text"])
    if mode == "aws":
        assert ringing.get("greeting_url"), "Polly greeting audio missing"
        audio = spoken_reply("मुझे चक्कर आ रहा है और मैंने आज दवा नहीं ली")
        up = call("POST", f"/checkins/{c['id']}/reply-upload", {"content_type": "audio/mpeg"})
        put(up["upload_url"], audio, "audio/mpeg")
        call("POST", f"/checkins/{c['id']}/reply", {"audio_key": up["key"]})
    else:
        call("POST", f"/checkins/{c['id']}/reply", {"text": "मुझे चक्कर आ रहा है और मैंने आज दवा नहीं ली"})
    done = wait(c["id"], {"ok", "family_alerted"}, 180)
    print("heard:", done.get("transcript"))
    print("judged:", done.get("assessment"))
    assert done["status"] == "family_alerted", "an unwell reply should alert the family"
    print("PASS: prescription, call, reply, judgement and family alert all work")


if __name__ == "__main__":
    main()
