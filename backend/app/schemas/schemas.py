"""Pydantic v2 schemas for CivicPulse AI REST API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=4, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class ComplaintCreate(BaseModel):
    complaint_id: str | None = Field(default=None, max_length=64)
    created_at: datetime | None = None
    department_name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=120)
    ward: str = Field(..., min_length=2, max_length=120)
    locality: str | None = Field(default=None, max_length=160)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    description: str = Field(..., min_length=8, max_length=3000)
    status: str = Field(default="Open", max_length=40)
    priority: str = Field(default="Medium", max_length=32)
    reported_channel: str | None = Field(default="Command Center", max_length=64)
    is_synthetic: bool = Field(default=False)


class ComplaintUpdate(BaseModel):
    status: str | None = Field(default=None, max_length=40)
    priority: str | None = Field(default=None, max_length=32)
    department_name: str | None = Field(default=None, max_length=120)


class AnalysisRunRequest(BaseModel):
    force_tfidf_fallback: bool = False
    weight_semantic: float = Field(default=0.40, ge=0.0, le=1.0)
    weight_geo: float = Field(default=0.25, ge=0.0, le=1.0)
    weight_temporal: float = Field(default=0.15, ge=0.0, le=1.0)
    weight_cross_dept: float = Field(default=0.20, ge=0.0, le=1.0)


class RecommendationDecisionRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)
    assigned_officer: str | None = Field(default=None, max_length=120)
    due_days: int = Field(default=10, ge=1, le=90)
    create_work_order: bool = True


class WorkOrderCreate(BaseModel):
    recommendation_id: int | None = None
    hypothesis_id: int | None = None
    title: str = Field(..., min_length=5, max_length=260)
    assigned_department: str = Field(..., min_length=2, max_length=120)
    collaborating_departments: list[str] = Field(default_factory=list)
    assigned_officer: str | None = Field(default=None, max_length=120)
    ward: str | None = Field(default=None, max_length=120)
    priority: str = Field(default="High", max_length=32)
    due_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=1500)


class WorkOrderPatch(BaseModel):
    status: str | None = Field(default=None, max_length=48)
    assigned_officer: str | None = Field(default=None, max_length=120)
    assigned_department: str | None = Field(default=None, max_length=120)
    priority: str | None = Field(default=None, max_length=32)
    notes: str | None = Field(default=None, max_length=1500)
    due_date: datetime | None = None


class InterventionVerifyRequest(BaseModel):
    status: str = Field(..., pattern="^(Monitoring|Verified Effective|Recurrence Detected|Unresolved Root Cause)$")
    verification_notes: str = Field(..., min_length=5, max_length=1500)
    unresolved_root_cause_flagged: bool | None = None


class CitizenFeedbackCreate(BaseModel):
    intervention_id: int | None = None
    complaint_id: int | None = None
    ward: str = Field(..., min_length=2, max_length=120)
    rating: int = Field(..., ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)
    issue_resolved_confirmed: bool = False


class DepartmentCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    head_officer: str | None = Field(default=None, max_length=120)
    sla_days: int = Field(default=7, ge=1, le=60)
    description: str | None = Field(default=None, max_length=500)
