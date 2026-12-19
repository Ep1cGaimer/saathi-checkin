"""Languages Saathi can speak and hear.

Amazon Polly speaks Hindi and Indian English (voice Kajal, neural engine).
Amazon Transcribe listens to both. Polly has no Malayalam voice yet, so
Malayalam is not offered for the spoken call.
"""

LANGUAGES = {
    "hi-IN": {"label": "हिन्दी (Hindi)", "polly_voice": "Kajal", "polly_lang": "hi-IN", "transcribe": "hi-IN"},
    "en-IN": {"label": "English (India)", "polly_voice": "Kajal", "polly_lang": "en-IN", "transcribe": "en-IN"},
}

DEFAULT_LANGUAGE = "hi-IN"


def get(code: str) -> dict:
    return LANGUAGES.get(code, LANGUAGES[DEFAULT_LANGUAGE])
