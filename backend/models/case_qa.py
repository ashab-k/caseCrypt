"""Pydantic schemas — Phase 4 case-grounded Q&A."""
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
    case_id: str
    question: str
    answer: str
    citations: list[CaseChatCitation]
    generation_mode: Literal["openai", "extractive", "unavailable"]
    notice: str = ""
