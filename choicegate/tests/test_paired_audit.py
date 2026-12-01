"""Tests for paired within-run record auditing."""

from __future__ import annotations

from pathlib import Path

from choicegate import audit_paired_records, load_paired_csv

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_paired_audit_certificates():
    rows = load_paired_csv(EXAMPLES / "sample_paired_runs.csv")
    report = audit_paired_records(rows)
    by_key = {(s["candidate"], s["window"]): s for s in report["summaries"]}

    # Stimulus_A in W1 has differences [-25, 10, 19, 7] -> mean +2.75, LOO min -2.67 -> unresolved
    a_w1 = by_key[("Stimulus_A", "W1")]
    assert a_w1["mean_difference"] == 2.75
    assert a_w1["full_sign"] == "positive"
    assert a_w1["omission_certificate"] == "unresolved"

    # Stimulus_A in W1_W2 has differences [-24, 25, 36, 4] -> mean +10.25, all LOO > 0 -> positive
    a_w12 = by_key[("Stimulus_A", "W1_W2")]
    assert a_w12["mean_difference"] == 10.25
    assert a_w12["omission_certificate"] == "positive"

    # Stimulus_B in W1 has differences [-12, 6, 12, 14] -> mean +5.0, all LOO > 0 -> positive
    b_w1 = by_key[("Stimulus_B", "W1")]
    assert b_w1["mean_difference"] == 5.0
    assert b_w1["omission_certificate"] == "positive"

    assert report["cross_window_certificates"]["Stimulus_A"] == "unresolved"
    assert report["cross_window_certificates"]["Stimulus_B"] == "positive"


def test_single_run_unresolved_certificate():
    rows = [{"candidate": "OnlyOne", "window": "W1", "candidate_count": 15, "control_count": 5}]
    report = audit_paired_records(rows)
    s = report["summaries"][0]
    assert s["full_sign"] == "positive"
    assert s["leave_one_out_means"] == []
    assert s["omission_certificate"] == "unresolved"
