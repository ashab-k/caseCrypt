"""Pydantic schemas — Phase 4 contradiction detection."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


ContradictionType = Literal["temporal", "factual", "numerical", "testimonial"]
ContradictionStatus = Literal["pending", "reviewed", "dismissed"]
ConfidenceLevel = Literal["high", "medium", "low"]


class StatementRef(BaseModel):
    document_id: str
    document_name: str
    page: Optional[int] = None
    text: str


class ContradictionOut(BaseModel):
    id: str
    case_id: str
    type: ContradictionType
    confidence: ConfidenceLevel
    nli_score: float
    statement_a: StatementRef
    statement_b: StatementRef
    explanation: str
    status: ContradictionStatus
    lawyer_notes: Optional[str] = None
    detection_method: str = "heuristic"
    created_at: datetime
    updated_at: datetime


class DetectResponse(BaseModel):
    case_id: str
    status: str = "completed"
    contradictions_found: int
    pairs_evaluated: int
    scan_duration_ms: int
    detection_method: str
    notice: str = ""


class ContradictionUpdate(BaseModel):
    status: ContradictionStatus
    lawyer_notes: Optional[str] = Field(default=None, max_length=2000)


class ContradictionJobOut(BaseModel):
    job_id: str
    case_id: str
    status: Literal["queued", "running", "completed", "failed"]
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[DetectResponse] = None
    error: Optional[str] = None
