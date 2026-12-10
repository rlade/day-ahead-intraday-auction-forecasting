# Track 1 results

A fresh refit reproduced the saved predictions on all 955,996 matched regular-session stock-days. Development scores are equal-weight annual means for 2022–2024.

| 15:30 correction | Log RMSE | WAPE |
| --- | ---: | ---: |
| Incumbent linear Ridge | 0.454460 | 33.8650% |
| A3: nonlinear Ridge | 0.454185 | 33.8250% |
| B1: LightGBM | 0.455958 | 34.1247% |
| C1: Ridge–LightGBM blend | 0.453573 | 33.8818% |

A3 improved both metrics in each development year. C1 had the largest reduction in log RMSE, but WAPE rose. Neither cleared the required 0.002 improvement in development log RMSE, so the linear Ridge correction remained the incumbent.

[Stock-day forecasts](track1_experiment_d_candidate_predictions.parquet) · [Error by auction size](track1_report_deciles.png) · [Errors by date](track1_report_daily_contributions.png) · [Absolute share error decomposition](track1_report_share_error_decomposition.png)

[Annual metrics](annual_metrics.csv) · [Paired bootstrap intervals](paired_intervals.csv) · [Adoption criteria](adoption_gate.csv)

All five notebooks were also rerun from a fresh clone. The annual metrics, development metrics, paired intervals and adoption criteria matched the saved results.
