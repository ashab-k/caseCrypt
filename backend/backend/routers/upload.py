"""
Upload router — case document uploads, listing, deletion, and file retrieval
"""
import hashlib
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database import get_db
from middleware.auth import get_current_user
from models.case import DocumentOut
from models.orm import Case, Document, User
from services.blockchain_service import log_custody_event, log_document_deletion

router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".jpg", ".jpeg", ".png"}
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # per file


def _client_ip(request: Request) -> str | None:
    # X-Forwarded-For is set by the caller, so it cannot be trusted in a custody record.
    return request.client.host if request.client else None


def _serialize_document(doc: Document) -> DocumentOut:
    return DocumentOut(
        id=doc.id,
        case_id=doc.case_id,
        filename=doc.filename,
        original_name=doc.original_name,
        file_type=doc.file_type,
        file_size=doc.file_size,
        sha256=doc.sha256,
        uploaded_at=doc.uploaded_at,
        extracted=doc.extracted,
    )


async def _get_owned_case(
    db: AsyncSession, case_id: str, owner_id: str
) -> Case:
    result = await db.execute(
        select(Case).where(Case.id == case_id, Case.owner_id == owner_id)
    )
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return case


@router.post(
    "/{case_id}/upload",
    response_model=list[DocumentOut],
    status_code=status.HTTP_201_CREATED,
)
async def upload_documents(
    case_id: str,
    request: Request,
    files: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    case = await _get_owned_case(db, case_id, current_user.id)

    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No files provided")

    saved_documents: list[Document] = []
    now = datetime.utcnow()
    client_ip = _client_ip(request)

    # Check every name before saving anything, so one bad file leaves nothing behind.
    for upload in files:
        ext = Path(upload.filename or "unnamed_file").suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Unsupported file format '{ext}'. "
                    f"Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
                ),
            )
    saved_paths: list[Path] = []

    for upload in files:
        original_filename = upload.filename or "unnamed_file"
        file_ext = Path(original_filename).suffix.lower()

        unique_prefix = uuid.uuid4().hex[:12]
        safe_filename = f"{unique_prefix}_{Path(original_filename).name}"
        destination_path = settings.upload_dir / safe_filename

        hasher = hashlib.sha256()
        bytes_written = 0

        saved_paths.append(destination_path)
        with open(destination_path, "wb") as f:
            while chunk := await upload.read(65536):
                if bytes_written + len(chunk) > MAX_UPLOAD_BYTES:
                    f.close()
                    for path in saved_paths:
                        path.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=413,
                        detail=f"'{original_filename}' is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB",
                    )
                hasher.update(chunk)
                f.write(chunk)
                bytes_written += len(chunk)

        digest = hasher.hexdigest()
        doc = Document(
            case_id=case_id,
            owner_id=current_user.id,
            filename=safe_filename,
            original_name=original_filename,
            file_type=file_ext.lstrip("."),
            file_size=bytes_written,
            sha256=digest,
            uploaded_at=now,
            extracted=False,
        )
        db.add(doc)
        saved_documents.append(doc)

    case.document_count += len(saved_documents)
    case.updated_at = now
    await db.flush()
    for doc in saved_documents:
        await db.refresh(doc)
        log_custody_event(
            doc_id=doc.id,
            case_id=case_id,
            file_hash=doc.sha256,
            action="UPLOAD",
            performed_by=current_user.email,
            client_ip=client_ip,
            details={
                "original_name": doc.original_name,
                "file_type": doc.file_type,
                "file_size": doc.file_size,
            },
        )

    return [_serialize_document(d) for d in saved_documents]


@router.get("/{case_id}/documents", response_model=list[DocumentOut])
async def list_documents(
    case_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_case(db, case_id, current_user.id)

    result = await db.execute(
        select(Document)
        .where(Document.case_id == case_id, Document.owner_id == current_user.id)
        .order_by(Document.uploaded_at.desc())
    )
    return [_serialize_document(d) for d in result.scalars().all()]


@router.delete("/{case_id}/documents/{doc_id}", status_code=status.HTTP_200_OK)
async def delete_document(
    case_id: str,
    doc_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    case = await _get_owned_case(db, case_id, current_user.id)

    result = await db.execute(
        select(Document).where(
            Document.id == doc_id,
            Document.case_id == case_id,
            Document.owner_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    log_document_deletion(doc, current_user.email, _client_ip(request), "document deleted")

    file_path = settings.upload_dir / doc.filename
    if file_path.exists():
        try:
            file_path.unlink()
        except OSError:
            pass

    await db.delete(doc)
    if case.document_count > 0:
        case.document_count -= 1
    case.updated_at = datetime.utcnow()

    return {"status": "deleted", "doc_id": doc_id}


@router.get("/{case_id}/documents/{doc_id}/download")
async def download_document(
    case_id: str,
    doc_id: str,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _get_owned_case(db, case_id, current_user.id)

    result = await db.execute(
        select(Document).where(
            Document.id == doc_id,
            Document.case_id == case_id,
            Document.owner_id == current_user.id,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    file_path = settings.upload_dir / doc.filename
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Physical file missing on server",
        )

    client_ip = _client_ip(request)
    log_custody_event(
        doc_id=doc.id,
        case_id=case_id,
        file_hash=doc.sha256,
        action="ACCESS",
        performed_by=current_user.email,
        client_ip=client_ip,
        details={"via": "download"},
    )

    media_type = "application/pdf" if doc.file_type == "pdf" else "application/octet-stream"
    return FileResponse(
        path=file_path,
        filename=doc.original_name,
        media_type=media_type,
    )
