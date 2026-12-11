"""Evaluation CLI.

python -m citerag.evaluate retrieval   # ablation: chunking x retriever, no LLM calls
python -m citerag.evaluate tune        # tune the refusal threshold on the dev split
python -m citerag.evaluate e2e         # full pipeline with the LLM (cached), faithfulness, cost
"""

from __future__ import annotations

import csv
import json
import statistics
import sys
import time

from . import config
from .corpus import load_jsonl
from .errors import SetupError
from .metrics import (
    best_threshold,
    gate_threshold,
    hit_at_k,
    pct,
    recall_at_k,
    reciprocal_rank,
    refusal_scores,
)
from .retrieve import MODES, Retriever, ranked_verses

KS = (1, 5, 10)
OUT = config.RESULTS_DIR


def load_questions() -> list[dict]:
    return [json.loads(x) for x in config.EVAL_FILE.open() if x.strip()]


def load_corpus():
    return load_jsonl(config.DATA_DIR / "corpus" / f"{config.CORPUS_LABEL.lower()}.jsonl", config.CORPUS_LABEL)


def _summ(rows: list[dict]) -> dict:
    out = {"n": len(rows)}
    for key in rows[0]:
        if key not in ("id", "split", "category"):
            out[key] = round(statistics.mean(r[key] for r in rows), 4)
    return out


KINDS = ("verse", "window", "verse_bsb", "window_bsb")


def retrieval() -> None:
    from sentence_transformers import CrossEncoder

    from .index import load_embedder
    from .pipeline import Pipeline

    qs = load_questions()
    corpus = load_corpus()
    emb = load_embedder()
    rer = CrossEncoder(config.RERANK_MODEL, device="cpu")
    per_q, table, scores_out = [], [], []
    for kind in KINDS:
        ret = Retriever(kind, embedder=emb, reranker=rer)
        pipe = Pipeline(corpus, ret, llm=None, threshold=-1e9)
        variants = [*MODES, "hybrid_rerank+router"]
        rows = {v: [] for v in variants}
        for q in qs:
            gold = set(q["gold"])
            for v in variants:
                t0 = time.perf_counter()
                if v == "hybrid_rerank+router":
                    hits, route, _ = pipe.retrieve(q["question"], k=20)
                else:
                    hits, route = ret.search(q["question"], v, k=20), "search"
                ms = (time.perf_counter() - t0) * 1000
                if v == "hybrid_rerank+router":
                    scores_out.append({"id": q["id"], "split": q["split"], "category": q["category"],
                                       "answerable": q["answerable"], "chunking": kind, "route": route,
                                       "top_score": hits[0].score if hits else None})
                if not q["answerable"]:
                    continue
                ranked = ranked_verses(hits)
                r = {"id": q["id"], "split": q["split"], "category": q["category"]}
                for k in KS:
                    r[f"hit@{k}"] = hit_at_k(ranked, gold, k)
                    r[f"recall@{k}"] = recall_at_k(ranked, gold, k)
                r["mrr"] = reciprocal_rank(ranked, gold)
                r["latency_ms"] = ms
                rows[v].append(r)
                per_q.append({"chunking": kind, "variant": v, **r, "top": ranked[:5]})
        for v in variants:
            for split in ("test", "all"):
                sel = [r for r in rows[v] if split == "all" or r["split"] == split]
                table.append({"chunking": kind, "retriever": v, "split": split, **_summ(sel)})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "retrieval_ablation.json").write_text(json.dumps(table, indent=2))
    with (OUT / "retrieval_ablation.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader()
        w.writerows(table)
    with (OUT / "retrieval_per_question.jsonl").open("w") as f:
        for r in per_q:
            f.write(json.dumps(r) + "\n")
    with (OUT / "retrieval_top_scores.jsonl").open("w") as f:
        for r in scores_out:
            f.write(json.dumps(r) + "\n")
    for t in table:
        if t["split"] == "test":
            print(f"{t['chunking']:6} {t['retriever']:22} n={t['n']} hit@1={t['hit@1']:.3f} "
                  f"hit@5={t['hit@5']:.3f} R@5={t['recall@5']:.3f} R@10={t['recall@10']:.3f} "
                  f"MRR={t['mrr']:.3f} ms={t['latency_ms']:.0f}")


def tune(kind: str = config.CHUNKING) -> None:
    rows = [json.loads(x) for x in (OUT / "retrieval_top_scores.jsonl").open()]
    rows = [r for r in rows if r["chunking"] == kind]
    gated = [r for r in rows if r["route"] == "search"]  # exact references bypass the gate

    def score_rows(split):
        return [r for r in gated if r["split"] == split]

    dev = score_rows("dev")
    test = score_rows("test")
    xs, ys = [r["top_score"] for r in dev], [not r["answerable"] for r in dev]
    t, m = gate_threshold(xs, ys, max_false_refusals=0)
    tb, mb = best_threshold(xs, ys)

    def on_test(th):
        return refusal_scores([not r["answerable"] for r in test], [r["top_score"] < th for r in test])

    out = {"chunking": kind, "rerank_model": config.RERANK_MODEL,
           "policy": "strictest gate with zero false refusals on dev (chosen)",
           "threshold": round(t, 4), "dev_gate_only": m, "test_gate_only": on_test(t),
           "alternative_max_balanced_accuracy": {"threshold": round(tb, 4), "dev_gate_only": mb,
                                                 "test_gate_only": on_test(tb)},
           "n_dev": len(dev), "n_test": len(test)}
    (OUT / "threshold.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))


def e2e(splits=("dev", "test"), neighbors: int = config.CONTEXT_NEIGHBORS) -> None:
    from .faithfulness import NLIJudge
    from .llm import LLM, spent_usd
    from .pipeline import Pipeline

    qs = [q for q in load_questions() if q["split"] in splits]
    corpus = load_corpus()
    pipe = Pipeline(corpus, Retriever(config.CHUNKING), LLM(), neighbors=neighbors)
    tag = f"_n{neighbors}"
    judge = NLIJudge()
    verse_text = {u.uid: u.text_index for u in corpus.units}
    items = []
    for q in qs:
        res = pipe.answer(q["question"])
        d = res.to_dict()
        d.update({"id": q["id"], "split": q["split"], "category": q["category"],
                  "answerable": q["answerable"], "gold": q["gold"]})
        if not res.refused:
            d["faithfulness"] = judge.judge(res.raw_answer, pipe.parser, verse_text)
        items.append(d)
        print(q["id"], res.reason, (res.answer[:90] + "...") if len(res.answer) > 90 else res.answer,
              flush=True)
    with (OUT / f"e2e_items{tag}.jsonl").open("w") as f:
        for d in items:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    summary = {s: summarize(items, s) for s in ("test", "dev", "all")}
    summary["config"] = {"chunking": config.CHUNKING, "neighbors": neighbors, "threshold": pipe.threshold,
                         "llm": config.LLM_MODEL, "context_k": pipe.context_k}
    summary["llm_spend_usd_total"] = round(spent_usd(), 4)
    (OUT / f"e2e_summary{tag}.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary["test"], indent=2))
    print("total spend", summary["llm_spend_usd_total"])


def summarize(items: list[dict], split: str) -> dict:
    it = [d for d in items if split == "all" or d["split"] == split]
    ans = [d for d in it if d["answerable"]]
    answered = [d for d in ans if not d["refused"]]
    ref = refusal_scores([not d["answerable"] for d in it], [d["refused"] for d in it])
    cited = [u for d in it if not d["refused"] for u in d["citations"].get("cited", [])]
    valid = [u for d in it if not d["refused"] for u in d["citations"].get("valid", [])]
    gold_hit = [bool(set(d["citations"]["valid"]) & set(d["gold"])) for d in answered]
    gold_prec = [len(set(d["citations"]["valid"]) & set(d["gold"])) / len(d["citations"]["valid"])
                 for d in answered if d["citations"]["valid"]]
    faith = [d["faithfulness"] for d in it if d.get("faithfulness", {}).get("entailed_rate") is not None]
    sents = [s for f in faith for s in f["sentences"]]
    # end-to-end = retrieval + the LLM call's own measured latency (kept in the cache, so cached reruns
    # report the original call time instead of ~0 ms)
    lat_total = [d["timings_ms"]["retrieval"] + d["timings_ms"].get("llm", 0) for d in it]
    lat_ret = [d["timings_ms"]["retrieval"] for d in it]
    lat_llm = [d["timings_ms"]["llm"] for d in it if "llm" in d["timings_ms"]]
    reasons: dict[str, int] = {}
    for d in it:
        reasons[d["reason"]] = reasons.get(d["reason"], 0) + 1

    def r(x):
        return round(x, 4) if isinstance(x, float) else x

    return {k: r(v) for k, v in {
        "n": len(it), "n_answerable": len(ans), "n_out_of_scope": len(it) - len(ans),
        "answer_rate_answerable": len(answered) / len(ans) if ans else None,
        "refusal_precision": ref["precision"], "refusal_recall": ref["recall"], "refusal_f1": ref["f1"],
        "refusal_confusion": {k2: ref[k2] for k2 in ("tp", "fp", "fn", "tn")},
        "citations_total": len(cited),
        "citation_validity": len(valid) / len(cited) if cited else None,
        "answers_citing_gold": sum(gold_hit) / len(gold_hit) if gold_hit else None,
        "citation_precision_vs_gold": statistics.mean(gold_prec) if gold_prec else None,
        "nli_sentence_entailment": sum(s["entailed"] for s in sents) / len(sents) if sents else None,
        "nli_sentence_contradiction": sum(s["contradicted"] for s in sents) / len(sents) if sents else None,
        "nli_answers_fully_entailed": sum(f["all_entailed"] for f in faith) / len(faith) if faith else None,
        "nli_sentences": len(sents),
        "latency_ms_p50_total": pct(lat_total, 50), "latency_ms_p95_total": pct(lat_total, 95),
        "latency_ms_p50_retrieval": pct(lat_ret, 50), "latency_ms_p50_llm": pct(lat_llm, 50),
        "reasons": reasons,
    }.items()}


def resummarize(neighbors: int) -> None:
    tag = f"_n{neighbors}"
    items = [json.loads(x) for x in (OUT / f"e2e_items{tag}.jsonl").open()]
    path = OUT / f"e2e_summary{tag}.json"
    old = json.loads(path.read_text())
    new = {s: summarize(items, s) for s in ("test", "dev", "all")}
    new["config"], new["llm_spend_usd_total"] = old.get("config"), old.get("llm_spend_usd_total")
    path.write_text(json.dumps(new, indent=2))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "retrieval"
    try:
        if cmd == "resummarize":
            resummarize(int(sys.argv[2]))
        elif cmd == "e2e" and len(sys.argv) > 2:
            e2e(neighbors=int(sys.argv[2]))
        else:
            {"retrieval": retrieval, "tune": tune, "e2e": e2e}[cmd]()
    except SetupError as e:
        sys.exit(f"error: {e}")
