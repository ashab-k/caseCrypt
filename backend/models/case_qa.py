"""Pydantic schemas — Phase 4 case-grounded Q&A (persisted history in Phase 6)."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class CaseChatRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)


class CaseChatCitation(BaseModel):
    document_id: str
    document_name: str
    page: Optional[int] = None
    quote: str
    score: float = 0.0


class CaseChatResponse(BaseModel):
    id: Optional[str] = None
    case_id: str
    question: str
    answer: str
    citations: list[CaseChatCitation]
    generation_mode: Literal["openai", "extractive", "unavailable"]
    notice: str = ""
    created_at: Optional[datetime] = None


class CaseChatHistoryItem(BaseModel):
    id: str
    case_id: str
    question: str
    answer: str
    citations: list[CaseChatCitation]
    generation_mode: Literal["openai", "extractive", "unavailable"]
    notice: str = ""
    created_at: datetime
