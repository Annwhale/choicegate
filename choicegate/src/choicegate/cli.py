# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""Command-line interface for choicegate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from choicegate.active_review import POLICIES, recommend_next_query
from choicegate.io import load_assay_json, load_paired_csv, save_report_json
from choicegate.models import AssaySpec
from choicegate.paired_audit import audit_paired_records
from choicegate.solver import infer_contrasts, normalized_contrast_width


def _demo_spec() -> AssaySpec:
    """Built-in four-choice assay illustration matching the worked tutorial."""
    return AssaySpec(
        times=(0.0, 1.0, 2.0, 3.0),
        cap=4,
        regions=4,
        shared_population=True,
        event_semantics="gross",
        counts=(
            ((1, 2), (1, 2), (2, 3), (2, 3)),
            ((0, 1), (0, 1), (0, 2), (0, 1)),
            ((0, 1), (1, 1), (0, 1), (0, 1)),
            ((0, 1), (0, 1), (0, 1), (0, 1)),
        ),
        entries=(
            ((0, 2), (0, 2), (0, 1)),
            ((0, 1), (0, 2), (0, 1)),
            ((0, 1), (0, 1), (0, 1)),
            ((0, 1), (0, 1), (0, 1)),
        ),
        exits=(
            ((0, 1), (0, 1), (0, 1)),
            ((0, 1), (0, 1), (0, 2)),
            ((0, 1), (0, 1), (0, 1)),
            ((0, 1), (0, 1), (0, 1)),
        ),
        totals=((2, 4), (2, 4), (2, 4), (2, 4)),
        target=(0, 1),
        event_cap=2,
        region_names=("Candidate_A", "Control", "Candidate_B", "Candidate_C"),
    )


def _emit(payload: dict, out_path: Path | None) -> None:
    if out_path is not None:
        save_report_json(payload, out_path)
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="choicegate",
        description="Decision-aware exact inference and active review for multi-choice behavioral assays.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_infer = sub.add_parser("infer", help="Compute exact contrast ranges and certificates from an assay JSON.")
    p_infer.add_argument("input", type=Path, help="Path to assay JSON file.")
    p_infer.add_argument("-o", "--output", type=Path, default=None, help="Optional output JSON path.")

    p_rec = sub.add_parser("recommend", help="Recommend the next most informative scalar observation to review.")
    p_rec.add_argument("input", type=Path, help="Path to assay JSON file.")
    p_rec.add_argument("--policy", choices=POLICIES, default="decision_full")
    p_rec.add_argument("--top-k", type=int, default=5)
    p_rec.add_argument("-o", "--output", type=Path, default=None)

    p_audit = sub.add_parser("audit", help="Audit paired within-run trial records from CSV.")
    p_audit.add_argument("input", type=Path, help="Path to paired CSV file.")
    p_audit.add_argument("--candidate-col", default="candidate")
    p_audit.add_argument("--window-col", default="window")
    p_audit.add_argument("--candidate-value-col", default="candidate_count")
    p_audit.add_argument("--control-value-col", default="control_count")
    p_audit.add_argument("-o", "--output", type=Path, default=None)

    p_demo = sub.add_parser("demo", help="Run the built-in four-choice worked tutorial example.")
    p_demo.add_argument("--policy", choices=POLICIES, default="decision_full")
    p_demo.add_argument("--top-k", type=int, default=3)
    p_demo.add_argument("-o", "--output", type=Path, default=None)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "infer":
        spec = load_assay_json(args.input)
        res = infer_contrasts(spec)
        payload = res.to_dict()
        if res.status == "feasible":
            payload["normalized_width"] = normalized_contrast_width(spec, res)
        _emit(payload, args.output)
        return 0

    if args.command == "recommend":
        spec = load_assay_json(args.input)
        payload = recommend_next_query(spec, policy=args.policy, top_k=args.top_k)
        _emit(payload, args.output)
        return 0

    if args.command == "audit":
        rows = load_paired_csv(args.input)
        payload = audit_paired_records(
            rows,
            candidate_key=args.candidate_col,
            window_key=args.window_col,
            candidate_value_key=args.candidate_value_col,
            control_value_key=args.control_value_col,
        )
        _emit(payload, args.output)
        return 0

    if args.command == "demo":
        spec = _demo_spec()
        payload = recommend_next_query(spec, policy=args.policy, top_k=args.top_k)
        _emit(payload, args.output)
        return 0

    parser.print_help(sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
