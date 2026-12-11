"""Build and load the search indexes: a FAISS dense index and a BM25 keyword index."""

from __future__ import annotations

import json
import re
import time
from dataclasses import asdict
from pathlib import Path

import numpy as np

from . import config
from .chunking import Chunk, make_chunks
from .corpus import Corpus
from .errors import SetupError

_TOKEN = re.compile(r"[a-z0-9]+")
STOPWORDS = frozenset(
    "a an and are as at be but by did do does for from had has have he her his how i in is it its "
    "me my of on or our she so that the their them then there they this to was we were what when "
    "where which who whom why will with you your about says say said bible".split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in STOPWORDS]


def index_dir(kind: str) -> Path:
    return config.DATA_DIR / "index" / kind


def load_embedder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(config.EMBED_MODEL, device="cpu")


def build(corpus: Corpus, kind: str, embedder=None, batch_size: int = 64,
          aid: dict[str, str] | None = None) -> dict:
    import faiss

    chunks = make_chunks(corpus, kind, config.WINDOW_SIZE, config.WINDOW_STRIDE, aid)
    embedder = embedder or load_embedder()
    t0 = time.perf_counter()
    vecs = embedder.encode([c.search_text for c in chunks], batch_size=batch_size,
                           normalize_embeddings=True, show_progress_bar=False,
                           convert_to_numpy=True).astype("float32")
    secs = time.perf_counter() - t0
    index = faiss.IndexFlatIP(vecs.shape[1])  # exact cosine search (vectors are normalized)
    index.add(vecs)
    out = index_dir(kind)
    out.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(out / "dense.faiss"))
    with (out / "chunks.jsonl").open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    meta = {"kind": kind, "chunks": len(chunks), "dim": int(vecs.shape[1]),
            "embed_model": config.EMBED_MODEL, "embed_seconds": round(secs, 1),
            "corpus_units": len(corpus), "corpus_label": corpus.label,
            "search_aid_verses": sum(bool(c.text_aid) for c in chunks)}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    return meta


def load_chunks(kind: str) -> list[Chunk]:
    if not (index_dir(kind) / "chunks.jsonl").is_file():
        raise SetupError(f"Search index '{kind}' not found at {index_dir(kind)}. Run: make index (all four "
                         "indexes, needed for the full evaluation) or make index-quick (the one the app uses).")
    chunks = []
    with (index_dir(kind) / "chunks.jsonl").open(encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            d["uids"] = tuple(d["uids"])
            chunks.append(Chunk(**d))
    return chunks


def load_dense(kind: str):
    import faiss

    return faiss.read_index(str(index_dir(kind) / "dense.faiss"))


class BM25:
    """Okapi BM25 over tokenized chunks (rank-bm25)."""

    def __init__(self, chunks: list[Chunk]):
        from rank_bm25 import BM25Okapi

        self.bm25 = BM25Okapi([tokenize(c.search_text) for c in chunks])

    def top(self, query: str, k: int) -> list[tuple[int, float]]:
        toks = tokenize(query)
        if not toks:
            return []
        scores = self.bm25.get_scores(toks)
        k = min(k, len(scores))
        idx = np.argpartition(-scores, k - 1)[:k]
        idx = idx[np.argsort(-scores[idx])]
        return [(int(i), float(scores[i])) for i in idx if scores[i] > 0]
