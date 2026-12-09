# Day-ahead results

The table uses equal-weight annual means for 2022–2024. All three models score the same test stock-days within each year.

| Model | Log RMSE | WAPE | Verified reference log RMSE |
| --- | ---: | ---: | ---: |
| Trailing 20-session median | 0.62114 | 43.47% | 0.62114 |
| Ridge | 0.48773 | 36.70% | 0.48765 |
| LightGBM | 0.46442 | 34.90% | 0.46374 |

Ridge and LightGBM are fresh fits on the panel rebuilt by notebook 05. The reference used a separately materialized panel. Reservoir sample fingerprints differ across rebuilds, so report the measured differences in [reference comparison](reference_comparison.csv).

## Largest realized auctions

This diagnostic selects stock-days at or above each test year's 90th percentile of realized auction shares. Quoted errors are development-year means. Signed volume bias is forecast shares divided by actual shares minus one.

| Model | Log RMSE | WAPE | Signed volume bias |
| --- | ---: | ---: | ---: |
| Trailing 20-session median | 1.09308 | 51.13% | -40.60% |
| Ridge | 0.75826 | 42.08% | -25.66% |
| LightGBM | 0.67282 | 39.65% | -27.20% |

[Annual metrics](annual_metrics.csv) · [Large-auction diagnostics](large_auction_diagnostics.csv) · [Reference comparison](reference_comparison.csv)
