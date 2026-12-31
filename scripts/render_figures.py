# FFRC | Freshwater Fisheries Research Center
# 淡水渔业研究中心 | choicegate
"""Render manuscript figures (PDF/SVG/PNG)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, PowerNorm
from matplotlib.patches import Patch, Polygon, Rectangle
from matplotlib.path import Path as MplPath
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "manuscript" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

WIDTH = 183.0 / 25.4  # 7.2047 in

INK = "#1E293B"
SUB = "#475569"
INDIGO = "#3B528B"     # primary method (decision_full)
TEAL = "#1F7A73"       # secondary / positive / path_mass_decision
CORAL = "#C04D3C"      # comparator (endpoint_width) / negative / corruption
AMBER = "#B9832B"      # highlight / ablation
SLATE = "#64748B"      # neutral / baselines
LIGHT = "#E2E8F0"      # subtle guides
WHITE = "#FFFFFF"

M_BLUE_F, M_BLUE_E = "#CFDCEB", "#4B6A8E"
M_TEAL_F, M_TEAL_E = "#C0DDD9", "#28766E"
M_SAND_F, M_SAND_E = "#EAD9BF", "#A2742B"
M_LAV_F, M_LAV_E = "#D8D0E4", "#634E87"
M_BG, M_DASH = "#F7F9FB", "#8B9AA8"

mpl.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
        "font.size": 9.0,
        "axes.titlesize": 9.6,
        "axes.titleweight": "bold",
        "axes.labelsize": 8.9,
        "xtick.labelsize": 8.4,
        "ytick.labelsize": 8.4,
        "legend.fontsize": 8.2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.75,
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
        "xtick.major.size": 3.0,
        "ytick.major.size": 3.0,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "savefig.facecolor": WHITE,
    }
)


def _save(fig: plt.Figure, stem: str) -> None:
    fig.savefig(OUT / f"{stem}.pdf", bbox_inches="tight", pad_inches=0.05)
    fig.savefig(OUT / f"{stem}.svg", bbox_inches="tight", pad_inches=0.05)
    fig.savefig(OUT / f"{stem}.png", dpi=300, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    print(f"Rendered {stem}", flush=True)


def _cell_ink(rgba) -> str:
    rgb = np.asarray(rgba[:3], dtype=float)
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lum = float(np.dot(lin, [0.2126, 0.7152, 0.0722]))
    return WHITE if (1.05 / (lum + 0.05)) >= ((lum + 0.05) / 0.05) else "#111827"


def _crop_white(img: Image.Image, pad: int = 24, thresh: int = 248) -> np.ndarray:
    arr = np.asarray(img.convert("RGB"))
    mask = np.any(arr < thresh, axis=2)
    ys, xs = np.where(mask)
    y0, y1 = max(0, ys.min() - pad), min(arr.shape[0], ys.max() + pad)
    x0, x1 = max(0, xs.min() - pad), min(arr.shape[1], xs.max() + pad)
    return arr[y0:y1, x0:x1]


def _ortho_box(
    ax: plt.Axes,
    cx: float,
    cy: float,
    w: float,
    h: float,
    text: str,
    fc: str,
    ec: str,
    size: float = 8.1,
    bold: bool = True,
    ls: str = "-",
) -> None:
    ax.add_patch(
        Rectangle(
            (cx - w / 2.0, cy - h / 2.0), w, h,
            facecolor=fc, edgecolor=ec, linewidth=1.05, linestyle=ls, zorder=3,
        )
    )
    ax.text(
        cx, cy, text, ha="center", va="center", fontsize=size,
        fontweight="bold" if bold else "normal", color=INK, linespacing=1.22, zorder=4,
    )


def _ortho_diamond(
    ax: plt.Axes,
    cx: float,
    cy: float,
    w: float,
    h: float,
    text: str,
    fc: str,
    ec: str,
    size: float = 8.0,
) -> None:
    pts = [[cx, cy + h / 2.0], [cx + w / 2.0, cy], [cx, cy - h / 2.0], [cx - w / 2.0, cy]]
    ax.add_patch(Polygon(pts, closed=True, facecolor=fc, edgecolor=ec, linewidth=1.05, zorder=3))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=size, fontweight="bold", color=INK, linespacing=1.18, zorder=4)


def _arrow_line(ax: plt.Axes, x0: float, y0: float, x1: float, y1: float, color: str = INK, lw: float = 1.05) -> None:
    ax.annotate(
        "", xy=(x1, y1), xytext=(x0, y0),
        arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, shrinkA=0, shrinkB=0, mutation_scale=9.5),
        zorder=5,
    )


# Figure 1: Apparatus (3D + unretouched photos) & orthogonal Morandi flowchart
def render_fig1_apparatus_and_workflow() -> None:
    fig = plt.figure(figsize=(WIDTH, 6.85))

    # Panel a: Blender 3D exploded four-choice apparatus
    ax_a = fig.add_axes([0.02, 0.44, 0.56, 0.52])
    arr_3d = _crop_white(Image.open(DATA / "assets" / "apparatus_exploded.png"), pad=28)
    ax_a.imshow(arr_3d, interpolation="none")
    ax_a.axis("off")
    ax_a.text(0.0, 1.04, "a  Four-choice apparatus", fontsize=9.6, fontweight="bold",
              color=INK, transform=ax_a.transAxes, va="top", ha="left")

    callouts = [
        ("Removable\nmesh gate", (0.43, 0.78), (0.10, 0.87), "left"),
        ("4 overhead\ncameras", (0.64, 0.76), (0.84, 0.90), "center"),
        ("Stimulus bars\n(channels 1–4)", (0.74, 0.50), (0.99, 0.69), "right"),
        ("Holding\nzone A", (0.24, 0.42), (0.02, 0.55), "left"),
        ("Water inlet", (0.14, 0.25), (0.03, 0.10), "left"),
        ("Release\nzone B", (0.44, 0.31), (0.33, 0.09), "center"),
    ]
    for label, xy, xytext, ha in callouts:
        ax_a.annotate(
            label, xy=xy, xycoords="axes fraction", xytext=xytext, textcoords="axes fraction",
            ha=ha, va="center", fontsize=8.0, color=INK, linespacing=1.12,
            arrowprops=dict(arrowstyle="-", color=SUB, lw=0.7, shrinkA=2, shrinkB=2),
        )

    # Panel b: Unretouched overhead channel frame
    ax_b = fig.add_axes([0.62, 0.72, 0.36, 0.22])
    ch_img = np.asarray(Image.open(DATA / "assets" / "assets" / "channel_frame.png"))
    ax_b.imshow(ch_img, interpolation="none")
    ax_b.set_xticks([])
    ax_b.set_yticks([])
    for sp in ax_b.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor("#94A3B8")
        sp.set_linewidth(0.7)
    ax_b.axhline(ch_img.shape[0] * 0.36, color=WHITE, ls="--", lw=0.85, alpha=0.88)
    ax_b.text(0.0, 1.15, "b  Channel recording", fontsize=9.6, fontweight="bold",
              color=INK, transform=ax_b.transAxes, va="top", ha="left")

    # Panel c: Real overhead dye dispersion verification
    ax_c = fig.add_axes([0.62, 0.44, 0.36, 0.225])
    dye_img = np.asarray(Image.open(DATA / "assets" / "assets" / "dye_dispersion.jpeg"))
    ax_c.imshow(dye_img, interpolation="none")
    ax_c.set_xticks([])
    ax_c.set_yticks([])
    for sp in ax_c.spines.values():
        sp.set_visible(True)
        sp.set_edgecolor("#94A3B8")
        sp.set_linewidth(0.7)
    for idx, yfrac in enumerate([0.19, 0.36, 0.62, 0.81], start=1):
        ax_c.text(
            0.24, 1.0 - yfrac, str(idx), transform=ax_c.transAxes,
            fontsize=8.0, fontweight="bold", color=WHITE, ha="center", va="center",
            bbox=dict(boxstyle="circle,pad=0.18", facecolor=INK, edgecolor=WHITE, lw=0.55, alpha=0.85),
        )
    ax_c.text(0.0, 1.14, "c  Plume dispersion", fontsize=9.6, fontweight="bold",
              color=INK, transform=ax_c.transAxes, va="top", ha="left")

    ax_d = fig.add_axes([0.02, 0.015, 0.96, 0.395])
    ax_d.set_xlim(0, 100)
    ax_d.set_ylim(0, 44)
    ax_d.axis("off")
    ax_d.text(0.0, 43.3, "d  choicegate active-review workflow", fontsize=9.6, fontweight="bold", color=INK, va="top")

    # Dashed outer iterative-loop container
    ax_d.add_patch(
        Rectangle((0.6, 11.2), 98.8, 28.4, facecolor=M_BG, edgecolor=M_DASH, linewidth=0.9, linestyle="--", zorder=1)
    )

    # Top row inside dashed loop
    _ortho_box(ax_d, 13.5, 32.8, 23.0, 9.2, "Bounded intervals\nCounts [L, U], events [L, U]\noptional cap N", M_BLUE_F, M_BLUE_E, size=7.8)
    _ortho_box(ax_d, 43.0, 32.8, 25.0, 9.2, "Layered count-balance DP\nClosed-form step extrema\nexact ΔE, ΔO ranges", M_BLUE_F, M_BLUE_E, size=7.8)
    _ortho_box(ax_d, 72.5, 32.8, 22.8, 9.2, "Score uncertain scalars\nBranch ambiguity\n+ residual width tie-break", M_TEAL_F, M_TEAL_E, size=7.8)

    # Decision diamond 1 (right)
    _ortho_diamond(ax_d, 90.2, 21.0, 11.8, 9.6, "Budget\nleft?", M_SAND_F, M_SAND_E, size=7.8)

    # Middle-lower row inside dashed loop
    _ortho_diamond(ax_d, 72.0, 21.0, 15.2, 9.4, "Both signs\ncertified?", M_TEAL_F, M_TEAL_E, size=7.8)
    _ortho_box(ax_d, 43.0, 18.8, 25.0, 8.8, "Manual verification\nFix 1 scalar observation\n(count, event, or total)", M_TEAL_F, M_TEAL_E, size=7.8)
    _ortho_box(ax_d, 13.5, 18.8, 23.0, 8.8, "Tighten bounds\nPrune incompatible paths\nflag conflict if empty", M_BLUE_F, M_BLUE_E, size=7.8)

    # Bottom terminal outputs (outside dashed container)
    _ortho_box(ax_d, 34.5, 4.8, 59.0, 7.6, "Record exact contrast intervals (ΔE, ΔO),\ndirectional certificates, and audit trace", M_LAV_F, M_LAV_E, size=8.0)
    _ortho_box(ax_d, 83.5, 4.8, 30.5, 7.6, "Downstream paired audit\nWithin-run LOO sign stability", M_BG, M_DASH, size=7.8, bold=False, ls="--")

    # Orthogonal connectors
    _arrow_line(ax_d, 25.0, 32.8, 30.5, 32.8)
    _arrow_line(ax_d, 55.5, 32.8, 61.1, 32.8)
    _arrow_line(ax_d, 72.0, 28.2, 72.0, 25.7)

    # Both signs certified? -> No (right to Budget left?) / Yes (down to output)
    _arrow_line(ax_d, 79.6, 21.0, 84.3, 21.0)
    ax_d.text(81.9, 22.4, "No", fontsize=7.6, color=CORAL, fontweight="bold", ha="center")

    # Both signs certified? -> Yes -> down to bottom lavender bar
    ax_d.plot([72.0, 72.0, 56.0, 56.0], [16.3, 12.6, 12.6, 9.6], color=INK, lw=1.05, zorder=4)
    _arrow_line(ax_d, 56.0, 10.1, 56.0, 8.6)
    ax_d.text(70.2, 14.3, "Yes", fontsize=7.6, color=TEAL, fontweight="bold", ha="right")

    # Budget left? -> Yes -> route under diamond to Manual verification
    ax_d.plot([90.2, 90.2, 61.5, 61.5], [16.2, 13.8, 13.8, 18.8], color=INK, lw=1.05, zorder=4)
    _arrow_line(ax_d, 61.5, 18.8, 55.5, 18.8)
    ax_d.text(88.8, 14.7, "Yes", fontsize=7.6, color=TEAL, fontweight="bold", ha="right")

    # Budget left? -> No -> right edge then down to output bar
    ax_d.plot([96.1, 98.3, 98.3, 61.0, 61.0], [21.0, 21.0, 10.2, 10.2, 9.2], color=INK, lw=1.05, zorder=4)
    _arrow_line(ax_d, 61.0, 9.5, 61.0, 8.6)
    ax_d.text(97.2, 22.7, "No", fontsize=7.6, color=CORAL, fontweight="bold", ha="center")

    # Manual verification -> Tighten bounds -> back up to DP
    _arrow_line(ax_d, 30.5, 18.8, 25.0, 18.8)
    ax_d.plot([13.5, 13.5, 36.0, 36.0], [23.2, 26.2, 26.2, 27.5], color=INK, lw=1.05, zorder=4)
    _arrow_line(ax_d, 36.0, 27.0, 36.0, 28.2)

    # Bottom output -> Downstream paired audit
    _arrow_line(ax_d, 64.0, 4.8, 68.25, 4.8)

    _save(fig, "fig1_apparatus_and_workflow")


def render_fig2_conservation_and_robustness(sim_bench: dict) -> None:
    ig = sim_bench["information_grid"]
    corr = sim_bench["corruption"]
    assert len(ig) == 1440 and len(corr) == 1440

    fig, axes = plt.subplots(2, 2, figsize=(WIDTH, 6.25))
    plt.subplots_adjust(left=0.095, right=0.975, top=0.935, bottom=0.095, wspace=0.33, hspace=0.40)

    c_radii = [0, 1, 2, 4]
    e_radii = [0, 1, 2]

    # Panels a & b: Annotated heatmaps of uncertainty width reduction (%)
    cm_ind = LinearSegmentedColormap.from_list("ind_seq", ["#F4F6FA", "#A7B9DC", "#3B528B"])
    cm_teal = LinearSegmentedColormap.from_list("teal_seq", ["#F3F8F8", "#8DC8C3", "#1F7A73"])

    for ax, ep, cmap, title, vmax in [
        (axes[0, 0], "event", cm_ind, "a  Entrance width reduction", 42.0),
        (axes[0, 1], "occupancy", cm_teal, "b  Occupancy width reduction", 66.0),
    ]:
        mat = np.zeros((len(c_radii), len(e_radii)), dtype=float)
        exact_mask = np.zeros_like(mat, dtype=bool)
        for i, cr in enumerate(c_radii):
            for j, er in enumerate(e_radii):
                recs = [r for r in ig if r["count_radius"] == cr and r["event_radius"] == er]
                fw = np.mean([r[f"{ep}_factorized"][1] - r[f"{ep}_factorized"][0] for r in recs])
                jw = np.mean([r[f"{ep}_joint"][1] - r[f"{ep}_joint"][0] for r in recs])
                if fw <= 0:
                    exact_mask[i, j] = True
                    mat[i, j] = 0.0
                else:
                    mat[i, j] = max(0.0, 100.0 * (1.0 - jw / fw))

        ax.set_xlim(-0.5, len(e_radii) - 0.5)
        ax.set_ylim(len(c_radii) - 0.5, -0.5)
        for i in range(len(c_radii)):
            for j in range(len(e_radii)):
                val = mat[i, j]
                rgba = "#F4F6FA" if exact_mask[i, j] else cmap(min(1.0, val / vmax))
                ax.add_patch(
                    Rectangle(
                        (j - 0.5, i - 0.5), 1.0, 1.0,
                        facecolor=rgba, edgecolor=WHITE, linewidth=1.8, zorder=2,
                    )
                )
                txt = "Exact" if exact_mask[i, j] else f"{val:.1f}%"
                col = SUB if exact_mask[i, j] else (_cell_ink(rgba) if val > 18 else INK)
                ax.text(j, i, txt, ha="center", va="center", fontsize=9.0,
                        fontweight="bold" if val >= 5.0 else "normal", color=col, zorder=4)

        ax.set_xticks(np.arange(len(e_radii)))
        ax.set_xticklabels([f"±{er}" for er in e_radii])
        ax.set_yticks(np.arange(len(c_radii)))
        ax.set_yticklabels([f"±{cr}" for cr in c_radii])
        for sp in ax.spines.values():
            sp.set_visible(True)
            sp.set_edgecolor("#CBD5E1")
            sp.set_linewidth(0.75)
        ax.set_xlabel("Event-bound radius")
        ax.set_ylabel("Count-bound radius")
        ax.set_title(title, loc="left", pad=8)

    # Panel c: Corruption resilience curves across p = 0..1 (1,440 cases)
    ax_c = axes[1, 0]
    levels = [0.0, 0.1, 0.25, 0.5, 0.75, 1.0]
    for mode, label_prefix, col, mk in [
        ("independent_event", "Event", TEAL, "o"),
        ("shared_count_offset", "Count", CORAL, "s"),
    ]:
        feas_pct = []
        truth_pct = []
        for p in levels:
            recs = [r for r in corr if r["mode"] == mode and r["fraction"] == p]
            feas_pct.append(100.0 * sum(1 for r in recs if r["feasible"]) / len(recs))
            truth_pct.append(100.0 * sum(1 for r in recs if r["feasible"] and r["contains_truth"]) / len(recs))
        ax_c.plot(levels, feas_pct, color=col, ls="--", lw=1.4, alpha=0.85, label=f"{label_prefix} (feasible)")
        ax_c.plot(levels, truth_pct, color=col, ls="-", lw=2.0, marker=mk, ms=4.5, label=f"{label_prefix} (truth)")
        ax_c.fill_between(levels, truth_pct, feas_pct, color=col, alpha=0.11)

    ax_c.annotate(
        "False certainty\n(feasible, no truth)",
        xy=(0.75, 32), xytext=(0.66, 15.0),
        fontsize=7.5, color=CORAL, fontweight="bold",
        arrowprops=dict(arrowstyle="-|>", color=CORAL, lw=0.85),
    )
    ax_c.set_xlim(-0.03, 1.03)
    ax_c.set_ylim(-3, 105)
    ax_c.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax_c.set_yticks([0, 25, 50, 75, 100])
    ax_c.set_xlabel("Singleton corruption rate (p)")
    ax_c.set_ylabel("Cases (%)")
    ax_c.grid(axis="y", color=LIGHT, lw=0.6)
    ax_c.set_title("c  Corruption resilience (1,440 cases)", loc="left", pad=8)
    ax_c.legend(loc="lower left", bbox_to_anchor=(0.0, 0.01), frameon=False, fontsize=7.5, handlelength=1.7)

    ax_d = axes[1, 1]
    subset = [r for r in corr if r["mode"] == "shared_count_offset" and r["fraction"] == 0.25]
    gates = [0.25, 0.5, 0.75, 1.0]

    for pol, lbl, col, mk, ls in [
        ("joint", "Joint conservation", INDIGO, "o", "-"),
        ("factorized", "Factorized baseline", SLATE, "s", "--"),
    ]:
        xs, ys, glbls = [], [], []
        for g in gates:
            if pol == "factorized":
                kept = [r for r in subset if r["factorized_width"] <= g]
                err = sum(1 for r in kept if not r["factorized_contains_truth"])
            else:
                kept = [r for r in subset if r["feasible"] and r["normalized_width"] <= g]
                err = sum(1 for r in kept if not r["contains_truth"])
            if kept:
                xs.append(100.0 * len(kept) / len(subset))
                ys.append(100.0 * err / len(kept))
                glbls.append(g)
        ax_d.plot(xs, ys, color=col, ls=ls, lw=1.7, marker=mk, ms=5.8, label=lbl, zorder=4)

    ax_d.annotate("Gate ≤ 0.25\n(1/120)", xy=(0.83, 100.0), xytext=(15, 86),
                  fontsize=7.6, color=INDIGO, arrowprops=dict(arrowstyle="-", color=INDIGO, lw=0.7))
    ax_d.annotate("Gate ≤ 0.50", xy=(65.0, 28.2), xytext=(51, 59), ha="left",
                  fontsize=7.6, color=INDIGO, arrowprops=dict(arrowstyle="-", color=INDIGO, lw=0.7))
    ax_d.annotate("Joint ≤ 0.75 / 1.0", xy=(85.0, 21.6), xytext=(64, 7.0), ha="center",
                  fontsize=7.6, color=INDIGO, arrowprops=dict(arrowstyle="-", color=INDIGO, lw=0.7))
    ax_d.annotate("Fact. ≤ 0.75 / 1.0", xy=(100.0, 19.2), xytext=(80, 41.5), ha="center",
                  fontsize=7.5, color=SLATE, arrowprops=dict(arrowstyle="-", color=SLATE, lw=0.7))

    ax_d.set_xlim(-4, 108)
    ax_d.set_ylim(0, 108)
    ax_d.set_xticks([0, 25, 50, 75, 100])
    ax_d.set_yticks([0, 25, 50, 75, 100])
    ax_d.set_xlabel("Accepted cases (%)")
    ax_d.set_ylabel("Conditional error among accepted (%)")
    ax_d.grid(axis="y", color=LIGHT, lw=0.6)
    ax_d.set_title("d  Width-gate trade-off (p = 0.25)", loc="left", pad=8)
    ax_d.legend(loc="upper right", frameon=False, fontsize=7.8)

    _save(fig, "fig2_conservation_and_robustness")


# Figure 3: 184-case benchmark curves, 11-policy Pareto frontier, Cleveland dumbbells
def render_fig3_active_review_benchmark(verified: dict) -> None:
    ps = verified["benchmark"]["policy_summary"]
    bs = verified["benchmark"]["by_source"]
    budgets = np.arange(7)

    fig = plt.figure(figsize=(WIDTH, 6.75))
    gs = fig.add_gridspec(2, 2, left=0.09, right=0.97, top=0.94, bottom=0.08, wspace=0.36, hspace=0.45,
                          height_ratios=[1.0, 1.15])

    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, 0])
    ax_d = fig.add_subplot(gs[1, 1])

    # Panels a & b: Budget trajectories 0..6
    styles = [
        ("decision_full", "Decision-aware", INDIGO, "-", "o", 2.1, 4.6),
        ("path_mass_decision", "Path-mass decision", TEAL, "--", "s", 1.6, 3.8),
        ("endpoint_width", "Width minimization", CORAL, "-", "^", 1.8, 4.2),
        ("decision_mean_only", "Mean ambiguity only", AMBER, "-.", "D", 1.3, 3.3),
        ("widest", "Widest interval", "#64748B", ":", None, 1.1, 0),
        ("chronological", "Chronological", "#94A3B8", ":", None, 1.0, 0),
        ("random", "Random", "#CBD5E1", ":", None, 0.95, 0),
    ]

    for ax, suite, title, denom, ylim in [
        (ax_a, "synthetic", "a  Synthetic suite (144 cases)", 288, (72, 155)),
        (ax_b, "annotation", "b  External videos (40 cases)", 80, (21, 41)),
    ]:
        df_c = np.array(ps[suite]["decision_full"]["budget_curve_0_to_6"])
        ew_c = np.array(ps[suite]["endpoint_width"]["budget_curve_0_to_6"])
        ax.fill_between(budgets, ew_c, df_c, color=INDIGO, alpha=0.11, zorder=1)
        for pol, lbl, col, ls, mk, lw, ms in styles:
            ax.plot(budgets, ps[suite][pol]["budget_curve_0_to_6"], label=lbl, color=col,
                    ls=ls, marker=mk, lw=lw, ms=ms, zorder=4 if pol in ("decision_full", "endpoint_width") else 2)
        ax.set_xticks(budgets)
        ax.set_xlim(-0.2, 6.85)
        ax.set_ylim(ylim)
        if suite == "annotation":
            ax.set_yticks([22, 26, 30, 34, 38])
        ax.set_xlabel("Exact review queries")
        ax.set_ylabel(f"Certified (of {denom})")
        ax.grid(axis="y", color=LIGHT, lw=0.6)
        ax.set_title(title, loc="left", pad=8)

        df_e = int(df_c[-1])
        pm_e = int(ps[suite]["path_mass_decision"]["final_certified"])
        ew_e = int(ew_c[-1])
        if suite == "synthetic":
            ax.text(6.16, df_e + 2.2, f"{df_e}", fontsize=8.4, fontweight="bold", color=INDIGO, va="center")
            ax.text(6.16, pm_e - 3.2, f"{pm_e}", fontsize=8.0, color=TEAL, va="center")
            ax.text(6.16, ew_e, f"{ew_e}", fontsize=8.4, fontweight="bold", color=CORAL, va="center")
        else:
            ax.text(6.16, pm_e + 0.75, f"{pm_e}", fontsize=8.0, color=TEAL, va="center")
            ax.text(6.16, df_e - 0.75, f"{df_e}", fontsize=8.4, fontweight="bold", color=INDIGO, va="center")
            ax.text(6.16, ew_e, f"{ew_e}", fontsize=8.4, fontweight="bold", color=CORAL, va="center")

    handles, labels = ax_a.get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.53, 0.545),
               ncol=4, frameon=False, fontsize=7.9, handlelength=1.9, columnspacing=1.0)

    # Panel c: 2D Policy Pareto Frontier (all 11 policies on synthetic suite, budget 6)
    syn_ps = ps["synthetic"]
    pol_points = [
        ("decision_full", "Decision-aware\n(& no-worst)", INDIGO, "o", 64, (0.145, 51.8), "left"),
        ("path_mass_decision", "Path-mass", TEAL, "s", 52, (0.145, 48.2), "left"),
        ("endpoint_width", "Width min.\n(& no-mean)", CORAL, "^", 56, (0.138, 44.3), "left"),
        ("answer_entropy", "Answer entropy", "#5B7C99", "v", 42, (0.156, 46.2), "left"),
        ("decision_mean_only", "Mean only", AMBER, "D", 44, (0.205, 44.6), "right"),
        ("widest", "Widest", SLATE, "P", 40, (0.202, 41.2), "right"),
        ("path_information_gain", "Path IG", "#7E6B9C", "X", 40, (0.181, 39.2), "right"),
        ("chronological", "Chronological", "#94A3B8", "o", 34, (0.190, 36.8), "right"),
        ("random", "Random", "#94A3B8", "o", 34, (0.202, 34.4), "right"),
    ]
    ax_c.axhspan(49.2, 53.2, xmin=0.0, xmax=0.35, color=INDIGO, alpha=0.07, zorder=0)
    for pol, lbl, col, mk, sz, (tx, ty), ha in pol_points:
        w_val = syn_ps[pol]["mean_width"]
        cert_pct = 100.0 * syn_ps[pol]["final_certified"] / 288.0
        ax_c.scatter([w_val], [cert_pct], s=sz, color=col, marker=mk, edgecolor=WHITE, lw=0.7, zorder=4)
        ax_c.annotate(
            lbl, xy=(w_val, cert_pct), xytext=(tx, ty), ha=ha, va="center",
            fontsize=7.5, color=col if pol in ("decision_full", "path_mass_decision", "endpoint_width") else SUB,
            fontweight="bold" if pol == "decision_full" else "normal",
            arrowprops=dict(arrowstyle="-", color="#CBD5E1", lw=0.65, shrinkA=1, shrinkB=4),
        )
    ax_c.set_xlim(0.115, 0.232)
    ax_c.set_ylim(33.0, 54.0)
    ax_c.set_xlabel("Mean residual width (lower is tighter)")
    ax_c.set_ylabel("Certified directions (%)")
    ax_c.grid(axis="y", color=LIGHT, lw=0.6)
    ax_c.set_title("c  11-policy frontier (synthetic, b = 6)", loc="left", pad=8)

    # Panel d: Paired Cleveland dumbbell plot across all 6 synthetic regimes + 5 external videos
    order_all = [
        ("synthetic", "two_region_quantized", "2-reg quant", 48),
        ("synthetic", "four_region_quantized", "4-reg quant", 48),
        ("synthetic", "four_region_variable_time", "4-reg var-dt", 48),
        ("synthetic", "two_region_asymmetric", "2-reg asym", 48),
        ("synthetic", "four_region_long", "4-reg 8-step", 48),
        ("synthetic", "four_region_asymmetric", "4-reg asym", 48),
        ("annotation", "Pigeons_29033_960_540_300f", "Pigeons-A", 16),
        ("annotation", "Pigeons_8234_1280_720", "Pigeons-B", 16),
        ("annotation", "Koi_5652_952_540", "Fish (Koi)", 16),
        ("annotation", "Pigeons_4927_960_540_600f", "Pigeons-C", 16),
        ("annotation", "Pigs_49651_960_540_500f", "Pigs", 16),
    ]
    y_pos = np.array([11.4, 10.4, 9.4, 8.4, 7.4, 6.4, 4.6, 3.6, 2.6, 1.6, 0.6])
    ax_d.axhline(5.5, color="#CBD5E1", ls="--", lw=0.75)

    for y, (suite, key, lbl, denom) in zip(y_pos, order_all):
        rec = bs[suite][key]
        iv = 100.0 * rec["initial"] / denom
        ev = 100.0 * rec["endpoint_width"] / denom
        dv = 100.0 * rec["decision_full"] / denom
        ax_d.plot([iv, max(ev, dv)], [y, y], color="#CBD5E1", lw=1.3, zorder=1)
        ax_d.plot([min(ev, dv), max(ev, dv)], [y, y], color=INDIGO if dv >= ev else CORAL, lw=2.2, zorder=2)
        ax_d.scatter([iv], [y], s=26, facecolor=WHITE, edgecolor=SLATE, lw=1.0, zorder=3)
        ax_d.scatter([ev], [y], s=30, marker="s", color=CORAL, edgecolor=WHITE, lw=0.5, zorder=4)
        ax_d.scatter([dv], [y], s=36, marker="o", color=INDIGO, edgecolor=WHITE, lw=0.5, zorder=5)
        diff = rec["decision_full"] - rec["endpoint_width"]
        d_txt = f"+{diff}" if diff > 0 else str(diff)
        ax_d.text(102.5, y, d_txt, va="center", ha="left", fontsize=7.8,
                  color=INDIGO if diff > 0 else (CORAL if diff < 0 else SUB),
                  fontweight="bold" if diff != 0 else "normal")

    ax_d.set_yticks(y_pos)
    ax_d.set_yticklabels([x[2] for x in order_all], fontsize=7.9)
    ax_d.set_xlim(0, 114)
    ax_d.set_xticks([0, 25, 50, 75, 100])
    ax_d.set_xlabel("Certified directions (%)")
    ax_d.grid(axis="x", color=LIGHT, lw=0.6)
    ax_d.set_title("d  Regime & cross-species gains", loc="left", pad=8)
    ax_d.text(102.5, 12.15, "Δ", fontsize=7.8, color=SUB, fontweight="bold")
    ax_d.text(1.5, 5.75, "Synthetic (of 48)", fontsize=7.1, color=SUB, style="italic")
    ax_d.text(1.5, 4.95, "External videos (of 16)", fontsize=7.1, color=SUB, style="italic")

    ax_d.legend(
        handles=[
            plt.Line2D([0], [0], marker="o", color="none", markerfacecolor=WHITE, markeredgecolor=SLATE, ms=5, label="Init"),
            plt.Line2D([0], [0], marker="s", color="none", markerfacecolor=CORAL, ms=5, label="Width"),
            plt.Line2D([0], [0], marker="o", color="none", markerfacecolor=INDIGO, ms=5.5, label="Decision"),
        ],
        loc="lower right", bbox_to_anchor=(0.86, 0.01), frameon=True, facecolor=WHITE, edgecolor="none",
        fontsize=7.2, handletextpad=0.25, borderpad=0.2,
    )

    _save(fig, "fig3_active_review_benchmark")


# Figure 4: Worked tutorial branching & smooth Koi spatial occupancy replay
def render_fig4_tutorial_and_replay(verified: dict, full_occ: dict) -> None:
    tut = verified["tutorial"]
    koi = full_occ["sources"]["Koi_5652_952_540"]

    fig = plt.figure(figsize=(WIDTH, 5.55))

    # Panel a (top-left): Worked tutorial contrast intervals
    ax_a = fig.add_axes([0.13, 0.565, 0.395, 0.365])
    rows_t = [
        ("Initial", tut["initial"], "3.16M"),
        ("Control t=2 → 0", tut["branch_outcomes"]["0"], "1.56M"),
        ("Control t=2 → 1", tut["branch_outcomes"]["1"], "1.43M"),
        ("Control t=2 → 2", tut["branch_outcomes"]["2"], "0.17M"),
    ]
    ys = np.arange(len(rows_t))[::-1]
    ax_a.axvline(0.0, color=INK, ls="--", lw=0.85, zorder=1)
    for y, (_, rec, pm_lbl) in zip(ys, rows_t):
        el, eu = rec["entry_contrast_range"]
        ol, ou = rec["occupancy_contrast_range"]
        o_cert = rec["occupancy_status"] != "unresolved"
        ax_a.barh(y + 0.16, eu - el, left=el, height=0.23, facecolor="#EDF2F7", edgecolor=SLATE, lw=0.8, zorder=2)
        ax_a.barh(y - 0.16, ou - ol, left=ol, height=0.26, facecolor=TEAL if o_cert else "#94A3B8", edgecolor="none", zorder=3)
        ax_a.text(ou + 0.25, y - 0.16, f"[{int(ol)}, {int(ou)}]" + (" (>0)" if o_cert else ""),
                  fontsize=7.6, color=TEAL if o_cert else SUB, va="center", fontweight="bold" if o_cert else "normal")
        ax_a.text(-4.35, y, pm_lbl, fontsize=7.2, color=SUB, va="center", ha="right")

    ax_a.set_yticks(ys)
    ax_a.set_yticklabels([r[0] for r in rows_t], fontsize=8.0)
    ax_a.set_xlim(-6.2, 10.4)
    ax_a.set_ylim(-0.62, 3.68)
    ax_a.set_xticks([-4, -2, 0, 2, 4, 6, 8])
    ax_a.set_xlabel("Contrast interval (Candidate − Control)")
    ax_a.set_title("a  Tutorial branching", loc="left", pad=9)
    ax_a.text(-4.35, 3.50, "Paths", fontsize=7.0, color=SUB, ha="right", va="center")
    ax_a.legend(
        handles=[
            Patch(facecolor="#EDF2F7", edgecolor=SLATE, lw=0.8, label="ΔE (entries)"),
            Patch(facecolor=TEAL, label="ΔO > 0"),
            Patch(facecolor="#94A3B8", label="ΔO unresolved"),
        ],
        loc="upper center", bbox_to_anchor=(0.50, -0.22), ncol=3,
        frameon=False, fontsize=7.3, handlelength=1.1, columnspacing=0.9,
    )

    # Panel b (bottom-left): Exact DP layer size shrinkage across t = 0..3
    ax_b = fig.add_axes([0.13, 0.095, 0.395, 0.295])
    ts = np.arange(4)
    layer_styles = [
        ("Initial (12 at t=2)", tut["initial"]["layer_sizes"], "#94A3B8", ":", "o"),
        ("Answer 0 (7)", tut["branch_outcomes"]["0"]["layer_sizes"], TEAL, "-", "s"),
        ("Answer 1 (4)", tut["branch_outcomes"]["1"]["layer_sizes"], INDIGO, "--", "^"),
        ("Answer 2 (1)", tut["branch_outcomes"]["2"]["layer_sizes"], CORAL, "-.", "D"),
    ]
    for lbl, sizes, col, ls, mk in layer_styles:
        ax_b.plot(ts, sizes, label=lbl, color=col, ls=ls, marker=mk, lw=1.6, ms=4.5)
    ax_b.set_xticks(ts)
    ax_b.set_xticklabels(["t = 0", "t = 1", "t = 2", "t = 3"])
    ax_b.set_ylim(0, 20.5)
    ax_b.set_yticks([0, 4, 8, 12, 16])
    ax_b.set_ylabel("Admissible states")
    ax_b.set_xlabel("Assay time step")
    ax_b.grid(axis="y", color=LIGHT, lw=0.6)
    ax_b.set_title("b  State-space compression", loc="left", pad=7)
    ax_b.legend(loc="upper center", frameon=False, fontsize=7.3, ncol=2, columnspacing=0.7, handlelength=1.5)

    # Panel c (top-right): Smooth interpolated Koi spatial occupancy contour
    ax_c = fig.add_axes([0.615, 0.52, 0.355, 0.415])
    raw_grid = np.array(koi["grid"], dtype=float)
    smooth_hi = np.clip(gaussian_filter(zoom(raw_grid, 10, order=3), sigma=3.8), 0.0, None)
    vmax = float(smooth_hi.max())
    norm = PowerNorm(0.65, 0.0, vmax)

    ny, nx = smooth_hi.shape
    xs_g = np.linspace(0.0, 1.0, nx)
    ys_g = np.linspace(0.0, 1.0, ny)
    cf = ax_c.contourf(xs_g, ys_g, smooth_hi, levels=np.linspace(0.0, vmax, 48), cmap="magma", norm=norm, antialiased=True)
    ax_c.contour(xs_g, ys_g, smooth_hi, levels=[vmax * f for f in (0.2, 0.4, 0.6, 0.8)], colors=WHITE, linewidths=0.4, alpha=0.65)
    ax_c.axvline(0.5, color=WHITE, ls="--", lw=0.85, alpha=0.9)
    ax_c.axhline(0.5, color=WHITE, ls="--", lw=0.85, alpha=0.9)
    ax_c.invert_yaxis()
    ax_c.set_aspect("equal")
    ax_c.set_xticks([0.0, 0.5, 1.0])
    ax_c.set_yticks([0.0, 0.5, 1.0])
    ax_c.set_xticklabels(["0", "0.5", "1"])
    ax_c.set_yticklabels(["0", "0.5", "1"])
    ax_c.set_xlabel("Normalized frame x", labelpad=2)
    ax_c.set_ylabel("Normalized frame y")
    ax_c.set_title("c  Koi occupancy field (536 f)", loc="left", pad=8)

    q_totals = koi["regional_label_frames"]
    for (qx, qy, qname, qval) in [
        (0.04, 0.07, "Q1", q_totals[0]),
        (0.54, 0.07, "Q2", q_totals[1]),
        (0.04, 0.57, "Q3", q_totals[2]),
        (0.54, 0.57, "Q4", q_totals[3]),
    ]:
        ax_c.text(qx, qy, f"{qname}: {qval}", fontsize=7.5, color=WHITE, fontweight="bold", va="top",
                  bbox=dict(boxstyle="round,pad=0.16", facecolor="#111827", edgecolor="none", alpha=0.58))

    cax = fig.add_axes([0.64, 0.415, 0.30, 0.017])
    cb = fig.colorbar(cf, cax=cax, orientation="horizontal")
    cb.set_ticks([0, round(vmax * 0.5, 0), round(vmax, 0)])
    cb.set_label("Smoothed detections / cell", fontsize=7.6, labelpad=1.5)
    cb.ax.tick_params(labelsize=7.4)

    # Panel d (bottom-right): 6th-query contrast divergence on Koi replay (frames 73-103)
    ax_d = fig.add_axes([0.615, 0.095, 0.355, 0.225])
    ax_d.axvline(0.0, color=INK, ls="--", lw=0.85, zorder=1)
    ax_d.axvline(-10.0, color=AMBER, ls=":", lw=1.15, zorder=2)
    ax_d.barh(1.0, 30.0, left=-30.0, height=0.34, facecolor=CORAL, alpha=0.32, edgecolor=CORAL, lw=1.0, zorder=2)
    ax_d.barh(0.0, 25.0, left=-30.0, height=0.34, facecolor=INDIGO, edgecolor="none", zorder=3)
    ax_d.scatter([-10.0, -10.0], [1.0, 0.0], marker="D", s=30, color=AMBER, edgecolor=INK, lw=0.7, zorder=5)
    ax_d.text(-30.0, 1.33, "[−30, 0]  unresolved", fontsize=7.8, color=CORAL, ha="left", va="center", fontweight="bold")
    ax_d.text(-30.0, 0.35, "[−30, −5]  certified < 0", fontsize=7.8, color=INDIGO, ha="left", va="center", fontweight="bold")
    ax_d.text(-10.0, 1.66, "True ΔO = −10", fontsize=7.4, color=AMBER, ha="center", va="center", fontweight="bold",
              bbox=dict(facecolor=WHITE, edgecolor="none", pad=1.2))
    ax_d.set_yticks([0.0, 1.0])
    ax_d.set_yticklabels(["Decision\n(q6: Q2 t=0)", "Width\n(q6: tot t=1)"], fontsize=7.8)
    ax_d.set_xlim(-33, 6.5)
    ax_d.set_ylim(-0.48, 1.86)
    ax_d.set_xlabel("Occupancy contrast ΔO (label-frames)")
    ax_d.set_title("d  Koi frames 73–103 divergence", loc="left", pad=7)

    _save(fig, "fig4_tutorial_and_replay")


# Figure 5: Complete 256-cell empirical four-arm record atlas & LOO stability
def render_fig5_empirical_record_atlas() -> None:
    short_map = {
        "YFTD1": "N-BYH", "YFTD2": "N-SCH", "YFTD3": "SCH",
        "YFTD4": "YLP",   "YFTD5": "SCP",   "YFTD6": "CUP",
        "YFTD7": "N-KMH", "YFTD8": "KMH",  "YFTD9": "N-CUH",
        "YFTD10": "BYH",  "YFTD11": "KMP", "YFTD12": "BYP",
    }

    with (DATA / "four_arm_raw_columns.csv").open(encoding="utf-8-sig", newline="") as f:
        raw = list(csv.DictReader(f))
    assert len(raw) == 256

    counts = {
        (int(x["group"]), int(x["repeat_row"]), int(x["raw_column"]), x["arm"]): int(x["entry_count"])
        for x in raw
    }

    profiles = []
    for g in range(1, 5):
        arms_raw = ["Fishmeal"] + [f"YFTD{3 * (g - 1) + j}" for j in range(1, 4)]
        for r in range(1, 5):
            for c in range(1, 5):
                ns = [counts[(g, r, c, a)] for a in arms_raw]
                tot = sum(ns)
                profiles.append({"group": g, "row": r, "column": c, "counts": ns, "shares": np.array(ns) / tot})

    def _loo_sign(g: int, j_arm: int, cols: tuple[int, ...]) -> str:
        run_diffs = [
            sum(counts[(g, r, c, f"YFTD{3 * (g - 1) + j_arm}")] for c in cols)
            - sum(counts[(g, r, c, "Fishmeal")] for c in cols)
            for r in range(1, 5)
        ]
        full_m = np.mean(run_diffs)
        loo_ms = [np.mean([run_diffs[k] for k in range(4) if k != omit]) for omit in range(4)]
        all_m = [full_m] + loo_ms
        if all(v > 0 for v in all_m):
            return "+"
        if all(v < 0 for v in all_m):
            return "-"
        return "0"

    fig = plt.figure(figsize=(WIDTH, 7.50))

    def _mk_ax(box, title):
        ax = fig.add_axes(box)
        w, h = fig.get_size_inches()
        ax.set_xlim(0.0, 100.0)
        ax.set_ylim(0.0, 100.0 * box[3] * h / (box[2] * w))
        ax.axis("off")
        ax.text(0.0, 1.0, title, fontsize=9.6, fontweight="bold", color=INK, va="top", ha="left", transform=ax.transAxes)
        return ax

    ax_a = _mk_ax([0.03, 0.515, 0.94, 0.455], "a  Four-arm allocation shares (% of run total)")
    ax_b = _mk_ax([0.03, 0.10, 0.94, 0.39], "b  Paired contrasts (candidate − fishmeal) & LOO stability")

    share_cm = LinearSegmentedColormap.from_list("record_share", ["#F3F5FA", "#A9BBD9", "#3B528B"])
    diff_cm = LinearSegmentedColormap.from_list("paired_contrast", ["#C04D3C", "#F8FAFC", "#1F7A73"])
    max_abs = max(abs(p["counts"][j] - p["counts"][0]) for p in profiles for j in (1, 2, 3))
    assert max_abs == 49

    x_grid0, col_step, cell_w = 15.8, 4.45, 4.25
    for ax, narms in [(ax_a, 4), (ax_b, 3)]:
        top_y = ax.get_ylim()[1]
        first_y = top_y - 9.8
        row_pitch = 2.40 if ax is ax_a else 2.38

        for r in range(1, 5):
            rx = x_grid0 + (r - 1) * 4 * col_step
            ax.text(rx + 2 * col_step - 0.1, top_y - 5.2, f"R{r}", fontsize=8.0, ha="center", va="center", fontweight="bold", color=INK)
            for c in range(1, 5):
                ax.text(rx + (c - 1) * col_step + cell_w / 2, top_y - 7.5, f"C{c}", fontsize=7.3, ha="center", va="center", color=SUB)

        if ax is ax_b:
            ax.text(93.4, top_y - 5.2, "LOO sign", fontsize=7.8, ha="center", va="center", fontweight="bold", color=INK)
            for si, wlbl in enumerate(["C1", "1+2", "1–4"]):
                ax.text(89.2 + si * 4.2, top_y - 7.5, wlbl, fontsize=7.2, ha="center", va="center", color=SUB)

        for g in range(1, 5):
            g_top = first_y - (g - 1) * (narms * row_pitch + 1.35)
            ax.text(0.5, g_top - (narms - 1) * row_pitch / 2, f"G{g}", fontsize=8.3, fontweight="bold", color=INDIGO, va="center")
            arm_indices = range(4) if ax is ax_a else range(1, 4)
            for ii, j in enumerate(arm_indices):
                y = g_top - ii * row_pitch
                arm_lbl = "Fishmeal" if j == 0 else short_map[f"YFTD{3 * (g - 1) + j}"]
                ax.text(x_grid0 - 1.4, y, arm_lbl, fontsize=7.7, ha="right", va="center",
                        color=SUB if j == 0 else INK, fontweight="bold" if arm_lbl == "N-SCH" else "normal")
                for p in [x for x in profiles if x["group"] == g]:
                    col_idx = (p["row"] - 1) * 4 + (p["column"] - 1)
                    xx = x_grid0 + col_idx * col_step
                    if ax is ax_a:
                        val = float(p["shares"][j])
                        rgba = share_cm(val)
                        txt = f"{100.0 * val:.0f}"
                    else:
                        val = p["counts"][j] - p["counts"][0]
                        rgba = diff_cm(0.5 + 0.5 * val / max_abs)
                        txt = f"+{val}" if val > 0 else str(val)
                    ax.add_patch(Rectangle((xx, y - 1.05), cell_w, 2.1, facecolor=rgba, lw=0))
                    ax.text(xx + cell_w / 2, y, txt, fontsize=7.2, ha="center", va="center", color=_cell_ink(rgba))

                if ax is ax_b:
                    for si, wcols in enumerate([(1,), (1, 2), (1, 2, 3, 4)]):
                        sgn = _loo_sign(g, j, wcols)
                        bx = 87.3 + si * 4.2
                        bcol = TEAL if sgn == "+" else (CORAL if sgn == "-" else "#EDF2F7")
                        btxt = "+" if sgn == "+" else ("−" if sgn == "-" else "·")
                        ax.add_patch(Rectangle((bx, y - 1.05), 3.7, 2.1, facecolor=bcol, lw=0))
                        ax.text(bx + 1.85, y, btxt, fontsize=8.2, ha="center", va="center",
                                color=WHITE if sgn != "0" else SUB, fontweight="bold")

    leg = fig.add_axes([0.03, 0.014, 0.94, 0.056])
    leg.axis("off")
    leg.set(xlim=(0, 100), ylim=(0, 5))
    leg.text(0.0, 4.1, "a  Recorded share (%)", fontsize=8.0, color=INK, fontweight="bold", va="center")
    leg.text(39.0, 4.1, "b  Paired contrast (entries)", fontsize=8.0, color=INK, fontweight="bold", va="center")
    leg.text(78.5, 4.1, "LOO sign stability", fontsize=8.0, color=INK, fontweight="bold", va="center")
    for k in range(100):
        leg.add_patch(Rectangle((0.0 + k * 0.28, 1.55), 0.29, 1.25, facecolor=share_cm(k / 99.0), lw=0))
        leg.add_patch(Rectangle((39.0 + k * 0.28, 1.55), 0.29, 1.25, facecolor=diff_cm(k / 99.0), lw=0))
    for px, lbl in [(0.0, "0%"), (14.0, "50%"), (28.0, "100%"), (39.0, f"−{max_abs}"), (53.0, "0"), (67.0, f"+{max_abs}")]:
        leg.text(px, 0.35, lbl, fontsize=7.6, ha="center", va="center", color=SUB)
    for lx, col, lbl in [(78.5, TEAL, "+"), (85.2, CORAL, "−"), (91.8, "#EDF2F7", "flips")]:
        leg.add_patch(Rectangle((lx, 1.55), 1.8, 1.25, facecolor=col, lw=0))
        leg.text(lx + 2.4, 2.15, lbl, fontsize=7.8, color=INK, va="center")

    _save(fig, "fig5_empirical_record_atlas")


# Figure 6: Real video smooth KDE contours, depth profiles & missing-gap raster
def _selected_pts(rec: dict, threshold: float = 0.1) -> np.ndarray:
    b = np.asarray(rec["boxes"], dtype=float).reshape(-1, 4)
    if len(b) == 0:
        return np.empty((0, 2), dtype=float)
    pts = (b[:, :2] + b[:, 2:]) / 2.0
    scores = np.asarray(rec["scores"], dtype=float)
    inside = MplPath(rec["polygon"]).contains_points(pts)
    return pts[(scores >= threshold) & inside]


def render_fig6_video_contours_and_gaps() -> None:
    va = DATA / "video_audit"
    frames = json.loads((va / "reference_and_predictions.json").read_text())["frames"]
    full = json.loads((va / "full_sample_predictions.json").read_text())
    polys = {v["camera"]: v["polygon"] for v in frames}

    X, Y = np.meshgrid(np.arange(2, 960, 4), np.arange(2, 540, 4))
    groups = {}
    surfaces = {}
    for cam in (2, 4):
        mask = MplPath(polys[cam]).contains_points(np.c_[X.ravel(), Y.ravel()]).reshape(X.shape)
        for kind in ("Manual", "Model"):
            pts = np.array([
                p for r in frames if r["camera"] == cam
                for p in (r["reference_centres"] if kind == "Manual" else _selected_pts(r).tolist())
            ])
            groups[(cam, kind)] = pts
            z = np.zeros_like(X, dtype=float)
            for x, y in pts:
                k = np.exp(-((X - x) ** 2 + (Y - y) ** 2) / 800.0) * mask
                k /= k.sum()
                z += k
            assert np.isclose(z.sum(), len(pts))
            surfaces[(cam, kind)] = np.ma.masked_where(~mask, z * 400.0 / (16.0 * 12.0))

    vmax = max(float(s.max()) for s in surfaces.values())
    norm = PowerNorm(0.55, 0.0, vmax)

    fig = plt.figure(figsize=(WIDTH, 7.95))
    gs_top = fig.add_gridspec(
        2, 3, left=0.075, right=0.975, top=0.965, bottom=0.495, wspace=0.30, hspace=0.44,
        width_ratios=[1.0, 1.0, 1.05],
    )
    for row, cam in enumerate((2, 4)):
        poly = np.asarray(polys[cam], dtype=float)
        lo, hi = float(poly[:, 1].min()), float(poly[:, 1].max())
        cut = lo + (hi - lo) / 3.0
        bg = np.asarray(Image.open(va / f"background_camera{cam}.jpg"))
        for j, kind in enumerate(("Manual", "Model")):
            ax = fig.add_subplot(gs_top[row, j])
            # Keep the native ROI pixels registered to the full-frame coordinates.
            pos = ax.get_position()
            ax.set_position([pos.x0, pos.y0 + pos.height * .06, pos.width, pos.height * .88])
            ax.imshow(bg[120:540, 310:670], extent=(309.5, 669.5, 539.5, 119.5),
                      interpolation="none")
            ax.contourf(X, Y, surfaces[(cam, kind)], levels=np.linspace(0.005 * vmax, vmax, 64),
                        norm=norm, cmap="magma", alpha=0.76, antialiased=True)
            ax.contour(X, Y, surfaces[(cam, kind)], levels=[vmax * f for f in (0.2, 0.4, 0.6, 0.8)],
                       colors=WHITE, linewidths=0.35, alpha=0.62)
            ax.add_patch(Polygon(poly, fill=False, edgecolor=WHITE, lw=0.75))
            ax.axhline(cut, color=WHITE, ls="--", lw=0.65)
            ax.set(xlim=(310, 670), ylim=(540, 120))
            ax.set_aspect("equal")
            ax.set_axis_off()
            letter = chr(97 + row * 3 + j)
            ax.set_title(f"{letter}  {kind} · Cam {cam}", loc="left", pad=6)

        ax_p = fig.add_subplot(gs_top[row, 2])
        ax_p.set_box_aspect(420.0 / 360.0)
        for kind, col, ls in [("Manual", INK, "-"), ("Model", TEAL, "--")]:
            ys = np.sort((groups[(cam, kind)][:, 1] - lo) / (hi - lo))
            ax_p.step(np.r_[0.0, np.arange(1, len(ys) + 1) / len(ys), 1.0], np.r_[0.0, ys, 1.0],
                      where="pre", color=col, lw=1.45, ls=ls, label=kind)
        ax_p.axhline(1.0 / 3.0, color=CORAL, lw=0.8, ls=":")
        ax_p.set(
            xlim=(0.0, 1.02), ylim=(1.0, 0.0),
            xticks=[0.0, 0.5, 1.0], xticklabels=["0", "50", "100"],
            yticks=[0.0, 1.0 / 3.0, 2.0 / 3.0, 1.0], yticklabels=["0", "1/3", "2/3", "1"],
            xlabel="Cumulative centres (%)", ylabel="Relative depth",
        )
        ax_p.set_title(f"{chr(99 + row * 3)}  Depth profile · Cam {cam}", loc="left", pad=6)
        if row == 0:
            ax_p.legend(loc="lower left", frameon=False, fontsize=8.0)

    cax = fig.add_axes([0.11, 0.430, 0.46, 0.013])
    cb = fig.colorbar(mpl.cm.ScalarMappable(norm=norm, cmap="magma"), cax=cax, orientation="horizontal")
    cb.solids.set_rasterized(False)
    cb.set_ticks([0.0, 0.01, 0.03, 0.05, 0.075])
    cb.set_label("Mean centres per 400 px² (24 blinded frames)", fontsize=8.0, labelpad=2)
    cb.ax.tick_params(labelsize=7.8)

    seconds = np.array([r["seconds"] for r in full], dtype=int)
    start_sec = 9 * 3600 + 35 * 60
    times_min = (seconds - start_sec) / 60.0
    observed = set(seconds.tolist())
    missing = []
    begin = None
    for sec in range(start_sec, start_sec + 1801):
        absent = (sec < start_sec + 1800) and (sec not in observed)
        if absent and begin is None:
            begin = sec
        if not absent and begin is not None:
            missing.append(((begin - start_sec) / 60.0, (sec - start_sec) / 60.0))
            begin = None

    gs_bot = fig.add_gridspec(
        3, 1, left=0.095, right=0.975, top=0.350, bottom=0.06, hspace=0.45,
        height_ratios=[1.0, 1.0, 0.52],
    )
    ax_g = fig.add_subplot(gs_bot[0])
    ax_h = fig.add_subplot(gs_bot[1], sharex=ax_g)
    ax_i = fig.add_subplot(gs_bot[2], sharex=ax_g)

    for ax, cam, letter in [(ax_g, 2, "g"), (ax_h, 4, "h")]:
        poly = np.asarray(polys[cam], dtype=float)
        lo, hi = float(poly[:, 1].min()), float(poly[:, 1].max())
        pts_list = []
        for r, tm in zip(full, times_min):
            pts = _selected_pts(dict(r[f"camera{cam}"], polygon=polys[cam]))
            pts_list.extend((tm, (p[1] - lo) / (hi - lo)) for p in pts)
        ev = np.asarray(pts_list, dtype=float)
        for a_m, b_m in missing:
            ax.axvspan(a_m, b_m, color="#E3E7EE", lw=0, zorder=0)
        ax.scatter(ev[:, 0], ev[:, 1], s=7.5, c=TEAL, alpha=0.58, linewidths=0, zorder=2)
        ax.axhline(1.0 / 3.0, color=CORAL, ls="--", lw=0.8, zorder=3)
        ax.set(ylim=(1.0, 0.0), yticks=[0.0, 0.5, 1.0], ylabel="Rel. depth")
        ax.set_title(f"{letter}  Time–depth occurrences · Cam {cam}", loc="left", pad=4)
        plt.setp(ax.get_xticklabels(), visible=False)

    edges = np.arange(start_sec, start_sec + 1860, 60)
    cov = np.histogram(seconds, edges)[0] / 60.0 * 100.0
    ax_i.bar(np.arange(30) + 0.5, cov, width=0.86, color=INDIGO, alpha=0.78)
    ax_i.set(
        xlim=(0.0, 30.0), ylim=(0.0, 105.0), yticks=[0, 50, 100],
        xticks=[0, 5, 10, 15, 20, 25, 30],
        xticklabels=["09:35", "09:40", "09:45", "09:50", "09:55", "10:00", "10:05"],
        ylabel="Cov. (%)", xlabel="Clock time (671 retained 1-s labels; 37.3% coverage)",
    )
    ax_i.set_title("i  Retained 1-min observation coverage", loc="left", pad=4)

    ax_g.legend(
        handles=[Patch(facecolor="#E3E7EE", label="Missing observation gap (NG bound)")],
        loc="upper right", bbox_to_anchor=(1.0, 1.42), frameon=False, fontsize=7.8,
    )

    _save(fig, "fig6_video_contours_and_gaps")


def main() -> None:
    sim_bench = json.loads((DATA / "SIMULATED_benchmark.json").read_text())
    verified = json.loads((DATA / "verified_numbers.json").read_text())
    full_occ = json.loads((DATA / "full_duration_occupancy.json").read_text())

    render_fig1_apparatus_and_workflow()
    render_fig2_conservation_and_robustness(sim_bench)
    render_fig3_active_review_benchmark(verified)
    render_fig4_tutorial_and_replay(verified, full_occ)
    render_fig5_empirical_record_atlas()
    render_fig6_video_contours_and_gaps()
    print("All 6 publication figures rendered cleanly.")


if __name__ == "__main__":
    main()
