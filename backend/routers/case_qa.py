"""Case-grounded natural language Q&A — Phase 4."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from middleware.auth import get_current_user
from models.case_qa import CaseChatRequest, CaseChatResponse
from models.orm import User
from routers.extract import _get_owned_case, _load_extraction_pairs
from services.case_qa_service import answer_case_question

router = APIRouter()


@router.post("/{case_id}/chat", response_model=CaseChatResponse)
async def chat_about_case(
    case_id: str,
    payload: CaseChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    case = await _get_owned_case(db, case_id, current_user.id)
    pairs = await _load_extraction_pairs(db, case_id, current_user.id)
    if not pairs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Run extraction before asking case questions",
        )

    question = payload.question.strip()
    result = await asyncio.to_thread(answer_case_question, case, question, pairs)
    return CaseChatResponse(
        case_id=case_id,
        question=question,
        answer=result["answer"],
        citations=result["citations"],
        generation_mode=result["generation_mode"],
        notice=result["notice"],
    )
