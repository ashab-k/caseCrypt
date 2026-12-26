# Phase 4 — Contradiction Detection & Case Similarity

> **Status**: ✅ Complete
> **Updated**: 26 December 2026
> **Goal**: Detect cross-document factual, temporal, and testimonial contradictions across case files + compute hybrid case similarity against precedent benchmarks.
> **Depends on**: Phase 1 (cases + documents in SQLite), Phase 2 (OCR + NLP extractions with sentence boundaries and dates)
> **Unlocks**: Phase 5 (immutable audit logging of verified contradiction reports) and unified lawyer dashboard

---

## What This Phase Builds

| Area | What |
|---|---|
| **Backend** | 3-stage contradiction detection pipeline (Semantic filter → DeBERTa NLI → GPT-4o verifier), hybrid BM25 + dense case similarity engine, case-level grounded Q&A router |
| **Frontend** | Contradiction review panel (side-by-side statement diffs, conflict badges, lawyer action buttons), case similarity visualizer with statute alignment, case chat drawer |

---

## Backend Files

| File | Purpose |
|---|---|
| `services/embedding_utils.py` | Shared MiniLM / hashing embeddings + lightweight BM25 |
| `services/contradiction_service.py` | 3-stage contradiction pipeline (candidate pairing, NLI/heuristic scoring, GPT-4o verification) |
| `services/similarity_service.py` | Hybrid BM25 (40%) + semantic cosine (60%) similarity matching across cases + benchmarks |
| `services/case_qa_service.py` | Case-specific RAG over extracted case documents, timeline, and entities |
| `routers/contradictions.py` | POST /cases/{id}/contradictions/detect, GET /cases/{id}/contradictions, PATCH /cases/{id}/contradictions/{flag_id} |
| `routers/similarity.py` | POST /cases/{id}/similarity, GET /cases/{id}/similarity |
| `routers/case_qa.py` | POST /cases/{id}/chat — natural language Q&A grounded in active case docs |
| `data/cases/benchmarks.json` | Static Indian-law benchmark summaries for similarity ranking |

---

## Contradiction Detection Pipeline (3-Stage)

```
Extracted Sentences & Claims from All Documents in Case
                         ↓
[Stage 1: Semantic / Lexical Candidate Pairing]
  - sentence-transformers (seeded MiniLM) or hashing fallback
  - Keeps cross-document pairs with cosine ≥ 0.35, Jaccard ≥ 0.20, or shared place/date/role anchors
                         ↓
[Stage 2: Cross-Encoder NLI Classification]
  - Model: cross-encoder/nli-deberta-v3-small when available
  - Offline fallback: date / place / number / polarity heuristics
  - Retains pairs where contradiction probability ≥ 0.70
                         ↓
[Stage 3: LLM Reasoning & Legal Validation]
  - GPT-4o (temperature=0) with structured output when OPENAI_API_KEY is set
  - Filters false alarms; categorizes Temporal / Factual / Numerical / Testimonial
  - Without a key, stage-2 flags are kept for lawyer review
                         ↓
Output: Flagged contradiction records in SQLite with review status "pending"
```

---

## Case Similarity Engine (Hybrid)

```
Combined Similarity = (0.40 × BM25_Lexical) + (0.60 × Cosine_Semantic)
```

Ranks against `data/cases/benchmarks.json` plus the user's other extracted cases. Cited provisions are boosted 1.5× and core facts 1.2× in the lexical bag.

---

## Case Natural Language Q&A Engine

Retrieves relevant excerpts from case documents, timeline events, and claims. With an OpenAI key, returns cited synthesis validated against exact quotes; otherwise returns labelled excerpts.

---

## API Endpoints

### Contradictions
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/api/cases/{id}/contradictions/detect` | JWT | Triggers full contradiction scan across case documents |
| GET | `/api/cases/{id}/contradictions` | JWT | List flagged contradictions (filter by status) |
| PATCH | `/api/cases/{id}/contradictions/{flag_id}` | JWT | Update review state (`reviewed` / `dismissed`) |

### Similarity
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/api/cases/{id}/similarity` | JWT | Compute similarity against benchmarks + other cases |
| GET | `/api/cases/{id}/similarity` | JWT | Retrieve cached similarity matches |

### Case Q&A
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/api/cases/{id}/chat` | JWT | Query case facts with citation-grounded response |

---

## SQLite Tables (Phase 4)

### `contradictions`
Stores flagged pairs (`statement_a_json`, `statement_b_json`), type, confidence, NLI score, lawyer status/notes, and detection method.

### `case_similarities`
One cached result row per case with `matches_json` and `computed_at`.

---

## Frontend Components

| Component | File | Description |
|---|---|---|
| Contradiction Panel | `components/contradiction/ContradictionPanel.tsx` | Overview badge count, filter tabs |
| Contradiction Card | `components/contradiction/ContradictionCard.tsx` | Side-by-side statements + review actions |
| Similarity Visualizer | `components/similarity/CaseSimilarityView.tsx` | Ranked matches, score breakdown, shared statutes |
| Case Chat Drawer | `components/chat/CaseChatDrawer.tsx` | Case Q&A with expandable citations |

---

## Deliverable / Definition of Done

- [x] Contradiction scanner processes extracted text across multiple documents in a case
- [x] Cross-encoder NLI model filters pairs when available; heuristic fallback works offline
- [x] GPT-4o verification step discards false alarms when an API key is configured
- [x] Lawyer can mark contradiction flags as `reviewed` or `dismissed` with custom notes
- [x] Hybrid similarity endpoint calculates combined lexical (BM25) and semantic score
- [x] Case Chat returns answers citing source document name and page number
- [x] Frontend displays side-by-side comparison cards with responsive status controls

---

## Known Limitations

- Running NLI across all sentence pairs scales quadratically $O(N^2)$; stage 1 filtering is required.
- Without the local MiniLM seed or NLI weights, hashing + heuristic signals are used (more false positives).
- Sarcasm, figurative language, or rhetorical legal arguments may trigger false positives.
- Cross-examination transcripts with contradictory testimony by design require lawyer discretion.
- Benchmark similarity uses curated summaries, not a live Indian judgment corpus.
