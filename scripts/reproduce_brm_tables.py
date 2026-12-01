# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""Reproduce benchmark tables and summary statistics."""

from __future__ import annotations

import collections
import concurrent.futures
import csv
import json
import os
import statistics
import time
from pathlib import Path

from choicegate import (
    POLICIES,
    AssaySpec,
    audit_paired_records,
    infer_contrasts,
    load_assay_json,
    recommend_next_query,
)
from choicegate.active_review import apply_query_answer, simulate_review_budget

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
EXAMPLES = ROOT / "choicegate" / "examples"


def _factorized_spec(case_dict: dict) -> AssaySpec:
    targets = case_dict["target"]
    return AssaySpec(
        times=tuple(float(t) for t in case_dict["times"]),
        cap=int(case_dict["cap"]),
        regions=2,
        shared_population=False,
        event_semantics=case_dict.get("event_semantics", "gross"),
        counts=tuple(tuple((int(p[0]), int(p[1])) for p in case_dict["counts"][j]) for j in targets),
        entries=tuple(tuple((int(p[0]), int(p[1])) for p in case_dict["entries"][j]) for j in targets),
        exits=tuple(tuple((int(p[0]), int(p[1])) for p in case_dict["exits"][j]) for j in targets),
        totals=None,
        target=(0, 1),
        event_cap=int(case_dict.get("event_cap", 0)) or None,
    )


def _verify_one_item(payload: tuple) -> int:
    item, replayed_policies, refs = payload
    checked = 0
    for policy in replayed_policies:
        hist = simulate_review_budget(
            item["case"],
            item["truth"],
            policy=policy,
            max_queries=6,
            seed=20261110 + item["case_id"],
        )
        for row in hist:
            r_ranges, r_labels, r_cert, r_queries = refs[(policy, row["budget"])]
            assert row["ranges"] == r_ranges
            assert row["labels"] == r_labels
            assert row["certified"] == r_cert
            assert row["queries"] == r_queries
            checked += 1
    return checked


def verify_tutorial() -> dict:
    spec = load_assay_json(EXAMPLES / "sample_assay.json")
    t0 = time.perf_counter()
    init = infer_contrasts(spec)
    rec = recommend_next_query(spec, policy="decision_full", top_k=3)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    top = rec["recommended"]
    q = tuple(top["query"])
    branch_outcomes = {}
    for ans in top["feasible_answers"]:
        upd = infer_contrasts(apply_query_answer(spec, q, ans))
        branch_outcomes[str(ans)] = upd.to_dict()
    return {
        "initial": init.to_dict(),
        "recommended": top,
        "top_candidates": rec["top_candidates"],
        "branch_outcomes": branch_outcomes,
        "elapsed_ms": round(elapsed_ms, 2),
    }


def verify_benchmark_and_shared_narrowing() -> dict:
    items = json.loads((DATA / "fixed_inputs.json").read_text(encoding="utf-8"))
    archived = json.loads((DATA / "complete_results.json").read_text(encoding="utf-8"))
    rows = archived["rows"]

    # 1. Verify shared-population initial narrowing directly via choicegate.infer_contrasts
    narrow_stats = {"synthetic": {"total": 0, "narrowed": 0, "init_cert_sep": 0, "init_cert_shared": 0},
                    "annotation": {"total": 0, "narrowed": 0, "init_cert_sep": 0, "init_cert_shared": 0}}
    max_layer = {"synthetic": 0, "annotation": 0}
    for item in items:
        suite = item["suite"]
        c = item["case"]
        shared_res = infer_contrasts(c)
        assert shared_res.status == "feasible"
        max_layer[suite] = max(max_layer[suite], max(shared_res.layer_sizes))
        if c["shared_population"]:
            sep_res = infer_contrasts(_factorized_spec(c))
            narrow_stats[suite]["total"] += 1
            narrow_stats[suite]["init_cert_sep"] += sep_res.certified_count
            narrow_stats[suite]["init_cert_shared"] += shared_res.certified_count
            assert shared_res.ranges is not None and sep_res.ranges is not None
            strictly_narrower = any(
                (s_hi - s_lo) < (f_hi - f_lo)
                for (s_lo, s_hi), (f_lo, f_hi) in zip(shared_res.ranges, sep_res.ranges)
            )
            if strictly_narrower:
                narrow_stats[suite]["narrowed"] += 1

    # 2. Verify full 184-case policy replay using choicegate in parallel
    replayed_policies = ("decision_full", "endpoint_width", "decision_no_worst", "decision_no_mean", "decision_mean_only", "path_mass_decision")
    row_lookup = {
        (r["identity"], r["policy"], r["budget"]): (r["ranges"], r["labels"], r["certified"], r["queries"])
        for r in rows
        if r["policy"] in replayed_policies
    }
    t0 = time.perf_counter()
    payloads = []
    for item in items:
        refs = {
            (policy, b): row_lookup[(item["identity"], policy, b)]
            for policy in replayed_policies
            for b in range(7)
        }
        payloads.append((item, replayed_policies, refs))
    workers = min(8, os.cpu_count() or 4)
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
        checked_records = sum(pool.map(_verify_one_item, payloads))
    replay_seconds = round(time.perf_counter() - t0, 2)

    # 3. Build policy budget curves & win/tie/loss summary vs endpoint_width
    policy_summary = {}
    for suite in ("synthetic", "annotation"):
        policy_summary[suite] = {}
        suite_rows = [r for r in rows if r["suite"] == suite]
        base_b6 = {
            r["identity"]: r
            for r in suite_rows
            if r["policy"] == "endpoint_width" and r["budget"] == 6
        }
        for policy in POLICIES:
            curve = []
            for b in range(7):
                rb = [r for r in suite_rows if r["policy"] == policy and r["budget"] == b]
                curve.append(sum(r["certified"] for r in rb))
            b6 = [r for r in suite_rows if r["policy"] == policy and r["budget"] == 6]
            b0 = {r["identity"]: r for r in suite_rows if r["policy"] == policy and r["budget"] == 0}
            wins = sum(r["certified"] > base_b6[r["identity"]]["certified"] for r in b6)
            ties = sum(r["certified"] == base_b6[r["identity"]]["certified"] for r in b6)
            losses = sum(r["certified"] < base_b6[r["identity"]]["certified"] for r in b6)
            entries_cert = sum(r["labels"][0] != "unresolved" for r in b6)
            occ_cert = sum(r["labels"][1] != "unresolved" for r in b6)
            policy_summary[suite][policy] = {
                "cases": len(b6),
                "denominator": 2 * len(b6),
                "initial_certified": curve[0],
                "budget_curve_0_to_6": curve,
                "final_certified": curve[6],
                "additional": curve[6] - curve[0],
                "entries_certified": entries_cert,
                "occupancy_certified": occ_cert,
                "mean_width": round(statistics.fmean(r["normalized_width"] for r in b6), 4),
                "median_selection_seconds": round(statistics.median(r["selection_seconds"] for r in b6), 3),
                "vs_width_wtl": [wins, ties, losses],
            }

    # 4. Per-source breakdown for annotation replay & synthetic regimes (decision_full vs endpoint_width)
    by_source = {}
    for suite in ("synthetic", "annotation"):
        by_source[suite] = {}
        sources = sorted({r["source"] for r in rows if r["suite"] == suite})
        for src in sources:
            b0 = [r for r in rows if r["suite"] == suite and r["source"] == src and r["policy"] == "decision_full" and r["budget"] == 0]
            df = [r for r in rows if r["suite"] == suite and r["source"] == src and r["policy"] == "decision_full" and r["budget"] == 6]
            ew = [r for r in rows if r["suite"] == suite and r["source"] == src and r["policy"] == "endpoint_width" and r["budget"] == 6]
            pm = [r for r in rows if r["suite"] == suite and r["source"] == src and r["policy"] == "path_mass_decision" and r["budget"] == 6]
            by_source[suite][src] = {
                "cases": len(df),
                "denominator": 2 * len(df),
                "initial": sum(r["certified"] for r in b0),
                "endpoint_width": sum(r["certified"] for r in ew),
                "decision_full": sum(r["certified"] for r in df),
                "path_mass_decision": sum(r["certified"] for r in pm),
            }

    return {
        "total_cases": len(items),
        "total_archived_records": len(rows),
        "choicegate_replayed_records_verified": checked_records,
        "choicegate_replay_seconds": replay_seconds,
        "shared_population_narrowing": narrow_stats,
        "max_admissible_layer": max_layer,
        "policy_summary": policy_summary,
        "by_source": by_source,
    }


def verify_empirical_carp_audit() -> dict:
    with (DATA / "all_paired_records.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        paired_rows = list(csv.DictReader(fh))
    # Filter contemporaneous material-vs-fishmeal rows across C1..C4 and C1+C2, C3+C4
    mat_rows = [
        {
            "candidate": r["material"],
            "window": r["window"],
            "candidate_count": float(r["passage_count"]),
            "control_count": float(r["reference_passage_count"]),
        }
        for r in paired_rows
        if r["comparison_family"] == "material_vs_contemporaneous_fishmeal"
    ]
    c1_c4_rows = [r for r in mat_rows if r["window"] in ("C1", "C2", "C3", "C4")]
    audit_all = audit_paired_records(mat_rows)
    audit_c1_c4 = audit_paired_records(c1_c4_rows)
    c1_certs = {
        s["candidate"]: s["omission_certificate"]
        for s in audit_all["summaries"]
        if s["window"] == "C1"
    }
    c12_certs = {
        s["candidate"]: s["omission_certificate"]
        for s in audit_all["summaries"]
        if s["window"] == "C1+C2"
    }
    pair_rows = [
        {
            "candidate": f'{r["material"]} vs {r["reference"]}',
            "window": r["window"],
            "candidate_count": float(r["passage_count"]),
            "control_count": float(r["reference_passage_count"]),
        }
        for r in paired_rows
        if r["comparison_family"] == "same_run_material_pair"
    ]
    pair_audit = audit_paired_records(pair_rows)
    return {
        "total_paired_rows": len(paired_rows),
        "c1_omission_certificates": c1_certs,
        "c1_c2_omission_certificates": c12_certs,
        "cross_c1_to_c4_certificates": audit_c1_c4["cross_window_certificates"],
        "direct_pair_summaries": [
            s for s in pair_audit["summaries"] if s["window"] in ("C1", "C1+C2")
        ],
    }


def main() -> None:
    payload = {
        "tutorial": verify_tutorial(),
        "benchmark": verify_benchmark_and_shared_narrowing(),
        "empirical_audit": verify_empirical_carp_audit(),
    }
    out_path = DATA / "verified_brm_numbers.json"
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Wrote", out_path)
    print(json.dumps({
        "replayed_records_verified": payload["benchmark"]["choicegate_replayed_records_verified"],
        "replay_seconds": payload["benchmark"]["choicegate_replay_seconds"],
        "shared_narrowing": payload["benchmark"]["shared_population_narrowing"],
        "tutorial_initial": payload["tutorial"]["initial"],
        "tutorial_recommended": payload["tutorial"]["recommended"]["description"],
        "c1_pos_neg": {
            "pos": [k for k, v in payload["empirical_audit"]["c1_omission_certificates"].items() if v == "positive"],
            "neg": [k for k, v in payload["empirical_audit"]["c1_omission_certificates"].items() if v == "negative"],
        },
        "c12_pos_neg": {
            "pos": [k for k, v in payload["empirical_audit"]["c1_c2_omission_certificates"].items() if v == "positive"],
            "neg": [k for k, v in payload["empirical_audit"]["c1_c2_omission_certificates"].items() if v == "negative"],
        },
        "cross_c1_c4_resolved": [k for k, v in payload["empirical_audit"]["cross_c1_to_c4_certificates"].items() if v != "unresolved"],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
