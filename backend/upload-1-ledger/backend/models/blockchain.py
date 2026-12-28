"""Pydantic schemas — Phase 5 evidence integrity / ledger."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


CustodyAction = Literal["UPLOAD", "ACCESS", "VERIFY", "TRANSFER", "EXPORT", "DELETE", "GENESIS"]
IntegrityStatus = Literal["INTACT", "TAMPERED", "UNVERIFIED", "MISSING"]


class CustodyEventOut(BaseModel):
    tx_id: str
    block_index: int
    doc_id: str
    case_id: str
    file_hash: str
    action: str
    performed_by: str
    client_ip: Optional[str] = None
    timestamp: str
    details: Optional[dict] = None
    tx_hash: str


class AuditTrailOut(BaseModel):
    doc_id: str
    total_events: int
    events: list[CustodyEventOut]
    chain_valid: bool


class VerifyResultOut(BaseModel):
    doc_id: str
    filename: str
    status: IntegrityStatus
    genesis_hash: str
    verified_hash: str
    last_verified_at: datetime
    chain_valid: bool
    tamper_detected: bool
    notice: str = ""


class DocumentIntegrityOut(BaseModel):
    doc_id: str
    filename: str
    status: IntegrityStatus
    genesis_hash: Optional[str] = None
    last_action: Optional[str] = None
    last_event_at: Optional[str] = None
    event_count: int = 0


class CaseIntegritySummaryOut(BaseModel):
    case_id: str
    total_documents: int
    intact: int
    tampered: int
    unverified: int
    missing: int
    chain_valid: bool
    documents: list[DocumentIntegrityOut]
    notice: str = ""


class ChainStatusOut(BaseModel):
    valid: bool
    block_count: int
    event_count: int
    genesis_hash: Optional[str] = None
    tip_hash: Optional[str] = None
    notice: str = ""


class TransferRequest(BaseModel):
    recipient: str = Field(..., min_length=2, max_length=200)
    reason: str = Field(..., min_length=2, max_length=300)
    notes: Optional[str] = Field(default=None, max_length=1000)


class CertificateOut(BaseModel):
    certificate_id: str
    generated_at: datetime
    act_reference: str = Field(
        default="Section 65B, Indian Evidence Act, 1872 / Section 63, Bharatiya Sakshya Adhiniyam, 2023"
    )
    case_id: str
    case_title: str
    document: dict
    cryptographic_proof: dict
    chain_of_custody: list[CustodyEventOut]
    system_certification: dict
    notice: str = (
        "Decision-support certificate of system integrity since digital intake. "
        "Does not attest lawful collection or pre-upload custody. Lawyer review required."
    )
