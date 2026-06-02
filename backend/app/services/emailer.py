"""Email delivery via Amazon SES (v2)."""
from __future__ import annotations

import html
from typing import Iterable

from ..config import settings
from .aws import sesv2


def _markdown_to_basic_html(text: str) -> str:
    """Very small markdown-ish to HTML conversion for email bodies."""
    escaped = html.escape(text)
    lines = []
    for line in escaped.splitlines():
        if line.startswith("### "):
            lines.append(f"<h3>{line[4:]}</h3>")
        elif line.startswith("## "):
            lines.append(f"<h2>{line[3:]}</h2>")
        elif line.startswith("# "):
            lines.append(f"<h1>{line[2:]}</h1>")
        elif line.strip().startswith("- "):
            lines.append(f"<li>{line.strip()[2:]}</li>")
        elif line.strip() == "":
            lines.append("<br/>")
        else:
            lines.append(f"<p>{line}</p>")
    return "<div style='font-family:sans-serif;line-height:1.5'>" + "\n".join(lines) + "</div>"


def send_summary(
    *,
    recipients: Iterable[str],
    subject: str,
    summary: str,
    transcript: str = "",
    include_transcript: bool = True,
    language: str = "ko",
) -> str:
    to = [r.strip() for r in recipients if r and r.strip()]
    if not to:
        raise ValueError("No recipients provided")
    if not settings.ses_sender:
        raise RuntimeError("SES_SENDER is not configured")

    transcript_label = "전체 녹취록" if language == "ko" else "Full Transcript"
    body_md = summary
    if include_transcript and transcript:
        body_md += f"\n\n---\n\n## {transcript_label}\n\n{transcript}"

    resp = sesv2().send_email(
        FromEmailAddress=settings.ses_sender,
        Destination={"ToAddresses": to},
        Content={
            "Simple": {
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {
                    "Text": {"Data": body_md, "Charset": "UTF-8"},
                    "Html": {"Data": _markdown_to_basic_html(body_md), "Charset": "UTF-8"},
                },
            }
        },
    )
    return resp["MessageId"]
