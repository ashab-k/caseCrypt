"""Offline Phase 4 regressions — no OpenAI or NLI model download required."""
from __future__ import annotations

import json
import unittest
from types import SimpleNamespace

from services.case_qa_service import answer_case_question, retrieve_case_context
from services.contradiction_service import (
    _heuristic_conflict,
    collect_case_statements,
    detect_contradictions,
)
from services.embedding_utils import bm25_scores, tokens
from services.similarity_service import build_case_profile, compute_similarity, load_benchmarks


def _extraction(raw_text: str, claims: list[str] | None = None, **kwargs):
    return SimpleNamespace(
        raw_text=raw_text,
        claims_json=json.dumps(claims or []),
        parties_json=json.dumps(kwargs.get("parties", {})),
        dates_json=json.dumps(kwargs.get("dates", [])),
        events_json=json.dumps(kwargs.get("events", [])),
        cited_provisions_json=json.dumps(kwargs.get("cited_provisions", [])),
        spacy_entities_json="[]",
    )


def _document(doc_id: str, name: str):
    return SimpleNamespace(id=doc_id, original_name=name, file_type="pdf")


class ContradictionTests(unittest.TestCase):
    def test_heuristic_detects_temporal_alibi_conflict(self):
        a = (
            "Accused was present at the site of the altercation in Indiranagar "
            "at 8:30 PM on 12-01-2024."
        )
        b = (
            "The applicant was attending a corporate conference in Hyderabad "
            "from 10-01-2024 to 14-01-2024."
        )
        ok, score, ctype = _heuristic_conflict(a, b)
        self.assertTrue(ok)
        self.assertGreaterEqual(score, 0.7)
        self.assertIn(ctype, {"temporal", "factual"})

    def test_heuristic_detects_numerical_conflict(self):
        ok, score, ctype = _heuristic_conflict(
            "The complainant claims cheque amount of Rs. 5,00,000 was unpaid.",
            "The accused states the cheque amount unpaid was only Rs. 50,000.",
        )
        self.assertTrue(ok)
        self.assertEqual(ctype, "numerical")
        self.assertGreaterEqual(score, 0.7)

    def test_pipeline_flags_cross_document_conflict(self):
        fir = _extraction(
            "--- Page 2 ---\n"
            "Accused was present at the site of the altercation in Indiranagar "
            "at 8:30 PM on 12-01-2024. The complainant alleges assault with a knife."
        )
        bail = _extraction(
            "--- Page 4 ---\n"
            "The applicant was attending a corporate conference in Hyderabad "
            "from 10-01-2024 to 14-01-2024 and was never present in Indiranagar."
        )
        pairs = [
            (fir, _document("doc-fir", "FIR_Complaint.pdf")),
            (bail, _document("doc-bail", "Bail_Application.docx")),
        ]
        statements = collect_case_statements(pairs)
        self.assertGreaterEqual(len({s.document_id for s in statements}), 2)

        result = detect_contradictions(pairs)
        self.assertGreaterEqual(result["pairs_evaluated"], 1)
        self.assertGreaterEqual(len(result["flags"]), 1)
        flag = result["flags"][0]
        self.assertNotEqual(flag["statement_a"]["document_id"], flag["statement_b"]["document_id"])
        self.assertIn(flag["type"], {"temporal", "factual", "numerical", "testimonial"})

    def test_single_document_skips_scan(self):
        pairs = [
            (
                _extraction("Accused was present at Indiranagar on 12-01-2024."),
                _document("doc-1", "only.pdf"),
            )
        ]
        result = detect_contradictions(pairs)
        self.assertEqual(result["flags"], [])
        self.assertIn("two extracted documents", result["notice"])


class SimilarityTests(unittest.TestCase):
    def test_benchmarks_load(self):
        benches = load_benchmarks()
        self.assertGreaterEqual(len(benches), 3)
        self.assertTrue(all("title" in row for row in benches))

    def test_hybrid_ranks_ipc_murder_case_high(self):
        case = SimpleNamespace(
            id="case-1",
            title="State v. Accused — murder FIR",
            description="Fatal assault in Bengaluru with alibi defence",
            case_type="criminal",
        )
        pairs = [
            (
                _extraction(
                    "FIR alleges murder under Section 302 IPC at Indiranagar. "
                    "Accused claims alibi in Hyderabad. Section 34 IPC also cited.",
                    cited_provisions=[
                        {"act": "IPC", "section": "302", "description": "Section 302 IPC"},
                        {"act": "IPC", "section": "34", "description": "Section 34 IPC"},
                    ],
                    claims=["Accused was present at Indiranagar during the assault."],
                    events=[
                        {
                            "date": "2024-01-12",
                            "description": "Alleged fatal assault in Indiranagar",
                            "type": "incident",
                        }
                    ],
                ),
                _document("d1", "fir.pdf"),
            )
        ]
        profile = build_case_profile(case, pairs)
        candidates = [
            {
                "id": "bench-ipc-302-alibi",
                "title": "State v. Kumar — murder with alibi defence",
                "summary": (
                    "Accused charged under Section 302 IPC for fatal assault in Bengaluru. "
                    "Bail application asserts conference alibi in Hyderabad. Section 34 IPC."
                ),
                "weighted_text": (
                    "Section 302 IPC Section 302 IPC Section 34 IPC murder alibi Bengaluru Hyderabad"
                ),
                "provisions": ["IPC 302", "IPC 34"],
                "source": "benchmark",
                "summary_overlap": "Fatal assault; alibi defence",
            },
            {
                "id": "bench-ni-138",
                "title": "Cheque dishonour",
                "summary": "Section 138 Negotiable Instruments Act cheque bounce dispute",
                "weighted_text": "cheque bounce NI Act 138 unpaid invoice",
                "provisions": ["NI Act 138"],
                "source": "benchmark",
                "summary_overlap": "Cheque dispute",
            },
        ]
        matches = compute_similarity(profile, candidates, top_k=2)
        self.assertGreaterEqual(len(matches), 1)
        self.assertEqual(matches[0]["benchmark_case_id"], "bench-ipc-302-alibi")
        self.assertGreater(matches[0]["combined_score"], matches[-1]["combined_score"] if len(matches) > 1 else 0)

    def test_bm25_prefers_overlapping_tokens(self):
        scores = bm25_scores(tokens("section 302 ipc murder"), [
            tokens("section 302 ipc murder alibi"),
            tokens("cheque bounce negotiable instruments"),
        ])
        self.assertGreater(scores[0], scores[1])


class CaseQaTests(unittest.TestCase):
    def test_retrieves_cited_excerpt(self):
        pairs = [
            (
                _extraction(
                    "--- Page 1 ---\n"
                    "Petitioner Asha Mehta filed an affidavit on 25.08.2020 seeking maintenance.\n"
                    "Respondent Rohan Shah disputes the income figures stated in the petition."
                ),
                _document("doc-aff", "affidavit.pdf"),
            )
        ]
        hits = retrieve_case_context("When was the affidavit filed?", pairs, top_k=3)
        self.assertGreaterEqual(len(hits), 1)
        self.assertTrue(any("25.08.2020" in h["text"] or "affidavit" in h["text"].lower() for h in hits))

    def test_extractive_answer_includes_citation_metadata(self):
        case = SimpleNamespace(id="c1", title="Maintenance petition", description="", case_type="civil")
        pairs = [
            (
                _extraction(
                    "--- Page 2 ---\n"
                    "The petitioner claims interim maintenance of Rs. 20,000 per month under Section 125 CrPC."
                ),
                _document("doc-1", "petition.pdf"),
            )
        ]
        result = answer_case_question(case, "What maintenance is claimed?", pairs)
        self.assertEqual(result["generation_mode"], "extractive")
        self.assertGreaterEqual(len(result["citations"]), 1)
        self.assertEqual(result["citations"][0]["document_name"], "petition.pdf")
        self.assertIn("20,000", result["answer"])


if __name__ == "__main__":
    unittest.main()
