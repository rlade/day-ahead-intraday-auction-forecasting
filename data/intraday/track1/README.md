# Track 1 inputs

The prepared 15:30 checkpoint panel is split into half-year Parquet files for 2021–2024. The Track 1 harness reads them together and sorts each fold by date and stock identifier before drawing the historical sample.

- `tree_*.parquet` holds the original day-ahead LightGBM forecasts used as fixed anchors.
- `preprocessors/` and `ridge_sample_manifest.csv` record the incumbent's input types and sampling configuration.
- `daily_segment_context.parquet` and `rebalance.parquet` supply stock and event labels for diagnostic tables.
- `matched_predictions.parquet` supplies the saved reference used by the exploratory notebook.

The checkpoint data use information available through 15:30 ET. The same-day realized auction volume is a target. Early closes are excluded from the matched evaluation.
