"""Central configuration loaded from environment variables.

All AWS resource names and model IDs are configurable so the same code runs
locally (with AWS credentials in the environment) and on Lambda.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


@dataclass
class Settings:
    # AWS region used for all SDK clients.
    aws_region: str = field(default_factory=lambda: _env("AWS_REGION", "ap-northeast-2"))

    # S3 bucket that holds uploaded audio, Transcribe output, and session metadata.
    media_bucket: str = field(default_factory=lambda: _env("MEDIA_BUCKET"))

    # Key prefixes inside the bucket.
    audio_prefix: str = field(default_factory=lambda: _env("AUDIO_PREFIX", "audio/"))
    transcribe_prefix: str = field(default_factory=lambda: _env("TRANSCRIBE_PREFIX", "transcribe/"))
    session_prefix: str = field(default_factory=lambda: _env("SESSION_PREFIX", "sessions/"))

    # Bedrock model id (or inference-profile id) for the Claude model used to summarize.
    # The exact id depends on your region/account — set it in the environment.
    bedrock_model_id: str = field(
        default_factory=lambda: _env("BEDROCK_MODEL_ID", "global.anthropic.claude-opus-4-6-v1")
    )
    bedrock_max_tokens: int = field(default_factory=lambda: int(_env("BEDROCK_MAX_TOKENS", "4096")))

    # SES verified sender address.
    ses_sender: str = field(default_factory=lambda: _env("SES_SENDER"))

    # How long presigned upload URLs stay valid (seconds).
    upload_url_ttl: int = field(default_factory=lambda: int(_env("UPLOAD_URL_TTL", "900")))

    # CORS allow-origin for the frontend (comma separated, or "*").
    cors_origins: str = field(default_factory=lambda: _env("CORS_ORIGINS", "*"))

    def require(self) -> None:
        """Fail fast with a clear message if mandatory settings are missing."""
        missing = [name for name in ("media_bucket",) if not getattr(self, name)]
        if missing:
            raise RuntimeError(
                "Missing required environment variables: "
                + ", ".join(m.upper() for m in missing)
            )


settings = Settings()
