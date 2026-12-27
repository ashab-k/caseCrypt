"""Evidence integrity & custody ledger endpoints — Phase 5."""
from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import get_db
from middleware.auth import get_current_user
from models.blockchain import (
    AuditTrailOut,
    CaseIntegritySummaryOut,
    CertificateOut,
    ChainStatusOut,
    CustodyEventOut,
    DocumentIntegrityOut,
    TransferRequest,
    VerifyResultOut,
)
from models.orm import Case, Document, User
from services import blockchain_service as ledger
from services.certificate_service import build_section_65b_certificate, render_section_65b_pdf

router = APIRouter()


async def _owned_document(
    db: AsyncSession, doc_id: str, owner_id: str
) -> tuple[Document, Case]:
    result = await db.execute(
        select(Document).where(Document.id == doc_id, Document.owner_id == owner_id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    case_result = await db.execute(
        select(Case).where(Case.id == doc.case_id, Case.owner_id == owner_id)
    )
    case = case_result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return doc, case


def _client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


@router.get("/blockchain/chain-status", response_model=ChainStatusOut)
async def chain_status(current_user: User = Depends(get_current_user)):
    _ = current_user
    status_payload = await asyncio.to_thread(ledger.validate_chain)
    return ChainStatusOut(**status_payload)


@router.post("/evidence/{doc_id}/verify", response_model=VerifyResultOut)
async def verify_evidence(
    doc_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc, _case = await _owned_document(db, doc_id, current_user.id)
    file_path = settings.upload_dir / doc.filename
    result = await asyncio.to_thread(
        ledger.verify_document_integrity,
        doc_id=doc.id,
        case_id=doc.case_id,
        filename=doc.original_name,
        file_path=file_path,
        performed_by=current_user.email,
        client_ip=_client_ip(request),
    )
    return VerifyResultOut(**{k: v for k, v in result.items() if k != "verify_event"})


@router.get("/evidence/{doc_id}/audit-trail", response_model=AuditTrailOut)
async def evidence_audit_trail(
    doc_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc, _case = await _owned_document(db, doc_id, current_user.id)
    events = await asyncio.to_thread(ledger.get_audit_trail, doc.id)
    chain = await asyncio.to_thread(ledger.validate_chain)
    return AuditTrailOut(
        doc_id=doc.id,
        total_events=len(events),
        events=events,
        chain_valid=bool(chain["valid"]),
    )


@router.get("/cases/{case_id}/integrity-summary", response_model=CaseIntegritySummaryOut)
async def case_integrity_summary(
    case_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    case_result = await db.execute(
        select(Case).where(Case.id == case_id, Case.owner_id == current_user.id)
    )
    case = case_result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    docs_result = await db.execute(
        select(Document)
        .where(Document.case_id == case_id, Document.owner_id == current_user.id)
        .order_by(Document.uploaded_at.asc())
    )
    documents = list(docs_result.scalars().all())
    chain = await asyncio.to_thread(ledger.validate_chain)

    rows: list[DocumentIntegrityOut] = []
    counts = {"INTACT": 0, "TAMPERED": 0, "UNVERIFIED": 0, "MISSING": 0}
    for doc in documents:
        file_path = settings.upload_dir / doc.filename
        status_info = await asyncio.to_thread(ledger.document_status, doc.id, file_path)
        status_value = status_info["status"]
        counts[status_value] = counts.get(status_value, 0) + 1
        rows.append(
            DocumentIntegrityOut(
                doc_id=doc.id,
                filename=doc.original_name,
                status=status_value,  # type: ignore[arg-type]
                genesis_hash=status_info.get("genesis_hash"),
                last_action=status_info.get("last_action"),
                last_event_at=status_info.get("last_event_at"),
                event_count=status_info.get("event_count") or 0,
            )
        )

    intact = counts["INTACT"]
    notice = (
        f"{intact} of {len(documents)} document(s) currently hash-match their UPLOAD digest."
        if documents
        else "No documents in this case."
    )
    return CaseIntegritySummaryOut(
        case_id=case_id,
        total_documents=len(documents),
        intact=intact,
        tampered=counts["TAMPERED"],
        unverified=counts["UNVERIFIED"],
        missing=counts["MISSING"],
        chain_valid=bool(chain["valid"]),
        documents=rows,
        notice=notice,
    )


@router.post("/evidence/{doc_id}/transfer", response_model=CustodyEventOut, status_code=status.HTTP_201_CREATED)
async def transfer_evidence(
    doc_id: str,
    payload: TransferRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc, _case = await _owned_document(db, doc_id, current_user.id)
    file_path = settings.upload_dir / doc.filename
    current_hash = ""
    if file_path.exists():
        current_hash = await asyncio.to_thread(ledger.sha256_file, file_path)

    event = await asyncio.to_thread(
        ledger.log_custody_event,
        doc_id=doc.id,
        case_id=doc.case_id,
        file_hash=current_hash or doc.sha256,
        action="TRANSFER",
        performed_by=current_user.email,
        client_ip=_client_ip(request),
        details={
            "recipient": payload.recipient.strip(),
            "reason": payload.reason.strip(),
            "notes": (payload.notes or "").strip() or None,
            "filename": doc.original_name,
        },
    )
    return CustodyEventOut(**event)


@router.get("/evidence/{doc_id}/certificate", response_model=CertificateOut)
async def evidence_certificate(
    doc_id: str,
    request: Request,
    format: Literal["json", "pdf"] = Query("json"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    doc, case = await _owned_document(db, doc_id, current_user.id)
    file_path = settings.upload_dir / doc.filename
    current_hash = ""
    if file_path.exists():
        current_hash = await asyncio.to_thread(ledger.sha256_file, file_path)

    # EXPORT custody event when a certificate is issued.
    await asyncio.to_thread(
        ledger.log_custody_event,
        doc_id=doc.id,
        case_id=doc.case_id,
        file_hash=current_hash or doc.sha256,
        action="EXPORT",
        performed_by=current_user.email,
        client_ip=_client_ip(request),
        details={"export_type": f"section_65b_certificate_{format}"},
    )

    cert = await asyncio.to_thread(
        build_section_65b_certificate,
        case_id=case.id,
        case_title=case.title,
        document={
            "id": doc.id,
            "original_name": doc.original_name,
            "file_type": doc.file_type,
            "file_size": doc.file_size,
            "filename": doc.filename,
            "sha256": doc.sha256,
        },
        performed_by=current_user.email,
    )
    if format == "pdf":
        pdf_bytes = await asyncio.to_thread(render_section_65b_pdf, cert)
        filename = f"casecrypt-65b-{cert['certificate_id'][:8]}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    return CertificateOut(**cert)
