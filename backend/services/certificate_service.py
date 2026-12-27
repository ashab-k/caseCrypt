"""Section 65B-style electronic evidence certificate (JSON + PDF) for Phase 5."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import fitz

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


def _wrap_text(text: str, max_chars: int = 88) -> list[str]:
    if not text:
        return ["—"]
    lines: list[str] = []
    for raw_line in text.splitlines() or [text]:
        words = raw_line.split(" ")
        current = ""
        for word in words:
            if not word:
                continue
            # Hard-wrap long unbroken tokens (such as 64-char SHA-256 hashes).
            while len(word) > max_chars:
                if current:
                    lines.append(current)
                    current = ""
                lines.append(word[:max_chars])
                word = word[max_chars:]
            candidate = f"{current} {word}".strip() if current else word
            if len(candidate) <= max_chars:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines or ["—"]


def render_section_65b_pdf(certificate: dict[str, Any]) -> bytes:
    """Render a court-readable printable PDF for a Section 65B / BSA 63 certificate."""
    pdf = fitz.open()
    page_width, page_height = 595.28, 841.89  # A4
    margin_x = 42.0
    top_y = 48.0
    bottom_y = page_height - 46.0

    page = pdf.new_page(width=page_width, height=page_height)
    y = top_y

    def ensure_space(needed: float) -> None:
        nonlocal page, y
        if y + needed > bottom_y:
            page = pdf.new_page(width=page_width, height=page_height)
            y = top_y

    def write_lines(
        lines: list[str],
        *,
        size: float = 9.5,
        fontname: str = "helv",
        color: tuple[float, float, float] = (0.15, 0.17, 0.2),
        line_gap: float = 13.0,
        indent: float = 0.0,
    ) -> None:
        nonlocal y
        for line in lines:
            ensure_space(line_gap)
            page.insert_text(
                (margin_x + indent, y),
                line,
                fontsize=size,
                fontname=fontname,
                color=color,
            )
            y += line_gap

    def heading(text: str) -> None:
        nonlocal y
        ensure_space(26)
        y += 8
        page.insert_text(
            (margin_x, y),
            text.upper(),
            fontsize=9.0,
            fontname="hebo",
            color=(0.09, 0.33, 0.29),
        )
        y += 4
        page.draw_line((margin_x, y), (page_width - margin_x, y), color=(0.8, 0.84, 0.83), width=0.7)
        y += 12

    def kv(label: str, value: Any, *, mono: bool = False) -> None:
        text = "—" if value is None or value == "" else str(value)
        font = "cour" if mono else "helv"
        max_chars = 66 if mono else 74
        write_lines([f"{label}:"], size=8.0, fontname="hebo", color=(0.35, 0.39, 0.43), line_gap=10.5)
        write_lines(_wrap_text(text, max_chars=max_chars), size=8.8 if mono else 9.5, fontname=font, line_gap=12.0, indent=6)
        nonlocal y
        y += 2

    # Header band
    page.insert_text(
        (margin_x, y),
        "CASECRYPT  |  ELECTRONIC EVIDENCE CERTIFICATE",
        fontsize=8.5,
        fontname="hebo",
        color=(0.09, 0.33, 0.29),
    )
    y += 18
    page.insert_text(
        (margin_x, y),
        "Certificate of Integrity & Chain of Custody",
        fontsize=17,
        fontname="hebo",
        color=(0.07, 0.09, 0.12),
    )
    y += 16
    write_lines(_wrap_text(str(certificate.get("act_reference") or ""), max_chars=92), size=9.0, color=(0.32, 0.36, 0.40), line_gap=12)

    generated = certificate.get("generated_at")
    generated_str = generated.isoformat() if isinstance(generated, datetime) else str(generated or "")

    heading("1. Certificate & Case Details")
    kv("Certificate ID", certificate.get("certificate_id"), mono=True)
    kv("Generated At (UTC)", generated_str)
    kv("Case Title", certificate.get("case_title"))
    kv("Case ID", certificate.get("case_id"), mono=True)

    doc = certificate.get("document") or {}
    heading("2. Electronic Record Metadata")
    kv("Original Filename", doc.get("original_name"))
    kv("Document ID", doc.get("doc_id"), mono=True)
    kv("File Type / Size", f"{doc.get('file_type') or 'unknown'} / {doc.get('file_size') or 0} bytes")
    kv("Stored Off-Chain Reference", doc.get("stored_filename"), mono=True)

    proof = certificate.get("cryptographic_proof") or {}
    heading("3. Cryptographic Proof (Append-Only Ledger)")
    kv("Hash Algorithm", proof.get("algorithm") or "SHA-256")
    kv("Genesis UPLOAD SHA-256", proof.get("genesis_file_hash"), mono=True)
    kv("Upload Transaction ID", proof.get("upload_tx_id"), mono=True)
    kv("Upload Block Index / Timestamp", f"Block {proof.get('upload_block_index')} @ {proof.get('upload_timestamp')}")
    kv(
        "Ledger Chain Health",
        f"{'VALID' if proof.get('ledger_chain_valid') else 'INVALID'} "
        f"({proof.get('ledger_block_count') or 0} blocks)",
    )
    kv("Ledger Tip Block Hash", proof.get("ledger_tip_hash"), mono=True)

    events = certificate.get("chain_of_custody") or []
    heading(f"4. Chain of Custody Log ({len(events)} event(s))")
    if not events:
        write_lines(["No custody events recorded on ledger."], size=9.0, color=(0.4, 0.43, 0.46))
    for idx, event in enumerate(events, start=1):
        ensure_space(48)
        details = event.get("details") or {}
        detail_parts = [f"{k}={v}" for k, v in details.items() if v is not None and v != ""]
        detail_str = ", ".join(detail_parts) if detail_parts else "—"
        write_lines(
            [
                f"#{idx}  [{event.get('action')}]  Block {event.get('block_index')}  |  "
                f"{event.get('timestamp')}  |  Actor: {event.get('performed_by')}"
            ],
            size=8.6,
            fontname="hebo",
            color=(0.1, 0.12, 0.15),
            line_gap=11.0,
        )
        write_lines(
            [f"TX ID: {event.get('tx_id')}  |  IP: {event.get('client_ip') or '—'}"],
            size=7.6,
            fontname="cour",
            color=(0.35, 0.38, 0.42),
            line_gap=10.0,
            indent=8,
        )
        write_lines(
            [f"SHA-256: {event.get('file_hash')}"],
            size=7.6,
            fontname="cour",
            color=(0.25, 0.28, 0.32),
            line_gap=10.0,
            indent=8,
        )
        write_lines(
            _wrap_text(f"Details: {detail_str}", max_chars=96),
            size=7.8,
            color=(0.35, 0.38, 0.42),
            line_gap=10.0,
            indent=8,
        )
        y += 4

    cert = certificate.get("system_certification") or {}
    heading("5. System Certification & Limitations")
    write_lines(_wrap_text(str(cert.get("statement") or ""), max_chars=92), size=9.0, line_gap=12.0)
    y += 4
    kv("Generated By", cert.get("generated_by"))
    for lim in cert.get("limitations") or []:
        write_lines(_wrap_text(f"- {lim}", max_chars=90), size=8.6, color=(0.32, 0.35, 0.39), line_gap=11.5, indent=4)

    y += 6
    write_lines(_wrap_text(str(certificate.get("notice") or ""), max_chars=92), size=8.3, fontname="hebo", color=(0.45, 0.22, 0.1), line_gap=11.5)

    # Footer with page numbers
    total_pages = len(pdf)
    for page_num in range(total_pages):
        p = pdf[page_num]
        p.draw_line((margin_x, page_height - 32), (page_width - margin_x, page_height - 32), color=(0.86, 0.88, 0.88), width=0.5)
        p.insert_text(
            (margin_x, page_height - 20),
            f"CaseCrypt Section 65B / BSA 63 Certificate  |  ID {str(certificate.get('certificate_id') or '')[:8]}",
            fontsize=7.5,
            fontname="helv",
            color=(0.45, 0.48, 0.52),
        )
        p.insert_text(
            (page_width - margin_x - 58, page_height - 20),
            f"Page {page_num + 1} of {total_pages}",
            fontsize=7.5,
            fontname="helv",
            color=(0.45, 0.48, 0.52),
        )

    data = pdf.tobytes()
    pdf.close()
    return data
