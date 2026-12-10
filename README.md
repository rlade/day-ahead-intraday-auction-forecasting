# Day-Ahead and Intraday Closing Auction Volume Forecasting

This project forecasts closing-auction volume for individual NYSE stocks. It produces a day-ahead forecast using information available at the prior close and updates it at 15:30 ET using trading activity observed during the session.

### Execution use case

For a portfolio or index rebalance, an estimate of closing-auction volume helps an execution desk size market-on-close orders and decide how much of the trade to work earlier in the session. The day-ahead forecast provides an estimate of expected auction participation for the initial plan. The 15:30 update lets the desk reassess that plan as trading activity unfolds.

| Workflow | Research and code | Results |
| --- | --- | --- |
| [Day-Ahead Forecasting](#day-ahead-forecasting) | [Executed EDA and feature notebooks](notebooks/day_ahead/eda/) · [Modeling code](modeling/) | [Forecasts, metrics and large-auction diagnostics](outputs/day_ahead/modeling/) |
| [Intraday Track 1](#intraday-track-1) | [Checkpoint data](data/intraday/track1/) · [Executed experiment notebooks](notebooks/intraday/track1/) | [Matched forecasts, bootstrap intervals and diagnostics](outputs/intraday/track1/) |

## Day-Ahead Forecasting

The design starts with a stock’s **trailing 20-session median auction volume**. Ridge and LightGBM predict the deviation from that benchmark in log1p shares, then convert the forecast back to shares. This gives the models a stock-specific reference and lets them focus on what makes the next auction unusually large or small.

### Data and feature development

| Stage | Notebook |
| --- | --- |
| Validate input coverage, stock-date keys and target availability | [01 Data quality and coverage](notebooks/day_ahead/eda/01_data_quality_and_coverage.ipynb) |
| Examine auction-volume distributions, persistence and calendar effects | [02 Target EDA](notebooks/day_ahead/eda/02_target_eda.ipynb) |
| Audit when covariates become available and how they relate to the target | [03 Covariate quality and leakage](notebooks/day_ahead/eda/03_covariate_quality_and_leakage.ipynb) · [04 Covariate relationships](notebooks/day_ahead/eda/04_covariate_target_relationships.ipynb) |
| Build and validate rolling auction, trading, liquidity and calendar features | [05 Feature engineering](notebooks/day_ahead/eda/05_feature_engineering_enriched_daily_panel.ipynb) · [06 Feature validation](notebooks/day_ahead/eda/06_feature_validation_and_role_audit.ipynb) |
| Explain the historical selection and verify the inputs against every fitted model | [07 Feature selection](notebooks/day_ahead/eda/07_feature_selection.ipynb) |
| Test options activity and scheduled FOMC meetings as additional signals | [14 Options EDA](notebooks/day_ahead/eda/14_options_and_auction_volume.ipynb) · [15 FOMC EDA](notebooks/day_ahead/eda/15_fomc_and_auction_volume.ipynb) |

Ridge uses **58 of the 99 audited candidate features**. LightGBM uses those 58 plus three ratios of recent auction volume to trailing medians. The feature-selection notebook records the historical decision and checks the saved fits. [Data inventory](data/day_ahead/inventory.csv) · [EDA tables and figures](outputs/day_ahead/eda/) · [Feature membership](outputs/day_ahead/feature_selection/feature_membership.csv)

### Day-ahead results

| Model | Log RMSE | WAPE |
| --- | ---: | ---: |
| Trailing 20-session median | 0.62114 | 43.47% |
| Ridge | 0.48773 | 36.70% |
| LightGBM | **0.46442** | **34.90%** |

The three models score the same stock-days within each test year. The table averages 2022–2024 equally. Results for 2025 are reported separately as historical confirmation. LightGBM reduced log RMSE by **25.2%** versus the trailing median. It also had the lowest error on the largest 10% of auctions, while still underpredicting their aggregate volume by 27.2%. [Annual results and diagnostics](outputs/day_ahead/modeling/)

## Intraday Track 1

At 15:30, the model uses cumulative volume, trade counts, recent trading activity and VWAP to estimate the remaining error in the day-ahead forecast. The original day-ahead LightGBM forecasts are held fixed across experiments. When a checkpoint is unavailable, the workflow uses the day-ahead estimate.

| 15:30 correction | Log RMSE | WAPE |
| --- | ---: | ---: |
| Incumbent linear Ridge | 0.454460 | 33.8650% |
| Nonlinear Ridge | 0.454185 | **33.8250%** |
| LightGBM | 0.455958 | 34.1247% |
| Ridge–LightGBM blend | **0.453573** | 33.8818% |

Track 1 evaluates all four corrections on **955,996 matched regular-session stock-days** across 2022–2024. Nonlinear Ridge improved both metrics. The blend achieved the lowest log RMSE, while its WAPE rose slightly. No challenger cleared the adoption threshold, so linear Ridge remained the incumbent. [Experiment sequence](notebooks/intraday/track1/) · [Results, intervals and adoption criteria](outputs/intraday/track1/)

## Run the project

Run from the repository root. The clean-clone checks used Python 3.15 with the pinned dependencies. LightGBM requires an OpenMP runtime on macOS.

```bash
python -m pip install -r requirements.txt
python -m ipykernel install --user --name auction-eda
for notebook in notebooks/day_ahead/eda/*.ipynb; do
  jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.kernel_name=auction-eda \
    --ExecutePreprocessor.timeout=600 "$notebook" || break
done
```

Notebooks 03, 05 and 14 regenerate the large intermediate Parquet files locally. Once notebook 05 has built the daily panel, fit and score the day-ahead models in a new output directory.

```bash
python -m modeling.run --output outputs/day_ahead/model_runs/refit
```

LightGBM uses saved validation selections by default. Pass `--retune` to repeat the validation grid. Follow the [Track 1 execution order](notebooks/intraday/track1/#inputs-and-execution) to rerun the intraday experiments with their pinned checkpoint inputs and daily anchors.

Both workflows were rerun from fresh clones. Day-ahead refits produced small metric differences on the same test cohorts. Track 1 reproduced the saved stock-day forecasts within numerical tolerance.
