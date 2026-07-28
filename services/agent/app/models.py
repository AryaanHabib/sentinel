from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

Severity = Literal["info", "low", "medium", "high", "critical"]


class CandidateFinding(BaseModel):
    file_path: str
    diff_position: int
    severity: Severity
    category: str
    description: str
    confidence: float = Field(ge=0.0, le=1.0)

    @field_validator("description", "category", "file_path")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("must not be empty")
        return v


class Pass1Response(BaseModel):
    findings: list[CandidateFinding] = Field(default_factory=list)


class VerificationResult(BaseModel):
    verdict: Literal["keep", "drop"]
    reason: str = ""


class ReviewSummary(BaseModel):
    id: UUID
    repo_owner: str
    repo_name: str
    pr_number: int
    commit_sha: str
    status: str
    model: Optional[str] = None
    summary: Optional[str] = None
    total_tokens: Optional[int] = None
    latency_ms: Optional[int] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    finding_count: int = 0


class FindingOut(BaseModel):
    id: UUID
    file_path: str
    diff_position: Optional[int] = None
    line_start: Optional[int] = None
    line_end: Optional[int] = None
    severity: str
    category: Optional[str] = None
    title: str
    description: Optional[str] = None
    suggestion: Optional[str] = None
    confidence: Optional[float] = None
    is_resolved: bool
    created_at: datetime


class ReviewDetail(ReviewSummary):
    findings: list[FindingOut] = Field(default_factory=list)
