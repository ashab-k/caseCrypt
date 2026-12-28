import sqlite3
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from config import settings
from services import blockchain_service as ledger


class LedgerTamperTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (settings.ledger_db, settings.upload_dir)
        settings.ledger_db = Path(self.tmp.name) / "ledger.db"
        settings.upload_dir = Path(self.tmp.name)
        self.path = Path(self.tmp.name) / "a.txt"
        self.path.write_text("original")
        ledger.log_custody_event(doc_id="d", case_id="c", file_hash=ledger.sha256_file(self.path),
                                 action="UPLOAD", performed_by="t")

    def tearDown(self):
        settings.ledger_db, settings.upload_dir = self.old
        self.tmp.cleanup()

    def _sql(self, table, statement, *args):
        con = sqlite3.connect(settings.ledger_db)
        con.execute(f"DROP TRIGGER deny_update_{table}")
        con.execute(statement, args)
        con.commit()
        con.close()

    def test_every_stored_field_is_protected(self):
        clean = settings.ledger_db.read_bytes()
        for column in ("tx_id", "doc_id", "case_id", "file_hash", "action", "performed_by",
                       "client_ip", "timestamp", "details"):
            with self.subTest(column=column):
                settings.ledger_db.write_bytes(clean)
                self.assertTrue(ledger.validate_chain()["valid"])
                self._sql("custody_events", f"UPDATE custody_events SET {column}='x' WHERE doc_id='d'")
                self.assertFalse(ledger.validate_chain()["valid"])

    def test_edited_record_is_never_reported_intact(self):
        self.path.write_text("changed")
        self._sql("custody_events", "UPDATE custody_events SET file_hash=? WHERE doc_id='d'",
                  ledger.sha256_file(self.path))
        self.assertEqual(ledger.document_status("d", self.path)["status"], "UNVERIFIED")

    def test_broken_block_link_is_detected(self):
        self._sql("blocks", "UPDATE blocks SET prev_hash=? WHERE block_index=1", "0" * 64)
        self.assertFalse(ledger.validate_chain()["valid"])

    def test_wrong_signing_key_fails_validation(self):
        old = settings.ledger_secret
        settings.ledger_secret = "someone-else"
        try:
            self.assertFalse(ledger.validate_chain()["valid"])
        finally:
            settings.ledger_secret = old

    def test_deletion_event_keeps_identity_and_hashes(self):
        doc = SimpleNamespace(id="d", case_id="c", filename="a.txt", original_name="a.txt",
                              file_type="txt", file_size=8, sha256=ledger.sha256_file(self.path))
        ledger.log_document_deletion(doc, "t", None, "document deleted")
        event = ledger.get_audit_trail("d")[-1]
        self.assertEqual(event["action"], "DELETE")
        self.assertEqual(event["details"]["upload_sha256"], doc.sha256)
        self.assertEqual(event["details"]["sha256_at_deletion"], doc.sha256)
        self.assertTrue(ledger.validate_chain()["valid"])


if __name__ == "__main__":
    unittest.main()
