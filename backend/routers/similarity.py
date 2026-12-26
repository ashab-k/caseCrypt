"""Case similarity endpoints — Phase 4."""
from __future__ import annotations

import asyncio
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from middleware.auth import get_current_user
from models.orm import Case, CaseSimilarityResult, User
from models.similarity import SimilarityComputeResponse, SimilarityOut
from routers.extract import _get_owned_case, _load_extraction_pairs
from services.similarity_service import build_case_profile, rank_similar_cases

router = APIRouter()


async def _other_case_profiles(
    db, owner_id: str, exclude_case_id: str
) -> list[dict]:
    result = await db.execute(
        select(Case).where(Case.owner_id == owner_id, Case.id != exclude_case_id)
    )
    profiles: list[dict] = []
    for other in result.scalars().all():
        pairs = await _load_extraction_pairs(db, other.id, owner_id)
        if not pairs:
            continue
        profiles.append(build_case_profile(other, pairs))
    return profiles


@router.post("/{case_id}/similarity", response_model=SimilarityComputeResponse)
async def compute_case_similarity(
    case_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    case = await _get_owned_case(db, case_id, current_user.id)
    pairs = await _load_extraction_pairs(db, case_id, current_user.id)
    if not pairs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Run extraction before computing case similarity",
        )

    others = await _other_case_profiles(db, current_user.id, case_id)
    ranked = await asyncio.to_thread(rank_similar_cases, case, pairs, others, 5)

    existing = await db.execute(
        select(CaseSimilarityResult).where(
            CaseSimilarityResult.case_id == case_id,
            CaseSimilarityResult.owner_id == current_user.id,
        )
    )
    row = existing.scalar_one_or_none()
    now = ranked["computed_at"]
    if row is None:
        row = CaseSimilarityResult(
            case_id=case_id,
            owner_id=current_user.id,
            matches_json=json.dumps(ranked["matches"]),
            computed_at=now,
        )
        db.add(row)
    else:
        row.matches_json = json.dumps(ranked["matches"])
        row.computed_at = now
    case.updated_at = datetime.utcnow()
    await db.flush()

    return SimilarityComputeResponse(
        case_id=case_id,
        matches=ranked["matches"],
        computed_at=now,
        notice=ranked["notice"],
        status="completed",
        candidates_scored=ranked["candidates_scored"],
    )


@router.get("/{case_id}/similarity", response_model=SimilarityOut)
async def get_case_similarity(
    case_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_case(db, case_id, current_user.id)
    result = await db.execute(
        select(CaseSimilarityResult).where(
            CaseSimilarityResult.case_id == case_id,
            CaseSimilarityResult.owner_id == current_user.id,
        )
    )
    row = result.scalar_one_or_none()
    if not row:
        return SimilarityOut(
            case_id=case_id,
            matches=[],
            computed_at=None,
            notice="No similarity results yet. Run similarity analysis from the case workspace.",
        )
    return SimilarityOut(
        case_id=case_id,
        matches=json.loads(row.matches_json or "[]"),
        computed_at=row.computed_at,
        notice="Cached similarity matches for lawyer review.",
    )
