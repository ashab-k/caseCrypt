"""Pydantic schemas — Phase 4 case similarity."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class SimilarityMatch(BaseModel):
    benchmark_case_id: str
    case_title: str
    combined_score: float
    lexical_score: float
    semantic_score: float
    shared_sections: list[str] = Field(default_factory=list)
    summary_overlap: str = ""
    source: str = "benchmark"  # benchmark | user_case


class SimilarityOut(BaseModel):
    case_id: str
    matches: list[SimilarityMatch]
    computed_at: Optional[datetime] = None
    notice: str = ""


class SimilarityComputeResponse(SimilarityOut):
    status: str = "completed"
    candidates_scored: int = 0
