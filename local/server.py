"""Run Saathi on your laptop.

    python local/server.py            # mock mode: no AWS account needed
    SAATHI_MODE=aws ... python local/server.py   # same pages, real AWS services (see README)

Open http://localhost:8000/family and http://localhost:8000/phone side by side.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

PORT = int(os.environ.get("PORT", "8000"))
os.environ.setdefault("SAATHI_LOCAL_BASE_URL", f"http://localhost:{PORT}")
os.environ.setdefault("RING_TIMEOUT_SECONDS", "60")

from fastapi import FastAPI, Request, Response  # noqa: E402

from saathi import api, blobs, config, webapp  # noqa: E402

app = FastAPI(title="Saathi (local)")


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT"])
async def api_route(path: str, request: Request):
    raw = await request.body()
    try:
        body = (await request.json()) if raw else {}
    except ValueError:
        return Response('{"error": "body must be JSON"}', status_code=400, media_type="application/json")
    status, payload = api.dispatch(request.method, "/" + path, body, dict(request.headers))
    import json
    return Response(json.dumps(payload), status_code=status, media_type="application/json")


@app.put("/blob/{key:path}")
async def put_blob(key: str, request: Request):
    if not config.settings.is_mock or ".." in key:
        return Response(status_code=404)
    blobs.put_bytes(key, await request.body(), request.headers.get("content-type", ""))
    return Response(status_code=200)


@app.get("/blob/{key:path}")
async def get_blob(key: str):
    if not config.settings.is_mock or ".." in key or not blobs.exists(key):
        return Response(status_code=404)
    import mimetypes
    return Response(blobs.get_bytes(key), media_type=mimetypes.guess_type(key)[0] or "application/octet-stream")


@app.get("/{path:path}")
async def pages(path: str):
    status, ctype, data = webapp.serve("/" + path)
    return Response(data, status_code=status, media_type=ctype.split(";")[0])


if __name__ == "__main__":
    import uvicorn
    print(f"Saathi running in {config.settings.mode} mode on http://localhost:{PORT}")
    uvicorn.run(app, host="0.0.0.0", port=PORT)
