"""Lazily-created, cached boto3 clients.

Creating boto3 clients is relatively expensive, so we build them once and reuse
them across Lambda invocations (warm starts) or local requests.
"""
from __future__ import annotations

from functools import lru_cache

import boto3

from ..config import settings


@lru_cache(maxsize=None)
def s3():
    return boto3.client("s3", region_name=settings.aws_region)


@lru_cache(maxsize=None)
def transcribe():
    return boto3.client("transcribe", region_name=settings.aws_region)


@lru_cache(maxsize=None)
def bedrock_runtime():
    return boto3.client("bedrock-runtime", region_name=settings.aws_region)


@lru_cache(maxsize=None)
def sesv2():
    return boto3.client("sesv2", region_name=settings.aws_region)
