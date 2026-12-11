"""Retrieval: dense, BM25, hybrid (Reciprocal Rank Fusion) and cross-encoder reranking."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import config
from .chunking import Chunk
from .index import BM25, load_chunks, load_dense, load_embedder

MODES = ("dense", "bm25", "hybrid", "hybrid_rerank")


@dataclass
class Hit:
    chunk: Chunk
    score: float  # the score that produced this ranking
    scores: dict = field(default_factory=dict)  # every stage's score, for display and debugging


def rrf(rankings: list[list[int]], k: int = config.RRF_K) -> list[tuple[int, float]]:
    """Reciprocal Rank Fusion: score(d) = sum over rankings of 1 / (k + rank), rank from 1."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, start=1):
            scores[doc] = scores.get(doc, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda x: (-x[1], x[0]))


class Retriever:
    def __init__(self, kind: str = config.CHUNKING, embedder=None, reranker=None, load_rerank=True):
        self.kind = kind
        self.chunks = load_chunks(kind)
        self.dense_index = load_dense(kind)
        self.bm25 = BM25(self.chunks)
        self.embedder = embedder or load_embedder()
        self.reranker = reranker
        if self.reranker is None and load_rerank:
            from sentence_transformers import CrossEncoder

            self.reranker = CrossEncoder(config.RERANK_MODEL, device="cpu")
        self.by_uid: dict[str, list[int]] = {}
        for c in self.chunks:
            for u in c.uids:
                self.by_uid.setdefault(u, []).append(c.cid)

    def dense(self, query: str, k: int) -> list[tuple[int, float]]:
        q = self.embedder.encode([config.EMBED_QUERY_PREFIX + query], normalize_embeddings=True,
                                 convert_to_numpy=True).astype("float32")
        scores, ids = self.dense_index.search(q, k)
        return [(int(i), float(s)) for i, s in zip(ids[0], scores[0]) if i >= 0]

    def rerank(self, query: str, cids: list[int]) -> list[tuple[int, float]]:
        if not cids:
            return []
        scores = self.reranker.predict([(query, self.chunks[c].search_text) for c in cids],
                                       batch_size=32, show_progress_bar=False)
        return sorted(zip(cids, (float(s) for s in scores)), key=lambda x: -x[1])

    def search(self, query: str, mode: str = "hybrid_rerank", k: int = 10,
               extra_cids: list[int] | None = None) -> list[Hit]:
        if mode not in MODES:
            raise ValueError(mode)
        n = config.CANDIDATES
        d = self.dense(query, n) if mode != "bm25" else []
        b = self.bm25.top(query, n) if mode != "dense" else []
        dense_s, bm25_s = dict(d), dict(b)
        if mode == "dense":
            ranked = d
        elif mode == "bm25":
            ranked = b
        else:
            ranked = rrf([[i for i, _ in d], [i for i, _ in b]])
        rrf_s = dict(ranked) if mode.startswith("hybrid") else {}
        if mode == "hybrid_rerank":
            pool = [i for i, _ in ranked[: config.RERANK_POOL]]
            for c in extra_cids or []:
                if c not in pool:
                    pool.append(c)
            ranked = self.rerank(query, pool)
        hits = []
        for cid, s in ranked[:k]:
            hits.append(Hit(self.chunks[cid], s, {
                "dense": dense_s.get(cid), "bm25": bm25_s.get(cid), "rrf": rrf_s.get(cid),
                "rerank": s if mode == "hybrid_rerank" else None}))
        return hits


def ranked_verses(hits: list[Hit]) -> list[str]:
    """Flatten chunk hits into a de-duplicated verse ranking (for verse-level metrics)."""
    seen, out = set(), []
    for h in hits:
        for u in h.chunk.uids:
            if u not in seen:
                seen.add(u)
                out.append(u)
    return out
