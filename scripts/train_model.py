"""Reproducible training, calibration and final test evaluation pipeline.

Run inside the isolated sandbox:
    python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/train_model.py

Design:
- Target: log1p(views at calendar delta 6 from first observation), an
  APPROXIMATE day-7 proxy (no upload timestamp exists in the dataset).
- Splits: chronological train / calibration / test with 6-day purge gaps so
  outcome windows do not overlap between periods.
- Model: LightGBM fitted only on train; 80% intervals calibrated only on
  calibration; test is used once for the final evaluation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

EXPECTED_MD5 = "c87a70e4ff0c437d58513f5e60830225"
TRAIN = (date(2024, 9, 30), date(2024, 11, 10))
CALIBRATION = (date(2024, 11, 17), date(2024, 11, 23))
TEST = (date(2024, 11, 30), date(2024, 12, 4))
AS_OF = "2024-12-10"
BUDGET_INR = 1_000_000.0
INTERVAL_LEVEL = 0.8


def md5sum(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def metrics(y_true, pred, lower, upper) -> dict:
    import numpy as np

    y_true = np.asarray(y_true, dtype=float)
    pred = np.asarray(pred, dtype=float)
    lower = np.asarray(lower, dtype=float)
    upper = np.asarray(upper, dtype=float)
    err = y_true - pred
    covered = (y_true >= lower) & (y_true <= upper)
    return {
        "n": int(len(y_true)),
        "mae_log1p": round(float(np.mean(np.abs(err))), 5),
        "rmse_log1p": round(float(np.sqrt(np.mean(err**2))), 5),
        "median_abs_error_log1p": round(float(np.median(np.abs(err))), 5),
        "interval_coverage_80": round(float(np.mean(covered)), 5),
        "mean_interval_width_log1p": round(float(np.mean(upper - lower)), 5),
        "mean_bias_log1p": round(float(np.mean(err)), 5),
    }


def split_rows(rows: list[dict], start: date, end: date) -> list[dict]:
    return [r for r in rows if start <= r["d0"] <= end]


def history_features(
    all_rows: list[dict], target_rows: list[dict]
) -> list[list[tuple[int, float]]]:
    by_channel: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for r in all_rows:
        by_channel[r["channel"]].append((r["d0n"], r["y"]))
    for values in by_channel.values():
        values.sort(key=lambda item: item[0])
    out = []
    for r in target_rows:
        eligible = [(d0n, y) for d0n, y in by_channel.get(r["channel"], []) if d0n + 6 < r["d0n"]]
        out.append(eligible)
    return out


def recent_creator_mean(histories: list[tuple[int, float]], n_recent: int = 5) -> float | None:
    if not histories:
        return None
    recent = histories[-n_recent:]
    return float(sum(y for _, y in recent) / len(recent))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-test", action="store_true")
    args = parser.parse_args()

    if os.environ.get("CP_SANDBOX") != "1":
        print(
            "Refusing to load pickle outside sandbox. Run via scripts/run_sandboxed.py.",
            file=sys.stderr,
        )
        return 1

    import joblib
    import lightgbm as lgb
    import numpy as np
    import pandas as pd

    repo = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo / "backend"))
    from app.core.config import MODEL_ARTIFACT_PATH, MODEL_METRICS_PATH
    from app.ml.features import FEATURE_NAMES, feature_matrix
    from app.services.optimizer import OptimizerCandidate, solve_campaign
    from app.services.pricing import simulated_price_inr

    pickle_path = repo / "backend/data/raw/candidate_b/videos.pkl"
    checksum = md5sum(pickle_path)
    if checksum != EXPECTED_MD5:
        raise RuntimeError("Pickle checksum mismatch")

    df = pd.read_pickle(pickle_path)
    subs = pd.to_numeric(df["subscribers"], errors="coerce")
    durations = pd.to_numeric(df["duration"], errors="coerce")

    rows: list[dict] = []
    for i in range(len(df)):
        ts = df["view_timeseries"].iloc[i]
        dates = [d.date() for _, d in ts]
        views = [int(v) for v, _ in ts]
        d0 = dates[0]
        delta_to_views = {(d - d0).days: v for d, v in zip(dates, views, strict=False)}
        target = delta_to_views.get(6)
        if target is None:
            continue
        if df["blacklisted"].iloc[i] is True:
            continue
        title = str(df["title"].iloc[i])
        duration_value = durations.iloc[i]
        duration_missing = 1.0 if pd.isna(duration_value) else 0.0
        duration_clean = 0.0 if pd.isna(duration_value) else max(float(duration_value), 0.0)
        subscriber_value = 0.0 if pd.isna(subs.iloc[i]) else max(float(subs.iloc[i]), 0.0)
        try:
            category_value = float(df["category"].iloc[i])
        except TypeError, ValueError:
            category_value = 0.0
        features = {
            "log_subscribers": math.log1p(subscriber_value),
            "log_duration": math.log1p(duration_clean),
            "duration_missing": duration_missing,
            "category_id": category_value,
            "title_chars": float(len(title)),
            "title_words": float(len(title.split())),
        }
        rows.append(
            {
                "channel": hashlib.sha256(str(df["channel_title"].iloc[i]).encode()).hexdigest(),
                "d0": d0,
                "d0n": d0.toordinal(),
                "y": math.log1p(target),
                "actual_views": float(target),
                "subscribers": subscriber_value,
                "features": features,
            }
        )

    train_rows = split_rows(rows, *TRAIN)
    cal_rows = split_rows(rows, *CALIBRATION)
    test_rows = split_rows(rows, *TEST)
    # Sanity: no target dates cross split boundaries; purge gaps are documented in
    # dataset_validation.json (train end + 6 = Nov 16 < Nov 17; cal end + 6 = Nov 29 < Nov 30).
    assert max(r["d0"] for r in train_rows) < min(r["d0"] for r in cal_rows)
    assert max(r["d0"] for r in cal_rows) < min(r["d0"] for r in test_rows)

    X_train = feature_matrix([r["features"] for r in train_rows])
    y_train = np.array([r["y"] for r in train_rows], dtype=float)
    X_cal = feature_matrix([r["features"] for r in cal_rows])
    y_cal = np.array([r["y"] for r in cal_rows], dtype=float)

    params = {
        "n_estimators": 300,
        "learning_rate": 0.05,
        "num_leaves": 31,
        "min_child_samples": 20,
        "subsample": 0.9,
        "colsample_bytree": 0.9,
        "random_state": 42,
        "n_jobs": 1,
        "verbose": -1,
    }
    model = lgb.LGBMRegressor(**params)
    model.fit(X_train, y_train)
    pred_cal = model.predict(X_cal)
    abs_residuals = np.abs(y_cal - pred_cal)
    n_cal = len(abs_residuals)
    quantile_level = min(1.0, math.ceil((n_cal + 1) * INTERVAL_LEVEL) / n_cal)
    conformal_q = float(np.quantile(abs_residuals, quantile_level, method="higher"))
    cal_metrics = metrics(y_cal, pred_cal, pred_cal - conformal_q, pred_cal + conformal_q)
    print(
        f"Calibration rows: {n_cal}, conformal q={conformal_q:.5f}, "
        f"calibration coverage={cal_metrics['interval_coverage_80']:.4f}, "
        f"MAE={cal_metrics['mae_log1p']:.4f}"
    )

    if args.skip_test:
        print("--skip-test set: test metrics and artifacts not written.")
        return 0

    X_test = feature_matrix([r["features"] for r in test_rows])
    y_test = np.array([r["y"] for r in test_rows], dtype=float)
    pred_test = model.predict(X_test)
    lower_test = pred_test - conformal_q
    upper_test = pred_test + conformal_q

    all_rows = train_rows + cal_rows + test_rows
    history_features(all_rows, train_rows)
    cal_histories = history_features(all_rows, cal_rows)
    test_histories = history_features(all_rows, test_rows)
    global_mean = float(np.mean(y_train))

    def group_metrics(
        split_rows_list: list[dict],
        histories: list[list[tuple[int, float]]],
        y_true: np.ndarray,
        pred: np.ndarray,
        lower: np.ndarray,
        upper: np.ndarray,
    ) -> dict:
        recent_preds = np.array(
            [recent_creator_mean(hist) if hist else global_mean for hist in histories],
            dtype=float,
        )
        global_preds = np.full_like(y_true, global_mean)
        hist_counts = np.array([len(hist) for hist in histories])
        groups = {
            "insufficient_history_0": hist_counts == 0,
            "limited_history_1_to_2": (hist_counts >= 1) & (hist_counts <= 2),
            "sufficient_history_3plus": hist_counts >= 3,
            "all_rows": np.ones(len(y_true), dtype=bool),
        }
        out = {}
        for name, mask in groups.items():
            if not np.any(mask):
                out[name] = {"n": 0}
                continue
            recent_group = recent_preds[mask]
            global_group = global_preds[mask]
            out[name] = {
                "n": int(mask.sum()),
                "model": metrics(y_true[mask], pred[mask], lower[mask], upper[mask]),
                "recent_creator_avg_baseline": metrics(
                    y_true[mask],
                    recent_group,
                    recent_group - conformal_q,
                    recent_group + conformal_q,
                ),
                "global_train_mean_baseline": metrics(
                    y_true[mask],
                    global_group,
                    global_group - conformal_q,
                    global_group + conformal_q,
                ),
            }
        out["usable_history_rows"] = int((hist_counts >= 1).sum())
        out["sufficient_history_rows"] = int((hist_counts >= 3).sum())
        out["max_usable_histories_per_row"] = int(hist_counts.max()) if len(hist_counts) else 0
        return out

    cal_eval = group_metrics(
        cal_rows,
        cal_histories,
        y_cal,
        pred_cal,
        pred_cal - conformal_q,
        pred_cal + conformal_q,
    )
    test_eval = group_metrics(test_rows, test_histories, y_test, pred_test, lower_test, upper_test)

    # Campaign-level baseline on test period: our picks vs most-followed creators,
    # same budget and same SIMULATED price formula.
    by_channel: dict[str, dict] = {}
    for r, p in zip(test_rows, pred_test, strict=True):
        cid = r["channel"]
        if cid not in by_channel or r["d0n"] < by_channel[cid]["row"]["d0n"]:
            by_channel[cid] = {
                "row": r,
                "pred_log": float(p),
                "pred_views": max(0.0, math.expm1(float(p))),
                "price": simulated_price_inr(r["subscribers"]),
            }
    campaign_candidates = list(by_channel.values())
    optim_candidates = [
        OptimizerCandidate(
            creator_id=f"cand_{i:04d}",
            price_inr=item["price"],
            predicted_views=item["pred_views"],
            priority_weight=1.0,
        )
        for i, item in enumerate(campaign_candidates)
    ]
    optim_result = solve_campaign(optim_candidates, BUDGET_INR)
    # Map selected candidate ids back to items robustly.
    selected_ids_set = set(optim_result.selected_ids)
    our_items = [
        campaign_candidates[i]
        for i, c in enumerate(optim_candidates)
        if c.creator_id in selected_ids_set
    ]
    # Most-followed baseline: greedy by subscribers under the same budget and prices.
    most_followed_sorted = sorted(
        campaign_candidates,
        key=lambda item: (-item["row"]["subscribers"], item["row"]["d0n"]),
    )
    remaining = BUDGET_INR
    most_followed_items = []
    for item in most_followed_sorted:
        if item["price"] <= remaining + 1e-9:
            most_followed_items.append(item)
            remaining -= item["price"]

    def campaign_summary(items: list[dict]) -> dict:
        realized = [item["row"]["actual_views"] for item in items]
        predicted = [item["pred_views"] for item in items]
        spent = sum(item["price"] for item in items)
        return {
            "creators_selected": len(items),
            "simulated_spend_inr": round(spent, 2),
            "remaining_budget_inr": round(BUDGET_INR - spent, 2),
            "realized_total_views_proxy": round(sum(realized), 1),
            "realized_mean_views_proxy": round(float(np.mean(realized)) if realized else 0.0, 1),
            "realized_median_views_proxy": round(
                float(np.median(realized)) if realized else 0.0, 1
            ),
            "predicted_total_views": round(sum(predicted), 1),
        }

    campaign_eval = {
        "budget_inr": BUDGET_INR,
        "pricing": (
            "SIMULATED: 12,000 + 0.04 * subscribers, capped at 175,000, rounded to nearest 1,000"
        ),
        "candidate_creators_with_test_target": len(campaign_candidates),
        "our_model_optimised_picks": campaign_summary(our_items),
        "most_followed_greedy_baseline": campaign_summary(most_followed_items),
        "realized_target_note": (
            "Realized views are approximate day-7 proxy values (calendar delta 6 from "
            "first reading) for the earliest test-period video per creator. "
            "Excludes blacklisted rows."
        ),
    }

    llm_baseline = {
        "status": "NOT RUN",
        "reason": (
            "No GEMINI_API_KEY is available inside the isolated training sandbox; "
            "LLM guessing baseline was not simulated."
        ),
    }

    global_importance = {
        name: float(value)
        for name, value in zip(FEATURE_NAMES, model.feature_importances_, strict=False)
    }
    eval_payload = {
        "as_of_date": AS_OF,
        "target": {
            "name": "log1p(views at calendar delta 6 from first reading)",
            "approximate_day7_proxy": True,
            "verified_day7_outcome": False,
            "note": (
                "No upload timestamp exists; delta-6 from first reading is an approximate proxy."
            ),
        },
        "checksum_md5": checksum,
        "split_definitions": {
            "train": {"start": str(TRAIN[0]), "end": str(TRAIN[1]), "rows": len(train_rows)},
            "calibration": {
                "start": str(CALIBRATION[0]),
                "end": str(CALIBRATION[1]),
                "rows": len(cal_rows),
            },
            "test": {"start": str(TEST[0]), "end": str(TEST[1]), "rows": len(test_rows)},
            "purge_gap_rule": (
                "next period starts after previous period's outcome window ends (delta-6 + strict)"
            ),
        },
        "model": {
            "type": "LightGBM regressor (sklearn API)",
            "params": params,
            "features": FEATURE_NAMES,
            "features_excluded": [
                "target or any target-video view-count readings",
                "title/name/identifier text (only title length and word count used)",
                "future outcomes or same-period sibling outcomes",
            ],
            "global_feature_importance": global_importance,
            "conformal_quantile_log1p": round(conformal_q, 6),
            "interval_level": INTERVAL_LEVEL,
            "calibration_finite_sample_quantile_level": round(quantile_level, 6),
        },
        "calibration_metrics": cal_metrics,
        "calibration_group_metrics": cal_eval,
        "test_metrics": test_eval["all_rows"]["model"],
        "test_group_metrics": test_eval,
        "test_all_metrics": test_eval["all_rows"],
        "test_sufficient_history_comparison": test_eval["sufficient_history_3plus"],
        "campaign_level_baseline": campaign_eval,
        "llm_guessing_baseline": llm_baseline,
        "history_definition": (
            "Earlier video by same pseudonymous channel with an exact delta-6 target "
            "whose observation window completed strictly before target first-reading date."
        ),
        "leakage_checks": {
            "temporal_split_assertions_passed": True,
            "features_exclude_target_views": True,
            "history_requires_outcome_window_completed_before_target": True,
            "blacklisted_excluded": True,
            "target_approximate_not_verified": True,
        },
    }

    metadata = {
        "target": eval_payload["target"],
        "as_of_date": AS_OF,
        "splits": eval_payload["split_definitions"],
        "n_train": len(train_rows),
        "n_calibration": len(cal_rows),
        "n_test": len(test_rows),
        "conformal_quantile": conformal_q,
        "interval_level": INTERVAL_LEVEL,
        "params": params,
        "test_mae_log1p": test_eval["all_rows"]["model"]["mae_log1p"],
        "test_rmse_log1p": test_eval["all_rows"]["model"]["rmse_log1p"],
        "test_interval_coverage_80": test_eval["all_rows"]["model"]["interval_coverage_80"],
    }
    artifact = {
        "model": model,
        "feature_names": FEATURE_NAMES,
        "conformal_quantile": conformal_q,
        "metadata": metadata,
        "global_importance": global_importance,
    }
    MODEL_ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, MODEL_ARTIFACT_PATH)
    MODEL_METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    MODEL_METRICS_PATH.write_text(json.dumps(eval_payload, indent=2))

    # Sanitized test subset for optional LLM baseline execution outside sandbox.
    subset_step = max(1, len(test_rows) // 120)
    llm_subset = []
    for idx in range(0, len(test_rows), subset_step)[:120]:
        r = test_rows[idx]
        hist = test_histories[idx]
        llm_subset.append(
            {
                "features": r["features"],
                "history_avg_log1p": recent_creator_mean(hist),
                "history_count": len(hist),
                "target_log1p": r["y"],
            }
        )
    (repo / "backend/data/processed/test_llm_subset.json").write_text(
        json.dumps(llm_subset, indent=2)
    )

    print("FINAL TEST METRICS")
    print(
        f"all rows n={test_eval['all_rows']['model']['n']} "
        f"MAE={test_eval['all_rows']['model']['mae_log1p']} "
        f"RMSE={test_eval['all_rows']['model']['rmse_log1p']} "
        f"coverage80={test_eval['all_rows']['model']['interval_coverage_80']} "
        f"width={test_eval['all_rows']['model']['mean_interval_width_log1p']}"
    )
    suff = test_eval["sufficient_history_3plus"]
    if suff.get("n", 0) > 0:
        print(
            f"suff-hist n={suff['n']} "
            f"model_MAE={suff['model']['mae_log1p']} "
            f"recent_avg_MAE={suff['recent_creator_avg_baseline']['mae_log1p']}"
        )
    else:
        print("suff-hist n=0")
    print(f"campaign our_picks={campaign_summary(our_items)}")
    print(f"campaign most_followed={campaign_summary(most_followed_items)}")
    print(
        f"Wrote {MODEL_ARTIFACT_PATH.relative_to(repo)} and {MODEL_METRICS_PATH.relative_to(repo)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
