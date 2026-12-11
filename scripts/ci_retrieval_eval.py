"""CI smoke eval: build indexes over the 12-chapter fixture and check retrieval quality.

No LLM and no secrets. Fails if hybrid+rerank Hit@5 drops below --min-hit5.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("CITERAG_DATA", tempfile.mkdtemp())

from citerag import config  # noqa: E402
from citerag.corpus import load_jsonl  # noqa: E402
from citerag.index import build, load_embedder  # noqa: E402
from citerag.metrics import hit_at_k, reciprocal_rank  # noqa: E402
from citerag.retrieve import MODES, Retriever, ranked_verses  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-hit5", type=float, default=0.65)
    args = ap.parse_args()
    corpus = load_jsonl(ROOT / "tests" / "fixtures" / "mini_kjv.jsonl")
    qs = [json.loads(x) for x in (ROOT / "eval" / "questions.jsonl").open() if x.strip()]
    qs = [q for q in qs if q["answerable"] and q["gold"] and all(g in corpus.by_uid for g in q["gold"])]
    emb = load_embedder()
    build(corpus, "verse", emb)
    ret = Retriever("verse", embedder=emb)
    report = {}
    for mode in MODES:
        hits = [ranked_verses(ret.search(q["question"], mode, 10)) for q in qs]
        report[mode] = {
            "hit@5": sum(hit_at_k(h, set(q["gold"]), 5) for h, q in zip(hits, qs)) / len(qs),
            "mrr": sum(reciprocal_rank(h, set(q["gold"])) for h, q in zip(hits, qs)) / len(qs),
        }
    print(json.dumps({"questions": len(qs), "data_dir": str(config.DATA_DIR), **report}, indent=2))
    return 0 if report["hybrid_rerank"]["hit@5"] >= args.min_hit5 else 1


if __name__ == "__main__":
    sys.exit(main())
