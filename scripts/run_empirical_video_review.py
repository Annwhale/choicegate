# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""End-to-end empirical video active-review audit on 24 prediction-blinded frames."""
from __future__ import annotations

import json
import sys
from pathlib import Path
import numpy as np
from matplotlib.path import Path as Polygon

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "choicegate" / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "choicegate" / "src"))

from choicegate import AssaySpec, apply_query_answer, infer_contrasts, recommend_next_query


def _poly_count(frame: dict, threshold: float) -> int:
    boxes = np.asarray(frame["boxes"], float).reshape(-1, 4)
    if len(boxes) == 0:
        return 0
    centres = (boxes[:, :2] + boxes[:, 2:]) / 2.0
    mask = (np.asarray(frame["scores"], float) >= threshold) & Polygon(
        frame["polygon"]
    ).contains_points(centres)
    return int(mask.sum())


def run_empirical_video_audit() -> dict:
    ref_path = ROOT / "data" / "video_audit" / "reference_and_predictions.json"
    frames = json.loads(ref_path.read_text(encoding="utf-8"))["frames"]

    pairs: dict[str, dict[int, dict]] = {}
    for frame in frames:
        pid = frame["id"].split("_")[0]
        pairs.setdefault(pid, {})[int(frame["camera"])] = frame

    times: list[int] = []
    cam2_bounds: list[list[int]] = []
    cam4_bounds: list[list[int]] = []
    gt2: list[int] = []
    gt4: list[int] = []
    mae_05, mae_10, mae_50 = [], [], []
    contained = 0

    for pid in sorted(pairs):
        f2, f4 = pairs[pid][2], pairs[pid][4]
        hh, mm, ss = map(int, f2["clock_candidate"].split(":"))
        times.append(hh * 3600 + mm * 60 + ss)
        for frame, b_list, g_list in ((f2, cam2_bounds, gt2), (f4, cam4_bounds, gt4)):
            gt = len(frame["reference_centres"])
            n_hi = _poly_count(frame, 0.50)
            n_10 = _poly_count(frame, 0.10)
            n_lo = _poly_count(frame, 0.05)
            mae_50.append(abs(n_hi - gt))
            mae_10.append(abs(n_10 - gt))
            mae_05.append(abs(n_lo - gt))
            lo = max(0, n_hi - 1)
            hi = min(19, max(n_lo, n_hi) + 1)
            if lo <= gt <= hi:
                contained += 1
            b_list.append([lo, hi])
            g_list.append(gt)

    t0 = times[0]
    rel_t = [t - t0 for t in times]
    k_steps = len(rel_t) - 1
    spec = AssaySpec.from_dict(
        {
            "regions": 2,
            "region_names": ["Camera_2", "Camera_4"],
            "times": rel_t,
            "counts": [cam2_bounds, cam4_bounds],
            "entries": [[[0, 19]] * k_steps, [[0, 19]] * k_steps],
            "exits": [[[0, 19]] * k_steps, [[0, 19]] * k_steps],
            "target_pair": [0, 1],
            "cap": 19,
            "event_cap": 19,
            "semantics": "gross",
        }
    )

    true_occ_contrast = sum((gt2[i] - gt4[i]) * (rel_t[i + 1] - rel_t[i]) for i in range(k_steps))
    initial = infer_contrasts(spec).to_dict()

    traces: dict[str, list[dict]] = {}
    for policy in ("decision_full", "chronological"):
        cur = spec
        step_log: list[dict] = []
        for step in range(1, 12):
            rec = recommend_next_query(cur, policy=policy, top_k=200)
            cands = [item for item in rec["top_candidates"] if item["query"][1] == "counts"]
            if not cands:
                break
            chosen = cands[0]["query"]
            region, _var, t_idx = chosen
            truth_val = gt2[t_idx] if region == 0 else gt4[t_idx]
            cur = apply_query_answer(cur, chosen, truth_val)
            res = infer_contrasts(cur).to_dict()
            step_log.append(
                {
                    "step": step,
                    "camera": 2 if region == 0 else 4,
                    "pair_id": f"PAIR{t_idx + 1:02d}",
                    "time_s": rel_t[t_idx],
                    "truth_count": truth_val,
                    "occupancy_contrast_range": res["occupancy_contrast_range"],
                    "occupancy_status": res["occupancy_status"],
                }
            )
            if res["occupancy_status"] != "unresolved":
                break
        traces[policy] = step_log

    return {
        "n_frames": len(frames),
        "n_pairs": len(pairs),
        "horizon_s": rel_t[-1],
        "detector_mae": {
            "score_0.50": round(float(np.mean(mae_50)), 3),
            "score_0.10": round(float(np.mean(mae_10)), 3),
            "score_0.05": round(float(np.mean(mae_05)), 3),
        },
        "interval_containment": f"{contained}/{len(frames)}",
        "true_occupancy_contrast_fish_s": true_occ_contrast,
        "initial_occupancy_range": initial["occupancy_contrast_range"],
        "initial_occupancy_status": initial["occupancy_status"],
        "max_layer_size": max(initial["layer_sizes"]),
        "traces": traces,
    }


if __name__ == "__main__":
    print(json.dumps(run_empirical_video_audit(), indent=2))
