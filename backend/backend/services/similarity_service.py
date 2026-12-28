"""Hybrid BM25 (40%) + semantic cosine (60%) case similarity."""
from __future__ import annotations

import json
import logging
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from config import settings
from services.embedding_utils import bm25_scores, cosine_similarity, encode_texts, tokens

logger = logging.getLogger(__name__)

LEXICAL_WEIGHT = 0.40
SEMANTIC_WEIGHT = 0.60
PROVISION_BOOST = 2  # whole numbers: they are how many times a feature is repeated
FACT_BOOST = 2
# Invented examples shipped with the code, so a fresh install has something to compare against.
SEED_BENCHMARKS = Path(__file__).resolve().parent.parent / "seed_data" / "benchmarks.json"


@lru_cache(maxsize=1)
def load_benchmarks() -> list[dict[str, Any]]:
    path = Path(settings.cases_dir) / "benchmarks.json"
    if not path.is_file():
        path = SEED_BENCHMARKS  # your own data/cases/benchmarks.json takes priority
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        logger.warning("Could not load case benchmarks from %s", path, exc_info=True)
        return []


def _parse_json(raw: str, default: Any) -> Any:
    try:
        return json.loads(raw or "")
    except json.JSONDecodeError:
        return default


def build_case_profile(case: Any, pairs: list[tuple[Any, Any]]) -> dict[str, Any]:
    parties: list[str] = []
    claims: list[str] = []
    events: list[str] = []
    provisions: list[str] = []
    for extraction, _document in pairs:
        party_data = _parse_json(extraction.parties_json, {})
        if isinstance(party_data, dict):
            for role in ("petitioner", "respondent", "counsel"):
                parties.extend(str(x) for x in (party_data.get(role) or []) if x)
        claims.extend(str(c) for c in _parse_json(extraction.claims_json, []) if c)
        for event in _parse_json(extraction.events_json, []):
            if isinstance(event, dict) and event.get("description"):
                events.append(str(event["description"]))
        for prov in _parse_json(extraction.cited_provisions_json, []):
            if not isinstance(prov, dict):
                continue
            act = str(prov.get("act") or "").strip()
            section = str(prov.get("section") or "").strip()
            if section:
                label = f"{act} {section}".strip() if act and act != "Unknown" else f"Section {section}"
                provisions.append(label)

    summary_parts = [
        str(getattr(case, "title", "") or ""),
        str(getattr(case, "description", "") or ""),
        " ".join(parties[:12]),
        " ".join(claims[:12]),
        " ".join(events[:12]),
        " ".join(provisions[:20]),
    ]
    # Weighted bag for BM25: repeat boosted features.
    weighted_text = " ".join(
        [
            str(getattr(case, "title", "") or ""),
            str(getattr(case, "description", "") or ""),
            " ".join(claims[:12]) + (" " + " ".join(claims[:12])) * (int(FACT_BOOST) - 1),
            " ".join(events[:12]),
            (" ".join(provisions[:20]) + " ") * int(PROVISION_BOOST),
        ]
    )
    return {
        "id": case.id,
        "title": case.title,
        "case_type": getattr(case, "case_type", "other"),
        "summary": " | ".join(p for p in summary_parts if p.strip()),
        "weighted_text": weighted_text,
        "provisions": sorted(set(provisions)),
        "source": "user_case",
    }


def _benchmark_profile(row: dict[str, Any]) -> dict[str, Any]:
    provisions = [str(p) for p in (row.get("provisions") or [])]
    facts = [str(f) for f in (row.get("key_facts") or [])]
    summary = str(row.get("summary") or "")
    weighted = " ".join(
        [
            str(row.get("title") or ""),
            summary,
            " ".join(facts) + (" " + " ".join(facts)) * (int(FACT_BOOST) - 1),
            (" ".join(provisions) + " ") * int(PROVISION_BOOST),
        ]
    )
    return {
        "id": str(row.get("id") or ""),
        "title": str(row.get("title") or "Benchmark case"),
        "case_type": str(row.get("case_type") or "other"),
        "summary": summary,
        "weighted_text": weighted,
        "provisions": provisions,
        "source": "benchmark",
        "summary_overlap": "; ".join(facts[:3]),
    }


def _normalize(scores: list[float]) -> list[float]:
    if not scores:
        return []
    peak = max(scores)
    if peak <= 0:
        return [0.0] * len(scores)
    return [float(s) / peak for s in scores]


def compute_similarity(
    query_profile: dict[str, Any],
    candidates: list[dict[str, Any]],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    if not candidates:
        return []

    query_tokens = tokens(query_profile["weighted_text"])
    corpus_tokens = [tokens(c["weighted_text"]) for c in candidates]
    lexical = _normalize(bm25_scores(query_tokens, corpus_tokens))

    texts = [query_profile["summary"]] + [c["summary"] for c in candidates]
    vectors = encode_texts(texts)
    qvec = vectors[0]
    semantic = [
        max(0.0, cosine_similarity(qvec, vectors[i + 1])) for i in range(len(candidates))
    ]

    query_provisions = {p.casefold() for p in query_profile.get("provisions") or []}
    matches: list[dict[str, Any]] = []
    for idx, candidate in enumerate(candidates):
        shared = [
            p
            for p in (candidate.get("provisions") or [])
            if p.casefold() in query_provisions
        ]
        combined = LEXICAL_WEIGHT * lexical[idx] + SEMANTIC_WEIGHT * semantic[idx]
        if shared:
            combined = min(1.0, combined + 0.05 * min(len(shared), 3))
        if combined < 0.12:
            continue
        overlap = candidate.get("summary_overlap") or ""
        if not overlap:
            overlap = (candidate.get("summary") or "")[:220]
        matches.append(
            {
                "benchmark_case_id": candidate["id"],
                "case_title": candidate["title"],
                "combined_score": round(combined, 4),
                "lexical_score": round(lexical[idx], 4),
                "semantic_score": round(semantic[idx], 4),
                "shared_sections": shared,
                "summary_overlap": overlap,
                "source": candidate.get("source") or "benchmark",
            }
        )

    matches.sort(key=lambda row: row["combined_score"], reverse=True)
    return matches[:top_k]


def rank_similar_cases(
    case: Any,
    pairs: list[tuple[Any, Any]],
    other_case_profiles: list[dict[str, Any]] | None = None,
    top_k: int = 5,
) -> dict[str, Any]:
    query = build_case_profile(case, pairs)
    candidates = [_benchmark_profile(row) for row in load_benchmarks()]
    if other_case_profiles:
        candidates.extend(other_case_profiles)
    # Never compare a case to itself.
    candidates = [c for c in candidates if c["id"] != case.id]
    matches = compute_similarity(query, candidates, top_k=top_k)
    notice = (
        "Similarity ranks benchmark summaries (the bundled ones are fictional demos) and your other extracted cases. "
        "Scores aid review; they are not precedent authority."
    )
    if not matches:
        notice = (
            "No strong matches found. Upload and extract more cases, or broaden case facts "
            "and cited provisions, then re-run similarity."
        )
    return {
        "matches": matches,
        "candidates_scored": len(candidates),
        "computed_at": datetime.utcnow(),
        "notice": notice,
    }
