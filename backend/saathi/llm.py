"""Small wrapper around the Amazon Bedrock Converse API."""
from __future__ import annotations

import json
import re

from . import config


def converse(system: str, user: str, max_tokens: int = 800, *, image: bytes | None = None) -> str:
    import boto3
    s = config.settings
    client = boto3.client("bedrock-runtime", region_name=s.region)
    content = [{"text": user}]
    if image is not None:
        fmt = "png" if image.startswith(b"\x89PNG") else "jpeg"
        content.append({"image": {"format": fmt, "source": {"bytes": image}}})
    res = client.converse(
        modelId=s.bedrock_model_id,
        system=[{"text": system}],
        messages=[{"role": "user", "content": content}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
    )
    parts = res["output"]["message"]["content"]
    return "".join(p.get("text", "") for p in parts)


def extract_json(text: str) -> dict:
    """Pull the first JSON object out of a model reply (tolerates ``` fences)."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fenced:
        return json.loads(fenced.group(1))
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in model reply")
    return json.loads(text[start:end + 1])
