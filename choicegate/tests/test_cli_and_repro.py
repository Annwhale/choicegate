"""End-to-end CLI and archived-benchmark equivalence tests."""

from __future__ import annotations

import json
from pathlib import Path

from choicegate.active_review import simulate_review_budget
from choicegate.cli import main as cli_main

PKG_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = PKG_ROOT.parent
DATA_DIR = PROJECT_ROOT / "data"


def test_cli_commands_end_to_end(tmp_path: Path, capsys):
    for argv in (
        ["demo"],
        ["infer", str(PKG_ROOT / "examples" / "sample_assay.json"), "-o", str(tmp_path / "infer.json")],
        ["recommend", str(PKG_ROOT / "examples" / "sample_assay.json"), "--policy", "decision_full"],
        ["audit", str(PKG_ROOT / "examples" / "sample_paired_runs.csv"), "-o", str(tmp_path / "audit.json")],
    ):
        rc = cli_main(argv)
        assert rc == 0
        out = json.loads(capsys.readouterr().out)
        assert isinstance(out, dict)
    assert (tmp_path / "infer.json").exists()
    assert (tmp_path / "audit.json").exists()


def test_choicegate_matches_archived_benchmark_cases():
    """Spot-verify choicegate against frozen synthetic and multi-species replay inputs."""
    fixed_inputs_path = DATA_DIR / "fixed_inputs.json"
    complete_results_path = DATA_DIR / "complete_results.json"
    if not fixed_inputs_path.exists() or not complete_results_path.exists():
        return

    items = json.loads(fixed_inputs_path.read_text(encoding="utf-8"))
    archived = json.loads(complete_results_path.read_text(encoding="utf-8"))
    row_lookup = {
        (r["identity"], r["policy"], r["budget"]): r for r in archived["rows"]
    }

    # Check representative synthetic and public-video replay cases across key policies
    sample_identities = [
        "synthetic/two_region_quantized/2026111001/0",
        "synthetic/four_region_asymmetric/2026111001/0",
        "synthetic/four_region_variable_time/2026111001/0",
        "annotation/Koi_5652_952_540/0",
        "annotation/Pigeons_29033_960_540_300f/0",
        "annotation/Pigs_49651_960_540_500f/0",
    ]
    by_id = {item["identity"]: item for item in items}
    for identity in sample_identities:
        item = by_id[identity]
        for policy in ("decision_full", "endpoint_width", "path_mass_decision"):
            hist = simulate_review_budget(
                item["case"],
                item["truth"],
                policy=policy,
                max_queries=6,
                seed=20261110 + item["case_id"],
            )
            for row in hist:
                ref = row_lookup[(identity, policy, row["budget"])]
                assert row["ranges"] == ref["ranges"]
                assert row["labels"] == ref["labels"]
                assert row["certified"] == ref["certified"]
                assert row["queries"] == ref["queries"]
