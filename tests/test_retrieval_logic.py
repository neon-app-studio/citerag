from citerag.metrics import (
    best_threshold,
    gate_threshold,
    hit_at_k,
    recall_at_k,
    reciprocal_rank,
    refusal_scores,
)
from citerag.retrieve import rrf


def test_rrf_rewards_agreement():
    fused = rrf([[1, 2, 3], [3, 1, 4]], k=60)
    order = [d for d, _ in fused]
    assert order[0] == 1  # ranks 1 and 2
    assert order[1] == 3  # ranks 3 and 1
    assert set(order) == {1, 2, 3, 4}
    assert abs(dict(fused)[1] - (1 / 61 + 1 / 62)) < 1e-12


def test_rrf_single_list_keeps_order():
    assert [d for d, _ in rrf([[5, 6, 7]])] == [5, 6, 7]


def test_retrieval_metrics():
    ranked = ["a", "b", "c", "d"]
    gold = {"c", "z"}
    assert hit_at_k(ranked, gold, 2) == 0.0
    assert hit_at_k(ranked, gold, 3) == 1.0
    assert recall_at_k(ranked, gold, 4) == 0.5
    assert abs(reciprocal_rank(ranked, gold) - 1 / 3) < 1e-12


def test_refusal_scores_and_threshold():
    scores = [5.0, 4.0, -3.0, -6.0]
    should = [False, False, True, True]
    t, m = best_threshold(scores, should)
    assert -3.0 < t <= 4.0
    assert m["balanced_accuracy"] == 1.0
    s = refusal_scores([True, False], [True, True])
    assert s["precision"] == 0.5 and s["recall"] == 1.0


def test_gate_threshold_never_blocks_answerable_on_dev():
    scores = [5.0, -1.0, -0.5, -6.0]
    should = [False, False, True, True]
    t, m = gate_threshold(scores, should, max_false_refusals=0)
    assert m["fp"] == 0 and t <= -1.0 and m["tp"] == 1
