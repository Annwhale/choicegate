# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""JSON and CSV I/O helpers for choicegate."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Mapping

from choicegate.models import AssaySpec


def load_assay_json(path: str | Path) -> AssaySpec:
    """Load an ``AssaySpec`` from a JSON file."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if "case" in raw and isinstance(raw["case"], Mapping):
        raw = raw["case"]
    return AssaySpec.from_dict(raw)


def save_assay_json(spec: AssaySpec, path: str | Path) -> None:
    """Write an ``AssaySpec`` to a formatted JSON file."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(spec.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_paired_csv(path: str | Path) -> list[dict[str, str]]:
    """Read paired within-run trial records from a UTF-8 CSV file."""
    with Path(path).open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def save_report_json(payload: Mapping[str, Any], path: str | Path) -> None:
    """Write an analysis or recommendation report to JSON."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
