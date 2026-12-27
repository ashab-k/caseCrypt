# Phase II Design Note: Hyperledger Fabric Bridge

> **Status**: Design only (no Fabric infrastructure required in Phase I)
> **Related**: [Phase 5 — Blockchain Evidence Integrity](../phases/phase_5.md), [Phase 6 — Workstream 6.4](../phases/phase_6.md)

---

## Purpose

Phase I records custody events (`UPLOAD`, `ACCESS`, `VERIFY`, `TRANSFER`, `EXPORT`) in an append-only SQLite hash-chain ledger (`backend/data/ledger.db`) protected by SQLite `BEFORE UPDATE` / `BEFORE DELETE` triggers and Merkle-chained blocks.

This design note defines the clean adapter boundary so Phase II can swap in a **permissioned Hyperledger Fabric network** without modifying routers, AI pipelines, or the frontend.

---

## Core Invariants (Preserved in Both Backends)

1. **Documents remain off-chain** (only SHA-256 digests and non-PII operational metadata are written to the ledger).
2. **Append-only history** (no mutation or deletion of prior custody transactions).
3. **Deterministic byte verification** (streaming disk bytes through SHA-256 and comparing to the genesis `UPLOAD` digest).
4. **Minimal on-chain PII** (avoid writing raw case text, names, or sensitive personal data into ledger entries; map `performed_by` to a Fabric X.509 identity / MSP ID in Phase II).

---

## Adapter Interface

`services/blockchain_service.py` already exposes the minimal surface required by all callers:

| Function | Phase I (SQLite Ledger) | Phase II (Hyperledger Fabric) |
|---|---|---|
| `init_ledger()` | Creates tables, triggers, genesis block | Connects Fabric Gateway client & verifies channel health |
| `log_custody_event(...)` | Appends a Merkle-hashed block to `ledger.db` | Submits `RecordCustodyEvent` chaincode transaction |
| `get_upload_event(doc_id)` | Queries first `UPLOAD` row | Evaluates `GetGenesisUpload(doc_id)` query |
| `get_audit_trail(doc_id)` | Queries ordered rows for `doc_id` | Evaluates `GetAuditTrail(doc_id)` (composite key scan) |
| `validate_chain()` | Recomputes `prev_hash`, `block_hash`, `merkle_root` | Queries QSCC (`GetChainInfo` / block height + peer endorsement status) |
| `verify_document_integrity(...)` | Re-hashes off-chain file, compares, logs `VERIFY` | Re-hashes off-chain file, invokes `VerifyEvidence` chaincode tx |
| `document_status(doc_id, file_path)` | Derives `INTACT` / `TAMPERED` / `UNVERIFIED` / `MISSING` | Same comparison against Fabric `GetGenesisUpload` |

Selection can be gated by a single setting in `backend/config.py`:

```python
ledger_backend: Literal["sqlite", "fabric"] = "sqlite"
```

---

## Proposed Chaincode Data Model (Go or TypeScript)

- **Composite key**: `custody~{case_id}~{doc_id}~{timestamp}~{tx_id}`
- **Value (JSON)**:
  ```json
  {
    "tx_id": "uuid",
    "doc_id": "uuid",
    "case_id": "uuid",
    "file_hash": "64-hex-sha256",
    "action": "UPLOAD | ACCESS | VERIFY | TRANSFER | EXPORT",
    "actor_msp_id": "LawFirm1MSP",
    "actor_cert_fingerprint": "sha256",
    "timestamp": "RFC3339-UTC",
    "details_digest": "optional-sha256-or-structured-non-pii"
  }
  ```
- **Endorsement policy**: `AND('CourtOrgMSP.peer', 'LawFirmOrgMSP.peer')` (or `OutOf(2, ...)` for multi-party legal consortia).
- **Private Data Collections (optional)**: Store case-specific transfer notes off the shared channel ledger if confidential across participating orgs.

---

## Migration Path

1. Extract a `LedgerBackend` protocol with `SQLiteLedgerBackend` (current code) and `FabricLedgerBackend` (stub using Fabric Gateway SDK).
2. Add dual-write verification script to mirror existing `ledger.db` digests into a testnet channel if historical migration is required.
3. Keep `certificate_service.py` unchanged — it consumes normalized `CustodyEvent` dicts and chain health metadata regardless of backend.
