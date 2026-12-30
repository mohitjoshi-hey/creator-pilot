"""Pure 14-day Wikipedia pageview forecasting and rolling-origin backtest helpers."""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np
from statsmodels.tsa.holtwinters import ExponentialSmoothing

HORIZON_DAYS = 14
MIN_TRAIN_DAYS = 56
BACKTEST_STEP_DAYS = 28
MIN_RECENT_DAYS = 14

# One Wikimedia page per fixed creator topic. The catch-all "other" bucket uses
# broad entertainment attention as a weak general-interest proxy.
TREND_TOPICS: tuple[dict[str, Any], ...] = (
    {
        "key": "skincare",
        "label": "Skincare",
        "article": "Skin_care",
        "categories": ["Howto & Style"],
        "tags": ["skincare", "beauty", "lifestyle"],
    },
    {
        "key": "beauty",
        "label": "Beauty",
        "article": "Cosmetics",
        "categories": ["Howto & Style"],
        "tags": ["beauty", "style", "lifestyle"],
    },
    {
        "key": "student life",
        "label": "Student life",
        "article": "Student_life",
        "categories": ["Education", "People & Blogs"],
        "tags": ["student life", "college", "students"],
    },
    {
        "key": "study",
        "label": "Study",
        "article": "Education",
        "categories": ["Education", "Howto & Style"],
        "tags": ["study", "education", "learning"],
    },
    {
        "key": "tech",
        "label": "Technology & AI",
        "article": "Artificial_intelligence",
        "categories": ["Science & Technology", "Education"],
        "tags": ["tech", "ai", "technology", "software"],
    },
    {
        "key": "fitness",
        "label": "Fitness",
        "article": "Physical_fitness",
        "categories": ["Sports", "Howto & Style"],
        "tags": ["fitness", "health", "wellness"],
    },
    {
        "key": "gaming",
        "label": "Gaming",
        "article": "Video_game",
        "categories": ["Gaming"],
        "tags": ["gaming", "games", "entertainment"],
    },
    {
        "key": "finance",
        "label": "Finance",
        "article": "Personal_finance",
        "categories": ["Education", "Howto & Style"],
        "tags": ["finance", "money", "investing"],
    },
    {
        "key": "food",
        "label": "Food",
        "article": "Food",
        "categories": ["Howto & Style"],
        "tags": ["food", "cooking", "recipe"],
    },
    {
        "key": "travel",
        "label": "Travel",
        "article": "Travel",
        "categories": ["Travel & Events"],
        "tags": ["travel", "trip", "tourism"],
    },
    {
        "key": "other",
        "label": "Other / entertainment",
        "article": "Entertainment",
        "categories": ["Entertainment", "People & Blogs"],
        "tags": ["other", "entertainment", "general"],
    },
)


def forecast_14_day_mean(series: np.ndarray, horizon: int = HORIZON_DAYS) -> np.ndarray:
    """Forecast future daily pageviews with the existing log1p Holt trend model."""
    if len(series) < 28:
        raise ValueError("At least 28 observations are required for a trend forecast.")
    model = ExponentialSmoothing(
        np.log1p(series),
        trend="add",
        seasonal=None,
        initialization_method="estimated",
    ).fit(optimized=True)
    return np.maximum(np.expm1(model.forecast(horizon)), 0.0)


def _window_metrics(actual: np.ndarray, predicted: np.ndarray) -> tuple[float, float, float]:
    log_errors = np.log1p(actual) - np.log1p(predicted)
    return (
        float(np.mean(np.abs(log_errors))),
        float(np.sqrt(np.mean(np.square(log_errors)))),
        float(np.mean(np.abs(actual - predicted))),
    )


def backtest_topic(
    dates: list[str],
    views: list[float],
    as_of: str,
    *,
    horizon: int = HORIZON_DAYS,
    min_train_days: int = MIN_TRAIN_DAYS,
    step_days: int = BACKTEST_STEP_DAYS,
) -> dict[str, Any] | None:
    """Rolling-origin backtest of the 14-day forecast vs last-14-day mean baseline.

    Every training window ends strictly before its 14-day test window, and every
    test window ends on or before the as-of date. The naive baseline predicts the
    mean of the last 14 training days for every future day.
    """
    as_of_date = date.fromisoformat(as_of)
    paired = sorted(
        (date.fromisoformat(day), float(value))
        for day, value in zip(dates, views, strict=False)
        if day <= as_of
    )
    if len(paired) < min_train_days + horizon:
        return None
    ordered_dates = [day for day, _ in paired]
    series = np.array([value for _, value in paired], dtype=float)

    model_mae_log: list[float] = []
    naive_mae_log: list[float] = []
    model_rmse_log: list[float] = []
    naive_rmse_log: list[float] = []
    model_mae_views: list[float] = []
    naive_mae_views: list[float] = []
    cutoffs: list[str] = []
    model_wins = 0
    naive_wins = 0

    cutoff_end = len(series) - horizon
    while cutoff_end >= min_train_days:
        train = series[:cutoff_end]
        actual = series[cutoff_end : cutoff_end + horizon]
        cutoff_date = ordered_dates[cutoff_end - 1]
        test_end_date = ordered_dates[cutoff_end + horizon - 1]
        if test_end_date > as_of_date:
            break
        try:
            forecast = forecast_14_day_mean(train, horizon)
        except Exception:
            cutoff_end -= step_days
            continue
        naive = np.repeat(float(np.mean(train[-MIN_RECENT_DAYS:])), horizon)
        m_mae, m_rmse, m_views = _window_metrics(actual, forecast)
        n_mae, n_rmse, n_views = _window_metrics(actual, naive)
        model_mae_log.append(m_mae)
        naive_mae_log.append(n_mae)
        model_rmse_log.append(m_rmse)
        naive_rmse_log.append(n_rmse)
        model_mae_views.append(m_views)
        naive_mae_views.append(n_views)
        cutoffs.append(cutoff_date.isoformat())
        if m_mae < n_mae:
            model_wins += 1
        elif n_mae < m_mae:
            naive_wins += 1
        cutoff_end -= step_days

    if not model_mae_log:
        return None
    return {
        "window_count": len(model_mae_log),
        "horizon_days": horizon,
        "min_train_days": min_train_days,
        "step_days": step_days,
        "first_cutoff": cutoffs[-1],
        "last_cutoff": cutoffs[0],
        "model_mae_log1p": round(float(np.mean(model_mae_log)), 4),
        "naive_mae_log1p": round(float(np.mean(naive_mae_log)), 4),
        "model_rmse_log1p": round(float(np.mean(model_rmse_log)), 4),
        "naive_rmse_log1p": round(float(np.mean(naive_rmse_log)), 4),
        "model_mae_views": round(float(np.mean(model_mae_views)), 2),
        "naive_mae_views": round(float(np.mean(naive_mae_views)), 2),
        "model_wins": model_wins,
        "naive_wins": naive_wins,
        "baseline": "last 14 training days' mean repeated for each of the next 14 days",
        "note": (
            "Rolling-origin backtest on earlier windows ending on or before the as-of date. "
            "Errors are daily pageview errors; lower is better."
        ),
    }


TREND_TOPIC_BY_KEY: dict[str, dict[str, Any]] = {str(topic["key"]): topic for topic in TREND_TOPICS}
