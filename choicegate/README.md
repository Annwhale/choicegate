# choicegate

**Decision-aware exact regional inference, directional contrast certification, and active review for multi-choice behavioral assays.**

`choicegate` (v1.0.0, MIT license, Python >= 3.9, runtime dependency `numpy >= 1.21`) is a lightweight, open-source Python package for behavioral researchers working with multi-region arenas (Y-mazes, T-mazes, four-choice preference chambers, social-interaction zones, and video-coded behavioral assays).

When automated detectors, occlusions, or partial manual logs yield interval-valued counts or boundary-crossing bounds rather than error-free individual tracks, `choicegate`:

1. **Computes exact feasible contrast ranges** for entrances ($\Delta E$; gross crossings or snapshot gains) and left-sampled regional occupancy ($\Delta O$) under conservation balance ($n_{i+1}^r = n_i^r + e_i^r - x_i^r$) and optional shared-population constraints ($\sum_r n_i^r \le N$).
2. **Issues explicit directional certificates** (`positive`, `negative`, `equal`, `unresolved`, or `inconsistent_evidence`) so researchers avoid over-interpreting ambiguous evidence.
3. **Recommends the next most informative scalar observation** for manual video or record verification using a decision-aware minimax criterion that targets contrast-sign resolution rather than generic interval width.
4. **Audits within-run paired trial tables** via contemporaneous control differences and leave-one-run-out directional sensitivity certificates.

## Installation

From inside the `choicegate/` directory:

```bash
cd choicegate
pip install -e ".[dev]"
pytest
```

For runtime-only installation (without `pytest`):

```bash
pip install -e .
```

## Quickstart (Python API)

```python
from choicegate import (
    apply_query_answer,
    audit_paired_records,
    infer_contrasts,
    load_assay_json,
    load_paired_csv,
    recommend_next_query,
)

# 1. Load an incomplete multi-region assay JSON
spec = load_assay_json("examples/sample_assay.json")
initial = infer_contrasts(spec)
print(initial.status, initial.entry_contrast_range, initial.occupancy_contrast_range)

# 2. Rank the most informative manual check under decision-aware active review
rec = recommend_next_query(spec, policy="decision_full", top_k=3)
top = rec["recommended"]
print(top["description"], "feasible answers:", top["feasible_answers"])

# 3. Record a manually verified integer value and re-run exact inference
updated_spec = apply_query_answer(spec, tuple(top["query"]), value=1)
updated = infer_contrasts(updated_spec)
print(updated.occupancy_contrast_range, updated.occupancy_status)

# 4. Audit a paired within-run trial CSV
rows = load_paired_csv("examples/sample_paired_runs.csv")
audit = audit_paired_records(rows)
print(audit["cross_window_certificates"])
```

## Command-Line Interface

Run from inside `choicegate/`:

```bash
# Built-in four-choice worked tutorial demo
choicegate demo

# Compute exact contrast ranges from an assay JSON
choicegate infer examples/sample_assay.json

# Recommend the next human-review check
choicegate recommend examples/sample_assay.json --policy decision_full --top-k 5

# Audit within-run paired trial counts from a CSV file
choicegate audit examples/sample_paired_runs.csv
```

## Input Data Schemas

### 1. Assay JSON Schema (`infer` / `recommend`)

| Field | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `times` | `list[float]` | Yes | Strictly increasing finite timestamps `[t_0, ..., t_K]` (length $K+1 \ge 2$). |
| `cap` | `int` | Yes | Non-negative integer upper bound $N$ on subject counts (enforced per region $U_i^r \le N$, and across all regions $\sum_r n_i^r \le N$ when `shared_population` is `true`). |
| `regions` | `int` | Yes | Number of monitored regions $R \ge 2$. |
| `counts` | `list[list[[int, int]]]` | Yes | Per-region count bounds `[lo, hi]`, shape `(R, K+1, 2)` with `0 <= lo <= hi <= cap`. |
| `entries` | `list[list[[int, int]]]` | Yes | Per-region entrance bounds `[lo, hi]`, shape `(R, K, 2)` with `0 <= lo <= hi`. |
| `exits` | `list[list[[int, int]]]` | Yes | Per-region exit bounds `[lo, hi]`, shape `(R, K, 2)` with `0 <= lo <= hi`. |
| `shared_population` | `bool` | No (default `true`) | Enforce $\sum_r n_i^r \le N$ at every timestamp. |
| `event_semantics` | `"gross"` or `"snapshot"` | No (default `"gross"`) | `"gross"` allows repeated crossings up to supplied event bounds; `"snapshot"` adds $e_i^r \le n_{i+1}^r, x_i^r \le n_i^r$ (outer relaxation of fixed-identity paths). |
| `totals` | `list[[int, int]]` or `null` | No | Optional total simultaneous count bounds across all regions, shape `(K+1, 2)`. |
| `target` | `[int, int]` | No (default `[0, 1]`) | Ordered pair `[candidate_region, reference_region]` for contrast `candidate - reference`. |
| `event_cap` | `int` or `null` | No | Per-interval event upper bound $M$ used only for width normalization. If omitted, inferred as the maximum upper bound across `entries` and `exits`. |
| `region_names` | `list[str]` | No | Human-readable labels for regions used in CLI/API query descriptions. |

**Constructing integer bounds from upstream trackers (e.g., DeepLabCut, SLEAP, EthoVision, BORIS):**
Count high-confidence detections inside each zone as the lower bound `lo` and add borderline/ambiguous detections (or maximum occluded subjects) to form `hi`; set `entries`/`exits` bounds to `[0, B]` when boundary crossings were not explicitly coded, or narrow around event-logger counts when manual coding was partial.

### 2. Paired Trial CSV Schema (`audit`)

Default columns expected by `choicegate audit` (customizable via `--candidate-col`, `--window-col`, `--candidate-value-col`, `--control-value-col`):

```csv
run_id,window,candidate,candidate_count,control_count
R1,W1,Stimulus_A,20,45
R2,W1,Stimulus_A,22,12
```

## Modeling Notes

- **`inconsistent_evidence`** signals that no integer sequence satisfies all supplied bounds simultaneously; `choicegate` flags the contradiction explicitly instead of imputing a repaired count.
- **Snapshot mode relaxation**: See `tests/test_solver.py::test_snapshot_outer_relaxation_counterexample` for the minimal $N=1$ example showing why `snapshot` mode is exact for the stated aggregate count contract and an outer relaxation of fixed-identity paths.

## License

MIT License. See [LICENSE](LICENSE).
