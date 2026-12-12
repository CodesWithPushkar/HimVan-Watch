"""Pydantic v2 API schemas for HimVan Watch."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    role: str
    division_id: int | None = None
    email: str
    language: str = "en"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class AssignRequest(BaseModel):
    user_id: int


class VerifyRequest(BaseModel):
    verdict: str = Field(..., pattern="^(verified_true|verified_false|actioned|closed)$")
    cause: str | None = None
    notes: str | None = None


class ThresholdDecisionRequest(BaseModel):
    decision: str = Field(..., pattern="^(approved|rejected)$")


class CameraDetectionRequest(BaseModel):
    camera_id: int | None = None
    camera_name: str | None = None
    lat: float
    lon: float
    confidence: float = Field(..., ge=0.0, le=1.0)
    label: str = "smoke"
    image_b64: str | None = None
    detected_at: datetime | None = None


class DroneMissionRequest(BaseModel):
    alert_id: int | None = None
    captured_at: datetime | None = None
    ortho_cog_url: str | None = None
    dsm_cog_url: str | None = None
    notes: str | None = None
