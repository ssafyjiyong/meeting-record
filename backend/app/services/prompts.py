"""Summary prompt templates.

Two modes (meeting / seminar) x two languages (ko / en). The output format is
intentionally unified per mode so every summary looks consistent.
"""
from __future__ import annotations

SUPPORTED_LANGUAGES = {"ko", "en"}
SUPPORTED_MODES = {"meeting", "seminar"}

# Language code mapping for Amazon Transcribe.
TRANSCRIBE_LANGUAGE_CODES = {
    "ko": "ko-KR",
    "en": "en-US",
}

_SYSTEM = {
    "ko": (
        "당신은 회의·세미나 녹취록을 정확하고 간결하게 정리하는 전문 서기입니다. "
        "추측하거나 없는 내용을 지어내지 말고, 녹취록에 근거해서만 작성하세요. "
        "반드시 한국어로, 주어진 양식을 정확히 따라 마크다운으로 작성합니다."
    ),
    "en": (
        "You are a professional note-taker who turns meeting and seminar transcripts "
        "into accurate, concise summaries. Do not invent information; rely only on the "
        "transcript. Write in English using markdown and follow the given template exactly."
    ),
}

_TEMPLATES = {
    ("meeting", "ko"): """다음은 회의 녹취록입니다. 아래 양식에 맞춰 요약하세요.

# 회의 요약: {title}

## 1. 개요
- 일시: {when}
- 주제: (녹취록에서 파악되는 핵심 주제 1~2줄)

## 2. 핵심 논의 사항
- (주제별로 항목화)

## 3. 결정 사항
- (명확히 합의/결정된 내용만. 없으면 "없음")

## 4. 액션 아이템
| 할 일 | 담당자 | 기한 |
|---|---|---|
| (내용) | (이름 또는 미정) | (기한 또는 미정) |

## 5. 다음 단계 / 후속 논의
- (있으면 작성, 없으면 "없음")

--- 녹취록 ---
{transcript}
""",
    ("meeting", "en"): """The following is a meeting transcript. Summarize it using the template below.

# Meeting Summary: {title}

## 1. Overview
- When: {when}
- Topic: (1-2 lines on the core topic from the transcript)

## 2. Key Discussion Points
- (bullet points by topic)

## 3. Decisions
- (only clearly agreed decisions; "None" if there are none)

## 4. Action Items
| Task | Owner | Due |
|---|---|---|
| (task) | (name or TBD) | (date or TBD) |

## 5. Next Steps / Follow-ups
- (write if any, otherwise "None")

--- TRANSCRIPT ---
{transcript}
""",
    ("seminar", "ko"): """다음은 세미나/발표 녹취록입니다. 아래 양식에 맞춰 요약하세요.

# 세미나 요약: {title}

## 1. 개요
- 일시: {when}
- 발표 주제 / 발표자: (파악되는 범위에서)

## 2. 핵심 내용
- (논리 흐름에 따라 섹션별로 항목화)

## 3. 주요 인사이트 / 시사점
- (청중이 기억해야 할 핵심 메시지)

## 4. Q&A 핵심
- (질의응답이 있으면 요약, 없으면 "없음")

## 5. 참고 / 후속 자료
- (언급된 자료·링크·후속 과제. 없으면 "없음")

--- 녹취록 ---
{transcript}
""",
    ("seminar", "en"): """The following is a seminar/talk transcript. Summarize it using the template below.

# Seminar Summary: {title}

## 1. Overview
- When: {when}
- Topic / Speaker: (as far as identifiable)

## 2. Key Content
- (bullet points by section following the talk's flow)

## 3. Key Insights / Takeaways
- (the core messages the audience should remember)

## 4. Q&A Highlights
- (summarize if there was a Q&A, otherwise "None")

## 5. References / Follow-ups
- (materials, links, or follow-up tasks mentioned; "None" if none)

--- TRANSCRIPT ---
{transcript}
""",
}


def system_prompt(language: str) -> str:
    return _SYSTEM.get(language, _SYSTEM["en"])


def build_summary_prompt(*, mode: str, language: str, title: str, when: str, transcript: str) -> str:
    key = (mode, language)
    if key not in _TEMPLATES:
        key = (mode if mode in SUPPORTED_MODES else "meeting", language if language in SUPPORTED_LANGUAGES else "en")
    template = _TEMPLATES[key]
    return template.format(
        title=title or ("제목 없음" if language == "ko" else "Untitled"),
        when=when or ("미상" if language == "ko" else "Unknown"),
        transcript=transcript,
    )
