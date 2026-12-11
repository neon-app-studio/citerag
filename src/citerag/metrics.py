"""Retrieval and refusal metrics."""

from __future__ import annotations

import statistics


def hit_at_k(ranked: list[str], gold: set[str], k: int) -> float:
    return float(any(u in gold for u in ranked[:k]))


def recall_at_k(ranked: list[str], gold: set[str], k: int) -> float:
    return len(gold.intersection(ranked[:k])) / len(gold) if gold else 0.0


def reciprocal_rank(ranked: list[str], gold: set[str]) -> float:
    for i, u in enumerate(ranked, start=1):
        if u in gold:
            return 1.0 / i
    return 0.0


def refusal_scores(should_refuse: list[bool], refused: list[bool]) -> dict:
    tp = sum(s and r for s, r in zip(should_refuse, refused))
    fp = sum((not s) and r for s, r in zip(should_refuse, refused))
    fn = sum(s and not r for s, r in zip(should_refuse, refused))
    tn = sum((not s) and (not r) for s, r in zip(should_refuse, refused))
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    n_pos, n_neg = tp + fn, tn + fp
    bal = ((tp / n_pos if n_pos else 0) + (tn / n_neg if n_neg else 0)) / 2
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": prec, "recall": rec, "f1": f1,
            "balanced_accuracy": bal}


def best_threshold(scores: list[float], should_refuse: list[bool]) -> tuple[float, dict]:
    """Pick the gate that maximises balanced accuracy; ties go to the lower (less strict) threshold."""
    cands = sorted(set(scores))
    cands = [cands[0] - 1e-6] + [(a + b) / 2 for a, b in zip(cands, cands[1:])] + [cands[-1] + 1e-6]
    best = None
    for t in cands:
        m = refusal_scores(should_refuse, [s < t for s in scores])
        if best is None or m["balanced_accuracy"] > best[1]["balanced_accuracy"] + 1e-12:
            best = (t, m)
    return best


def gate_threshold(scores: list[float], should_refuse: list[bool], max_false_refusals: int = 0):
    """Strictest gate that wrongly refuses at most max_false_refusals answerable dev questions.

    The gate sits before the LLM. A question it lets through can still be refused by the model
    (NOT_FOUND) or by the citation check, but a question it wrongly blocks is lost for good, so it
    is tuned to protect answerable questions first and catch out-of-scope ones second.
    """
    cands = sorted(set(scores))
    cands = [cands[0] - 1e-6] + [(a + b) / 2 for a, b in zip(cands, cands[1:])] + [cands[-1] + 1e-6]
    best = None
    for t in cands:
        m = refusal_scores(should_refuse, [s < t for s in scores])
        if m["fp"] <= max_false_refusals:
            best = (t, m)
    return best


def pct(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    if len(values) == 1:
        return values[0]
    return statistics.quantiles(values, n=100, method="inclusive")[int(q) - 1]
