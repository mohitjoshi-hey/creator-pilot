"""Reproducible history-aware evaluation pipeline for Candidate B.

Run inside the isolated sandbox:
    python3 scripts/run_sandboxed.py backend/.venv/bin/python scripts/train_model.py

Use --calibration-only to validate the calibration procedure without touching
the test split. The final evaluation is run once after the method is fixed.

Design:
- Target: log1p(views at calendar delta 6 from first observation), an
  APPROXIMATE day-7 proxy (no upload timestamp exists in the dataset).
- Splits: chronological train / calibration / test with 6-day purge gaps so
  outcome windows do not overlap between periods.
- Model: LightGBM fitted only on train, using metadata features only.
- History-aware blend: w(n) * recent creator average + (1 - w(n)) * model in
  log1p space; w(n)=0 for n=0 and w* chosen on calibration creator group A.
- Intervals: 80% split-conformal quantile fitted on disjoint calibration
  creator group B, using the fixed blend.
- Test is used once for the final evaluation after the method is documented.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

EXPECTED_MD5 = "c87a70e4ff0c437d58513f5e60830225"
TRAIN = (date(2024, 9, 30), date(2024, 11, 10))
CALIBRATION = (date(2024, 11, 17), date(2024, 11, 23))
TEST = (date(2024, 11, 30), date(2024, 12, 4))
AS_OF = "2024-12-10"
BUDGET_INR = 1_000_000.0
INTERVAL_LEVEL = 0.8
LLM_SAMPLE_SIZE = 60
LLM_SAMPLE_SEED = 20261231
ROBUSTNESS_POOLS = 500
ROBUSTNESS_POOL_SIZE = 200
ROBUSTNESS_SEED = 20261231
SIZE_BINS = (
    ("under_100k", 0.0, 100_000.0),
    ("100k_to_500k", 100_000.0, 500_000.0),
    ("500k_to_2m", 500_000.0, 2_000_000.0),
    ("2m_and_above", 2_000_000.0, float("inf")),
)
CATEGORY_NAMES = {
    1: "Film & Animation",
    2: "Autos & Vehicles",
    10: "Music",
    15: "Pets & Animals",
    17: "Sports",
    19: "Travel & Events",
    20: "Gaming",
    22: "People & Blogs",
    23: "Comedy",
    24: "Entertainment",
    25: "News & Politics",
    26: "Howto & Style",
    27: "Education",
    28: "Science & Technology",
    29: "Nonprofits & Activism",
}


def md5sum(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def point_metrics(y_true, pred) -> dict:
    import numpy as np

    y_true = np.asarray(y_true, dtype=float)
    pred = np.asarray(pred, dtype=float)
    err = y_true - pred
    return {
        "n": len(y_true),
        "mae_log1p": round(float(np.mean(np.abs(err))), 5),
        "rmse_log1p": round(float(np.sqrt(np.mean(err**2))), 5),
        "median_abs_error_log1p": round(float(np.median(np.abs(err))), 5),
        "mean_bias_log1p": round(float(np.mean(err)), 5),
    }


def metrics(y_true, pred, lower, upper) -> dict:
    import numpy as np

    y_true = np.asarray(y_true, dtype=float)
    pred = np.asarray(pred, dtype=float)
    lower = np.asarray(lower, dtype=float)
    upper = np.asarray(upper, dtype=float)
    err = y_true - pred
    covered = (y_true >= lower) & (y_true <= upper)
    return {
        "n": len(y_true),
        "mae_log1p": round(float(np.mean(np.abs(err))), 5),
        "rmse_log1p": round(float(np.sqrt(np.mean(err**2))), 5),
        "median_abs_error_log1p": round(float(np.median(np.abs(err))), 5),
        "interval_coverage_80": round(float(np.mean(covered)), 5),
        "mean_interval_width_log1p": round(float(np.mean(upper - lower)), 5),
        "mean_bias_log1p": round(float(np.mean(err)), 5),
    }


def split_rows(rows: list[dict], start: date, end: date) -> list[dict]:
    return [r for r in rows if start <= r["d0"] <= end]


def history_features(all_rows: list[dict], target_rows: list[dict]) -> list[list[float]]:
    by_channel: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for r in all_rows:
        by_channel[r["channel"]].append((r["d0n"], r["y"]))
    for values in by_channel.values():
        values.sort(key=lambda item: item[0])
    out: list[list[float]] = []
    for r in target_rows:
        eligible = [y for d0n, y in by_channel.get(r["channel"], []) if d0n + 6 < r["d0n"]]
        out.append(eligible)
    return out


def calibration_group(channel_hash: str) -> int:
    """Deterministic creator split: parity of the hash of the channel hash.

    ``channel_hash`` is ``sha256(channel_title)`` (already pseudonymous).
    Hashing it again for the split avoids correlating with catalog ID ordering.
    0 = group A (weight selection), 1 = group B (conformal calibration).
    """
    split_hash = hashlib.sha256(channel_hash.encode()).hexdigest()
    return int(split_hash[:2], 16) % 2


def recent_average_for(histories: list[float]) -> list[float | None]:
    from app.ml.blend import recent_creator_average_log1p

    return [recent_creator_average_log1p(history) for history in histories]


def describe_distribution(values: list[float]) -> dict:
    import numpy as np

    array = np.asarray(values, dtype=float)
    return {
        "n_pools": len(array),
        "median": round(float(np.median(array)), 1),
        "mean": round(float(np.mean(array)), 1),
        "p25": round(float(np.quantile(array, 0.25)), 1),
        "p75": round(float(np.quantile(array, 0.75)), 1),
        "min": round(float(np.min(array)), 1),
        "max": round(float(np.max(array)), 1),
    }


def size_band(subscribers: float) -> str:
    for name, lower, upper in SIZE_BINS:
        if lower <= subscribers < upper:
            return name
    return SIZE_BINS[-1][0]


def history_band(count: int) -> str:
    if count <= 2:
        return str(count)
    if count <= 5:
        return "3_to_5"
    return "6_plus"


def grouped_metrics(
    y_true,
    pred,
    lower,
    upper,
    keys: list[str],
) -> dict[str, dict]:
    import numpy as np

    y_true = np.asarray(y_true, dtype=float)
    pred = np.asarray(pred, dtype=float)
    lower = np.asarray(lower, dtype=float)
    upper = np.asarray(upper, dtype=float)
    keys_array = np.asarray(keys, dtype=object)
    out: dict[str, dict] = {}
    for key in sorted(set(keys)):
        mask = keys_array == key
        out[str(key)] = metrics(y_true[mask], pred[mask], lower[mask], upper[mask])
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--calibration-only",
        action="store_true",
        help="Run train/calibration selection and conformal fit without touching test.",
    )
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
    from app.ml.blend import (
        BLEND_WEIGHT_GRID,
        RECENT_HISTORY_WINDOW,
        apply_blend,
        select_blend_weight,
        split_conformal_quantile,
    )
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
                "category_id": int(category_value) if category_value else 0,
                "category_name": CATEGORY_NAMES.get(int(category_value), "Unknown"),
                "features": features,
            }
        )

    train_rows = split_rows(rows, *TRAIN)
    cal_rows = split_rows(rows, *CALIBRATION)
    test_rows = split_rows(rows, *TEST)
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
    pred_cal_model = model.predict(X_cal)
    global_mean = float(np.mean(y_train))

    all_rows = train_rows + cal_rows + test_rows
    train_histories = history_features(all_rows, train_rows)
    cal_histories = history_features(all_rows, cal_rows)
    cal_counts = np.array([len(history) for history in cal_histories], dtype=int)
    cal_recent = recent_average_for(cal_histories)
    cal_groups = np.array([calibration_group(r["channel"]) for r in cal_rows], dtype=int)

    group_a_mask = cal_groups == 0
    group_b_mask = cal_groups == 1
    group_a_indices = [idx for idx, flag in enumerate(group_a_mask) if flag]
    group_b_indices = [idx for idx, flag in enumerate(group_b_mask) if flag]
    selected_a_indices = [idx for idx in group_a_indices if int(cal_counts[idx]) > 0]
    selected_b_indices = [idx for idx in group_b_indices if int(cal_counts[idx]) > 0]

    selection = select_blend_weight(
        pred_cal_model[group_a_mask],
        [cal_recent[idx] for idx in group_a_indices],
        cal_counts[group_a_mask],
        y_cal[group_a_mask],
        weight_grid=BLEND_WEIGHT_GRID,
    )
    weight = float(selection["weight"])
    selection["selection_creators"] = len({cal_rows[idx]["channel"] for idx in selected_a_indices})

    blend_cal = np.array(
        [
            apply_blend(
                float(pred_cal_model[idx]),
                cal_recent[idx],
                int(cal_counts[idx]),
                weight_for_history=weight,
            )
            for idx in range(len(cal_rows))
        ],
        dtype=float,
    )
    group_b_pred = blend_cal[group_b_mask]
    group_b_true = y_cal[group_b_mask]
    residuals_b = group_b_true - group_b_pred
    conformal_q, quantile_level = split_conformal_quantile(residuals_b, level=INTERVAL_LEVEL)
    cal_b_metrics = metrics(
        group_b_true,
        group_b_pred,
        group_b_pred - conformal_q,
        group_b_pred + conformal_q,
    )
    group_a_hist_mask = group_a_mask & (cal_counts > 0)
    group_a_metrics = point_metrics(y_cal[group_a_hist_mask], blend_cal[group_a_hist_mask])
    group_a_creators = len({r["channel"] for r in cal_rows if calibration_group(r["channel"]) == 0})
    group_b_creators = len({r["channel"] for r in cal_rows if calibration_group(r["channel"]) == 1})
    group_b_history_creators = len({cal_rows[idx]["channel"] for idx in selected_b_indices})

    print(
        f"Calibration split creators: A={group_a_creators}, B={group_b_creators}; "
        f"history creators A={selection['selection_creators']}, "
        f"B={group_b_history_creators}"
    )
    print(
        f"Selected w={weight:.2f} on A history rows n={selection['selection_rows']} "
        f"MAE={selection['mae_log1p']}; conformal group B rows={len(group_b_true)} "
        f"q={conformal_q:.5f} coverage={cal_b_metrics['interval_coverage_80']:.4f}"
    )
    print(f"Train usable-history rows: {sum(1 for history in train_histories if history)}")

    blend_metadata = {
        "formula": "blend = w(n) * recent_creator_average + (1 - w(n)) * model in log1p space",
        "n_definition": (
            "Number of earlier videos by the same pseudonymous channel whose approximate "
            "day-7 outcome window completed strictly before the target first-reading date."
        ),
        "recent_average_window": RECENT_HISTORY_WINDOW,
        "weight_for_n0": 0.0,
        "weight_for_history": weight,
        "weight_grid": list(BLEND_WEIGHT_GRID),
        "selection_split": {
            "rule": (
                "channel_hash = sha256(channel_title); "
                "int(sha256(channel_hash)[:2], 16) % 2 == 0 (group A)"
            ),
            "group_a_rows": int(group_a_mask.sum()),
            "group_a_creators": group_a_creators,
            "group_a_history_rows": int(selection["selection_rows"]),
            "group_a_history_creators": selection["selection_creators"],
            "group_a_history_n_distribution": {
                str(key): int(value)
                for key, value in sorted(Counter(cal_counts[group_a_hist_mask]).items())
            },
            "group_a_selected_weight_mae_log1p": selection["mae_log1p"],
        },
        "conformal_split": {
            "rule": (
                "channel_hash = sha256(channel_title); "
                "int(sha256(channel_hash)[:2], 16) % 2 == 1 (group B)"
            ),
            "group_b_rows": int(group_b_mask.sum()),
            "group_b_creators": group_b_creators,
            "group_b_history_rows": len(selected_b_indices),
            "group_b_history_creators": group_b_history_creators,
            "group_b_history_n_distribution": {
                str(key): int(value)
                for key, value in sorted(
                    Counter(cal_counts[group_b_mask & (cal_counts > 0)]).items()
                )
            },
            "conformal_quantile_log1p": round(conformal_q, 6),
            "finite_sample_quantile_level": round(quantile_level, 6),
            "interval_level": INTERVAL_LEVEL,
            "group_b_calibration_metrics": cal_b_metrics,
        },
        "caveats": [
            "Train has no usable-history rows; w was chosen using very few calibration creators.",
            "Group A and group B are disjoint creators, but history rows are dominated by "
            "a few creators.",
            "Earlier metadata-only test results had already been seen before this blend "
            "evaluation.",
            "Subscriber counts were captured after upload, not at historical as-of-upload time.",
        ],
    }

    if args.calibration_only:
        print("--calibration-only: test split was not evaluated and no artifacts written.")
        return 0

    X_test = feature_matrix([r["features"] for r in test_rows])
    y_test = np.array([r["y"] for r in test_rows], dtype=float)
    pred_test_model = model.predict(X_test)
    test_histories = history_features(all_rows, test_rows)
    test_counts = np.array([len(history) for history in test_histories], dtype=int)
    test_recent = recent_average_for(test_histories)
    pred_test_blend = np.array(
        [
            apply_blend(
                float(pred_test_model[idx]),
                test_recent[idx],
                int(test_counts[idx]),
                weight_for_history=weight,
            )
            for idx in range(len(test_rows))
        ],
        dtype=float,
    )
    lower_test = pred_test_blend - conformal_q
    upper_test = pred_test_blend + conformal_q

    def group_metrics(
        histories: list[list[float]],
        recent_values: list[float | None],
        counts: np.ndarray,
        y_true: np.ndarray,
        pred_blend: np.ndarray,
        pred_model: np.ndarray,
        lower: np.ndarray,
        upper: np.ndarray,
    ) -> dict:
        recent_preds = np.array(
            [value if value is not None else global_mean for value in recent_values],
            dtype=float,
        )
        global_preds = np.full_like(y_true, global_mean)
        groups = {
            "insufficient_history_0": counts == 0,
            "limited_history_1_to_2": (counts >= 1) & (counts <= 2),
            "sufficient_history_3plus": counts >= 3,
            "all_rows": np.ones(len(y_true), dtype=bool),
        }
        out: dict = {}
        for name, mask in groups.items():
            if not np.any(mask):
                out[name] = {"n": 0}
                continue
            out[name] = {
                "n": int(mask.sum()),
                "blended_model": metrics(y_true[mask], pred_blend[mask], lower[mask], upper[mask]),
                "model_only_point": point_metrics(y_true[mask], pred_model[mask]),
                "recent_creator_avg_baseline": point_metrics(y_true[mask], recent_preds[mask]),
                "global_train_mean_baseline": point_metrics(y_true[mask], global_preds[mask]),
            }
        out["usable_history_rows"] = int((counts >= 1).sum())
        out["sufficient_history_rows"] = int((counts >= 3).sum())
        out["max_usable_histories_per_row"] = int(counts.max()) if len(counts) else 0
        return out

    test_histories_by_group = test_histories
    test_eval = group_metrics(
        test_histories_by_group,
        test_recent,
        test_counts,
        y_test,
        pred_test_blend,
        pred_test_model,
        lower_test,
        upper_test,
    )

    category_names = [r["category_name"] for r in test_rows]
    size_bands = [size_band(r["subscribers"]) for r in test_rows]
    history_bands = [history_band(int(count)) for count in test_counts]
    failure_analysis = {
        "by_category": grouped_metrics(
            y_test, pred_test_blend, lower_test, upper_test, category_names
        ),
        "by_size_band": grouped_metrics(
            y_test, pred_test_blend, lower_test, upper_test, size_bands
        ),
        "by_history_count": grouped_metrics(
            y_test, pred_test_blend, lower_test, upper_test, history_bands
        ),
        "size_band_edges_inr_subscribers": [
            {"name": name, "lower": lower, "upper": None if math.isinf(upper) else upper}
            for name, lower, upper in SIZE_BINS
        ],
        "history_band_definition": "0, 1, 2, 3_to_5, 6_plus",
    }

    # Fixed random sample for the optional LLM baseline, selected before any test result is used.
    rng_sample = random.Random(LLM_SAMPLE_SEED)
    sample_size = min(LLM_SAMPLE_SIZE, len(test_rows))
    sample_indices = sorted(rng_sample.sample(range(len(test_rows)), sample_size))
    sample_recent = [test_recent[idx] for idx in sample_indices]
    sample_counts = test_counts[sample_indices]
    sample_y = y_test[sample_indices]
    sample_blend = pred_test_blend[sample_indices]
    sample_model = pred_test_model[sample_indices]
    sample_recent_preds = np.array(
        [value if value is not None else global_mean for value in sample_recent],
        dtype=float,
    )
    llm_subset = []
    for idx in sample_indices:
        r = test_rows[idx]
        llm_subset.append(
            {
                "features": r["features"],
                "history_count": int(test_counts[idx]),
                "history_recent_avg_log1p": test_recent[idx],
                "target_log1p": r["y"],
            }
        )
    (repo / "backend/data/processed/test_llm_subset.json").write_text(
        json.dumps(llm_subset, indent=2)
    )
    llm_fixed_sample = {
        "n": int(sample_size),
        "seed": LLM_SAMPLE_SEED,
        "unique_creators": len({test_rows[idx]["channel"] for idx in sample_indices}),
        "selection": (
            "random.Random(seed).sample(range(len(test_rows)), 60), sorted by row index; "
            "fixed before test outcomes were inspected."
        ),
        "history_rows": int((sample_counts > 0).sum()),
        "blended_model_metrics": metrics(
            sample_y, sample_blend, sample_blend - conformal_q, sample_blend + conformal_q
        ),
        "model_only_point": point_metrics(sample_y, sample_model),
        "recent_creator_avg_baseline": point_metrics(sample_y, sample_recent_preds),
    }

    # Campaign-level baseline on the current 2,622-creator pool.
    by_channel: dict[str, dict] = {}
    for idx, r in enumerate(test_rows):
        cid = r["channel"]
        if cid not in by_channel or r["d0n"] < by_channel[cid]["row"]["d0n"]:
            by_channel[cid] = {
                "row": r,
                "blend_log": float(pred_test_blend[idx]),
                "model_log": float(pred_test_model[idx]),
                "recent_log": test_recent[idx],
                "pred_views": max(0.0, math.expm1(float(pred_test_blend[idx]))),
                "recent_views": max(
                    0.0,
                    math.expm1(
                        float(test_recent[idx]) if test_recent[idx] is not None else global_mean
                    ),
                ),
                "price": simulated_price_inr(r["subscribers"]),
            }
    campaign_candidates = [by_channel[cid] for cid in sorted(by_channel)]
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
    selected_ids_set = set(optim_result.selected_ids)
    our_items = [
        campaign_candidates[i]
        for i, c in enumerate(optim_candidates)
        if c.creator_id in selected_ids_set
    ]

    recent_optim_candidates = [
        OptimizerCandidate(
            creator_id=f"cand_{i:04d}",
            price_inr=item["price"],
            predicted_views=item["recent_views"],
            priority_weight=1.0,
        )
        for i, item in enumerate(campaign_candidates)
    ]
    recent_optim_result = solve_campaign(recent_optim_candidates, BUDGET_INR)
    recent_selected_ids = set(recent_optim_result.selected_ids)
    recent_items = [
        campaign_candidates[i]
        for i, c in enumerate(recent_optim_candidates)
        if c.creator_id in recent_selected_ids
    ]

    most_followed_sorted = sorted(
        enumerate(campaign_candidates),
        key=lambda pair: (-pair[1]["row"]["subscribers"], pair[0]),
    )
    remaining = BUDGET_INR
    most_followed_items = []
    for _, item in most_followed_sorted:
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
        "recent_average_optimised_picks": campaign_summary(recent_items),
        "realized_target_note": (
            "Realized views are approximate day-7 proxy values (calendar delta 6 from "
            "first reading) for the earliest test-period video per creator. "
            "Excludes blacklisted rows."
        ),
    }

    # Robustness: 500 random candidate pools of 200 creators, fixed seed.
    robustness_rng = random.Random(ROBUSTNESS_SEED)
    pool_results = {"model": [], "most_followed": [], "recent_average": []}
    pool_winners = Counter()
    pool_strict_wins = Counter()
    pairwise_model_mf = Counter()
    pool_size = min(ROBUSTNESS_POOL_SIZE, len(campaign_candidates))
    for pool_index in range(ROBUSTNESS_POOLS):
        selected_indices = sorted(robustness_rng.sample(range(len(campaign_candidates)), pool_size))
        pool = [campaign_candidates[idx] for idx in selected_indices]
        model_candidates = [
            OptimizerCandidate(
                creator_id=f"p{pool_index}_{i:03d}",
                price_inr=item["price"],
                predicted_views=item["pred_views"],
                priority_weight=1.0,
            )
            for i, item in enumerate(pool)
        ]
        recent_candidates = [
            OptimizerCandidate(
                creator_id=f"p{pool_index}_{i:03d}",
                price_inr=item["price"],
                predicted_views=item["recent_views"],
                priority_weight=1.0,
            )
            for i, item in enumerate(pool)
        ]
        model_result = solve_campaign(model_candidates, BUDGET_INR)
        recent_result = solve_campaign(recent_candidates, BUDGET_INR)
        model_ids = set(model_result.selected_ids)
        recent_ids = set(recent_result.selected_ids)
        pool_most_followed = []
        remaining_pool = BUDGET_INR
        for _, item in sorted(
            enumerate(pool), key=lambda pair: (-pair[1]["row"]["subscribers"], pair[0])
        ):
            if item["price"] <= remaining_pool + 1e-9:
                pool_most_followed.append(item)
                remaining_pool -= item["price"]
        totals = {
            "model": sum(
                item["row"]["actual_views"]
                for i, item in enumerate(pool)
                if model_candidates[i].creator_id in model_ids
            ),
            "most_followed": sum(item["row"]["actual_views"] for item in pool_most_followed),
            "recent_average": sum(
                item["row"]["actual_views"]
                for i, item in enumerate(pool)
                if recent_candidates[i].creator_id in recent_ids
            ),
        }
        for strategy, total in totals.items():
            pool_results[strategy].append(float(total))
        highest = max(totals.values())
        winners = [name for name, total in totals.items() if abs(total - highest) <= 1e-9]
        for name in winners:
            pool_winners[name] += 1.0 / len(winners)
        if len(winners) == 1:
            pool_strict_wins[winners[0]] += 1
        if totals["model"] > totals["most_followed"] + 1e-9:
            pairwise_model_mf["wins"] += 1
        elif totals["model"] < totals["most_followed"] - 1e-9:
            pairwise_model_mf["losses"] += 1
        else:
            pairwise_model_mf["ties"] += 1

    robustness_eval = {
        "n_pools": ROBUSTNESS_POOLS,
        "pool_size": pool_size,
        "seed": ROBUSTNESS_SEED,
        "pricing": campaign_eval["pricing"],
        "budget_inr": BUDGET_INR,
        "strategy_definition": (
            "model and recent_average use PuLP under the same budget and simulated prices; "
            "most_followed is greedy by subscribers under the same budget and prices."
        ),
        "win_rate_definition": (
            "Share of 500 pools where the strategy has the highest realised total views proxy; "
            "ties are split equally among tied strategies. strict_win_rate counts unique wins."
        ),
        "strategies": {
            name: {
                "realised_total_views_proxy": describe_distribution(values),
                "win_rate": round(pool_winners[name] / ROBUSTNESS_POOLS, 5),
                "strict_win_rate": round(pool_strict_wins[name] / ROBUSTNESS_POOLS, 5),
            }
            for name, values in pool_results.items()
        },
        "model_vs_most_followed": {
            "wins": int(pairwise_model_mf["wins"]),
            "losses": int(pairwise_model_mf["losses"]),
            "ties": int(pairwise_model_mf["ties"]),
            "win_rate": round(pairwise_model_mf["wins"] / ROBUSTNESS_POOLS, 5),
        },
        "original_single_result_kept": True,
    }

    llm_placeholder = {
        "status": "NOT RUN",
        "reason": (
            "LLM baseline is executed outside the sandbox by scripts/llm_baseline.py; "
            "see docs/research/llm_baseline.json and scripts/run_evaluation.py."
        ),
        "sample_n": int(sample_size),
    }

    global_importance = {
        name: float(value)
        for name, value in zip(FEATURE_NAMES, model.feature_importances_, strict=False)
    }
    test_all = test_eval["all_rows"]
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
            "train": {
                "start": str(TRAIN[0]),
                "end": str(TRAIN[1]),
                "rows": len(train_rows),
                "creators": len({r["channel"] for r in train_rows}),
                "usable_history_rows": sum(1 for history in train_histories if history),
            },
            "calibration": {
                "start": str(CALIBRATION[0]),
                "end": str(CALIBRATION[1]),
                "rows": len(cal_rows),
                "creators": len({r["channel"] for r in cal_rows}),
                "usable_history_rows": int((cal_counts > 0).sum()),
            },
            "test": {
                "start": str(TEST[0]),
                "end": str(TEST[1]),
                "rows": len(test_rows),
                "creators": len({r["channel"] for r in test_rows}),
                "usable_history_rows": int((test_counts > 0).sum()),
            },
            "purge_gap_rule": (
                "next period starts after previous period's outcome window ends (delta-6 + strict)"
            ),
        },
        "temporal_timing_disclosure": (
            "Features use only pre-target information; history requires earlier outcome windows "
            "to finish strictly before target first-reading. Subscriber counts were recorded in "
            "the same crawl as the first view reading, after upload, not at historical "
            "as-of-upload time."
        ),
        "history_definition": (
            "Earlier video by same pseudonymous channel with an exact delta-6 target "
            "whose observation window completed strictly before target first-reading date."
        ),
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
            "interval_level": INTERVAL_LEVEL,
        },
        "blend_method": blend_metadata,
        "calibration_metrics": cal_b_metrics,
        "calibration_group_a_selection_metrics": group_a_metrics,
        "test_metrics": test_all["blended_model"],
        "test_model_only_point_metrics": test_all["model_only_point"],
        "test_group_metrics": test_eval,
        "test_all_metrics": test_all,
        "test_sufficient_history_comparison": test_eval.get("sufficient_history_3plus", {"n": 0}),
        "failure_analysis": failure_analysis,
        "campaign_level_baseline": campaign_eval,
        "robustness_random_pools": robustness_eval,
        "llm_fixed_sample": llm_fixed_sample,
        "llm_guessing_baseline": llm_placeholder,
        "leakage_checks": {
            "temporal_split_assertions_passed": True,
            "features_exclude_target_views": True,
            "history_requires_outcome_window_completed_before_target": True,
            "blacklisted_excluded": True,
            "target_approximate_not_verified": True,
            "weight_and_conformal_calibration_creator_groups_disjoint": True,
            "subscriber_recorded_after_upload_disclosed": True,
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
        "blend_weight": weight,
        "blend_method": blend_metadata,
        "params": params,
        "test_mae_log1p": test_all["blended_model"]["mae_log1p"],
        "test_rmse_log1p": test_all["blended_model"]["rmse_log1p"],
        "test_interval_coverage_80": test_all["blended_model"]["interval_coverage_80"],
    }
    artifact = {
        "model": model,
        "feature_names": FEATURE_NAMES,
        "conformal_quantile": conformal_q,
        "blend": {
            "weight": weight,
            "recent_history_window": RECENT_HISTORY_WINDOW,
            "weight_for_n0": 0.0,
            "history_feature": "history_recent_avg_views_proxy",
            "method": blend_metadata["formula"],
        },
        "metadata": metadata,
        "global_importance": global_importance,
    }
    MODEL_ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, MODEL_ARTIFACT_PATH)
    MODEL_METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    MODEL_METRICS_PATH.write_text(json.dumps(eval_payload, indent=2))

    print("FINAL TEST METRICS (blended)")
    print(
        f"all rows n={test_all['blended_model']['n']} "
        f"MAE={test_all['blended_model']['mae_log1p']} "
        f"RMSE={test_all['blended_model']['rmse_log1p']} "
        f"coverage80={test_all['blended_model']['interval_coverage_80']} "
        f"width={test_all['blended_model']['mean_interval_width_log1p']}"
    )
    suff = test_eval.get("sufficient_history_3plus", {"n": 0})
    if suff.get("n", 0) > 0:
        print(
            f"suff-hist n={suff['n']} "
            f"blend_MAE={suff['blended_model']['mae_log1p']} "
            f"recent_avg_MAE={suff['recent_creator_avg_baseline']['mae_log1p']}"
        )
    else:
        print("suff-hist n=0")
    print(f"campaign our_picks={campaign_summary(our_items)}")
    print(f"campaign most_followed={campaign_summary(most_followed_items)}")
    print(
        "robustness median views: "
        + ", ".join(
            f"{name}={robustness_eval['strategies'][name]['realised_total_views_proxy']['median']}"
            for name in ("model", "most_followed", "recent_average")
        )
    )
    print(
        f"Wrote {MODEL_ARTIFACT_PATH.relative_to(repo)} and {MODEL_METRICS_PATH.relative_to(repo)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
