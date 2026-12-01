# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""Worked tutorial demonstrating choicegate on an incomplete four-choice assay.

Demonstrates loading an incomplete four-choice assay specification, computing
exact entrance and occupancy contrast ranges, inspecting the recommended next
manual-verification query, applying an observed answer, and auditing paired
within-run trial records.
"""

from __future__ import annotations

import json
from pathlib import Path

from choicegate import (
    apply_query_answer,
    audit_paired_records,
    infer_contrasts,
    load_assay_json,
    load_paired_csv,
    recommend_next_query,
)

HERE = Path(__file__).resolve().parent


def main() -> None:
    spec = load_assay_json(HERE / "sample_assay.json")
    initial = infer_contrasts(spec)
    print("Initial inference:")
    print(json.dumps(initial.to_dict(), indent=2))

    rec = recommend_next_query(spec, policy="decision_full", top_k=3)
    top = rec["recommended"]
    print("\nTop recommended human-review query:")
    print(json.dumps(top, indent=2))

    # Simulate an experimenter checking the recommended observation and finding
    # 1 subject in the Control region at t=2 (one of the feasible answers).
    query = tuple(top["query"])
    observed_value = top["feasible_answers"][1]
    updated_spec = apply_query_answer(spec, query, observed_value)
    updated = infer_contrasts(updated_spec)
    print(f"\nAfter recording answer {observed_value} for {top['description']}:")
    print(json.dumps(updated.to_dict(), indent=2))

    # Audit paired within-run trial records
    rows = load_paired_csv(HERE / "sample_paired_runs.csv")
    audit = audit_paired_records(rows)
    print("\nPaired-record audit summary:")
    print(json.dumps(audit, indent=2))


if __name__ == "__main__":
    main()
