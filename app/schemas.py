"""Pydantic v2 request and response schemas for Đọc Rõ REST API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TokenOverrideRequest(BaseModel):
    override_category: Optional[str] = Field(
        default=None,
        description="New category to assign, or null to restore original AI auto_category",
    )
    teacher_note: Optional[str] = Field(default=None, max_length=300)
    actor_name: str = Field(default="Cô Nguyễn Thị Mai", min_length=1, max_length=100)


class DialectChangeRequest(BaseModel):
    dialect_profile: str = Field(..., description="south_hcm | north_hanoi | central_hue | strict_standard")
    actor_name: str = Field(default="Cô Nguyễn Thị Mai", min_length=1, max_length=100)
    reason: Optional[str] = Field(default=None, max_length=300)


class SessionVerifyRequest(BaseModel):
    actor_name: str = Field(default="Cô Nguyễn Thị Mai", min_length=1, max_length=100)
    reason: Optional[str] = Field(default="교사 오디오 확인 및 판정 완료", max_length=300)


class CreateSessionJsonRequest(BaseModel):
    student_id: int
    passage_id: int
    dialect_profile: str = "south_hcm"
    duration_sec: float = Field(default=52.0, ge=5.0, le=300.0)
    demo_scenario: str = Field(default="south_hcm_typical")
    actor_name: str = Field(default="Cô Nguyễn Thị Mai")
    offline_synced: bool = False


class ParentTokenCreateRequest(BaseModel):
    session_id: Optional[int] = None


class AuditLogOut(BaseModel):
    id: int
    session_id: int
    token_id: Optional[int]
    actor_name: str
    action_type: str
    previous_value: Optional[Dict[str, Any]]
    new_value: Dict[str, Any]
    reason: Optional[str]
    prev_hash: str
    entry_hash: str
    created_at: str
