"""Tests for active review query recommendation and budget simulation."""

from __future__ import annotations

from pathlib import Path

from choicegate import (
    POLICIES,
    evaluate_query_candidates,
    load_assay_json,
    recommend_next_query,
    simulate_review_budget,
)

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_recommend_all_policies_on_sample_assay():
    spec = load_assay_json(EXAMPLES / "sample_assay.json")
    scored = evaluate_query_candidates(spec)
    assert len(scored) > 0
    for policy in POLICIES:
        rec = recommend_next_query(spec, policy=policy, top_k=3)
        assert rec["policy"] == policy
        assert rec["recommended"] is not None
        assert len(rec["top_candidates"]) >= 1
        assert len(rec["recommended"]["feasible_answers"]) >= 2


def test_budget_simulation_is_monotone():
    spec = {
        "times": [0.0, 1.0, 2.0],
        "cap": 2,
        "regions": 2,
        "event_cap": 2,
        "shared_population": True,
        "counts": [[[0, 2], [0, 2], [0, 2]], [[0, 2], [0, 2], [0, 2]]],
        "entries": [[[0, 2], [0, 2]], [[0, 2], [0, 2]]],
        "exits": [[[0, 2], [0, 2]], [[0, 2], [0, 2]]],
        "totals": [[0, 2], [0, 2], [0, 2]],
        "target": [0, 1],
    }
    truth = {
        "counts": [[1, 2, 2], [0, 0, 0]],
        "entries": [[1, 0], [0, 0]],
        "exits": [[0, 0], [0, 0]],
        "totals": [1, 2, 2],
    }
    hist = simulate_review_budget(spec, truth, policy="decision_full", max_queries=4)
    assert len(hist) == 5
    widths = [row["normalized_width"] for row in hist]
    assert all(b <= a + 1e-12 for a, b in zip(widths, widths[1:]))
    assert hist[-1]["certified"] >= hist[0]["certified"]
