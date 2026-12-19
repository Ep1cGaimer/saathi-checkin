"""The spoken side of a check-in.

Amazon Polly reads the greeting aloud; Amazon Transcribe turns the recorded
reply back into text. In mock mode the phone page uses the browser's own
speech instead and the reply arrives as typed text.
"""
from __future__ import annotations

import json

from . import blobs, config, languages

SLOT_WORDS = {
    "hi-IN": {"morning": "सुबह", "afternoon": "दोपहर", "night": "रात"},
    "en-IN": {"morning": "morning", "afternoon": "afternoon", "night": "night"},
}
FOOD_WORDS = {
    "hi-IN": {"after food": "खाने के बाद", "before food": "खाने से पहले", "": ""},
    "en-IN": {"after food": "after food", "before food": "before food", "": ""},
}


def _med_phrase(lang: str, med: dict) -> str:
    food = FOOD_WORDS.get(lang, FOOD_WORDS["en-IN"]).get(med.get("food", ""), "")
    bits = [med["name"], med.get("strength", ""), food]
    return " ".join(b for b in bits if b)


def greeting_text(elder: dict, meds_due: list[dict], slot: str, attempt: int) -> str:
    lang = elder.get("language", languages.DEFAULT_LANGUAGE)
    name = elder.get("call_name") or elder.get("name", "")
    if lang == "hi-IN":
        slot_word = SLOT_WORDS["hi-IN"][slot]
        opener = (f"नमस्ते {name}, मैं साथी फिर से बोल रही हूँ।" if attempt > 1
                  else f"नमस्ते {name}, मैं साथी बोल रही हूँ।")
        parts = [opener, "आज बहुत ठंड है, आपकी तबियत कैसी है?"]
        if meds_due:
            meds = "; ".join(_med_phrase(lang, m) for m in meds_due)
            parts.append(f"{slot_word} की दवा का समय है: {meds}।")
            parts.append("बीप के बाद बताइए कि आपकी तबियत कैसी है और दवा ली या नहीं।")
        else:
            parts.append("बीप के बाद बताइए कि आपकी तबियत कैसी है।")
        return " ".join(parts)
    opener = (f"Hello {name}, this is Saathi calling again." if attempt > 1
              else f"Hello {name}, this is Saathi.")
    parts = [opener, "It is very cold today. How are you feeling?"]
    if meds_due:
        meds = "; ".join(_med_phrase("en-IN", m) for m in meds_due)
        parts.append(f"It is time for your {slot} medicine: {meds}.")
        parts.append("After the beep, tell me how you feel and whether you took your medicine.")
    else:
        parts.append("After the beep, tell me how you feel.")
    return " ".join(parts)


def synthesize(text: str, lang: str, key: str) -> str | None:
    """Speak the text with Polly and store the mp3. Returns the blob key, or None in mock mode."""
    if config.settings.is_mock:
        return None
    import boto3
    info = languages.get(lang)
    polly = boto3.client("polly", region_name=config.settings.region)
    res = polly.synthesize_speech(
        Engine="neural", VoiceId=info["polly_voice"], LanguageCode=info["polly_lang"],
        OutputFormat="mp3", Text=text,
    )
    blobs.put_bytes(key, res["AudioStream"].read(), "audio/mpeg")
    return key


def media_format(key: str) -> str:
    ext = key.rsplit(".", 1)[-1].lower()
    return {"weba": "webm", "oga": "ogg", "mpeg": "mp3"}.get(ext, ext)


def start_transcription(job_name: str, audio_key: str, lang: str, out_key: str) -> None:
    import boto3
    s = config.settings
    boto3.client("transcribe", region_name=s.region).start_transcription_job(
        TranscriptionJobName=job_name,
        LanguageCode=languages.get(lang)["transcribe"],
        Media={"MediaFileUri": blobs.s3_uri(audio_key)},
        MediaFormat=media_format(audio_key),
        OutputBucketName=s.bucket_name,
        OutputKey=out_key,
    )


def check_transcription(job_name: str, out_key: str) -> dict:
    """Returns {"status": IN_PROGRESS|COMPLETED|FAILED, "text": str}."""
    import boto3
    job = boto3.client("transcribe", region_name=config.settings.region).get_transcription_job(
        TranscriptionJobName=job_name)["TranscriptionJob"]
    status = job["TranscriptionJobStatus"]
    if status != "COMPLETED":
        return {"status": "FAILED" if status == "FAILED" else "IN_PROGRESS", "text": "",
                "error": job.get("FailureReason", "")}
    data = json.loads(blobs.get_bytes(out_key))
    texts = [t["transcript"] for t in data["results"]["transcripts"]]
    return {"status": "COMPLETED", "text": " ".join(texts).strip()}
