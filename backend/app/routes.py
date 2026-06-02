"""HTTP routes wiring the services into the one-button pipeline."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from . import models
from .services import emailer, storage, summarization, transcription

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    return {"ok": True, "time": datetime.now(timezone.utc).isoformat()}


@router.post("/sessions", response_model=models.CreateSessionResponse)
def create_session(req: models.CreateSessionRequest):
    session_id = uuid.uuid4().hex[:12]
    meta = models.SessionState(
        id=session_id,
        language=req.language,
        mode=req.mode,
        title=req.title,
        when=req.when or datetime.now().strftime("%Y-%m-%d %H:%M"),
        status="created",
    ).model_dump()
    storage.save_meta(meta)

    upload = storage.create_upload_url(session_id, req.content_type, req.ext)
    return models.CreateSessionResponse(
        id=session_id,
        upload_url=upload["url"],
        upload_key=upload["key"],
        content_type=upload["content_type"],
    )


def _load_or_404(session_id: str) -> dict:
    meta = storage.load_meta(session_id)
    if not meta:
        raise HTTPException(status_code=404, detail="session not found")
    return meta


@router.post("/sessions/{session_id}/process")
def process(session_id: str, req: models.ProcessRequest):
    meta = _load_or_404(session_id)
    transcription.start_job(session_id, meta["language"], req.media_format, req.max_speakers)
    meta["status"] = "transcribing"
    storage.save_meta(meta)
    return {"status": meta["status"]}


@router.get("/sessions/{session_id}", response_model=models.SessionState)
def get_session(session_id: str):
    meta = _load_or_404(session_id)

    # Advance the state machine on read: if a Transcribe job is running, check it.
    if meta["status"] == "transcribing":
        status = transcription.job_status(session_id)
        if status == "COMPLETED":
            result = transcription.fetch_transcript(session_id)
            meta["transcript"] = result["plain"]
            meta["transcript_by_speaker"] = result["by_speaker"]
            meta["status"] = "transcribed"
            storage.save_meta(meta)
        elif status == "FAILED":
            meta["status"] = "failed"
            meta["error"] = "Transcription job failed"
            storage.save_meta(meta)

    return models.SessionState(**meta)


@router.post("/sessions/{session_id}/summarize", response_model=models.SessionState)
def summarize(session_id: str, req: models.SummarizeRequest):
    meta = _load_or_404(session_id)
    transcript = meta.get("transcript_by_speaker") or meta.get("transcript") or ""
    if not transcript.strip():
        raise HTTPException(status_code=409, detail="transcript not ready")

    summary = summarization.summarize(
        transcript=transcript,
        mode=meta["mode"],
        language=meta["language"],
        title=req.title if req.title is not None else meta.get("title", ""),
        when=req.when if req.when is not None else meta.get("when", ""),
    )
    meta["summary"] = summary
    meta["status"] = "summarized"
    storage.save_meta(meta)
    return models.SessionState(**meta)


@router.post("/sessions/{session_id}/email")
def send_email(session_id: str, req: models.EmailRequest):
    meta = _load_or_404(session_id)
    if not meta.get("summary"):
        raise HTTPException(status_code=409, detail="summary not ready")

    default_subject = (
        f"[회의록] {meta.get('title') or meta.get('when')}"
        if meta["language"] == "ko"
        else f"[Meeting Notes] {meta.get('title') or meta.get('when')}"
    )
    try:
        message_id = emailer.send_summary(
            recipients=req.recipients,
            subject=req.subject or default_subject,
            summary=meta["summary"],
            transcript=meta.get("transcript_by_speaker") or meta.get("transcript", ""),
            include_transcript=req.include_transcript,
            language=meta["language"],
        )
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    meta["status"] = "emailed"
    storage.save_meta(meta)
    return {"status": "emailed", "message_id": message_id}
