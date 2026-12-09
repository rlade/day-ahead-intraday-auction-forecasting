# Day-Ahead Closing Auction Volume Forecasting

This review covers the data and exploratory analysis behind the day-ahead forecast of official closing auction shares. The work tests which signals are available before the session and how they relate to auction volume.

| Step | Study |
| --- | --- |
| 01 | [Data quality and coverage](notebooks/day_ahead/eda/01_data_quality_and_coverage.ipynb) |
| 02 | [Target distributions, persistence and calendar effects](notebooks/day_ahead/eda/02_target_eda.ipynb) |
| 03 | [Covariate quality and leakage audit](notebooks/day_ahead/eda/03_covariate_quality_and_leakage.ipynb) |
| 04 | [Relationships between covariates and the target](notebooks/day_ahead/eda/04_covariate_target_relationships.ipynb) |
| 05 | [Feature construction and enriched daily panel](notebooks/day_ahead/eda/05_feature_engineering_enriched_daily_panel.ipynb) |
| 06 | [Feature validation and role audit](notebooks/day_ahead/eda/06_feature_validation_and_role_audit.ipynb) |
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
