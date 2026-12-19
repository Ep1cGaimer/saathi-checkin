"""Decide whether a reply means the person is fine, needs a look, or needs help now.

AWS mode asks Amazon Bedrock; the keyword rules are the fallback and the
mock-mode path. Rules can only raise the level the model gives, never lower
it, so a clear "chest pain" is never missed because of a model slip.
"""
from __future__ import annotations

import re

from . import config, llm

URGENT = [
    "chest pain", "can't breathe", "cannot breathe", "breathless", "fell", "fallen", "unconscious",
    "help me", "seene mein dard", "saans", "gir gay", "behosh", "bachao",
    "सीने", "सांस", "साँस", "गिर", "बेहोश", "बचाओ",
]
CONCERN = [
    "dizzy", "fever", "cough", "pain", "weak", "not well", "not feeling well", "unwell", "cold",
    "chakkar", "bukhar", "khansi", "dard", "kamzori", "theek nahi",
    "चक्कर", "बुखार", "खांसी", "खाँसी", "दर्द", "कमजोरी", "कमज़ोरी", "ठीक नहीं", "ठंड लग",
]
MISSED = [
    "didn't take", "did not take", "forgot", "haven't taken", "not taken", "ran out", "finished",
    "nahi li", "bhool", "khatam",
    "नहीं ली", "नहीं खाई", "भूल", "खत्म", "ख़त्म",
]
TOOK = ["took", "taken", "have taken", "le li", "kha li", "ले ली", "ली है", "खा ली", "खा लिया", "ले लिया"]

LEVELS = ["ok", "concern", "urgent"]


def _has(text: str, words: list[str]) -> list[str]:
    t = text.lower()
    return [w for w in words if re.search(rf"(?<!\w){re.escape(w)}", t)]


def assess_rules(text: str, meds_due: list[dict]) -> dict:
    urgent, concern, missed, took = _has(text, URGENT), _has(text, CONCERN), _has(text, MISSED), _has(text, TOOK)
    if not text.strip():
        return {"level": "concern", "took_medicine": "unclear", "reason": "empty reply",
                "summary": "The reply was silent or could not be heard."}
    level = "urgent" if urgent else "concern" if concern else "ok"
    if missed:
        took_medicine = "no"
    elif took:
        took_medicine = "yes"
    else:
        took_medicine = "unclear" if meds_due else "n/a"
    if took_medicine == "no" and level == "ok":
        level = "concern"
    words = urgent + concern + missed
    reason = ("heard: " + ", ".join(words)) if words else "no warning words heard"
    return {"level": level, "took_medicine": took_medicine, "reason": reason,
            "summary": f"Rule check: {reason}."}


SYSTEM_PROMPT = """You check on an elderly person who lives alone in India during a cold wave.
You get the transcript of their spoken reply (Hindi or English) to a daily check-in call, and the medicines that were due.
Return ONLY JSON: {"level": "ok"|"concern"|"urgent", "took_medicine": "yes"|"no"|"unclear"|"n/a",
"reason": short English phrase, "summary": one plain English sentence for their family}.
urgent = chest pain, trouble breathing, a fall, confusion, fainting, asking for help.
concern = feeling unwell, fever, dizziness, very cold, missed or ran out of medicine, sad or lonely, unclear reply.
ok = says they are fine and (if medicine was due) took it. When unsure, choose the higher level."""


def assess(text: str, meds_due: list[dict]) -> dict:
    rules = assess_rules(text, meds_due)
    if config.settings.is_mock:
        return {**rules, "source": "rules"}
    try:
        meds = ", ".join(f"{m['name']} {m.get('strength', '')}".strip() for m in meds_due) or "none"
        reply = llm.converse(SYSTEM_PROMPT, f"Medicines due now: {meds}\nTranscript: {text}", max_tokens=300)
        model = llm.extract_json(reply)
        level = model.get("level") if model.get("level") in LEVELS else "concern"
        if LEVELS.index(rules["level"]) > LEVELS.index(level):
            level = rules["level"]
        return {"level": level, "took_medicine": model.get("took_medicine", rules["took_medicine"]),
                "reason": model.get("reason", rules["reason"]), "summary": model.get("summary", ""),
                "source": "bedrock"}
    except Exception as exc:
        print(f"bedrock assess failed, using rules: {exc!r}")
        return {**rules, "source": "rules"}
