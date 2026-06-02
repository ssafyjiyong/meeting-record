"""Summarization via Amazon Bedrock using the Claude model (Converse API)."""
from __future__ import annotations

from ..config import settings
from .aws import bedrock_runtime
from .prompts import build_summary_prompt, system_prompt


def summarize(*, transcript: str, mode: str, language: str, title: str = "", when: str = "") -> str:
    if not transcript.strip():
        return "(빈 녹취록 — 요약할 내용이 없습니다.)" if language == "ko" else "(Empty transcript — nothing to summarize.)"

    prompt = build_summary_prompt(
        mode=mode, language=language, title=title, when=when, transcript=transcript
    )

    resp = bedrock_runtime().converse(
        modelId=settings.bedrock_model_id,
        system=[{"text": system_prompt(language)}],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": settings.bedrock_max_tokens, "temperature": 0.2},
    )

    parts = resp["output"]["message"]["content"]
    return "".join(p.get("text", "") for p in parts).strip()
