"""Offline Phase 5 & Phase 6 tests — append-only ledger, tamper detection, PDF cert, chat history."""
from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from config import settings
from models.orm import CaseChatMessage
from routers.case_qa import _serialize_message
from services import blockchain_service as ledger
from services.certificate_service import build_section_65b_certificate, render_section_65b_pdf


class LedgerIntegrityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmpdir.name)
        self._orig_ledger = settings.ledger_db
        settings.ledger_db = self.tmp / "ledger.db"
        ledger.init_ledger()

    def tearDown(self) -> None:
        settings.ledger_db = self._orig_ledger
        self._tmpdir.cleanup()

    def test_genesis_and_chain_validation(self) -> None:
        status = ledger.validate_chain()
        self.assertTrue(status["valid"])
        self.assertEqual(status["block_count"], 1)
        self.assertEqual(status["event_count"], 1)

    def test_sqlite_triggers_block_update_and_delete(self) -> None:
        conn = sqlite3.connect(str(settings.ledger_db))
        try:
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE blocks SET nonce = 99 WHERE block_index = 0")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("DELETE FROM blocks WHERE block_index = 0")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("UPDATE custody_events SET action = 'TAMPER'")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("DELETE FROM custody_events")
        finally:
            conn.close()

    def test_verify_intact_tampered_and_missing(self) -> None:
        sample = self.tmp / "fir.pdf"
        sample.write_bytes(b"original FIR content byte stream")
        genesis_hash = ledger.sha256_file(sample)

        ledger.log_custody_event(
            doc_id="doc-1",
            case_id="case-1",
            file_hash=genesis_hash,
            action="UPLOAD",
            performed_by="lawyer@example.com",
            client_ip="127.0.0.1",
            details={"original_name": "fir.pdf"},
        )

        intact = ledger.verify_document_integrity(
            doc_id="doc-1",
            case_id="case-1",
            filename="fir.pdf",
            file_path=sample,
            performed_by="lawyer@example.com",
        )
        self.assertEqual(intact["status"], "INTACT")
        self.assertFalse(intact["tamper_detected"])
        self.assertTrue(intact["chain_valid"])
        self.assertEqual(intact["genesis_hash"], intact["verified_hash"])

        # Modify a single byte on disk -> TAMPERED
        sample.write_bytes(b"original FIR content byte streaM")
        tampered = ledger.verify_document_integrity(
            doc_id="doc-1",
            case_id="case-1",
            filename="fir.pdf",
            file_path=sample,
            performed_by="lawyer@example.com",
        )
        self.assertEqual(tampered["status"], "TAMPERED")
        self.assertTrue(tampered["tamper_detected"])
        self.assertNotEqual(tampered["genesis_hash"], tampered["verified_hash"])

        # Remove file on disk -> MISSING
        sample.unlink()
        missing = ledger.verify_document_integrity(
            doc_id="doc-1",
            case_id="case-1",
            filename="fir.pdf",
            file_path=sample,
            performed_by="lawyer@example.com",
        )
        self.assertEqual(missing["status"], "MISSING")
        self.assertTrue(missing["tamper_detected"])

    def test_unrecorded_document_is_unverified(self) -> None:
        sample = self.tmp / "untracked.pdf"
        sample.write_bytes(b"untracked")
        res = ledger.verify_document_integrity(
            doc_id="doc-unknown",
            case_id="case-1",
            filename="untracked.pdf",
            file_path=sample,
            performed_by="lawyer@example.com",
        )
        self.assertEqual(res["status"], "UNVERIFIED")
        self.assertFalse(res["tamper_detected"])

    def test_validate_chain_detects_tampered_block(self) -> None:
        ledger.log_custody_event(
            doc_id="doc-2",
            case_id="case-2",
            file_hash="a" * 64,
            action="UPLOAD",
            performed_by="lawyer@example.com",
        )
        self.assertTrue(ledger.validate_chain()["valid"])

        # Simulate out-of-band DB tampering by dropping trigger first
        conn = sqlite3.connect(str(settings.ledger_db))
        try:
            conn.execute("DROP TRIGGER deny_update_custody_events")
            conn.execute("UPDATE custody_events SET tx_hash = ? WHERE block_index = 1", ("f" * 64,))
            conn.commit()
        finally:
            conn.close()

        after = ledger.validate_chain()
        self.assertFalse(after["valid"])
        self.assertIn("Merkle root mismatch", after["notice"])

    def test_transfer_and_section_65b_pdf_certificate(self) -> None:
        file_hash = "b" * 64
        ledger.log_custody_event(
            doc_id="doc-3",
            case_id="case-3",
            file_hash=file_hash,
            action="UPLOAD",
            performed_by="alice@example.com",
            details={"original_name": "contract.pdf"},
        )
        ledger.log_custody_event(
            doc_id="doc-3",
            case_id="case-3",
            file_hash=file_hash,
            action="ACCESS",
            performed_by="alice@example.com",
            details={"via": "extraction"},
        )
        ledger.log_custody_event(
            doc_id="doc-3",
            case_id="case-3",
            file_hash=file_hash,
            action="TRANSFER",
            performed_by="alice@example.com",
            details={"recipient": "Senior Counsel", "reason": "Court filing"},
        )
        trail = ledger.get_audit_trail("doc-3")
        self.assertEqual([e["action"] for e in trail], ["UPLOAD", "ACCESS", "TRANSFER"])

        cert = build_section_65b_certificate(
            case_id="case-3",
            case_title="State v. Demo",
            document={
                "id": "doc-3",
                "original_name": "contract.pdf",
                "file_type": "pdf",
                "file_size": 1024,
                "filename": "uuid_contract.pdf",
                "sha256": file_hash,
            },
            performed_by="alice@example.com",
        )
        self.assertTrue(cert["cryptographic_proof"]["ledger_chain_valid"])
        self.assertEqual(len(cert["chain_of_custody"]), 3)

        pdf_bytes = render_section_65b_pdf(cert)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 500)


class Phase6HelperTests(unittest.TestCase):
    def test_case_chat_message_serialization(self) -> None:
        row = CaseChatMessage(
            id="msg-1",
            case_id="case-1",
            owner_id="user-1",
            question="When was the FIR filed?",
            answer="On 12-01-2024 [1].",
            citations_json=json.dumps(
                [
                    {
                        "document_id": "doc-1",
                        "document_name": "fir.pdf",
                        "page": 1,
                        "quote": "FIR filed on 12-01-2024.",
                        "score": 0.91,
                    }
                ]
            ),
            generation_mode="extractive",
            notice="Extractive mode.",
            created_at=datetime(2026, 12, 27, 10, 0, 0),
        )
        item = _serialize_message(row)
        self.assertEqual(item.id, "msg-1")
        self.assertEqual(len(item.citations), 1)
        self.assertEqual(item.citations[0].document_name, "fir.pdf")


if __name__ == "__main__":
    unittest.main()
