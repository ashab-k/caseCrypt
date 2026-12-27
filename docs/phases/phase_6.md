# Phase 6 — Hardening, Coverage & Production Readiness

> **Status**: 🔨 In Progress (6.3 async jobs & chat persistence, 6.4 custody completeness & Hyperledger bridge note, 6.5 basic observability implemented)
> **Goal**: Improve reliability, legal coverage, and UX of Phases 1–5 without changing the product’s decision-support posture.
> **Depends on**: Phases 1–5 complete
> **Unlocks**: Stronger demos, fewer false positives, closer alignment with current Indian criminal law, and a clearer path to Phase II (Hyperledger)

---

## Why This Phase Exists

Phases 1–5 deliver the full objective stack (extract → research → contradict → integrity). Phase 6 is an **improvement layer**: tighten what already ships, fill known gaps called out in earlier phase docs, and prepare for real-chamber use.

---

## Workstreams

### 6.1 Corpus & Legal Currency (improves Phase 3)

| Item | Improvement |
|---|---|
| BNS / BNSS / BSA | Index or clearly route the 2023 replacement criminal laws effective 1 July 2024 |
| Amendment awareness | Label snapshot date per act; surface “verify current text” more prominently |
| Cross-encoder rerank | Optional retrieval stage discarded in Phase 3 for latency — revisit with a local cross-encoder |
| Query expansion | Deterministic synonym / provision-alias expansion for Indian statute phrasing |

### 6.2 Extraction Quality (improves Phase 2)

| Item | Improvement |
|---|---|
| Batch GPT extraction | One structured call per multi-page bundle where safe, with cost caps |
| OCR confidence | Flag pages below a DPI / confidence threshold for human review |
| Party disambiguation | Stronger separation of caption parties vs names in cited precedents |

### 6.3 Contradiction & Similarity Precision (improves Phase 4)

| Item | Improvement |
|---|---|
| Seeded NLI weights | First-class install path for `nli-deberta-v3-small` under `data/sample_corpus/models/nli-deberta` |
| Async scan jobs | Queue long contradiction runs; poll/status endpoint instead of blocking HTTP |
| Live judgment corpus | Replace or augment `benchmarks.json` with an IL-PCSR-style Indian judgment subset |
| Persisted case chat | Store Q&A turns per case (with citations) for session continuity |

### 6.4 Evidence Integrity Maturity (improves Phase 5)

| Item | Improvement |
|---|---|
| ACCESS on every read path | Log ledger ACCESS when extraction, contradiction, chat, or download touches a file |
| EXPORT / TRANSFER actions | Explicit custody events for certificate download and case handoff |
| External attestation | Optional server-side signature or e-Mudhra / USB token hook (enterprise) |
| Hyperledger bridge | Design note + adapter stub toward Phase II permissioned fabric |

### 6.5 Product & Ops Hardening (cross-cutting)

| Item | Improvement |
|---|---|
| Demo fixtures | Packaged FIR vs bail conflict PDFs + expected contradiction flags |
| Background workers | Shared job runner for extract, contradict, seed rebuild |
| Observability | Structured logs, per-request IDs, basic latency metrics on AI routes |
| Auth refresh | Token refresh / shorter JWT TTL + secure cookie option for browser clients |
| Backup story | Documented volume backup for `casecrypt.db`, `ledger.db`, uploads, Chroma |

---

## Suggested Delivery Order

1. Demo fixtures + seeded NLI install script (fastest demo wins)
2. BNS/BNSS/BSA corpus decision (index vs explicit unsupported notice)
3. Async contradiction jobs
4. Persist case chat + ACCESS logging completeness
5. Hyperledger design note (no infra commitment in Phase I)

---

## Definition of Done (Phase 6)

- [ ] Replacement criminal laws are either indexed or unambiguously refused with guidance
- [x] Contradiction scans can run asynchronously for large cases (`POST/GET /api/cases/{id}/contradictions/jobs`)
- [ ] NLI model can be installed offline via a documented seed command
- [ ] Similarity uses more than static benchmark JSON (or documents why not)
- [x] Case chat history persists per case (`GET/POST/DELETE /api/cases/{id}/chat`)
- [x] Custody ACCESS/EXPORT/TRANSFER events cover the main document touchpoints
- [x] Hyperledger Fabric Phase II bridge design note added (`docs/design/hyperledger_bridge.md`)
- [ ] Demo pack reproduces Phase 4–5 flows without handcrafted pastes

---

## Out of Scope

- Autonomous legal advice or court filing automation
- Replacing lawyer review of AI flags
- Full Hyperledger Fabric production network (Phase II)
- Training a proprietary legal LLM from scratch

---

## Relationship to Earlier Phases

| Prior phase | Phase 6 focus |
|---|---|
| 1 Auth / cases | Token refresh, backup, ops docs |
| 2 OCR / NLP | Confidence flags, batching, party quality |
| 3 RAG | Current-law corpus, rerank, aliases |
| 4 Contradict / similarity / chat | NLI seed, async jobs, judgment corpus, chat persistence |
| 5 Blockchain | Full custody event coverage, signatures, Hyperledger path |
