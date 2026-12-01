# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""Within-run paired contrast and leave-one-run-out certificate auditing."""

from __future__ import annotations

import collections
import statistics
from typing import Any, Mapping, Sequence

from choicegate.models import ContrastStatus, PairedAuditSummary


def _sign_of_value(val: float) -> ContrastStatus:
    if val > 0:
        return "positive"
    if val < 0:
        return "negative"
    return "equal"


def _certificate_of_means(values: Sequence[float]) -> ContrastStatus:
    if all(v > 0 for v in values):
        return "positive"
    if all(v < 0 for v in values):
        return "negative"
    if all(v == 0 for v in values):
        return "equal"
    return "unresolved"


def audit_paired_records(
    records: Sequence[Mapping[str, Any]],
    candidate_key: str = "candidate",
    window_key: str = "window",
    candidate_value_key: str = "candidate_count",
    control_value_key: str = "control_count",
) -> dict[str, Any]:
    """Compute within-run paired contrasts and leave-one-run-out certificates.

    Each input record represents one contemporaneous candidate-versus-control
    observation within the same trial/run and time window.
    """
    grouped: dict[tuple[str, str], list[float]] = collections.defaultdict(list)
    by_candidate: dict[str, list[float]] = collections.defaultdict(list)

    for row in records:
        cand = str(row[candidate_key])
        win = str(row[window_key])
        diff = float(row[candidate_value_key]) - float(row[control_value_key])
        grouped[(cand, win)].append(diff)

    summaries: list[PairedAuditSummary] = []
    for (cand, win), diffs in sorted(grouped.items()):
        n = len(diffs)
        full_mean = statistics.fmean(diffs)
        above = sum(d > 0 for d in diffs)
        equal = sum(d == 0 for d in diffs)
        below = sum(d < 0 for d in diffs)
        if n > 1:
            loo_means = tuple(
                statistics.fmean(diffs[:i] + diffs[i + 1 :]) for i in range(n)
            )
            cert = _certificate_of_means((full_mean, *loo_means))
            by_candidate[cand].extend((full_mean, *loo_means))
        else:
            loo_means = ()
            cert = "unresolved"
            by_candidate[cand].append(full_mean)

        summaries.append(
            PairedAuditSummary(
                candidate=cand,
                window=win,
                run_differences=tuple(diffs),
                mean_difference=full_mean,
                above_equal_below=(above, equal, below),
                leave_one_out_means=loo_means,
                full_sign=_sign_of_value(full_mean),
                omission_certificate=cert,
            )
        )

    cross_window = {
        cand: _certificate_of_means(vals) for cand, vals in sorted(by_candidate.items())
    }
    return {
        "summaries": [s.to_dict() for s in summaries],
        "cross_window_certificates": cross_window,
    }
