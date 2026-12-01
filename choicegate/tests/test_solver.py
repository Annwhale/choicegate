"""Unit and exhaustive verification tests for choicegate.solver."""

from __future__ import annotations

import copy
import itertools
import random

import pytest

from choicegate import (
    AssaySpec,
    contrast_status,
    freeze_spec,
    infer_contrasts,
    make_cached_solver,
    normalized_contrast_width,
)


def _exhaustive_reference(spec: AssaySpec):
    """Independent brute-force enumeration of all compatible count-event paths."""
    r = spec.regions
    k = len(spec.times) - 1
    s, t = spec.target
    layers = []
    for i in range(k + 1):
        allowed = []
        for state in itertools.product(
            *(range(spec.counts[j][i][0], spec.counts[j][i][1] + 1) for j in range(r))
        ):
            if spec.shared_population and sum(state) > spec.cap:
                continue
            if spec.totals is not None and not (
                spec.totals[i][0] <= sum(state) <= spec.totals[i][1]
            ):
                continue
            allowed.append(state)
        layers.append(allowed)

    values = []
    for path in itertools.product(*layers):
        choices = []
        for i in range(k):
            accepted = []
            for e in itertools.product(
                *(range(spec.entries[j][i][0], spec.entries[j][i][1] + 1) for j in range(r))
            ):
                x = tuple(path[i][j] + e[j] - path[i + 1][j] for j in range(r))
                if any(not (spec.exits[j][i][0] <= x[j] <= spec.exits[j][i][1]) for j in range(r)):
                    continue
                if spec.cap == 0 and any(e[j] or x[j] for j in range(r)):
                    continue
                if spec.event_semantics == "snapshot" and any(
                    e[j] > path[i + 1][j] or x[j] > path[i][j] for j in range(r)
                ):
                    continue
                accepted.append(e)
            choices.append(accepted)
        for events in itertools.product(*choices):
            entry_diff = sum(e[s] - e[t] for e in events)
            occ_diff = sum(
                (path[i][s] - path[i][t]) * (spec.times[i + 1] - spec.times[i])
                for i in range(k)
            )
            values.append((entry_diff, occ_diff))
    if not values:
        return None, 0
    return (
        (
            (min(v[0] for v in values), max(v[0] for v in values)),
            (min(v[1] for v in values), max(v[1] for v in values)),
        ),
        len(values),
    )


@pytest.mark.parametrize("r,k,n,iterations", [(2, 2, 2, 200), (4, 1, 2, 60)])
def test_independent_exhaustive_260_problems(r: int, k: int, n: int, iterations: int):
    rng = random.Random(20261110 + r)
    for number in range(iterations):
        interval = lambda limit: tuple(sorted(rng.choices(range(limit + 1), k=2)))
        spec = AssaySpec(
            regions=r,
            cap=n,
            event_cap=2,
            shared_population=bool(number % 2),
            event_semantics="snapshot" if number % 3 == 0 else "gross",
            times=tuple([0.0, 0.5, 2.0][: k + 1]),
            counts=tuple(tuple(interval(n) for _ in range(k + 1)) for _ in range(r)),
            entries=tuple(tuple(interval(2) for _ in range(k)) for _ in range(r)),
            exits=tuple(tuple(interval(2) for _ in range(k)) for _ in range(r)),
            totals=tuple(interval(n) for _ in range(k + 1)) if number % 4 == 0 else None,
        )
        expected_ranges, expected_mass = _exhaustive_reference(spec)
        actual = infer_contrasts(spec)
        if expected_ranges is None:
            assert actual.status == "inconsistent_evidence"
            assert actual.path_mass == 0
        else:
            assert actual.status == "feasible"
            assert actual.ranges == expected_ranges
            assert actual.path_mass == expected_mass


def test_shared_population_resolves_target_from_other_regions():
    base = dict(
        regions=4,
        cap=4,
        event_cap=2,
        shared_population=True,
        times=[0.0, 1.0],
        totals=None,
        counts=[[[0, 2], [0, 2]], [[0, 0], [0, 0]], [[2, 2], [2, 2]], [[2, 2], [2, 2]]],
        entries=[[[0, 2]] for _ in range(4)],
        exits=[[[0, 2]] for _ in range(4)],
    )
    constrained = infer_contrasts(base)
    base_unconstrained = dict(base, shared_population=False)
    unconstrained = infer_contrasts(base_unconstrained)
    assert constrained.occupancy_contrast_range == (0.0, 0.0)
    assert constrained.occupancy_status == "equal"
    assert unconstrained.occupancy_contrast_range == (0.0, 2.0)
    assert unconstrained.occupancy_status == "unresolved"


def test_snapshot_and_gross_event_semantics_differ():
    gross = AssaySpec(
        regions=2,
        cap=1,
        event_cap=1,
        shared_population=True,
        event_semantics="gross",
        times=(0.0, 1.0),
        counts=(((0, 0), (0, 0)), ((0, 0), (0, 0))),
        entries=(((0, 1),), ((0, 0),)),
        exits=(((0, 1),), ((0, 0),)),
    )
    snap = AssaySpec.from_dict(dict(gross.to_dict(), event_semantics="snapshot"))
    assert infer_contrasts(gross).entry_contrast_range == (0.0, 1.0)
    assert infer_contrasts(snap).entry_contrast_range == (0.0, 0.0)


def test_snapshot_outer_relaxation_counterexample():
    """Verify the minimal N=1 fixed-identity relaxation example documented in the manuscript.

    With N=1, two regions, constant counts (1, 0) -> (1, 0), and region-0 events
    fixed to e=1, x=1, the aggregate snapshot count-balance model is feasible
    with contrast (1, 1), whereas a single fixed identity remaining in region 0
    would have zero snapshot-membership change.
    """
    spec = AssaySpec(
        regions=2,
        cap=1,
        event_cap=1,
        shared_population=True,
        event_semantics="snapshot",
        times=(0.0, 1.0),
        counts=(((1, 1), (1, 1)), ((0, 0), (0, 0))),
        entries=(((1, 1),), ((0, 0),)),
        exits=(((1, 1),), ((0, 0),)),
    )
    res = infer_contrasts(spec)
    assert res.status == "feasible"
    assert res.entry_contrast_range == (1.0, 1.0)
    assert res.occupancy_contrast_range == (1.0, 1.0)


def test_zero_population_excludes_events():
    spec = AssaySpec(
        regions=2,
        cap=0,
        event_cap=1,
        shared_population=True,
        times=(0.0, 1.0),
        counts=(((0, 0), (0, 0)), ((0, 0), (0, 0))),
        entries=(((1, 1),), ((0, 0),)),
        exits=(((1, 1),), ((0, 0),)),
    )
    assert infer_contrasts(spec).status == "inconsistent_evidence"


def test_contradictory_evidence_returns_inconsistent():
    spec = AssaySpec(
        regions=2,
        cap=2,
        event_cap=2,
        shared_population=True,
        times=(0.0, 1.0),
        counts=(((0, 0), (0, 0)), ((0, 0), (0, 0))),
        entries=(((1, 1),), ((0, 0),)),
        exits=(((0, 0),), ((0, 0),)),
    )
    res = infer_contrasts(spec)
    assert res.status == "inconsistent_evidence"
    assert res.ranges is None
    assert res.path_mass == 0


@pytest.mark.parametrize("times", [[0.0, 0.0], [1.0, 0.0], [0.0, float("nan")], [0.0, float("inf")]])
def test_invalid_times_rejected(times):
    spec = dict(
        regions=2,
        cap=1,
        event_cap=1,
        shared_population=False,
        times=times,
        counts=[[[0, 1], [0, 1]]] * 2,
        entries=[[[0, 1]]] * 2,
        exits=[[[0, 1]]] * 2,
    )
    with pytest.raises(ValueError):
        infer_contrasts(spec)


def test_exact_big_integer_path_mass():
    k = 40
    spec = AssaySpec(
        regions=2,
        cap=1,
        event_cap=1,
        shared_population=False,
        times=tuple(float(i) for i in range(k + 1)),
        counts=tuple(tuple((0, 1) for _ in range(k + 1)) for _ in range(2)),
        entries=tuple(tuple((0, 1) for _ in range(k)) for _ in range(2)),
        exits=tuple(tuple((0, 1) for _ in range(k)) for _ in range(2)),
    )
    res = infer_contrasts(spec)
    assert isinstance(res.path_mass, int)
    assert res.path_mass == 4 * (3 ** (2 * k))


def test_cache_and_non_mutation():
    raw = dict(
        regions=2,
        cap=1,
        event_cap=1,
        shared_population=False,
        times=[0.0, 1.0],
        counts=[[[0, 1], [0, 1]]] * 2,
        entries=[[[0, 1]]] * 2,
        exits=[[[0, 1]]] * 2,
    )
    before = copy.deepcopy(raw)
    solver = make_cached_solver()
    assert solver(freeze_spec(raw)) == infer_contrasts(raw)
    assert raw == before
    assert contrast_status((1.0, 2.0)) == "positive"
    assert contrast_status((-2.0, -0.5)) == "negative"
    assert contrast_status((0.0, 0.0)) == "equal"
    assert contrast_status((-1.0, 1.0)) == "unresolved"
    assert normalized_contrast_width(raw, infer_contrasts(raw)) == pytest.approx(1.0)


def test_normalized_width_zero_event_cap():
    spec = AssaySpec(
        regions=2,
        cap=2,
        event_cap=0,
        shared_population=True,
        times=(0.0, 1.0),
        counts=(((0, 2), (0, 2)), ((0, 2), (0, 2))),
        entries=(((0, 0),), ((0, 0),)),
        exits=(((0, 0),), ((0, 0),)),
    )
    res = infer_contrasts(spec)
    assert res.status == "feasible"
    assert res.ranges == ((0.0, 0.0), (-2.0, 2.0))
    # Even when event_cap == 0, occupancy contrast width remains strictly positive
    assert normalized_contrast_width(spec, res) == pytest.approx(1.0)
