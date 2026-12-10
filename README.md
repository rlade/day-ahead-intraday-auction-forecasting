# Day-Ahead and Intraday Closing Auction Volume Forecasting

Forecast official closing-auction shares before the trading session and update the estimate at 15:30 ET.

| Workflow | Notebooks | Results |
| --- | --- | --- |
| [Day-Ahead Forecasting](#day-ahead-forecasting) | [EDA, feature engineering and selection](notebooks/day_ahead/eda/) | [Baseline, Ridge and LightGBM](outputs/day_ahead/modeling/) |
| [Intraday Track 1](#intraday-track-1) | [Nonlinear 15:30 corrections](notebooks/intraday/track1/) | [Matched-cohort evaluation](outputs/intraday/track1/) |

## Day-Ahead Forecasting

| Step | Study |
| --- | --- |
| 01 | [Data quality and coverage](notebooks/day_ahead/eda/01_data_quality_and_coverage.ipynb) |
| 02 | [Target distributions, persistence and calendar effects](notebooks/day_ahead/eda/02_target_eda.ipynb) |
| 03 | [Covariate quality and leakage audit](notebooks/day_ahead/eda/03_covariate_quality_and_leakage.ipynb) |
| 04 | [Relationships between covariates and the target](notebooks/day_ahead/eda/04_covariate_target_relationships.ipynb) |
| 05 | [Feature construction and enriched daily panel](notebooks/day_ahead/eda/05_feature_engineering_enriched_daily_panel.ipynb) |
| 06 | [Feature validation and role audit](notebooks/day_ahead/eda/06_feature_validation_and_role_audit.ipynb) |
| 07 | [Feature selection and fitted-model checks](notebooks/day_ahead/eda/07_feature_selection.ipynb) |
| 14 | [Options activity and auction volume](notebooks/day_ahead/eda/14_options_and_auction_volume.ipynb) |
| 15 | [FOMC decisions and auction volume](notebooks/day_ahead/eda/15_fomc_and_auction_volume.ipynb) |

[Data inventory](data/day_ahead/inventory.csv) · [EDA tables and figures](outputs/day_ahead/eda/)

The data folder contains the day-ahead inputs. Each notebook includes its executed output. The three large intermediate Parquet panels are generated locally by notebooks 03, 05 and 14.

From the repository root, install the dependencies and run the notebooks in filename order.

```bash
python -m pip install -r requirements.txt
python -m ipykernel install --user --name auction-eda
for notebook in notebooks/day_ahead/eda/*.ipynb; do
  jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.kernel_name=auction-eda \
    --ExecutePreprocessor.timeout=600 "$notebook" || break
done
```

This portfolio is based on a team capstone. Ravij Lade contributed the options and FOMC studies. The data and feature audits document the shared research workflow.

## Day-ahead modeling

| Model | Forecast |
| --- | --- |
| Historical median | Prior 20-session median auction shares, with a historical training median fallback |
| Ridge | Log-volume residual around the historical median using 58 inputs |
| LightGBM | The same residual with 61 inputs, including three additional ratios of recent to trailing auction volume |

The models use chronological annual folds. Ridge selects its penalty on the year before each test fold. LightGBM refits using the saved validation selections by default. It can repeat the validation grid with `--retune`. The comparison uses the same eligible stock-days for all three models. Development results average 2022–2024 equally. The previously inspected 2025 fold provides historical confirmation.

After running notebook 05, run the following command from the repository root. LightGBM requires an OpenMP runtime on macOS.

```bash
python -m modeling.run --output outputs/day_ahead/model_runs/refit
```

The run saves annual forecasts, model parameters, validation records and matched-cohort metrics. The [saved modeling results](outputs/day_ahead/modeling/) include annual scores, deviations from the verified reference and a diagnostic for the largest 10% of realized auctions within each test year.

## Intraday Track 1

Track 1 tests nonlinear updates to the day-ahead LightGBM estimate using information available at 15:30 ET. It compares nonlinear Ridge, LightGBM and their blend against the incumbent linear Ridge correction. See the [research notebooks and execution order](notebooks/intraday/track1/) and [matched-cohort results](outputs/intraday/track1/).
