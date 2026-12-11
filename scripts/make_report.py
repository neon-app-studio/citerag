"""Turn results/*.json into results/RESULTS.md (tables pasted into the README). No rounding tricks:
values are printed to 3 decimals exactly as measured."""

from __future__ import annotations

import collections
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
USD = "\u0024"
NAMES = {"dense": "Dense only (bge-small)", "bm25": "BM25 only", "hybrid": "Hybrid (RRF)",
         "hybrid_rerank": "Hybrid + rerank", "hybrid_rerank+router": "Hybrid + rerank + reference router"}
CHUNK = {"verse": "verse", "window": "3-verse window", "verse_bsb": "verse + BSB search aid",
         "window_bsb": "window + BSB search aid"}


def f(x):
    return "n/a" if x is None else f"{x:.3f}"


def main() -> None:
    abl = json.loads((RES / "retrieval_ablation.json").read_text())
    out = []
    for split in ("test", "all"):
        rows = [r for r in abl if r["split"] == split]
        out.append(f"### Retrieval ablation ({split} split, n={rows[0]['n']} answerable questions)\n")
        out.append("| Chunking | Retriever | Hit@1 | Hit@5 | Recall@5 | Recall@10 | MRR | ms/query |")
        out.append("|---|---|---|---|---|---|---|---|")
        for r in rows:
            out.append(f"| {CHUNK[r['chunking']]} | {NAMES[r['retriever']]} | {f(r['hit@1'])} | {f(r['hit@5'])} | "
                       f"{f(r['recall@5'])} | {f(r['recall@10'])} | {f(r['mrr'])} | {r['latency_ms']:.0f} |")
        out.append("")
    per = [json.loads(x) for x in (RES / "retrieval_per_question.jsonl").open()]
    sel = [r for r in per if r["chunking"] == "verse_bsb" and r["variant"] == "hybrid_rerank+router"
           and r["split"] == "test"]
    by = collections.defaultdict(list)
    for r in sel:
        by[r["category"]].append(r)
    out.append("### Final retriever by question type (test split)\n")
    out.append("| Type | n | Hit@5 | Recall@10 | MRR |")
    out.append("|---|---|---|---|---|")
    for c, v in by.items():
        out.append(f"| {c} | {len(v)} | {f(statistics.mean(x['hit@5'] for x in v))} | "
                   f"{f(statistics.mean(x['recall@10'] for x in v))} | {f(statistics.mean(x['mrr'] for x in v))} |")
    out.append("")
    th = json.loads((RES / "threshold.json").read_text())
    out.append("### Refusal gate (rerank score, tuned on dev)\n")
    out.append(f"Threshold {th['threshold']:.3f} ({th['policy']}).\n")
    out.append("| Split | OOS caught by gate | Answerable wrongly blocked |")
    out.append("|---|---|---|")
    for s in ("dev", "test"):
        m = th[f"{s}_gate_only"]
        out.append(f"| {s} | {m['tp']}/{m['tp'] + m['fn']} | {m['fp']}/{m['fp'] + m['tn']} |")
    alt = th["alternative_max_balanced_accuracy"]
    a_d, a_t = alt["dev_gate_only"], alt["test_gate_only"]
    out.append(f"| test, if tuned for best dev balanced accuracy (t={alt['threshold']:.3f}, rejected) | "
               f"{a_t['tp']}/{a_t['tp'] + a_t['fn']} | {a_t['fp']}/{a_t['fp'] + a_t['tn']} |")
    out.append(f"\n(dev at that alternative: {a_d['tp']}/{a_d['tp'] + a_d['fn']} caught, "
               f"{a_d['fp']}/{a_d['fp'] + a_d['tn']} wrongly blocked)\n")
    e = {n: json.loads((RES / f"e2e_summary_n{n}.json").read_text()) for n in (0, 2)}
    out.append("### End-to-end (gpt-6.2-sol), context expansion off vs on\n")
    keys = [("answer_rate_answerable", "Answerable questions answered"),
            ("refusal_recall", "Out-of-scope refused (refusal recall)"),
            ("refusal_precision", "Refusal precision"),
            ("citation_validity", "Citations that exist and were in the context"),
            ("answers_citing_gold", "Answers citing at least one gold verse"),
            ("citation_precision_vs_gold", "Cited verses that are gold (mean per answer)"),
            ("nli_sentence_entailment", "Answer sentences entailed by cited verses (NLI)"),
            ("nli_answers_fully_entailed", "Answers with every sentence entailed (NLI)"),
            ("latency_ms_p50_total", "Latency p50, ms"), ("latency_ms_p95_total", "Latency p95, ms")]
    out.append("| Metric | test, ±0 verses | test, ±2 verses (default) | dev, ±0 | dev, ±2 |")
    out.append("|---|---|---|---|---|")
    for k, label in keys:
        vals = [e[n][s][k] for s in ("test", "dev") for n in (0, 2)]

        def fm(v, k=k):
            return f"{v:.0f}" if k.startswith("latency") else f(v)

        out.append(f"| {label} | {fm(vals[0])} | {fm(vals[1])} | {fm(vals[2])} | {fm(vals[3])} |")
    t0, t2 = e[0]["test"], e[2]["test"]
    out.append(f"\nTest split: {t2['n']} questions ({t2['n_answerable']} answerable, {t2['n_out_of_scope']} "
               f"out-of-scope). Refusal confusion at ±2: {t2['refusal_confusion']}; at ±0: {t0['refusal_confusion']}.")
    out.append(f"Refusal reasons at ±2 (test): {t2['reasons']}.\n")
    use = [json.loads(x) for x in (RES / "llm_usage.jsonl").open() if x.strip()]
    pin, pout = sum(u["prompt_tokens"] for u in use), sum(u["completion_tokens"] for u in use)
    cost = sum(u["cost_usd"] for u in use)
    out.append("### LLM cost (every paid call made by the two evaluation runs)\n")
    out.append("| API calls | Input tokens | Output tokens | Cost (USD, 2 per 1M in, 10 per 1M out) | Mean per call |")
    out.append("|---|---|---|---|---|")
    out.append(f"| {len(use)} | {pin:,} | {pout:,} | {USD}{cost:.4f} | {USD}{cost / len(use):.5f} |")
    (RES / "RESULTS.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
