"""Section 65B-style electronic evidence certificate (JSON) for Phase 5."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from services.blockchain_service import get_audit_trail, get_upload_event, validate_chain


def build_section_65b_certificate(
    *,
    case_id: str,
    case_title: str,
    document: dict[str, Any],
    performed_by: str,
) -> dict[str, Any]:
    doc_id = document["id"]
    upload = get_upload_event(doc_id)
    trail = get_audit_trail(doc_id)
    chain = validate_chain()
    generated_at = datetime.now(timezone.utc)

    cryptographic_proof = {
        "algorithm": "SHA-256",
        "genesis_file_hash": upload["file_hash"] if upload else None,
        "upload_tx_id": upload["tx_id"] if upload else None,
        "upload_block_index": upload["block_index"] if upload else None,
        "upload_timestamp": upload["timestamp"] if upload else None,
        "ledger_chain_valid": bool(chain["valid"]),
        "ledger_tip_hash": chain.get("tip_hash"),
        "ledger_block_count": chain.get("block_count"),
    }

    system_certification = {
        "system": "CaseCrypt Smart Legal Case Intelligence System",
        "statement": (
            "This certificate affirms that, from the moment of digital intake into CaseCrypt, "
            "custody events for the identified electronic record were appended to an immutable "
            "SHA-256 hash chain ledger, and that the ledger chain validated at generation time "
            f"as {'VALID' if chain['valid'] else 'INVALID'}."
        ),
        "generated_by": performed_by,
        "limitations": [
            "Does not prove lawful collection or custody before upload.",
            "Phase I ledger is a permissioned append-only SQLite simulation, not a distributed consensus network.",
            "Lawyer review and applicable Evidence Act / BSA formalities remain required.",
        ],
    }

    return {
        "certificate_id": str(uuid4()),
        "generated_at": generated_at,
        "act_reference": (
            "Section 65B, Indian Evidence Act, 1872 / "
            "Section 63, Bharatiya Sakshya Adhiniyam, 2023"
        ),
        "case_id": case_id,
        "case_title": case_title,
        "document": {
            "doc_id": doc_id,
            "original_name": document.get("original_name"),
            "file_type": document.get("file_type"),
            "file_size": document.get("file_size"),
            "stored_filename": document.get("filename"),
            "sha256_at_upload_record": document.get("sha256"),
        },
        "cryptographic_proof": cryptographic_proof,
        "chain_of_custody": trail,
        "system_certification": system_certification,
        "notice": (
            "Decision-support certificate of system integrity since digital intake. "
            "Does not attest lawful collection or pre-upload custody. Lawyer review required."
        ),
    }
