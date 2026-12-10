# Intraday Track 1

Forecast closing-auction shares at 15:30 ET by updating a fixed day-ahead LightGBM forecast. The target is the difference between log1p actual shares and log1p day-ahead forecast shares. If checkpoint data are unavailable, the forecast falls back to the day-ahead estimate.

| Notebook | Question |
| --- | --- |
| [A. Nonlinear Ridge](track1_nonlinear.ipynb) | Does the correction change when trading volume is above or below normal, or when historical liquidity is different? |
| [B. LightGBM](track1_lightgbm.ipynb) | Does a standalone tree correction improve the 15:30 forecast? |
| [C. Hybrid corrections](track1_hybrid.ipynb) | Does blending the Ridge and tree corrections or fitting a tree to Ridge residuals improve the forecast? |
| [D. Annual evaluation](track1_full_evaluation.ipynb) | How do the finalists compare against the incumbent on matched 2022–2024 stock-days? |
| [Diagnostics](track1_diagnostics_completed.ipynb) | Which auction-size ranges and trading dates drive the difference? |

Ravij Lade developed the nonlinear correction experiments and diagnostics using the shared capstone evaluation harness.

## Inputs and execution

[Track 1 data](../../../data/intraday/track1/) contains the prepared checkpoint panel, the historical daily anchor forecasts, and the segment inputs used in the original study. These anchors are pinned to the original Track 1 run. The separate day-ahead refit in this repo can yield slightly different forecasts.

From the repository root, use the same environment as the day-ahead notebooks. Run A–C for the exploratory comparisons, D for the annual refit and the diagnostics notebook for the saved stock-day results.

```bash
for name in nonlinear lightgbm hybrid full_evaluation diagnostics_completed; do
  jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.kernel_name=auction-eda \
    --ExecutePreprocessor.timeout=600 "notebooks/intraday/track1/track1_${name}.ipynb" || break
done
```

[Results and figures](../../../outputs/intraday/track1/)
