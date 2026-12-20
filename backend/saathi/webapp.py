"""Serves the web pages (family dashboard, phone page) from the same function as the API."""
from __future__ import annotations

import mimetypes
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
PAGES = {"/": "index.html", "/demo": "demo.html", "/family": "family.html", "/phone": "phone.html"}


def serve(path: str) -> tuple[int, str, bytes]:
    name = PAGES.get(path.rstrip("/") or "/")
    if name is None and path.startswith("/static/"):
        name = path[len("/static/"):]
    if not name:
        return 404, "text/plain", b"not found"
    target = (WEB_DIR / name).resolve()
    if WEB_DIR not in target.parents or not target.is_file():
        return 404, "text/plain", b"not found"
    ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
    if ctype.startswith("text/") or ctype in ("application/javascript",):
        ctype += "; charset=utf-8"
    return 200, ctype, target.read_bytes()
