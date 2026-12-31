![Welcome](assets/welcome.gif)

# choicegate

## V5 series replication update (5.2)

This update adds analysis scripts. The solver remains at 1.0.0. The original release tag v1.0.0 and the pre-update tree at ac50cdd114596a77cf2420b95635a9094a80759f remain available.

Use Python 3.12 and the installation below. Run in a working copy from the repository root. Results are regenerated locally and can overwrite earlier outputs.

```bash
python scripts/audit.py
python scripts/normalized.py
python scripts/weighted.py
python scripts/sensitivity.py
python scripts/check_sensitivity.py
python scripts/plot_sensitivity.py
```

The first three commands use the existing frozen cases and camera predictions. Normalized time weighting resolves 124 constructed and 25 annotation directions at budget six. The last three commands replay the May 18 audit, verify integer witnesses against the public inputs and data/v5_expected.json, and plot the sensitivity results. Of 17 unchecked counts, four and eight can invalidate the sign under one- and two-fish perturbations, respectively. Coordinates are zero-based (region, sample). Times are nominal seconds and occupancy contrasts are in fish-seconds.

Optional cross-date analyses require a separate data/sensitivity_inputs.json, absent from this public release. Its fields are human (per-camera elapsed seconds, reference count and three detector counts), runs (camera, timestamp span, overlap flag, grid span and two bounds), paired (weights and two interval arrays per day), slots (nominal and observed counts) and may16_pairs. Without it, only the May 18 sensitivity analysis runs. No raw footage, training pipeline, or new photographs are distributed by this update.

For citation, identify the choicegate contributors, this repository, the V5.2 analysis update, the exact commit returned by git rev-parse HEAD and the input paths used. Cite the source annotations separately [Kuncheva et al., Zenodo](https://doi.org/10.5281/zenodo.7322821). The MIT license in choicegate/LICENSE covers software. Data and images retain their respective rights. This Git repository has no archival DOI assigned by this update.

FFRC · Freshwater Fisheries Research Center · 淡水渔业研究中心

## 中文

`choicegate`（v1.0.0，MIT 开源）是面向多区域行为选择实验（如 Y 迷宫、偏爱测试场、多通道视频实验）的精确区间推理与决策导向主动人工复核 Python 工具包。配套论文：*choicegate: Decision-Aware Exact Inference and Active Review for Multi-Region Behavioral Choice Assays*。

本仓库包含完整可安装的 `choicegate` 软件包、20 项单元测试（含 260 组穷举验证）、四通道教程、184 例基准与 2,880 例压力测试数据、256 格实证记录与 24 帧盲标录像数据，以及表格与图表一键复现脚本。

## English

`choicegate` (v1.0.0, MIT license) is an installable Python package and CLI for exact multiregion contrast inference ($\Delta E$, $\Delta O$), decision-aware active human review, and within-run paired trial auditing in multi-region behavioral choice assays. Companion repository for *choicegate: Decision-Aware Exact Inference and Active Review for Multi-Region Behavioral Choice Assays*.

The repository bundles the installable `choicegate` package (`numpy` as sole runtime dependency), 20 verification tests (including 260 exhaustive brute-force checks), a worked four-choice tutorial, all frozen benchmark and stress-test datasets (184 benchmark cases, 2,880 stress cases), the empirical four-choice assay and 24-frame video calibration records, and reproduction scripts.

## Repository Structure / 目录结构

- `choicegate/`: Installable Python package (`src/choicegate/`), unit & exhaustive tests (`tests/`), and worked tutorial (`examples/`)
- `data/`: Frozen benchmark inputs/results (`fixed_inputs.json`, `complete_results.json`, `SIMULATED_benchmark.json`), empirical four-choice records (`four_arm_raw_columns.csv`, `all_paired_records.csv`), and video calibration records (`video_audit/`)
- `scripts/`: Reproduction scripts (`reproduce_tables.py`, `run_empirical_video_review.py`, `render_figures.py`)

## Installation & Reproduction / 安装与复现

```bash
# 1. Install choicegate with test and plotting dependencies
pip install -e "./choicegate[dev,plot]"

# 2. Run all 20 unit and exhaustive verification tests
pytest choicegate/tests

# 3. Run the worked four-choice tutorial and CLI
python choicegate/examples/tutorial_four_choice.py
choicegate demo

# 4. Reproduce benchmark tables, empirical video active review, and manuscript figures
python scripts/reproduce_tables.py
python scripts/run_empirical_video_review.py
python scripts/render_figures.py
```

## License / 许可协议

MIT License (`choicegate/LICENSE`).
