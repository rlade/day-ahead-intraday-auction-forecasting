"""Fit and compare day-ahead forecasts on the same annual stock-day cohorts."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import tomllib

import duckdb
import pandas as pd

from .preprocessing import forecast_metrics
from .recipes import (
    add_scores,
    read_json,
    refit_tuned,
    require_same_labels,
    run_baselines,
    run_ridge,
    save_scores,
)


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "modeling/reference"
DEFAULT_PANEL = ROOT / "outputs/day_ahead/eda/05_feature_engineering/enriched_daily_panel.parquet"


@dataclass
class ModelRun:
    panel: Path
    years: list
    settings: dict
    paths: dict
    retune: bool


def evaluate(output, years, development_years):
    sources = [
        ("baseline", "median20_fallback", "median20_fallback"),
        ("ridge", "forecast", "frozen_ridge_58"),
        ("lightgbm", "forecast", "tuned_lightgbm_61"),
    ]
    annual = []
    tail = []
    for year in years:
        cohort = pd.read_parquet(output / "baseline" / f"forecasts_{year}.parquet")
        threshold = cohort.auction_volume.quantile(0.9)
        for stage, field, recipe in sources:
            frame = pd.read_parquet(output / stage / f"forecasts_{year}.parquet")
            require_same_labels(cohort, frame)
            annual.append({"year": year, "recipe": recipe, **forecast_metrics(frame.auction_volume, frame[field])})
            large = frame.loc[frame.auction_volume >= threshold]
            tail.append({"year": year, "recipe": recipe, "threshold_shares": threshold,
                         **forecast_metrics(large.auction_volume, large[field])})
    annual = pd.DataFrame(annual)
    annual.to_csv(output / "annual_metrics.csv", index=False)
    pd.DataFrame(tail).to_csv(output / "large_auction_diagnostics.csv", index=False)
    development = annual.loc[annual.year.isin(development_years)]
    development.groupby("recipe", sort=False)[["rmse_log", "wape"]].mean().to_csv(
        output / "development_metrics.csv"
    )
    reference = pd.read_csv(REFERENCE / "verified_annual_metrics.csv")
    reference = reference.loc[
        reference["recipe"].isin([source[2] for source in sources])
        & reference.evidence.isin(["reconstructed_rules", "fresh_historical_refit"])
    ]
    columns = ["year", "recipe", "rmse_log", "wape"]
    matched = annual[columns].merge(reference[columns], on=["year", "recipe"],
                                    validate="one_to_one", suffixes=("", "_reference"))
    if len(matched) != len(annual):
        raise ValueError("Missing verified reference metrics for one or more annual folds.")
    matched["rmse_log_delta"] = matched.rmse_log - matched.rmse_log_reference
    matched["wape_delta"] = matched.wape - matched.wape_reference
    matched.to_csv(output / "reference_comparison.csv", index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, default=DEFAULT_PANEL)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--years", type=int, nargs="+")
    parser.add_argument("--retune", action="store_true", help="Repeat the LightGBM validation grid.")
    args = parser.parse_args()
    settings = tomllib.loads((REFERENCE / "recipes.toml").read_text())
    years = args.years or settings["evaluation"]["years"]
    if len(set(years)) != len(years) or not set(years) <= set(settings["evaluation"]["years"]):
        parser.error("Use distinct test years from 2022 through 2025.")
    if not args.panel.is_file():
        parser.error("Run EDA notebook 05 to build the feature panel or pass --panel.")
    args.output.mkdir(parents=True, exist_ok=False)
    run = ModelRun(args.panel, years, settings, {
        "feature_sets": REFERENCE / "feature_sets.json",
        "catalog": ROOT / "outputs/day_ahead/eda/05_feature_engineering/approved_enriched_daily_features.csv",
        "baseline": REFERENCE / "baseline.json",
        "tuned_validation": REFERENCE / "lightgbm_validation.csv",
        "tuned_search_space": REFERENCE / "tuned_search_space.csv",
    }, args.retune)
    with duckdb.connect(config={"threads": 4, "memory_limit": "4GB"}) as con:
        for stage, operation in [("baseline", run_baselines), ("ridge", run_ridge)]:
            directory = args.output / stage
            directory.mkdir()
            operation(con, run, directory)
        directory = args.output / "lightgbm"
        directory.mkdir()
        features = read_json(run.paths["feature_sets"])
        rows = []
        for year in years:
            frame = refit_tuned(con, run, directory, year, features)
            frame.to_parquet(directory / f"forecasts_{year}.parquet", index=False)
            add_scores(rows, year, "tuned_lightgbm_61", "fresh_historical_refit", frame, frame.forecast)
            print(f"LightGBM fold {year} complete", flush=True)
        save_scores(rows, directory)
    evaluate(args.output, years, settings["evaluation"]["development_years"])


if __name__ == "__main__":
    main()
