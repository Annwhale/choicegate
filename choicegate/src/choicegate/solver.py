# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""Exact multiregion count-balance inference via layered dynamic programming.

The solver operates on a finite integer observation contract linking regional
counts, entrances, exits, and an optional shared population cap. In ``gross``
mode, repeated crossings within a single interval are permitted up to the
declared event bounds. In ``snapshot`` mode, ``e_i^r <= n_{i+1}^r`` and
``x_i^r <= n_i^r`` are additionally imposed; this aggregate count-event model
is an exact solver over the stated constraints and an outer relaxation of
fixed-identity snapshot membership paths.
"""

from __future__ import annotations

import functools
import itertools
import math
from typing import Any, Callable, Mapping

import numpy as np

from choicegate.models import AssaySpec, ContrastStatus, InferenceResult

ENDPOINTS = ("entries", "left_sampled_occupancy")


def _coerce_spec(spec: AssaySpec | Mapping[str, Any]) -> AssaySpec:
    if isinstance(spec, AssaySpec):
        return spec
    return AssaySpec.from_dict(spec)


def validate_spec(spec: AssaySpec | Mapping[str, Any]) -> AssaySpec:
    """Validate an ``AssaySpec`` and raise ``ValueError`` on contract violations."""
    c = _coerce_spec(spec)
    times = c.times
    r = c.regions
    n = c.cap
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("Finite non-negative integer population cap required")
    if isinstance(r, bool) or not isinstance(r, int) or r < 2:
        raise ValueError("At least two regions required")
    if (
        len(times) < 2
        or not all(math.isfinite(x) for x in times)
        or any(b <= a for a, b in zip(times, times[1:]))
    ):
        raise ValueError("Strictly increasing finite times required")
    if c.event_semantics not in ("gross", "snapshot"):
        raise ValueError(f"Unknown event semantics: {c.event_semantics!r}")

    expected_lengths = (
        ("counts", c.counts, len(times)),
        ("entries", c.entries, len(times) - 1),
        ("exits", c.exits, len(times) - 1),
    )
    for field_name, arr, expected_len in expected_lengths:
        if len(arr) != r or any(len(arm) != expected_len for arm in arr):
            raise ValueError(f"Array shape mismatch for {field_name!r}")
        for arm in arr:
            for pair in arm:
                if len(pair) != 2 or any(
                    isinstance(v, bool) or not isinstance(v, (int, np.integer))
                    for v in pair
                ):
                    raise ValueError(f"Finite integer bounds required for {field_name!r}")
                lo, hi = int(pair[0]), int(pair[1])
                if not (0 <= lo <= hi) or (field_name == "counts" and hi > n):
                    raise ValueError(f"Invalid bound {(lo, hi)} for {field_name!r}")

    s, t = c.target
    if len(c.target) != 2 or s == t or any(x < 0 or x >= r for x in c.target):
        raise ValueError(f"Distinct valid target regions required, got {c.target!r}")

    if c.totals is not None:
        if len(c.totals) != len(times):
            raise ValueError("Total bound shape mismatch")
        for pair in c.totals:
            if len(pair) != 2 or any(
                isinstance(v, bool) or not isinstance(v, (int, np.integer))
                for v in pair
            ):
                raise ValueError("Finite integer total bounds required")
            if not (0 <= int(pair[0]) <= int(pair[1]) <= n):
                raise ValueError(f"Invalid total bound {pair!r}")
    return c


def contrast_status(interval: tuple[float, float]) -> ContrastStatus:
    """Classify a contrast interval into a directional certificate."""
    lo, hi = interval
    if lo > 0:
        return "positive"
    if hi < 0:
        return "negative"
    if lo == 0 and hi == 0:
        return "equal"
    return "unresolved"


def freeze_spec(spec: AssaySpec | Mapping[str, Any]) -> tuple[Any, ...]:
    """Convert an ``AssaySpec`` into a hashable key suitable for LRU caching."""
    c = _coerce_spec(spec)
    return (
        c.times,
        c.cap,
        c.regions,
        c.shared_population,
        c.event_semantics,
        c.counts,
        c.entries,
        c.exits,
        c.totals,
        c.target,
        c.event_cap,
    )


def thaw_spec(key: tuple[Any, ...]) -> AssaySpec:
    """Reconstruct an ``AssaySpec`` from ``freeze_spec``."""
    (
        times,
        cap,
        regions,
        shared_population,
        event_semantics,
        counts,
        entries,
        exits,
        totals,
        target,
        event_cap,
    ) = key
    return AssaySpec(
        times=times,
        cap=cap,
        regions=regions,
        shared_population=shared_population,
        event_semantics=event_semantics,
        counts=counts,
        entries=entries,
        exits=exits,
        totals=totals,
        target=target,
        event_cap=event_cap,
    )


def infer_contrasts(spec: AssaySpec | Mapping[str, Any]) -> InferenceResult:
    """Compute exact feasible entrance and left-sampled occupancy contrasts.

    Parameters
    ----------
    spec:
        ``AssaySpec`` or equivalent dictionary describing observation bounds.

    Returns
    -------
    InferenceResult
        Exact coordinate extrema over all compatible count-event sequences,
        directional certificates, and exact integer path multiplicity.
    """
    c = validate_spec(spec)
    r = c.regions
    cap = c.cap
    k = len(c.times) - 1
    s, t = c.target
    snapshot = c.event_semantics == "snapshot"

    layers: list[np.ndarray] = []
    for i in range(k + 1):
        ranges_i = (range(c.counts[j][i][0], c.counts[j][i][1] + 1) for j in range(r))
        states = list(itertools.product(*ranges_i))
        if c.shared_population:
            states = [x for x in states if sum(x) <= cap]
        if c.totals is not None:
            lo_tot, hi_tot = c.totals[i]
            states = [x for x in states if lo_tot <= sum(x) <= hi_tot]
        if not states:
            return InferenceResult(
                status="inconsistent_evidence",
                entry_contrast_range=None,
                occupancy_contrast_range=None,
                entry_status=None,
                occupancy_status=None,
                path_mass=0,
                layer_sizes=tuple(len(arr) for arr in layers) + (0,),
            )
        layers.append(np.array(states, dtype=np.int64))

    layer_sizes = tuple(len(arr) for arr in layers)
    first = layers[0]
    mins = np.zeros((2, len(first)), dtype=float)
    maxs = mins.copy()
    mass = np.ones(len(first), dtype=object)

    for i, (a, b) in enumerate(zip(layers, layers[1:])):
        # Given fixed adjacent count vectors a and b, balance x = a + e - b
        # uniquely determines exits from entrances.
        delta = a[:, None, :] - b[None, :, :]
        e_lo = np.array([c.entries[j][i][0] for j in range(r)], dtype=np.int64)
        e_hi = np.array([c.entries[j][i][1] for j in range(r)], dtype=np.int64)
        x_lo = np.array([c.exits[j][i][0] for j in range(r)], dtype=np.int64)
        x_hi = np.array([c.exits[j][i][1] for j in range(r)], dtype=np.int64)

        low = np.maximum(e_lo, x_lo - delta)
        high = np.minimum(e_hi, x_hi - delta)
        if snapshot:
            high = np.minimum(high, b[None, :, :])
            high = np.minimum(high, a[:, None, :] - delta)
        if cap == 0:
            high = np.minimum(high, 0)

        valid = np.all(low <= high, axis=2)
        if not np.any(valid & (mass[:, None] > 0)):
            return InferenceResult(
                status="inconsistent_evidence",
                entry_contrast_range=None,
                occupancy_contrast_range=None,
                entry_status=None,
                occupancy_status=None,
                path_mass=0,
                layer_sizes=layer_sizes,
            )

        event_lo = low[:, :, s] - high[:, :, t]
        event_hi = high[:, :, s] - low[:, :, t]
        occ = (a[:, s] - a[:, t]) * (c.times[i + 1] - c.times[i])

        new_min = []
        new_max = []
        for j, (edge_lo, edge_hi) in enumerate(
            ((event_lo, event_hi), (occ[:, None], occ[:, None]))
        ):
            new_min.append(np.min(np.where(valid, mins[j][:, None] + edge_lo, np.inf), axis=0))
            new_max.append(np.max(np.where(valid, maxs[j][:, None] + edge_hi, -np.inf), axis=0))

        multiplicity = np.prod(np.maximum(0, high - low + 1).astype(object), axis=2)
        mass = np.sum(mass[:, None] * np.where(valid, multiplicity, 0), axis=0)
        mins = np.array(new_min)
        maxs = np.array(new_max)

    entry_range = (float(np.min(mins[0])), float(np.max(maxs[0])))
    occ_range = (float(np.min(mins[1])), float(np.max(maxs[1])))
    if not all(math.isfinite(v) for pair in (entry_range, occ_range) for v in pair):
        raise OverflowError("Nonfinite inference output")

    return InferenceResult(
        status="feasible",
        entry_contrast_range=entry_range,
        occupancy_contrast_range=occ_range,
        entry_status=contrast_status(entry_range),
        occupancy_status=contrast_status(occ_range),
        path_mass=int(np.sum(mass)),
        layer_sizes=layer_sizes,
    )


def make_cached_solver(maxsize: int = 30000) -> Callable[[tuple[Any, ...]], InferenceResult]:
    """Create an LRU-cached exact solver keyed by ``freeze_spec``."""

    @functools.lru_cache(maxsize=maxsize)
    def _cached(key: tuple[Any, ...]) -> InferenceResult:
        return infer_contrasts(thaw_spec(key))

    return _cached


def normalized_contrast_width(
    spec: AssaySpec | Mapping[str, Any],
    result: InferenceResult | tuple[tuple[float, float], tuple[float, float]],
) -> float:
    """Compute dimensionless average width across active entrance and occupancy terms."""
    c = _coerce_spec(spec)
    ranges = result.ranges if isinstance(result, InferenceResult) else result
    if ranges is None:
        raise ValueError("Cannot compute normalized width for infeasible evidence")
    horizon = c.times[-1] - c.times[0]
    k = len(c.times) - 1
    ecap = c.inferred_event_cap()
    terms: list[float] = []
    if k > 0 and ecap > 0:
        terms.append((ranges[0][1] - ranges[0][0]) / (2.0 * k * ecap))
    if c.cap is not None and c.cap > 0 and horizon > 0:
        terms.append((ranges[1][1] - ranges[1][0]) / (2.0 * c.cap * horizon))
    if not terms:
        return 0.0
    return sum(terms) / len(terms)
