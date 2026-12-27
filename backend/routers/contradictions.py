"""Contradiction detection endpoints — Phase 4 (async jobs & ACCESS logging in Phase 6)."""
from __future__ import annotations

import asyncio
import json
import threading
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import AsyncSessionLocal, get_db
from middleware.auth import get_current_user
from models.contradiction import (
    ContradictionJobOut,
    ContradictionOut,
    ContradictionUpdate,
    DetectResponse,
)
from models.orm import Contradiction, User
from routers.extract import _client_ip, _get_owned_case, _load_extraction_pairs
from services.blockchain_service import log_custody_event
from services.contradiction_service import detect_contradictions

router = APIRouter()

_JOBS_LOCK = threading.RLock()
_JOBS: dict[str, dict] = {}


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


async def _persist_scan_results(
    db: AsyncSession,
    *,
    case_id: str,
    owner_id: str,
    actor_email: str,
    client_ip: str | None,
    pairs: list,
    result: dict,
) -> DetectResponse:
    case = await _get_owned_case(db, case_id, owner_id)
    existing = await db.execute(
        select(Contradiction).where(
            Contradiction.case_id == case_id,
            Contradiction.owner_id == owner_id,
        )
    )
    for row in existing.scalars().all():
        await db.delete(row)

    now = datetime.utcnow()
    for flag in result["flags"]:
        db.add(
            Contradiction(
                case_id=case_id,
                owner_id=owner_id,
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

    for _ext, doc in pairs:
        await asyncio.to_thread(
            log_custody_event,
            doc_id=doc.id,
            case_id=case_id,
            file_hash=doc.sha256,
            action="ACCESS",
            performed_by=actor_email,
            client_ip=client_ip,
            details={"via": "contradiction_scan", "filename": doc.original_name},
        )

    return DetectResponse(
        case_id=case_id,
        status="completed",
        contradictions_found=len(result["flags"]),
        pairs_evaluated=result["pairs_evaluated"],
        scan_duration_ms=result["scan_duration_ms"],
        detection_method=result["detection_method"],
        notice=result["notice"],
    )


async def _run_contradiction_job(
    *,
    job_id: str,
    case_id: str,
    owner_id: str,
    actor_email: str,
    client_ip: str | None,
) -> None:
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            return
        job["status"] = "running"
        job["started_at"] = datetime.utcnow()
    try:
        async with AsyncSessionLocal() as db:
            pairs = await _load_extraction_pairs(db, case_id, owner_id)
            if len(pairs) < 2:
                raise ValueError("Run extraction on at least two documents before detecting contradictions")
            result = await asyncio.to_thread(detect_contradictions, pairs)
            response = await _persist_scan_results(
                db,
                case_id=case_id,
                owner_id=owner_id,
                actor_email=actor_email,
                client_ip=client_ip,
                pairs=pairs,
                result=result,
            )
            await db.commit()
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if job:
                job["status"] = "completed"
                job["completed_at"] = datetime.utcnow()
                job["result"] = response
    except Exception as exc:
        with _JOBS_LOCK:
            job = _JOBS.get(job_id)
            if job:
                job["status"] = "failed"
                job["completed_at"] = datetime.utcnow()
                job["error"] = str(exc)


@router.post(
    "/{case_id}/contradictions/jobs",
    response_model=ContradictionJobOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def enqueue_contradiction_job(
    case_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_case(db, case_id, current_user.id)
    pairs = await _load_extraction_pairs(db, case_id, current_user.id)
    if len(pairs) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Run extraction on at least two documents before detecting contradictions",
        )
    job_id = str(uuid4())
    now = datetime.utcnow()
    record = {
        "job_id": job_id,
        "case_id": case_id,
        "owner_id": current_user.id,
        "status": "queued",
        "created_at": now,
        "started_at": None,
        "completed_at": None,
        "result": None,
        "error": None,
    }
    with _JOBS_LOCK:
        _JOBS[job_id] = record
    asyncio.create_task(
        _run_contradiction_job(
            job_id=job_id,
            case_id=case_id,
            owner_id=current_user.id,
            actor_email=current_user.email,
            client_ip=_client_ip(request),
        )
    )
    return ContradictionJobOut(**{k: v for k, v in record.items() if k != "owner_id"})


@router.get("/{case_id}/contradictions/jobs/{job_id}", response_model=ContradictionJobOut)
async def get_contradiction_job(
    case_id: str,
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_case(db, case_id, current_user.id)
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
        if not job or job["case_id"] != case_id or job["owner_id"] != current_user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
        payload = {k: v for k, v in job.items() if k != "owner_id"}
    return ContradictionJobOut(**payload)


@router.post("/{case_id}/contradictions/detect", response_model=DetectResponse)
async def detect_case_contradictions(
    case_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_case(db, case_id, current_user.id)
    pairs = await _load_extraction_pairs(db, case_id, current_user.id)
    if len(pairs) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Run extraction on at least two documents before detecting contradictions",
        )

    result = await asyncio.to_thread(detect_contradictions, pairs)
    return await _persist_scan_results(
        db,
        case_id=case_id,
        owner_id=current_user.id,
        actor_email=current_user.email,
        client_ip=_client_ip(request),
        pairs=pairs,
        result=result,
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
