"""Amazon Transcribe integration (asynchronous batch jobs).

Real-time is not required, so we use batch transcription jobs which are cheaper
and support speaker diarization. Each job is named after the session id.
"""
from __future__ import annotations

from typing import Any

from ..config import settings
from . import storage
from .aws import transcribe
from .prompts import TRANSCRIBE_LANGUAGE_CODES


def job_name(session_id: str) -> str:
    return f"meetingrec-{session_id}"


def start_job(session_id: str, language: str, media_format: str = "webm", max_speakers: int = 10) -> None:
    transcribe().start_transcription_job(
        TranscriptionJobName=job_name(session_id),
        LanguageCode=TRANSCRIBE_LANGUAGE_CODES.get(language, "en-US"),
        MediaFormat=media_format,
        Media={"MediaFileUri": storage.s3_uri(storage.audio_key(session_id, media_format))},
        OutputBucketName=settings.media_bucket,
        OutputKey=storage.transcribe_output_key(session_id),
        Settings={
            "ShowSpeakerLabels": True,
            "MaxSpeakerLabels": max(2, min(max_speakers, 30)),
        },
    )


def job_status(session_id: str) -> str:
    """Return one of: QUEUED, IN_PROGRESS, COMPLETED, FAILED, NOT_FOUND."""
    try:
        resp = transcribe().get_transcription_job(TranscriptionJobName=job_name(session_id))
    except transcribe().exceptions.BadRequestException:
        return "NOT_FOUND"
    return resp["TranscriptionJob"]["TranscriptionJobStatus"]


def fetch_transcript(session_id: str) -> dict[str, Any]:
    """Read the completed Transcribe output from S3 and return plain + speaker text."""
    data = storage.read_transcribe_output(session_id)
    results = data.get("results", {})
    plain = ""
    if results.get("transcripts"):
        plain = results["transcripts"][0].get("transcript", "")

    speaker_text = _format_by_speaker(results)
    return {"plain": plain, "by_speaker": speaker_text or plain}


def _format_by_speaker(results: dict[str, Any]) -> str:
    """Group word-level items by speaker label into readable paragraphs."""
    segments = results.get("speaker_labels", {}).get("segments")
    items = results.get("items")
    if not segments or not items:
        return ""

    # Map start_time -> spoken word for quick lookup.
    word_at: dict[str, str] = {}
    for it in items:
        if it.get("type") == "pronunciation" and it.get("start_time"):
            alt = it.get("alternatives", [{}])[0]
            word_at[it["start_time"]] = alt.get("content", "")

    lines: list[str] = []
    current_speaker = None
    buffer: list[str] = []

    def flush():
        if buffer and current_speaker is not None:
            lines.append(f"{current_speaker}: {' '.join(buffer)}")

    for seg in segments:
        speaker = seg.get("speaker_label", "spk")
        if speaker != current_speaker:
            flush()
            buffer = []
            current_speaker = speaker
        for w in seg.get("items", []):
            st = w.get("start_time")
            if st in word_at:
                buffer.append(word_at[st])
    flush()
    return "\n".join(lines)
