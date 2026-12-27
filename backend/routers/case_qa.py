"""Case-grounded natural language Q&A — Phase 4 (persisted history & ACCESS logging in Phase 6)."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from middleware.auth import get_current_user
from models.case_qa import CaseChatHistoryItem, CaseChatRequest, CaseChatResponse
from models.orm import CaseChatMessage, User
from routers.extract import _client_ip, _get_owned_case, _load_extraction_pairs
from services.blockchain_service import log_custody_event
from services.case_qa_service import answer_case_question

router = APIRouter()


def _serialize_message(row: CaseChatMessage) -> CaseChatHistoryItem:
    try:
        citations = json.loads(row.citations_json or "[]")
    except json.JSONDecodeError:
        citations = []
    return CaseChatHistoryItem(
        id=row.id,
        case_id=row.case_id,
        question=row.question,
        answer=row.answer,
        citations=citations,
        generation_mode=row.generation_mode,  # type: ignore[arg-type]
        notice=row.notice,
        created_at=row.created_at,
    )


@router.get("/{case_id}/chat", response_model=list[CaseChatHistoryItem])
async def list_case_chat_history(
    case_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_case(db, case_id, current_user.id)
    result = await db.execute(
        select(CaseChatMessage)
        .where(
            CaseChatMessage.case_id == case_id,
            CaseChatMessage.owner_id == current_user.id,
        )
        .order_by(CaseChatMessage.created_at.desc())
        .limit(50)
    )
    return [_serialize_message(row) for row in result.scalars().all()]


@router.delete("/{case_id}/chat", status_code=status.HTTP_200_OK)
async def clear_case_chat_history(
    case_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_case(db, case_id, current_user.id)
    await db.execute(
        delete(CaseChatMessage).where(
            CaseChatMessage.case_id == case_id,
            CaseChatMessage.owner_id == current_user.id,
        )
    )
    return {"status": "cleared", "case_id": case_id}


@router.post("/{case_id}/chat", response_model=CaseChatResponse)
async def chat_about_case(
    case_id: str,
    payload: CaseChatRequest,
    request: Request,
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
    now = datetime.utcnow()

    record = CaseChatMessage(
        case_id=case_id,
        owner_id=current_user.id,
        question=question,
        answer=result["answer"],
        citations_json=json.dumps(result["citations"]),
        generation_mode=result["generation_mode"],
        notice=result["notice"],
        created_at=now,
    )
    db.add(record)
    await db.flush()
    await db.refresh(record)

    # Phase 6.4 — record ACCESS custody event for cited documents.
    docs_by_id = {doc.id: doc for _ext, doc in pairs}
    cited_ids = list({c["document_id"] for c in result["citations"] if c.get("document_id") in docs_by_id})
    client_ip = _client_ip(request)
    for doc_id in cited_ids:
        doc = docs_by_id[doc_id]
        await asyncio.to_thread(
            log_custody_event,
            doc_id=doc.id,
            case_id=case_id,
            file_hash=doc.sha256,
            action="ACCESS",
            performed_by=current_user.email,
            client_ip=client_ip,
            details={"via": "case_qa", "message_id": record.id, "filename": doc.original_name},
        )

    return CaseChatResponse(
        id=record.id,
        case_id=case_id,
        question=question,
        answer=result["answer"],
        citations=result["citations"],
        generation_mode=result["generation_mode"],
        notice=result["notice"],
        created_at=record.created_at,
    )
