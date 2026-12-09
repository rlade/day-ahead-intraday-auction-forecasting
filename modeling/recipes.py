"""Chronological baseline, Ridge and LightGBM forecasts."""

import hashlib
import json

import numpy as np
import pandas as pd

from .preprocessing import (
    apply_preprocessor, fit_preprocessor, fit_ridge, forecast_metrics, predict_ridge,
)

KEYS = ["date", "permno"]
LABELS = [*KEYS, "auction_volume"]


def sql_path(path):
    return str(path).replace("'", "''")


def parquet(path):
    return f"read_parquet('{sql_path(path)}')"


BASELINES = {
    "lag1_auction": "lag1_auction_volume", "avg5_auction": "avg5_auction_volume",
    "median20_auction": "median20_auction_volume", "median60_auction": "median60_auction_volume",
}
TREE_CONTEXT = [
    "date", "permno", "auction_volume", "log1p_auction_volume", "median20_auction_volume",
    "size_percentile", "prior_auction_observations", "quarterly_options_expiry",
    "monthly_options_expiry", "is_last_trading_day_month",
]
RIDGE_CONTEXT = [
    "date", "permno", "auction_volume", "log1p_auction_volume", "median20_auction_volume",
    "avg20_daily_volume", "size_percentile", "liquidity_percentile", "auction_intensity_percentile",
    "prior_auction_observations", "quarterly_options_expiry", "monthly_options_expiry",
    "is_last_trading_day_month", "is_early_close",
]
BOOLEAN = [
    "auction_spike_lag1", "is_monday", "is_friday", "is_first_trading_day_month",
    "is_last_trading_day_month", "is_last_3_trading_days_month", "is_last_5_trading_days_month",
    "is_last_trading_day_quarter", "is_last_3_trading_days_quarter", "is_last_5_trading_days_quarter",
    "is_last_trading_day_year", "monthly_options_expiry", "quarterly_options_expiry",
    "after_long_market_gap", "before_long_market_gap", "is_early_close",
    "early_close_month_end_window", "expiry_month_end_window",
]
RIDGE_BOOLEAN = [*BOOLEAN, "lag1_dividend_flag", "lag1_distribution_flag", "lag1_price_adjustment_flag"]
RIDGE_CATEGORIES = ["month", "day_of_week", "ff12_code", "size_decile", "liquidity_decile"]


def write_json(path, contents):
    path.write_text(json.dumps(contents, indent=2, allow_nan=False) + "\n")


def save_frame(con, frame, path):
    con.register("phase2_output", frame)
    try:
        con.execute(f"COPY phase2_output TO '{sql_path(path)}' (FORMAT PARQUET, COMPRESSION ZSTD)")
    finally:
        con.unregister("phase2_output")


def load_daily(con, panel, columns, start, end, rows=None, seed=None, sorted_rows=False):
    sample = f"USING SAMPLE {rows} ROWS (reservoir, {seed})" if rows else ""
    frame = con.execute(f"""
        SELECT * FROM (
            SELECT {', '.join(columns)} FROM {parquet(panel)}
            WHERE eligible_target AND date >= DATE '{start}-01-01' AND date < DATE '{end}-01-01'
        ) {sample}
    """).df()
    if sorted_rows:
        return frame.sort_values(KEYS, kind="mergesort").reset_index(drop=True)
    return frame


def fold_samples(con, run, year, recipe, columns, output, sorted_rows, offset=0, score=True):
    history = recipe["history_years"]
    specifications = {
        "tune": (year - history - 1, year - 1, recipe["sample_rows"][0], recipe["seed"] + year + offset),
        "validation": (year - 1, year, recipe["sample_rows"][1], recipe["seed"] + 100 + year + offset),
        "refit": (year - history, year, recipe["sample_rows"][2], recipe["seed"] + 200 + year + offset),
    }
    if not score:
        specifications = {"refit": specifications["refit"]}
    frames = {}
    manifest = {}
    for role, (start, end, size, seed) in specifications.items():
        frame = load_daily(con, run.panel, columns, start, end, size, seed, sorted_rows)
        frames[role] = frame
        manifest[role] = sample_metadata(frame, start, end, seed)
    write_json(output / f"samples_{year}.json", manifest)
    return frames


def sample_metadata(frame, start, end, seed):
    return {
        "window_start": str(start), "window_end_exclusive": str(end), "seed": seed,
        "rows": len(frame), "first_date": str(frame.date.min()), "last_date": str(frame.date.max()),
        "ordered_key_hash": hashlib.sha256(pd.util.hash_pandas_object(frame[KEYS], index=False).to_numpy().tobytes()).hexdigest(),
    }


def require_same_labels(expected, observed):
    left = expected[LABELS].sort_values(KEYS).reset_index(drop=True)
    right = observed[LABELS].sort_values(KEYS).reset_index(drop=True)
    if left[KEYS].isna().any(axis=None) or right[KEYS].isna().any(axis=None):
        raise ValueError("Forecast comparison contains null keys.")
    if left.duplicated(KEYS).any() or right.duplicated(KEYS).any():
        raise ValueError("Forecast comparison contains duplicate keys.")
    pd.testing.assert_frame_equal(left, right, check_dtype=False, check_exact=True)


def read_json(path):
    return json.loads(path.read_text())


def quoted(names):
    return [f'"{name}"' for name in dict.fromkeys(names)]


def log_baseline(frame, fallback):
    return np.log1p(frame.median20_auction_volume.fillna(fallback).to_numpy(dtype=float))


def residual_parameters(training):
    fallback = float(np.median(training.auction_volume))
    bounds = np.quantile(training.log1p_auction_volume.to_numpy(dtype=float), [0.001, 0.999])
    return fallback, bounds


def reconstruct(residual, base, bounds):
    return np.maximum(np.expm1(np.clip(residual + base, *bounds)), 0)


def add_scores(rows, year, recipe, evidence, frame, forecast):
    rows.append({"year": year, "recipe": recipe, "evidence": evidence,
                 **forecast_metrics(frame.auction_volume, forecast)})


def save_scores(rows, output):
    scores = pd.DataFrame(rows)
    scores.to_csv(output / "annual_metrics.csv", index=False)
    return scores


def run_baselines(con, run, output):
    published = read_json(run.paths["baseline"])
    history = run.settings["historical_baselines"]
    rows, parameters = [], {}
    columns = quoted([*LABELS, *BASELINES.values(), "avg20_auction_share", "avg20_daily_volume"])
    for year in run.years:
        test = load_daily(con, run.panel, columns, year, year + 1, sorted_rows=True)
        result = test[LABELS].copy()
        # The original fallback was the median of the expanding historical reservoir sample.
        fallback = published[str(year)]["training_global_median_raw_target"]
        parameters[year] = {"training_period": [history["history_start"], year - 1],
                            "validation_period": None, "sample_rows": history["sample_rows"],
                            "sample_seed": history["seed"] + year, "median20_fallback": fallback}
        for rule, field in BASELINES.items():
            result[rule] = test[field]
        result["auction_participation_x_adv"] = test.avg20_auction_share * test.avg20_daily_volume
        result["median20_fallback"] = result.median20_auction.fillna(fallback)
        for name in result.columns[len(LABELS):]:
            add_scores(rows, year, name, "reconstructed_rules", result, result[name])
        save_frame(con, result, output / f"forecasts_{year}.parquet")
    write_json(output / "parameters.json", parameters)
    write_json(output / "features.json", {**BASELINES, "auction_participation_x_adv": ["avg20_auction_share", "avg20_daily_volume"],
                                         "median20_fallback": "median20_auction_volume"})
    return save_scores(rows, output)


def ridge_residual(train, score, x_train, x_score, strength):
    fallback, bounds = residual_parameters(train)
    target = train.log1p_auction_volume.to_numpy(dtype=float) - log_baseline(train, fallback)
    coefficients = fit_ridge(x_train, target, strength)
    forecast_log = np.clip(log_baseline(score, fallback) + predict_ridge(x_score, coefficients), *bounds)
    return forecast_log, coefficients, fallback, bounds


def run_ridge(con, run, output):
    recipe = run.settings["frozen_ridge_58"]
    candidate = recipe["candidate"]
    feature_sets = read_json(run.paths["feature_sets"])
    names = pd.read_csv(run.paths["catalog"]).variable.tolist()
    types = ([name for name in names if name not in RIDGE_BOOLEAN + RIDGE_CATEGORIES],
             RIDGE_BOOLEAN, RIDGE_CATEGORIES)
    columns = quoted([*RIDGE_CONTEXT, *names])
    write_json(output / "features.json", feature_sets["ridge_58"])
    rows, trials = [], []
    for year in run.years:
        test = load_daily(con, run.panel, columns, year, year + 1)
        frames = fold_samples(con, run, year, recipe, columns, output, sorted_rows=False,
                              offset=recipe["seed_window_offset"])
        train, validation, refit = (frames[role] for role in ("tune", "validation", "refit"))
        x_train, prep = fit_preprocessor(train, *types)
        mask = np.isin(prep["output_sources"], feature_sets["ridge_58"])
        x_train = x_train[:, mask]
        x_validation = apply_preprocessor(validation, prep, *types)[:, mask]
        losses = []
        for strength in recipe["penalties"]:
            predicted, *_ = ridge_residual(train, validation, x_train, x_validation, strength)
            loss = float(np.sqrt(np.mean((validation.log1p_auction_volume - predicted) ** 2)))
            trials.append({"year": year, "strength": strength, "validation_rmse_log": loss})
            losses.append(loss)
        strength = recipe["penalties"][int(np.argmin(losses))]
        x_refit, prep = fit_preprocessor(refit, *types)
        mask = np.isin(prep["output_sources"], feature_sets["ridge_58"])
        x_test = apply_preprocessor(test, prep, *types)[:, mask]
        forecast, coefficients, fallback, bounds = ridge_residual(refit, test, x_refit[:, mask], x_test, strength)
        result = test[LABELS].assign(forecast=np.expm1(forecast))
        add_scores(rows, year, "frozen_ridge_58", "fresh_historical_refit", result, result.forecast)
        save_frame(con, result, output / f"forecasts_{year}.parquet")
        write_json(output / f"model_{year}.json", {"strength": strength, "preprocessor": prep,
                                                  "output_features": np.asarray(prep["output_names"])[mask].tolist(),
                                                  "coefficient": coefficients.tolist(), "fallback": fallback,
                                                  "clip_log": bounds.tolist()})
        print(f"Ridge fold {year} complete", flush=True)
    pd.DataFrame(trials).to_csv(output / "validation.csv", index=False)
    return save_scores(rows, output)


def tuned_model(recipe, settings, rounds, seed):
    import lightgbm as lgb

    return lgb.LGBMRegressor(n_estimators=rounds, random_state=seed, n_jobs=recipe["jobs"],
                             deterministic=True, force_col_wise=True, verbosity=-1, **settings)


def refit_tuned(con, run, output, year, features):
    import lightgbm as lgb

    recipe = run.settings["tuned_lightgbm_61"]
    names = features["lightgbm_61"]
    ratios = features["lightgbm_ratio_sql"]
    types = ([name for name in names if name not in BOOLEAN + ["month", "day_of_week"]],
             [name for name in names if name in BOOLEAN], [name for name in names if name in {"month", "day_of_week"}])
    columns = quoted([*TREE_CONTEXT, *features["ridge_58"], "lag1_auction_volume", "avg5_auction_volume", "median60_auction_volume"])
    columns += [f"{expression} AS {name}" for name, expression in ratios.items()]
    test = load_daily(con, run.panel, columns, year, year + 1, sorted_rows=True)
    frames = fold_samples(con, run, year, recipe, columns, output, sorted_rows=True, score=run.retune)
    refit = frames["refit"]
    if run.retune:
        train, validation = frames["tune"], frames["validation"]
        x_train, prep = fit_preprocessor(train, *types)
        x_validation = apply_preprocessor(validation, prep, *types)
        fallback, bounds = residual_parameters(train)
        target = train.log1p_auction_volume - log_baseline(train, fallback)
        offset = log_baseline(validation, fallback)
        y_validation = validation.log1p_auction_volume - offset
        trials = []
        grid = pd.read_csv(run.paths["tuned_search_space"])
        for row in grid.to_dict("records"):
            config_id = row.pop("config_id")
            model = tuned_model(recipe, row, recipe["max_rounds"], recipe["seed"] + year + config_id)
            model.fit(x_train, target, eval_set=[(x_validation, y_validation)], eval_metric="rmse",
                      callbacks=[lgb.early_stopping(recipe["patience"], verbose=False)])
            log = np.clip(offset + model.booster_.predict(x_validation), *bounds)
            trials.append({"config_id": config_id, "config": json.dumps(row),
                           "best_iteration": model.best_iteration_,
                           "validation_rmse_log": float(np.sqrt(np.mean((validation.log1p_auction_volume - log) ** 2)))})
        validation_history = pd.DataFrame(trials)
    else:
        validation_history = pd.read_csv(run.paths["tuned_validation"])
        validation_history = validation_history[(validation_history.test_year == year)
                                                & (validation_history.candidate == recipe["candidate"])]
    validation_history.to_csv(output / f"tuned_validation_{year}.csv", index=False)
    chosen = validation_history.loc[validation_history.validation_rmse_log.idxmin()].to_dict()
    x_refit, prep = fit_preprocessor(refit, *types)
    fallback, bounds = residual_parameters(refit)
    target = refit.log1p_auction_volume.to_numpy() - log_baseline(refit, fallback)
    iterations = max(25, int(chosen["best_iteration"]))
    model = tuned_model(recipe, json.loads(chosen["config"]), iterations, recipe["seed"] + 300 + year)
    model.fit(x_refit, target)
    model.booster_.save_model(str(output / f"tuned_booster_{year}.txt"))
    matrix = apply_preprocessor(test, prep, *types)
    forecast = reconstruct(model.booster_.predict(matrix, num_threads=recipe["jobs"]), log_baseline(test, fallback), bounds)
    write_json(output / f"tuned_model_{year}.json",
               {"preprocessor": prep, "choice": chosen, "fallback": fallback, "clip_log": bounds.tolist(),
                "tune_years": [year - 6, year - 2], "validation_year": year - 1,
                "refit_years": [year - 5, year - 1], "retuned": run.retune, "iterations": iterations})
    return test[LABELS].assign(forecast=forecast)
