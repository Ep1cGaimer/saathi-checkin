"""File storage: S3 in AWS mode, a local folder in mock mode.

Holds prescription photos, Polly greetings and recorded replies.
"""
from __future__ import annotations

import os
from pathlib import Path

from . import config

LOCAL_DIR = Path(os.environ.get("SAATHI_LOCAL_BLOBS", "/tmp/saathi-blobs"))
LOCAL_BASE_URL = os.environ.get("SAATHI_LOCAL_BASE_URL", "")


def _s3():
    import boto3
    from botocore.config import Config
    s = config.settings
    return boto3.client("s3", region_name=s.region,
                        config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))


def put_bytes(key: str, data: bytes, content_type: str) -> None:
    s = config.settings
    if s.is_mock:
        path = LOCAL_DIR / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return
    _s3().put_object(Bucket=s.bucket_name, Key=key, Body=data, ContentType=content_type)


def get_bytes(key: str) -> bytes:
    s = config.settings
    if s.is_mock:
        return (LOCAL_DIR / key).read_bytes()
    return _s3().get_object(Bucket=s.bucket_name, Key=key)["Body"].read()


def exists(key: str) -> bool:
    s = config.settings
    if s.is_mock:
        return (LOCAL_DIR / key).exists()
    try:
        _s3().head_object(Bucket=s.bucket_name, Key=key)
        return True
    except Exception:
        return False


def upload_url(key: str, content_type: str, expires: int = 600) -> str:
    """URL the browser can PUT a file to."""
    s = config.settings
    if s.is_mock:
        return f"{LOCAL_BASE_URL}/blob/{key}"
    return _s3().generate_presigned_url(
        "put_object",
        Params={"Bucket": s.bucket_name, "Key": key, "ContentType": content_type},
        ExpiresIn=expires,
    )


def download_url(key: str, expires: int = 3600) -> str:
    s = config.settings
    if s.is_mock:
        return f"{LOCAL_BASE_URL}/blob/{key}"
    return _s3().generate_presigned_url(
        "get_object", Params={"Bucket": s.bucket_name, "Key": key}, ExpiresIn=expires)


def s3_uri(key: str) -> str:
    return f"s3://{config.settings.bucket_name}/{key}"
