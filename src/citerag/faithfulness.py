"""Free faithfulness check: does each answer sentence follow from the verses it cites? (local NLI model)"""

from __future__ import annotations

import re

import numpy as np

from . import config
from .refs import CITATION_RE, RefParser, extract_citations

_SENT = re.compile(r"(?<=[.!?\]])\s+(?=[A-Z\"\u201c'])")


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text) if s.strip()]


class NLIJudge:
    def __init__(self):
        from sentence_transformers import CrossEncoder

        self.model = CrossEncoder(config.NLI_MODEL, device="cpu")
        cfg = getattr(self.model, "config", None) or self.model.model.config
        labels = {int(k): v.lower() for k, v in cfg.id2label.items()}
        self.idx = {v: k for k, v in labels.items()}

    def judge(self, answer: str, parser: RefParser, verse_text: dict[str, str]) -> dict:
        sentences = split_sentences(answer)
        all_cited = [u for c in extract_citations(answer, parser) for r in c.refs for u in r.uids()]
        rows, pairs = [], []
        for s in sentences:
            cited = [u for c in extract_citations(s, parser) for r in c.refs for u in r.uids()]
            hyp = CITATION_RE.sub("", s).strip()
            if len(hyp.split()) < 3:
                continue
            uids = [u for u in (cited or all_cited) if u in verse_text]
            if not uids:
                continue
            premise = " ".join(verse_text[u] for u in uids)
            rows.append({"sentence": hyp, "cited": uids})
            pairs.append((premise, hyp))
        if not pairs:
            return {"sentences": [], "entailed_rate": None, "all_entailed": None}
        logits = np.asarray(self.model.predict(pairs, show_progress_bar=False))
        probs = np.exp(logits - logits.max(1, keepdims=True))
        probs /= probs.sum(1, keepdims=True)
        for row, p in zip(rows, probs):
            row["entail"] = round(float(p[self.idx["entailment"]]), 3)
            row["contradict"] = round(float(p[self.idx["contradiction"]]), 3)
            row["entailed"] = row["entail"] >= 0.5
            row["contradicted"] = row["contradict"] >= 0.5
        n = len(rows)
        return {"sentences": rows,
                "entailed_rate": sum(r["entailed"] for r in rows) / n,
                "contradicted_rate": sum(r["contradicted"] for r in rows) / n,
                "all_entailed": all(r["entailed"] for r in rows)}
