"""Request/response schemas."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Language = Literal["ko", "en"]
Mode = Literal["meeting", "seminar"]


class CreateSessionRequest(BaseModel):
    language: Language = "ko"
    mode: Mode = "meeting"
    title: str = ""
    when: str = ""
    content_type: str = "audio/webm"
    ext: str = "webm"


class CreateSessionResponse(BaseModel):
    id: str
    upload_url: str
    upload_key: str
    content_type: str


class ProcessRequest(BaseModel):
    # Allows overriding the audio container format if the browser used something else.
    media_format: str = "webm"
    max_speakers: int = 10


class SummarizeRequest(BaseModel):
    # Optional overrides; defaults come from the stored session.
    title: Optional[str] = None
    when: Optional[str] = None


class EmailRequest(BaseModel):
    recipients: list[str] = Field(default_factory=list)
    subject: Optional[str] = None
    include_transcript: bool = True


class SessionState(BaseModel):
    id: str
    language: Language
    mode: Mode
    title: str = ""
    when: str = ""
    status: str = "created"  # created -> uploaded -> transcribing -> transcribed -> summarized -> emailed
    transcript: str = ""
    transcript_by_speaker: str = ""
    summary: str = ""
    error: str = ""
