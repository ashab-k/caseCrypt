"""
Append-only SHA-256 custody ledger (Phase 5).

Invariants:
- ledger.db never receives UPDATE or DELETE from application code
- SQLite triggers reject mutation attempts
- Only hashes + metadata are stored; document bytes stay off-chain
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from config import settings

_LOCK = threading.RLock()
_ZERO = "0" * 64


def _utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _connect() -> sqlite3.Connection:
    settings.ledger_db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(settings.ledger_db), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _install_immutability_triggers(conn: sqlite3.Connection) -> None:
    for table in ("blocks", "custody_events"):
        conn.execute(
            f"""
            CREATE TRIGGER IF NOT EXISTS deny_update_{table}
            BEFORE UPDATE ON {table}
            BEGIN
              SELECT RAISE(ABORT, 'ledger is append-only: UPDATE forbidden on {table}');
            END;
            """
        )
        conn.execute(
            f"""
            CREATE TRIGGER IF NOT EXISTS deny_delete_{table}
            BEFORE DELETE ON {table}
            BEGIN
              SELECT RAISE(ABORT, 'ledger is append-only: DELETE forbidden on {table}');
            END;
            """
        )


def init_ledger() -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS blocks (
                    block_index INTEGER PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    merkle_root TEXT NOT NULL,
                    block_hash TEXT NOT NULL UNIQUE,
                    nonce INTEGER DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS custody_events (
                    tx_id TEXT PRIMARY KEY,
                    block_index INTEGER NOT NULL,
                    doc_id TEXT NOT NULL,
                    case_id TEXT NOT NULL,
                    file_hash TEXT NOT NULL,
                    action TEXT NOT NULL,
                    performed_by TEXT NOT NULL,
                    client_ip TEXT,
                    timestamp TEXT NOT NULL,
                    details TEXT,
                    tx_hash TEXT NOT NULL,
                    FOREIGN KEY(block_index) REFERENCES blocks(block_index)
                );
                CREATE INDEX IF NOT EXISTS idx_custody_doc ON custody_events(doc_id);
                CREATE INDEX IF NOT EXISTS idx_custody_case ON custody_events(case_id);
                """
            )
            _install_immutability_triggers(conn)
            row = conn.execute("SELECT COUNT(*) AS n FROM blocks").fetchone()
            if int(row["n"]) == 0:
                _append_block(
                    conn,
                    events=[
                        {
                            "doc_id": "GENESIS",
                            "case_id": "GENESIS",
                            "file_hash": _ZERO,
                            "action": "GENESIS",
                            "performed_by": "system",
                            "client_ip": None,
                            "details": {"note": "CaseCrypt custody ledger genesis block"},
                        }
                    ],
                )
            conn.commit()
        finally:
            conn.close()


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def _tx_hash(row: Any) -> str:
    """Digest over every stored field of one custody event."""
    fields = ("tx_id", "doc_id", "case_id", "file_hash", "action",
              "performed_by", "client_ip", "timestamp", "details")
    payload = json.dumps([row[name] for name in fields])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _ledger_key() -> bytes:
    """Secret kept outside the ledger database, so editing the database is not enough.

    Set LEDGER_SECRET in production. Otherwise a random key file is created beside
    the ledger (named *.db so the existing ignore rules keep it out of git).
    """
    if settings.ledger_secret:
        return settings.ledger_secret.encode("utf-8")
    path = settings.ledger_db.with_name("ledger_key.db")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_hex(32), encoding="utf-8")
        path.chmod(0o600)
    return path.read_text(encoding="utf-8").strip().encode("utf-8")


def _merkle_root(tx_hashes: list[str]) -> str:
    if not tx_hashes:
        return _ZERO
    layer = list(tx_hashes)
    while len(layer) > 1:
        if len(layer) % 2 == 1:
            layer.append(layer[-1])
        nxt = []
        for i in range(0, len(layer), 2):
            nxt.append(hashlib.sha256((layer[i] + layer[i + 1]).encode("utf-8")).hexdigest())
        layer = nxt
    return layer[0]


def _block_hash(block_index: int, prev_hash: str, merkle_root: str, timestamp: str, nonce: int) -> str:
    payload = f"{block_index}{prev_hash}{merkle_root}{timestamp}{nonce}"
    return hmac.new(_ledger_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()


def _tip(conn: sqlite3.Connection) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM blocks ORDER BY block_index DESC LIMIT 1"
    ).fetchone()


def _append_block(conn: sqlite3.Connection, events: list[dict[str, Any]]) -> int:
    tip = _tip(conn)
    block_index = 0 if tip is None else int(tip["block_index"]) + 1
    prev_hash = _ZERO if tip is None else tip["block_hash"]
    timestamp = _utcnow()
    prepared: list[dict[str, Any]] = []
    tx_hashes: list[str] = []
    for event in events:
        tx_id = str(uuid4())
        record = {
            **event,
            "tx_id": tx_id,
            "timestamp": timestamp,
            "client_ip": event.get("client_ip"),
            "details": json.dumps(event.get("details") or {}),
        }
        digest = _tx_hash(record)
        tx_hashes.append(digest)
        prepared.append({**record, "tx_hash": digest})

    merkle = _merkle_root(tx_hashes)
    nonce = 0
    block_digest = _block_hash(block_index, prev_hash, merkle, timestamp, nonce)
    conn.execute(
        """
        INSERT INTO blocks (block_index, timestamp, prev_hash, merkle_root, block_hash, nonce)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (block_index, timestamp, prev_hash, merkle, block_digest, nonce),
    )
    for event in prepared:
        conn.execute(
            """
            INSERT INTO custody_events (
                tx_id, block_index, doc_id, case_id, file_hash, action,
                performed_by, client_ip, timestamp, details, tx_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event["tx_id"],
                block_index,
                event["doc_id"],
                event["case_id"],
                event["file_hash"],
                event["action"],
                event["performed_by"],
                event["client_ip"],
                event["timestamp"],
                event["details"],
                event["tx_hash"],
            ),
        )
    return block_index


def log_custody_event(
    *,
    doc_id: str,
    case_id: str,
    file_hash: str,
    action: str,
    performed_by: str,
    client_ip: str | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    init_ledger()
    with _LOCK:
        conn = _connect()
        try:
            block_index = _append_block(
                conn,
                [
                    {
                        "doc_id": doc_id,
                        "case_id": case_id,
                        "file_hash": file_hash,
                        "action": action,
                        "performed_by": performed_by,
                        "client_ip": client_ip,
                        "details": details or {},
                    }
                ],
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM custody_events WHERE block_index = ? ORDER BY rowid DESC LIMIT 1",
                (block_index,),
            ).fetchone()
            return _event_dict(row)
        finally:
            conn.close()


def _event_dict(row: sqlite3.Row) -> dict[str, Any]:
    details_raw = row["details"] or "{}"
    try:
        details = json.loads(details_raw)
    except json.JSONDecodeError:
        details = {"raw": details_raw}
    return {
        "tx_id": row["tx_id"],
        "block_index": int(row["block_index"]),
        "doc_id": row["doc_id"],
        "case_id": row["case_id"],
        "file_hash": row["file_hash"],
        "action": row["action"],
        "performed_by": row["performed_by"],
        "client_ip": row["client_ip"],
        "timestamp": row["timestamp"],
        "details": details,
        "tx_hash": row["tx_hash"],
    }


def get_upload_event(doc_id: str) -> dict[str, Any] | None:
    init_ledger()
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute(
                """
                SELECT * FROM custody_events
                WHERE doc_id = ? AND action = 'UPLOAD'
                ORDER BY block_index ASC LIMIT 1
                """,
                (doc_id,),
            ).fetchone()
            return _event_dict(row) if row else None
        finally:
            conn.close()


def log_document_deletion(doc: Any, performed_by: str, client_ip: str | None, reason: str) -> dict[str, Any]:
    """Record what was deleted, including whether the file still matched its upload digest."""
    path = settings.upload_dir / doc.filename
    current = sha256_file(path) if path.is_file() else None
    return log_custody_event(
        doc_id=doc.id,
        case_id=doc.case_id,
        file_hash=current or doc.sha256,
        action="DELETE",
        performed_by=performed_by,
        client_ip=client_ip,
        details={
            "original_name": doc.original_name,
            "stored_name": doc.filename,
            "file_type": doc.file_type,
            "file_size": doc.file_size,
            "upload_sha256": doc.sha256,
            "sha256_at_deletion": current,
            "file_present": current is not None,
            "reason": reason,
        },
    )


def get_audit_trail(doc_id: str) -> list[dict[str, Any]]:
    init_ledger()
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute(
                """
                SELECT * FROM custody_events
                WHERE doc_id = ?
                ORDER BY block_index ASC, timestamp ASC
                """,
                (doc_id,),
            ).fetchall()
            return [_event_dict(row) for row in rows]
        finally:
            conn.close()


def get_case_events(case_id: str) -> list[dict[str, Any]]:
    init_ledger()
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute(
                """
                SELECT * FROM custody_events
                WHERE case_id = ?
                ORDER BY block_index ASC, timestamp ASC
                """,
                (case_id,),
            ).fetchall()
            return [_event_dict(row) for row in rows]
        finally:
            conn.close()


def validate_chain() -> dict[str, Any]:
    init_ledger()
    with _LOCK:
        conn = _connect()
        try:
            blocks = conn.execute(
                "SELECT * FROM blocks ORDER BY block_index ASC"
            ).fetchall()
            event_count = conn.execute("SELECT COUNT(*) AS n FROM custody_events").fetchone()["n"]
            if not blocks:
                return {
                    "valid": False,
                    "block_count": 0,
                    "event_count": 0,
                    "genesis_hash": None,
                    "tip_hash": None,
                    "notice": "Ledger has no blocks.",
                }
            for i, block in enumerate(blocks):
                expected_prev = _ZERO if i == 0 else blocks[i - 1]["block_hash"]
                if block["prev_hash"] != expected_prev:
                    return {
                        "valid": False,
                        "block_count": len(blocks),
                        "event_count": int(event_count),
                        "genesis_hash": blocks[0]["block_hash"],
                        "tip_hash": blocks[-1]["block_hash"],
                        "notice": f"Broken prev_hash link at block {block['block_index']}.",
                    }
                recomputed = _block_hash(
                    int(block["block_index"]),
                    block["prev_hash"],
                    block["merkle_root"],
                    block["timestamp"],
                    int(block["nonce"]),
                )
                if recomputed != block["block_hash"]:
                    return {
                        "valid": False,
                        "block_count": len(blocks),
                        "event_count": int(event_count),
                        "genesis_hash": blocks[0]["block_hash"],
                        "tip_hash": blocks[-1]["block_hash"],
                        "notice": f"Block hash mismatch at index {block['block_index']}.",
                    }
                # Recompute merkle from stored events in the block.
                txs = conn.execute(
                    """
                    SELECT * FROM custody_events
                    WHERE block_index = ?
                    ORDER BY rowid ASC
                    """,
                    (block["block_index"],),
                ).fetchall()
                merkle = _merkle_root([row["tx_hash"] for row in txs])
                if merkle != block["merkle_root"]:
                    return {
                        "valid": False,
                        "block_count": len(blocks),
                        "event_count": int(event_count),
                        "genesis_hash": blocks[0]["block_hash"],
                        "tip_hash": blocks[-1]["block_hash"],
                        "notice": f"Merkle root mismatch at block {block['block_index']}.",
                    }
                if any(_tx_hash(row) != row["tx_hash"] for row in txs):
                    return {
                        "valid": False,
                        "block_count": len(blocks),
                        "event_count": int(event_count),
                        "genesis_hash": blocks[0]["block_hash"],
                        "tip_hash": blocks[-1]["block_hash"],
                        "notice": f"Custody record altered in block {block['block_index']}.",
                    }
            return {
                "valid": True,
                "block_count": len(blocks),
                "event_count": int(event_count),
                "genesis_hash": blocks[0]["block_hash"],
                "tip_hash": blocks[-1]["block_hash"],
                "notice": "Ledger chain hashes and merkle roots validate.",
            }
        finally:
            conn.close()


def verify_document_integrity(
    *,
    doc_id: str,
    case_id: str,
    filename: str,
    file_path: Path,
    performed_by: str,
    client_ip: str | None = None,
) -> dict[str, Any]:
    upload = get_upload_event(doc_id)
    chain = validate_chain()
    if not file_path.exists():
        status = "MISSING"
        current_hash = ""
        genesis_hash = upload["file_hash"] if upload else ""
        tamper = True
    else:
        current_hash = sha256_file(file_path)
        if not upload:
            status = "UNVERIFIED"
            genesis_hash = ""
            tamper = False
        else:
            genesis_hash = upload["file_hash"]
            tamper = current_hash != genesis_hash
            status = "TAMPERED" if tamper else "INTACT"
            if status == "INTACT" and not chain["valid"]:
                status = "UNVERIFIED"

    event = log_custody_event(
        doc_id=doc_id,
        case_id=case_id,
        file_hash=current_hash or genesis_hash or _ZERO,
        action="VERIFY",
        performed_by=performed_by,
        client_ip=client_ip,
        details={
            "status": status,
            "genesis_hash": genesis_hash,
            "verified_hash": current_hash,
            "filename": filename,
        },
    )
    return {
        "doc_id": doc_id,
        "filename": filename,
        "status": status,
        "genesis_hash": genesis_hash,
        "verified_hash": current_hash,
        "last_verified_at": datetime.now(timezone.utc),
        "chain_valid": bool(chain["valid"]),
        "tamper_detected": bool(tamper),
        "notice": (
            chain["notice"]
            if not chain["valid"]
            else "Compared live file bytes to the genesis UPLOAD digest on the append-only ledger."
            if upload
            else "No UPLOAD custody event found for this document; integrity cannot be proven."
        ),
        "verify_event": event,
    }


def document_status(doc_id: str, file_path: Path | None = None) -> dict[str, Any]:
    upload = get_upload_event(doc_id)
    trail = get_audit_trail(doc_id)
    last = trail[-1] if trail else None
    chain_valid = validate_chain()["valid"]
    if not upload:
        status = "UNVERIFIED"
        genesis = None
    elif file_path is not None and not file_path.exists():
        status = "MISSING"
        genesis = upload["file_hash"]
    elif file_path is not None:
        current = sha256_file(file_path)
        genesis = upload["file_hash"]
        status = "INTACT" if current == genesis else "TAMPERED"
    else:
        # Without opening the file, report last VERIFY if present, else UNVERIFIED-after-upload.
        genesis = upload["file_hash"]
        verify_events = [e for e in trail if e["action"] == "VERIFY"]
        if verify_events:
            last_verify = verify_events[-1]
            status = (last_verify.get("details") or {}).get("status") or "UNVERIFIED"
        else:
            status = "UNVERIFIED"
    if status == "INTACT" and not chain_valid:
        status = "UNVERIFIED"
    return {
        "status": status,
        "genesis_hash": genesis,
        "last_action": last["action"] if last else None,
        "last_event_at": last["timestamp"] if last else None,
        "event_count": len(trail),
    }
