![Welcome](assets/welcome.gif)

# choicegate

FFRC · Freshwater Fisheries Research Center · 淡水渔业研究中心

## 中文

`choicegate`（v1.0.0，MIT 开源）是面向多区域行为选择实验（如 Y 迷宫、偏爱测试场、多通道视频实验）的精确区间推理与决策导向主动人工复核 Python 工具包。配套论文：*choicegate: Decision-Aware Exact Inference and Active Review for Multi-Region Behavioral Choice Assays*（投稿 *Behavior Research Methods*）。

本仓库包含完整可安装的 `choicegate` 软件包、20 项单元测试（含 260 组穷举验证）、四通道教程、184 例基准与 2,880 例压力测试数据、256 格实证记录与 24 帧盲标录像数据，以及表格与图表一键复现脚本。

## English

`choicegate` (v1.0.0, MIT license) is an installable Python package and CLI for exact multiregion contrast inference ($\Delta E$, $\Delta O$), decision-aware active human review, and within-run paired trial auditing in multi-region behavioral choice assays. Companion repository for *choicegate: Decision-Aware Exact Inference and Active Review for Multi-Region Behavioral Choice Assays* (*Behavior Research Methods*).

The repository bundles the installable `choicegate` package (`numpy` as sole runtime dependency), 20 verification tests (including 260 exhaustive brute-force checks), a worked four-choice tutorial, all frozen benchmark and stress-test datasets (184 benchmark cases, 2,880 stress cases), the empirical four-choice assay and 24-frame video calibration records, and reproduction scripts.

## Repository Structure / 目录结构

- `choicegate/`: Installable Python package (`src/choicegate/`), unit & exhaustive tests (`tests/`), and worked tutorial (`examples/`)
- `data/`: Frozen benchmark inputs/results (`fixed_inputs.json`, `complete_results.json`, `SIMULATED_benchmark.json`), empirical four-choice records (`four_arm_raw_columns.csv`, `all_paired_records.csv`), and video calibration records (`video_audit/`)
- `scripts/`: Reproduction scripts (`reproduce_brm_tables.py`, `run_empirical_video_review.py`, `render_brm_figures.py`)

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
python scripts/reproduce_brm_tables.py
python scripts/run_empirical_video_review.py
python scripts/render_brm_figures.py
```

## License / 许可协议

MIT License (`choicegate/LICENSE`).
