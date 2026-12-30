"""History-aware log-space blend shared by evaluation and inference."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

RECENT_HISTORY_WINDOW = 5
BLEND_WEIGHT_GRID = tuple(round(index * 0.05, 2) for index in range(21))
DEFAULT_BLEND_WEIGHT = 0.0


def recent_creator_average_log1p(histories: list[float]) -> float | None:
    """Return the mean log1p outcome of up to the 5 most recent eligible posts."""
    if not histories:
        return None
    recent = histories[-RECENT_HISTORY_WINDOW:]
    return float(sum(recent) / len(recent))


def blend_weight_for_history_count(n: int, *, weight_for_history: float) -> float:
    """n=0 is model only; any completed history uses the calibrated weight."""
    if int(n) <= 0:
        return 0.0
    return float(weight_for_history)


def apply_blend(
    model_log_prediction: float,
    recent_average_log1p: float | None,
    history_count: int,
    *,
    weight_for_history: float,
) -> float:
    """Blend model and recent creator average in log1p space."""
    weight = blend_weight_for_history_count(history_count, weight_for_history=weight_for_history)
    if weight == 0.0 or recent_average_log1p is None:
        return float(model_log_prediction)
    return float(
        (1.0 - weight) * float(model_log_prediction) + weight * float(recent_average_log1p)
    )


def recent_average_log1p_from_creator(creator: dict[str, Any]) -> float | None:
    """Read the recent log-space history average stored on a catalog creator profile."""
    history_count = int(creator.get("history_count", 0) or 0)
    if history_count <= 0:
        return None
    recent_views = creator.get("history_recent_avg_views_proxy")
    if recent_views is None:
        recent_views = creator.get("history_avg_views_proxy")
    if recent_views is None:
        return None
    try:
        value = float(recent_views)
    except TypeError, ValueError:
        return None
    if math.isnan(value) or math.isinf(value):
        return None
    return math.log1p(max(0.0, value))


def select_blend_weight(
    model_log_predictions: np.ndarray,
    recent_average_log1p_values: list[float | None],
    history_counts: np.ndarray,
    y_true: np.ndarray,
    *,
    weight_grid: tuple[float, ...] = BLEND_WEIGHT_GRID,
) -> dict[str, Any]:
    """Choose w for n>=1 by minimum MAE on the weight-selection history rows."""
    model_predictions = np.asarray(model_log_predictions, dtype=float)
    counts = np.asarray(history_counts, dtype=int)
    targets = np.asarray(y_true, dtype=float)
    mask = np.array(
        [
            int(count) > 0 and recent is not None
            for count, recent in zip(counts, recent_average_log1p_values, strict=True)
        ],
        dtype=bool,
    )
    if not np.any(mask):
        return {
            "weight": DEFAULT_BLEND_WEIGHT,
            "grid": list(weight_grid),
            "selection_rows": 0,
            "selection_creators": 0,
            "mae_log1p": None,
        }
    targets_selected = targets[mask]
    model_selected = model_predictions[mask]
    recent_selected = np.array(
        [float(value) for value in np.asarray(recent_average_log1p_values, dtype=object)[mask]],
        dtype=float,
    )
    best_weight = float(weight_grid[0])
    best_mae = float("inf")
    for weight in weight_grid:
        blended = (1.0 - weight) * model_selected + weight * recent_selected
        mae = float(np.mean(np.abs(targets_selected - blended)))
        if mae < best_mae - 1e-12:
            best_mae = mae
            best_weight = float(weight)
    return {
        "weight": round(best_weight, 4),
        "grid": list(weight_grid),
        "selection_rows": int(mask.sum()),
        "mae_log1p": round(best_mae, 6),
    }


def split_conformal_quantile(
    absolute_residuals: np.ndarray,
    *,
    level: float,
) -> tuple[float, float]:
    """Return score quantile and finite-sample quantile level."""
    residuals = np.abs(np.asarray(absolute_residuals, dtype=float))
    n = len(residuals)
    if n == 0:
        raise ValueError("Conformal calibration requires at least one residual.")
    quantile_level = min(1.0, math.ceil((n + 1) * level) / n)
    quantile = float(np.quantile(residuals, quantile_level, method="higher"))
    return quantile, quantile_level
