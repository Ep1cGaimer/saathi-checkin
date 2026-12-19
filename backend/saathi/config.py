"""Runtime settings, read from environment variables.

MODE=mock runs everything in-process with no AWS calls (for local dev and tests).
MODE=aws uses the real AWS services named below.
"""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    mode: str
    region: str
    table_name: str
    bucket_name: str
    state_machine_arn: str
    alert_topic_arn: str
    bedrock_model_id: str
    ring_timeout_seconds: int
    max_attempts: int
    api_token: str

    @property
    def is_mock(self) -> bool:
        return self.mode == "mock"


def load() -> Settings:
    return Settings(
        mode=os.environ.get("SAATHI_MODE", "mock"),
        region=os.environ.get("AWS_REGION", os.environ.get("SAATHI_REGION", "us-east-1")),
        table_name=os.environ.get("TABLE_NAME", "saathi"),
        bucket_name=os.environ.get("BUCKET_NAME", "saathi-local"),
        state_machine_arn=os.environ.get("STATE_MACHINE_ARN", ""),
        alert_topic_arn=os.environ.get("ALERT_TOPIC_ARN", ""),
        bedrock_model_id=os.environ.get("BEDROCK_MODEL_ID", "us.amazon.nova-lite-v1:0"),
        ring_timeout_seconds=int(os.environ.get("RING_TIMEOUT_SECONDS", "90")),
        max_attempts=int(os.environ.get("MAX_ATTEMPTS", "2")),
        api_token=os.environ.get("API_TOKEN", ""),
    )


settings = load()


def reload() -> Settings:
    global settings
    settings = load()
    return settings
