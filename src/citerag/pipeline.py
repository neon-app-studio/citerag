"""End-to-end question answering: route, retrieve, gate, generate, verify citations, or refuse."""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field

from . import config
from .citations import check, strip_bad_citations
from .corpus import Corpus
from .errors import SetupError
from .refs import RefParser
from .retrieve import Hit, Retriever

SYSTEM_PROMPT = """You answer questions using ONLY the King James Version passages provided.
Rules:
1. End every sentence that states something from the passages with a citation in square brackets, using \
the reference as written, e.g. [John 3:16] or [Proverbs 3:5-6]. You may cite one verse inside a passage \
range, e.g. [Matthew 6:9].
2. Use only what the passages say. No outside knowledge.
3. If the passages do not answer the question, if the question is about something outside this text, or \
if it rests on a false premise, reply with exactly: NOT_FOUND
4. Be concise: at most 5 sentences. Short quotes are welcome."""

NOT_FOUND = "NOT_FOUND"
REFERENCE_SCORE = 100.0  # stands in for a retrieval score when the user typed an exact reference


@dataclass
class Result:
    question: str
    answer: str
    refused: bool
    reason: str  # answered | reference_not_in_text | low_retrieval_score | model_not_found | no_valid_citations
    route: str  # search | reference | reference_missing
    top_score: float | None
    context: list[dict] = field(default_factory=list)
    citations: dict = field(default_factory=dict)
    raw_answer: str = ""
    timings_ms: dict = field(default_factory=dict)
    llm: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def load_threshold() -> float:
    p = config.RESULTS_DIR / "threshold.json"
    if p.exists():
        return float(json.loads(p.read_text())["threshold"])
    return config.DEFAULT_THRESHOLD


class Pipeline:
    def __init__(self, corpus: Corpus, retriever: Retriever, llm=None, threshold: float | None = None,
                 context_k: int = config.CONTEXT_K, neighbors: int = config.CONTEXT_NEIGHBORS):
        self.corpus, self.retriever, self.llm = corpus, retriever, llm
        self.parser = RefParser(corpus.books)
        self.threshold = load_threshold() if threshold is None else threshold
        self.context_k = context_k
        self.neighbors = neighbors

    # ---- retrieval -------------------------------------------------------------------------
    def retrieve(self, question: str, k: int | None = None) -> tuple[list[Hit], str, list[str]]:
        """Returns (hits, route, missing reference labels)."""
        k = k or self.context_k
        refs = self.parser.find(question)
        verse_refs = [r for r in refs if r.v_start is not None]
        if verse_refs:
            wanted = [u for r in verse_refs for u in r.uids()]
            present = [u for u in wanted if u in self.corpus.by_uid]
            if not present:
                return [], "reference_missing", [r.label(self.corpus.books) for r in verse_refs]
            hits, seen = [], set()
            for u in present:
                for cid in self.retriever.by_uid.get(u, []):
                    if cid not in seen:
                        seen.add(cid)
                        hits.append(Hit(self.retriever.chunks[cid], REFERENCE_SCORE, {"reference": True}))
            # add search hits after the exact verses so the model also sees nearby context
            for h in self.retriever.search(question, "hybrid_rerank", k):
                if h.chunk.cid not in seen and len(hits) < max(k, len(present)):
                    seen.add(h.chunk.cid)
                    hits.append(h)
            return hits, "reference", []
        extra = []
        for r in refs:  # chapter-only reference, e.g. "Psalm 23": let the reranker see that chapter
            for u in self.corpus.chapters.get((r.book, r.chapter), []):
                extra.extend(self.retriever.by_uid.get(u.uid, []))
        return self.retriever.search(question, "hybrid_rerank", k, extra_cids=extra), "search", []

    # ---- context ---------------------------------------------------------------------------
    def passages(self, hits: list[Hit]) -> list[dict]:
        """Context for the LLM. With neighbors > 0, each hit grows to +/- n verses of its chapter
        ("small-to-big"): search stays precise at verse level while the model sees the surrounding
        lines a multi-verse answer needs. Overlapping ranges in a chapter are merged."""
        if self.neighbors <= 0:
            return [{"label": h.chunk.label, "uids": list(h.chunk.uids), "text": h.chunk.text,
                     "prompt_text": h.chunk.text_index, "score": h.score, "scores": h.scores} for h in hits]
        groups: list[dict] = []
        for h in hits:
            c = h.chunk
            lo, hi = c.v_start - self.neighbors, c.v_end + self.neighbors
            for g in groups:
                if g["key"] == (c.book, c.chapter) and lo <= g["hi"] + 1 and hi >= g["lo"] - 1:
                    g["lo"], g["hi"] = min(g["lo"], lo), max(g["hi"], hi)
                    g["hits"].append(h)
                    break
            else:
                groups.append({"key": (c.book, c.chapter), "lo": lo, "hi": hi, "hits": [h]})
        out = []
        for g in groups:
            units = [u for u in self.corpus.chapters[g["key"]] if g["lo"] <= u.verse <= g["hi"]]
            first, last = units[0], units[-1]
            label = (f"{first.book_name} {first.chapter}:{first.verse}" if first is last
                     else f"{first.book_name} {first.chapter}:{first.verse}-{last.verse}")
            best = g["hits"][0]
            out.append({"label": label, "uids": [u.uid for u in units],
                        "text": " ".join(f"({u.verse}) {u.text}" for u in units),
                        "prompt_text": " ".join(f"({u.verse}) {u.text_index}" for u in units),
                        "score": best.score, "scores": best.scores,
                        "hit_labels": [h.chunk.label for h in g["hits"]]})
        return out

    # ---- generation ------------------------------------------------------------------------
    def build_messages(self, question: str, passages: list[dict]) -> list[dict]:
        body = "\n".join(f"[{p['label']}] {p['prompt_text']}" for p in passages)
        user = f"Passages:\n{body}\n\nQuestion: {question}"
        return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]

    def answer(self, question: str) -> Result:
        t0 = time.perf_counter()
        stripped = question.strip()
        if not stripped or len(stripped) > config.MAX_QUESTION_CHARS:
            res = Result(question[:200], "", True, "", "none", None)
            if stripped:
                res.answer = f"Question too long (limit {config.MAX_QUESTION_CHARS} characters)."
                res.reason = "question_too_long"
            else:
                res.answer, res.reason = "Type a question first.", "empty_question"
            return self._done(res, t0)
        hits, route, missing = self.retrieve(question)
        t_ret = (time.perf_counter() - t0) * 1000
        top = hits[0].score if hits else None
        context = self.passages(hits)
        res = Result(question, "", True, "", route, top, context, timings_ms={"retrieval": round(t_ret, 1)})
        if route == "reference_missing":
            res.answer = f"{', '.join(missing)} is not in the KJV text."
            res.reason = "reference_not_in_text"
            return self._done(res, t0)
        if route == "search" and (top is None or top < self.threshold):
            res.answer, res.reason = config.REFUSAL_TEXT, "low_retrieval_score"
            return self._done(res, t0)
        if self.llm is None:
            res.answer, res.reason, res.refused = "(retrieval only: no LLM configured)", "no_llm", False
            return self._done(res, t0)
        t1 = time.perf_counter()
        raw, meta = self.llm.complete(self.build_messages(question, context))
        res.timings_ms["llm"] = round(meta.get("latency_s", 0) * 1000 if meta.get("cached")
                                      else (time.perf_counter() - t1) * 1000, 1)
        res.llm, res.raw_answer = meta, raw
        if raw.strip().upper().startswith(NOT_FOUND):
            res.answer, res.reason = config.REFUSAL_TEXT, "model_not_found"
            return self._done(res, t0)
        context_uids = [u for p in context for u in p["uids"]]
        rep = check(raw, self.parser, self.corpus.by_uid, context_uids)
        res.citations = asdict(rep)
        if not rep.ok:
            res.answer, res.reason = config.REFUSAL_TEXT, "no_valid_citations"
            return self._done(res, t0)
        res.answer = strip_bad_citations(raw, self.parser, set(rep.valid))
        res.refused, res.reason = False, "answered"
        return self._done(res, t0)

    @staticmethod
    def _done(res: Result, t0: float) -> Result:
        res.timings_ms["total"] = round((time.perf_counter() - t0) * 1000, 1)
        return res


def load_default(with_llm: bool = True) -> Pipeline:
    from .corpus import load_jsonl
    from .llm import LLM

    corpus_file = config.DATA_DIR / "corpus" / f"{config.CORPUS_LABEL.lower()}.jsonl"
    index_file = config.DATA_DIR / "index" / config.CHUNKING / "chunks.jsonl"
    if not corpus_file.is_file() or not index_file.is_file():
        raise SetupError(f"Search index '{config.CHUNKING}' not found under {config.DATA_DIR}. "
                         "Build it first: make index (or make index-quick). See the README quickstart.")
    corpus = load_jsonl(corpus_file, config.CORPUS_LABEL)
    return Pipeline(corpus, Retriever(config.CHUNKING), LLM() if with_llm else None)
