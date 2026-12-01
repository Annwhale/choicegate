# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""Data structures for choicegate behavioral assay specifications and outputs."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Literal, Mapping, Sequence

EventSemantics = Literal["gross", "snapshot"]
ContrastStatus = Literal["positive", "negative", "equal", "unresolved"]
InferenceStatus = Literal["feasible", "inconsistent_evidence"]
QueryTargetKey = Literal["counts", "entries", "exits", "totals"]
QueryId = tuple[int, QueryTargetKey, int]


@dataclass(frozen=True)
class AssaySpec:
    """Finite integer observation bounds for a multi-region behavioral assay.

    Attributes
    ----------
    times:
        Strictly increasing observation timestamps ``t_0 < t_1 < ... < t_K``.
    cap:
        Non-negative integer upper bound on simultaneous subjects in the assay.
    regions:
        Number of monitored regions (at least 2).
    counts:
        Per-region count interval bounds ``[lo, hi]`` at each timestamp.
        Shape ``(regions, K + 1, 2)``.
    entries:
        Per-region entrance interval bounds ``[lo, hi]`` on each interval.
        Shape ``(regions, K, 2)``.
    exits:
        Per-region exit interval bounds ``[lo, hi]`` on each interval.
        Shape ``(regions, K, 2)``.
    shared_population:
        If ``True``, enforces ``sum_r n_i^r <= cap`` across all regions.
    event_semantics:
        ``"gross"`` for cumulative physical boundary crossings (allowing
        repeated visits within an interval) or ``"snapshot"`` for aggregate
        snapshot-membership transitions (adding ``e_i^r <= n_{i+1}^r`` and
        ``x_i^r <= n_i^r``; an outer count relaxation of fixed-identity paths).
    totals:
        Optional interval bounds ``[lo, hi]`` on total simultaneous count
        across all regions at each timestamp. Shape ``(K + 1, 2)``.
    target:
        Ordered pair ``(candidate_region, reference_region)`` whose contrast
        ``candidate - reference`` is evaluated.
    event_cap:
        Optional per-interval entrance/exit upper bound used only for width
        normalization. If omitted, inferred from maximum supplied entry/exit
        upper bound.
    region_names:
        Optional human-readable labels for the regions.
    """

    times: tuple[float, ...]
    cap: int
    regions: int
    counts: tuple[tuple[tuple[int, int], ...], ...]
    entries: tuple[tuple[tuple[int, int], ...], ...]
    exits: tuple[tuple[tuple[int, int], ...], ...]
    shared_population: bool = True
    event_semantics: EventSemantics = "gross"
    totals: tuple[tuple[int, int], ...] | None = None
    target: tuple[int, int] = (0, 1)
    event_cap: int | None = None
    region_names: tuple[str, ...] | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "AssaySpec":
        """Construct an ``AssaySpec`` from a plain JSON-compatible mapping."""
        times = tuple(float(t) for t in data["times"])
        counts = tuple(
            tuple((int(p[0]), int(p[1])) for p in arm) for arm in data["counts"]
        )
        entries = tuple(
            tuple((int(p[0]), int(p[1])) for p in arm) for arm in data["entries"]
        )
        exits = tuple(
            tuple((int(p[0]), int(p[1])) for p in arm) for arm in data["exits"]
        )
        raw_totals = data.get("totals")
        totals = (
            None
            if raw_totals is None
            else tuple((int(p[0]), int(p[1])) for p in raw_totals)
        )
        target_raw = data.get("target", (0, 1))
        target = (int(target_raw[0]), int(target_raw[1]))
        raw_names = data.get("region_names")
        region_names = None if raw_names is None else tuple(str(x) for x in raw_names)
        event_cap = data.get("event_cap")
        if event_cap is not None:
            event_cap = int(event_cap)
        return cls(
            times=times,
            cap=int(data["cap"]),
            regions=int(data["regions"]),
            counts=counts,
            entries=entries,
            exits=exits,
            shared_population=bool(data.get("shared_population", True)),
            event_semantics=str(data.get("event_semantics", "gross")),  # type: ignore[arg-type]
            totals=totals,
            target=target,
            event_cap=event_cap,
            region_names=region_names,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize into a plain JSON-compatible dictionary."""
        out: dict[str, Any] = {
            "times": list(self.times),
            "cap": self.cap,
            "regions": self.regions,
            "shared_population": self.shared_population,
            "event_semantics": self.event_semantics,
            "counts": [[list(p) for p in arm] for arm in self.counts],
            "entries": [[list(p) for p in arm] for arm in self.entries],
            "exits": [[list(p) for p in arm] for arm in self.exits],
            "totals": None if self.totals is None else [list(p) for p in self.totals],
            "target": list(self.target),
        }
        if self.event_cap is not None:
            out["event_cap"] = self.event_cap
        if self.region_names is not None:
            out["region_names"] = list(self.region_names)
        return out

    def inferred_event_cap(self) -> int:
        """Return explicit ``event_cap`` or the largest upper event bound."""
        if self.event_cap is not None:
            return self.event_cap
        hi_vals = [p[1] for arm in self.entries for p in arm] + [
            p[1] for arm in self.exits for p in arm
        ]
        return max(hi_vals) if hi_vals else 0


@dataclass(frozen=True)
class InferenceResult:
    """Exact paired contrast ranges and feasibility status."""

    status: InferenceStatus
    entry_contrast_range: tuple[float, float] | None
    occupancy_contrast_range: tuple[float, float] | None
    entry_status: ContrastStatus | None
    occupancy_status: ContrastStatus | None
    path_mass: int
    layer_sizes: tuple[int, ...] = field(default_factory=tuple)

    @property
    def ranges(self) -> tuple[tuple[float, float], tuple[float, float]] | None:
        if self.entry_contrast_range is None or self.occupancy_contrast_range is None:
            return None
        return (self.entry_contrast_range, self.occupancy_contrast_range)

    @property
    def certified_count(self) -> int:
        if self.status != "feasible":
            return 0
        return int(self.entry_status != "unresolved") + int(
            self.occupancy_status != "unresolved"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "ranges": None
            if self.ranges is None
            else [list(self.ranges[0]), list(self.ranges[1])],
            "entry_contrast_range": None
            if self.entry_contrast_range is None
            else list(self.entry_contrast_range),
            "occupancy_contrast_range": None
            if self.occupancy_contrast_range is None
            else list(self.occupancy_contrast_range),
            "entry_status": self.entry_status,
            "occupancy_status": self.occupancy_status,
            "certified_count": self.certified_count,
            "path_mass": self.path_mass,
            "layer_sizes": list(self.layer_sizes),
        }


@dataclass(frozen=True)
class QueryCandidateScore:
    """Decision-aware and diagnostic scores for one candidate review query."""

    query: QueryId
    feasible_answers: tuple[int, ...]
    worst_ambiguity: int
    mean_ambiguity: float
    worst_width: float
    answer_entropy: float
    path_entropy: float
    path_mean_ambiguity: Fraction
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": list(self.query),
            "description": self.description,
            "feasible_answers": list(self.feasible_answers),
            "worst_ambiguity": self.worst_ambiguity,
            "mean_ambiguity": self.mean_ambiguity,
            "worst_width": self.worst_width,
            "answer_entropy": self.answer_entropy,
            "path_entropy": self.path_entropy,
            "path_mean_ambiguity": f"{self.path_mean_ambiguity.numerator}/{self.path_mean_ambiguity.denominator}",
            "path_mean_ambiguity_float": float(self.path_mean_ambiguity),
        }


@dataclass(frozen=True)
class PairedAuditSummary:
    """Within-run paired contrast and leave-one-run-out directional certificate."""

    candidate: str
    window: str
    run_differences: tuple[float, ...]
    mean_difference: float
    above_equal_below: tuple[int, int, int]
    leave_one_out_means: tuple[float, ...]
    full_sign: ContrastStatus
    omission_certificate: ContrastStatus

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate": self.candidate,
            "window": self.window,
            "run_differences": list(self.run_differences),
            "mean_difference": self.mean_difference,
            "above_equal_below": list(self.above_equal_below),
            "leave_one_out_means": list(self.leave_one_out_means),
            "full_sign": self.full_sign,
            "omission_certificate": self.omission_certificate,
        }
