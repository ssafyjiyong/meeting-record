"""S3-backed storage for audio, transcripts, and session metadata.

We avoid a separate database: each session's state lives in a small JSON object
in S3 under ``sessions/{id}/meta.json``. This keeps the stack fully serverless
and cheap for low volume.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from ..config import settings
from .aws import s3


def audio_key(session_id: str, ext: str = "webm") -> str:
    return f"{settings.audio_prefix}{session_id}.{ext}"


def meta_key(session_id: str) -> str:
    return f"{settings.session_prefix}{session_id}/meta.json"


def transcribe_output_key(session_id: str) -> str:
    # Amazon Transcribe writes "<job-name>.json" under this prefix.
    return f"{settings.transcribe_prefix}{session_id}.json"


def s3_uri(key: str) -> str:
    return f"s3://{settings.media_bucket}/{key}"


def create_upload_url(session_id: str, content_type: str, ext: str = "webm") -> dict[str, str]:
    """Return a presigned PUT URL the browser uses to upload the recording."""
    key = audio_key(session_id, ext)
    url = s3().generate_presigned_url(
        "put_object",
        Params={
            "Bucket": settings.media_bucket,
            "Key": key,
            "ContentType": content_type,
        },
        ExpiresIn=settings.upload_url_ttl,
    )
    return {"url": url, "key": key, "content_type": content_type}


def save_meta(meta: dict[str, Any]) -> None:
    s3().put_object(
        Bucket=settings.media_bucket,
        Key=meta_key(meta["id"]),
        Body=json.dumps(meta, ensure_ascii=False).encode("utf-8"),
        ContentType="application/json",
    )


def load_meta(session_id: str) -> Optional[dict[str, Any]]:
    try:
        obj = s3().get_object(Bucket=settings.media_bucket, Key=meta_key(session_id))
    except s3().exceptions.NoSuchKey:
        return None
    except s3().exceptions.ClientError as exc:  # pragma: no cover - defensive
        if exc.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
            return None
        raise
    return json.loads(obj["Body"].read().decode("utf-8"))


def read_transcribe_output(session_id: str) -> dict[str, Any]:
    obj = s3().get_object(Bucket=settings.media_bucket, Key=transcribe_output_key(session_id))
    return json.loads(obj["Body"].read().decode("utf-8"))
