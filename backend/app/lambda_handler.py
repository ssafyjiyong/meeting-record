"""AWS Lambda adapter for the FastAPI app (used behind API Gateway / Lambda URL)."""
from __future__ import annotations

from mangum import Mangum

from .main import app

handler = Mangum(app)
