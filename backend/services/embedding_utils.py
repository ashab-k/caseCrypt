"""Shared embeddings for Phase 4 — prefers the seeded local MiniLM, falls back offline."""
from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache

import numpy as np

from config import settings

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


@lru_cache(maxsize=1)
def _local_encoder():
    from pathlib import Path

    local = settings.corpus_dir / "models" / "local"
    if local.is_dir():
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(str(local), device="cpu", local_files_only=True)
    return None


def encode_texts(texts: list[str]) -> np.ndarray:
    """Return L2-normalized embeddings. Hashing fallback keeps offline tests usable."""
    if not texts:
        return np.zeros((0, 32), dtype=np.float32)
    try:
        model = _local_encoder()
        if model is not None:
            vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return np.asarray(vectors, dtype=np.float32)
    except Exception:
        pass
    return _hash_embeddings(texts)


def _hash_embeddings(texts: list[str], dim: int = 64) -> np.ndarray:
    out = np.zeros((len(texts), dim), dtype=np.float32)
    for i, text in enumerate(texts):
        for token in tokens(text):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:2], "little") % dim
            sign = 1.0 if digest[2] % 2 == 0 else -1.0
            out[i, idx] += sign
        norm = float(np.linalg.norm(out[i]))
        if norm > 0:
            out[i] /= norm
    return out


def cosine_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    if a.size == 0 or b.size == 0:
        return np.zeros((len(a), len(b)), dtype=np.float32)
    return np.clip(a @ b.T, -1.0, 1.0)


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    if a.size == 0 or b.size == 0:
        return 0.0
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom <= 1e-12:
        return 0.0
    return float(np.clip(np.dot(a, b) / denom, -1.0, 1.0))


def bm25_scores(query_tokens: list[str], corpus: list[list[str]]) -> list[float]:
    """Lightweight BM25 without requiring a fitted index object."""
    if not corpus or not query_tokens:
        return [0.0] * len(corpus)
    n = len(corpus)
    avgdl = sum(len(doc) for doc in corpus) / max(n, 1)
    df: dict[str, int] = {}
    for doc in corpus:
        for term in set(doc):
            df[term] = df.get(term, 0) + 1
    k1, b = 1.5, 0.75
    scores = []
    for doc in corpus:
        tf: dict[str, int] = {}
        for term in doc:
            tf[term] = tf.get(term, 0) + 1
        score = 0.0
        dl = len(doc) or 1
        for term in query_tokens:
            if term not in tf:
                continue
            idf = math.log(1 + (n - df.get(term, 0) + 0.5) / (df.get(term, 0) + 0.5))
            freq = tf[term]
            score += idf * (freq * (k1 + 1)) / (freq + k1 * (1 - b + b * dl / max(avgdl, 1e-9)))
        scores.append(score)
    return scores
