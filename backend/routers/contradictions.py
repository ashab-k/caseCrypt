"""Contradiction detection endpoints — Phase 4."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from middleware.auth import get_current_user
from models.contradiction import ContradictionOut, ContradictionUpdate, DetectResponse
from models.orm import Contradiction, User
from routers.extract import _get_owned_case, _load_extraction_pairs
from services.contradiction_service import detect_contradictions

router = APIRouter()


def _serialize(flag: Contradiction) -> ContradictionOut:
    notes = (flag.lawyer_notes or "").strip() or None
    return ContradictionOut(
        id=flag.id,
        case_id=flag.case_id,
        type=flag.contradiction_type,  # type: ignore[arg-type]
        confidence=flag.confidence,  # type: ignore[arg-type]
        nli_score=float(flag.nli_score or 0),
        statement_a=json.loads(flag.statement_a_json or "{}"),
        statement_b=json.loads(flag.statement_b_json or "{}"),
        explanation=flag.explanation,
        status=flag.status,  # type: ignore[arg-type]
        lawyer_notes=notes,
        detection_method=flag.detection_method,
        created_at=flag.created_at,
        updated_at=flag.updated_at,
    )


@router.post("/{case_id}/contradictions/detect", response_model=DetectResponse)
async def detect_case_contradictions(
    case_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    case = await _get_owned_case(db, case_id, current_user.id)
    pairs = await _load_extraction_pairs(db, case_id, current_user.id)
    if len(pairs) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Run extraction on at least two documents before detecting contradictions",
        )

    result = await asyncio.to_thread(detect_contradictions, pairs)

    # Replace previous scan results for a clean re-run.
    existing = await db.execute(
        select(Contradiction).where(
            Contradiction.case_id == case_id,
            Contradiction.owner_id == current_user.id,
        )
    )
    for row in existing.scalars().all():
        await db.delete(row)

    now = datetime.utcnow()
    for flag in result["flags"]:
        db.add(
            Contradiction(
                case_id=case_id,
                owner_id=current_user.id,
                contradiction_type=flag["type"],
                confidence=flag["confidence"],
                nli_score=str(flag["nli_score"]),
                statement_a_json=json.dumps(flag["statement_a"]),
                statement_b_json=json.dumps(flag["statement_b"]),
                explanation=flag["explanation"],
                status="pending",
                lawyer_notes="",
                detection_method=flag["detection_method"],
                created_at=now,
                updated_at=now,
            )
        )
    case.updated_at = now
    await db.flush()

    return DetectResponse(
        case_id=case_id,
        status="completed",
        contradictions_found=len(result["flags"]),
        pairs_evaluated=result["pairs_evaluated"],
        scan_duration_ms=result["scan_duration_ms"],
        detection_method=result["detection_method"],
        notice=result["notice"],
    )


@router.get("/{case_id}/contradictions", response_model=list[ContradictionOut])
async def list_contradictions(
    case_id: str,
    status_filter: str | None = Query(
        None, alias="status", pattern="^(pending|reviewed|dismissed)$"
    ),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_case(db, case_id, current_user.id)
    stmt = select(Contradiction).where(
        Contradiction.case_id == case_id,
        Contradiction.owner_id == current_user.id,
    )
    if status_filter:
        stmt = stmt.where(Contradiction.status == status_filter)
    stmt = stmt.order_by(Contradiction.created_at.desc())
    result = await db.execute(stmt)
    return [_serialize(row) for row in result.scalars().all()]


@router.patch(
    "/{case_id}/contradictions/{flag_id}",
    response_model=ContradictionOut,
)
async def update_contradiction(
    case_id: str,
    flag_id: str,
    payload: ContradictionUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_case(db, case_id, current_user.id)
    result = await db.execute(
        select(Contradiction).where(
            Contradiction.id == flag_id,
            Contradiction.case_id == case_id,
            Contradiction.owner_id == current_user.id,
        )
    )
    flag = result.scalar_one_or_none()
    if not flag:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contradiction not found")

    flag.status = payload.status
    if payload.lawyer_notes is not None:
        flag.lawyer_notes = payload.lawyer_notes
    flag.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(flag)
    return _serialize(flag)
