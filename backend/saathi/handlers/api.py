"""API Gateway (HTTP API, payload v2) entry point: /api/* is the JSON API, everything else is a web page."""
import base64
import json

from saathi import api, webapp

CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "content-type,x-saathi-token",
    "Access-Control-Allow-Methods": "GET,POST,PUT,OPTIONS",
}


def handler(event, _context):
    method = event["requestContext"]["http"]["method"]
    path = event.get("rawPath", "/")
    if method == "OPTIONS":
        return {"statusCode": 204, "headers": CORS, "body": ""}
    if not path.startswith("/api/"):
        status, ctype, data = webapp.serve(path)
        if ctype.startswith(("text/", "application/javascript")):
            return {"statusCode": status, "headers": {"Content-Type": ctype}, "body": data.decode()}
        return {"statusCode": status, "headers": {"Content-Type": ctype},
                "body": base64.b64encode(data).decode(), "isBase64Encoded": True}
    raw = event.get("body") or ""
    if event.get("isBase64Encoded") and raw:
        raw = base64.b64decode(raw).decode()
    try:
        body = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return {"statusCode": 400, "headers": CORS, "body": json.dumps({"error": "body must be JSON"})}
    status, payload = api.dispatch(method, path[len("/api"):], body, event.get("headers"))
    return {"statusCode": status, "headers": {**CORS, "Content-Type": "application/json"},
            "body": json.dumps(payload)}
