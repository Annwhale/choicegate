# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""Decision-aware active human-review query recommendation and budget simulation."""

from __future__ import annotations

import copy
import math
import random
import statistics
from fractions import Fraction
from typing import Any, Callable, Mapping

from choicegate.models import AssaySpec, InferenceResult, QueryCandidateScore, QueryId
from choicegate.solver import (
    _coerce_spec,
    freeze_spec,
    make_cached_solver,
    normalized_contrast_width,
)

POLICIES: tuple[str, ...] = (
    "decision_full",
    "decision_no_worst",
    "decision_no_mean",
    "decision_mean_only",
    "endpoint_width",
    "chronological",
    "widest",
    "random",
    "answer_entropy",
    "path_information_gain",
    "path_mass_decision",
)


def candidate_queries(spec: AssaySpec) -> list[QueryId]:
    """Enumerate all uncertain scalar observations in fixed canonical order."""
    out: list[QueryId] = []
    for arm in range(spec.regions):
        for key in ("counts", "entries", "exits"):
            arr = getattr(spec, key)[arm]
            for idx, (lo, hi) in enumerate(arr):
                if lo != hi:
                    out.append((arm, key, idx))  # type: ignore[arg-type]
    if spec.totals is not None:
        for idx, (lo, hi) in enumerate(spec.totals):
            if lo != hi:
                out.append((-1, "totals", idx))
    return out


def query_interval(spec: AssaySpec, query: QueryId) -> tuple[int, int]:
    """Return current ``(lo, hi)`` interval for ``query``."""
    arm, key, idx = query
    if arm == -1:
        assert spec.totals is not None
        return spec.totals[idx]
    return getattr(spec, key)[arm][idx]


def apply_query_answer(spec: AssaySpec, query: QueryId, value: int) -> AssaySpec:
    """Return a new ``AssaySpec`` with ``query`` fixed to exact integer ``value``."""
    v = int(value)
    pair = (v, v)
    arm, key, idx = query
    if arm == -1:
        assert spec.totals is not None
        new_totals = spec.totals[:idx] + (pair,) + spec.totals[idx + 1 :]
        return AssaySpec(
            times=spec.times,
            cap=spec.cap,
            regions=spec.regions,
            counts=spec.counts,
            entries=spec.entries,
            exits=spec.exits,
            shared_population=spec.shared_population,
            event_semantics=spec.event_semantics,
            totals=new_totals,
            target=spec.target,
            event_cap=spec.event_cap,
            region_names=spec.region_names,
        )
    old_field = getattr(spec, key)
    old_arm = old_field[arm]
    new_arm = old_arm[:idx] + (pair,) + old_arm[idx + 1 :]
    new_field = old_field[:arm] + (new_arm,) + old_field[arm + 1 :]
    return AssaySpec(
        times=spec.times,
        cap=spec.cap,
        regions=spec.regions,
        counts=new_field if key == "counts" else spec.counts,
        entries=new_field if key == "entries" else spec.entries,
        exits=new_field if key == "exits" else spec.exits,
        shared_population=spec.shared_population,
        event_semantics=spec.event_semantics,
        totals=spec.totals,
        target=spec.target,
        event_cap=spec.event_cap,
        region_names=spec.region_names,
    )


def describe_query(spec: AssaySpec, query: QueryId) -> str:
    """Format a human-readable description of a scalar review query."""
    arm, key, idx = query
    if arm == -1:
        return f"Verify total simultaneous count across all regions at t={spec.times[idx]:g}"
    rname = (
        spec.region_names[arm]
        if spec.region_names and arm < len(spec.region_names)
        else f"region {arm}"
    )
    if key == "counts":
        return f"Verify count in {rname} at t={spec.times[idx]:g}"
    noun = "entrances into" if key == "entries" else "exits from"
    return f"Verify {noun} {rname} during [{spec.times[idx]:g}, {spec.times[idx + 1]:g})"


def evaluate_query_candidates(
    spec: AssaySpec | Mapping[str, Any],
    solver: Callable[[tuple[Any, ...]], InferenceResult] | None = None,
) -> list[QueryCandidateScore]:
    """Score every non-trivial uncertain observation under exact branch inference.

    Queries with fewer than two feasible answers are logically determined by
    existing constraints and are excluded under all policies.
    """
    c = _coerce_spec(spec)
    cached_solver = solver if solver is not None else make_cached_solver()
    parent = cached_solver(freeze_spec(c))
    if parent.status != "feasible":
        return []

    scored: list[QueryCandidateScore] = []
    for q in candidate_queries(c):
        lo, hi = query_interval(c, q)
        branches: list[tuple[int, InferenceResult]] = []
        for val in range(lo, hi + 1):
            updated = apply_query_answer(c, q, val)
            res = cached_solver(freeze_spec(updated))
            if res.status == "feasible":
                branches.append((val, res))
        if len(branches) < 2:
            continue

        ambiguities = [2 - res.certified_count for _, res in branches]
        masses = [res.path_mass for _, res in branches]
        total_mass = sum(masses)
        if total_mass != parent.path_mass:
            raise AssertionError(
                f"Branch path mass mismatch for query {q}: {total_mass} != {parent.path_mass}"
            )
        probs = [m / total_mass for m in masses]
        scored.append(
            QueryCandidateScore(
                query=q,
                feasible_answers=tuple(v for v, _ in branches),
                worst_ambiguity=max(ambiguities),
                mean_ambiguity=float(statistics.mean(ambiguities)),
                worst_width=max(
                    normalized_contrast_width(c, res) for _, res in branches
                ),
                answer_entropy=math.log(len(branches)),
                path_entropy=round(
                    -math.fsum(p * math.log(p) for p in probs if p > 0.0), 12
                ),
                path_mean_ambiguity=Fraction(
                    sum(m * a for m, a in zip(masses, ambiguities)), total_mass
                ),
                description=describe_query(c, q),
            )
        )
    return scored


def select_query(
    spec: AssaySpec,
    scored: list[QueryCandidateScore],
    policy: str = "decision_full",
    rng: random.Random | None = None,
) -> QueryCandidateScore | None:
    """Choose the next review query according to ``policy``."""
    if not scored:
        return None
    if policy == "random":
        chooser = rng if rng is not None else random.Random(0)
        return chooser.choice(scored)

    def key_fn(row: QueryCandidateScore) -> tuple[Any, ...]:
        q = row.query
        w = row.worst_width
        a = row.worst_ambiguity
        m = row.mean_ambiguity
        if policy == "chronological":
            return (q[2], q[0], q[1])
        if policy == "widest":
            lo, hi = query_interval(spec, q)
            return (-(hi - lo), q)
        if policy == "endpoint_width":
            return (w, q)
        if policy == "decision_full":
            return (a, m, w, q)
        if policy == "decision_no_worst":
            return (m, w, q)
        if policy == "decision_no_mean":
            return (a, w, q)
        if policy == "decision_mean_only":
            return (m, q)
        if policy == "answer_entropy":
            return (-row.answer_entropy, w, q)
        if policy == "path_information_gain":
            return (-row.path_entropy, w, q)
        if policy == "path_mass_decision":
            return (row.path_mean_ambiguity, w, q)
        raise ValueError(f"Unknown policy: {policy!r}. Expected one of {POLICIES}")

    return min(scored, key=key_fn)


def recommend_next_query(
    spec: AssaySpec | Mapping[str, Any],
    policy: str = "decision_full",
    top_k: int = 5,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Run inference and return the top recommended human-review observations."""
    c = _coerce_spec(spec)
    solver = make_cached_solver()
    current = solver(freeze_spec(c))
    scored = evaluate_query_candidates(c, solver=solver)
    best = select_query(c, scored, policy=policy, rng=rng)

    ranked: list[QueryCandidateScore]
    if policy == "random":
        ranked = ([best] if best is not None else []) + [
            r for r in scored if best is None or r.query != best.query
        ]
    else:
        ranked = sorted(
            scored,
            key=lambda row: _rank_key_for_sorting(c, row, policy),
        )
    return {
        "policy": policy,
        "current_inference": current.to_dict(),
        "recommended": None if best is None else best.to_dict(),
        "top_candidates": [row.to_dict() for row in ranked[: max(1, top_k)]],
        "num_nontrivial_candidates": len(scored),
    }


def _rank_key_for_sorting(
    spec: AssaySpec, row: QueryCandidateScore, policy: str
) -> tuple[Any, ...]:
    q = row.query
    w = row.worst_width
    a = row.worst_ambiguity
    m = row.mean_ambiguity
    if policy == "chronological":
        return (q[2], q[0], q[1])
    if policy == "widest":
        lo, hi = query_interval(spec, q)
        return (-(hi - lo), q)
    if policy == "endpoint_width":
        return (w, q)
    if policy == "decision_full":
        return (a, m, w, q)
    if policy == "decision_no_worst":
        return (m, w, q)
    if policy == "decision_no_mean":
        return (a, w, q)
    if policy == "decision_mean_only":
        return (m, q)
    if policy == "answer_entropy":
        return (-row.answer_entropy, w, q)
    if policy == "path_information_gain":
        return (-row.path_entropy, w, q)
    if policy == "path_mass_decision":
        return (row.path_mean_ambiguity, w, q)
    raise ValueError(f"Unknown policy: {policy!r}")


def _scalar_truth(truth: Mapping[str, Any], query: QueryId) -> int:
    arm, key, idx = query
    if arm == -1:
        return int(truth["totals"][idx])
    return int(truth[key][arm][idx])


def simulate_review_budget(
    spec: AssaySpec | Mapping[str, Any],
    truth: Mapping[str, Any],
    policy: str = "decision_full",
    max_queries: int = 6,
    seed: int = 0,
) -> list[dict[str, Any]]:
    """Simulate sequential exact scalar oracle review up to ``max_queries``."""
    c = _coerce_spec(spec)
    solver = make_cached_solver()
    rng = random.Random(seed)
    history: list[dict[str, Any]] = []
    asked: list[list[Any]] = []
    prev_ranges: tuple[tuple[float, float], tuple[float, float]] | None = None

    for budget in range(max_queries + 1):
        res = solver(freeze_spec(c))
        if res.status != "feasible" or res.ranges is None:
            raise RuntimeError(f"Infeasible state encountered at budget {budget}")
        if prev_ranges is not None:
            for (old_lo, old_hi), (new_lo, new_hi) in zip(prev_ranges, res.ranges):
                if not (old_lo <= new_lo <= new_hi <= old_hi):
                    raise AssertionError("Information monotonicity violated")
        history.append(
            {
                "budget": budget,
                "actual_queries": len(asked),
                "ranges": [list(res.ranges[0]), list(res.ranges[1])],
                "labels": [res.entry_status, res.occupancy_status],
                "certified": res.certified_count,
                "normalized_width": normalized_contrast_width(c, res),
                "queries": copy.deepcopy(asked),
            }
        )
        if budget == max_queries:
            break
        scored = evaluate_query_candidates(c, solver=solver)
        chosen = select_query(c, scored, policy=policy, rng=rng)
        if chosen is not None:
            val = _scalar_truth(truth, chosen.query)
            if val not in chosen.feasible_answers:
                raise ValueError(
                    f"Oracle answer {val} for {chosen.query} outside feasible {chosen.feasible_answers}"
                )
            c = apply_query_answer(c, chosen.query, val)
            asked.append([*chosen.query, val])
        prev_ranges = res.ranges
    return history
