"""Trend Scout: Wikipedia pageview attention proxy + Statsmodels forecasts."""

from __future__ import annotations

import json
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

import numpy as np

from app.core.config import AS_OF_DATE, TREND_SNAPSHOT_PATH
from app.core.formatting import format_number, format_views
from app.schemas.campaign import TimingAssessmentOut, TrendOut
from app.services.trend_forecast import (
    HORIZON_DAYS,
    TREND_TOPIC_BY_KEY,
    forecast_14_day_mean,
)

TREND_WEIGHT_CAP = 0.10
MIN_TOPIC_MEDIAN_DAILY_VIEWS = 100.0
TREND_WEIGHT_ASSUMPTION = (
    "Trend Scout applies a bounded priority-weight multiplier to matched creator topics: "
    "1 + clip(14-day forecast growth, -10%, +10%), so the multiplier stays between 0.90 "
    "and 1.10. Topics with median daily views under 100 are marked not enough data, the "
    "catch-all 'other' topic has no trend effect, and both use weight 1.0. This is a "
    "stated planning assumption, not a views prediction; displayed predicted views are "
    "unchanged."
)


@lru_cache(maxsize=1)
def _load_snapshot() -> dict[str, Any]:
    if not TREND_SNAPSHOT_PATH.exists():
        return {}
    return json.loads(TREND_SNAPSHOT_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _load_forecasts() -> list[dict[str, Any]]:
    payload = _load_snapshot()
    if not payload:
        return []
    as_of = AS_OF_DATE
    as_of_date = date.fromisoformat(as_of)
    results = []
    for topic in payload.get("topics", []):
        dates = topic.get("dates", [])
        views = topic.get("views", [])
        paired = [(d, float(v)) for d, v in zip(dates, views, strict=False) if d <= as_of]
        last14_mean = round(float(np.mean([v for _, v in paired[-14:]])), 1) if paired else None
        median_daily = round(float(np.median([v for _, v in paired])), 1) if paired else None
        if len(paired) < 28 or (
            median_daily is not None and median_daily < MIN_TOPIC_MEDIAN_DAILY_VIEWS
        ):
            if len(paired) < 28:
                note = (
                    f"Not enough data: only {len(paired)} daily observations through {as_of} "
                    "(need at least 28); trend treated as neutral (weight 1.0, no warning or "
                    "conflict)."
                )
            else:
                note = (
                    "Not enough data: median daily pageviews "
                    f"{format_number(median_daily, 1)} through {as_of} is below "
                    f"{MIN_TOPIC_MEDIAN_DAILY_VIEWS:.0f}; trend treated as neutral "
                    "(weight 1.0, no warning or conflict)."
                )
            results.append(
                {
                    "key": topic["key"],
                    "label": topic["label"],
                    "categories": topic.get("categories", []),
                    "tags": topic.get("tags", []),
                    "growth_pct_14d": 0.0,
                    "direction": "not_enough_data",
                    "data_sufficient": False,
                    "median_daily_views": median_daily,
                    "forecast_note": note,
                    "last14_mean_views": last14_mean,
                    "next14_mean_views_forecast": None,
                    "forecast_available": False,
                    "forecast_dates": [],
                    "forecast_views": [],
                    "backtest": topic.get("backtest"),
                }
            )
            continue
        series = np.array([v for _, v in paired], dtype=float)
        recent = series[-14:]
        forecast: np.ndarray | None = None
        forecast_mean: float | None = None
        forecast_available = False
        try:
            forecast = forecast_14_day_mean(series, HORIZON_DAYS)
            forecast_mean = float(np.mean(forecast))
            last_mean = float(np.mean(recent))
            growth = ((forecast_mean / max(last_mean, 1e-9)) - 1.0) * 100.0
            forecast_note = (
                f"Statsmodels ExponentialSmoothing on log1p daily pageviews; "
                f"14-day forecast mean {format_views(forecast_mean)} vs last-14-day mean "
                f"{format_views(last_mean)}."
            )
            forecast_available = True
        except Exception:
            growth = 0.0
            forecast_note = "Daily forecast failed; treated as stable attention proxy."
        data_sufficient = True
        if topic["key"] == "other":
            growth = 0.0
            data_sufficient = False
            forecast_note += (
                " Catch-all 'other' topic has no trend effect (weight 1.0, no warning or conflict)."
            )
        direction = "rising" if growth >= 5.0 else "declining" if growth <= -5.0 else "stable"
        forecast_dates = (
            [(as_of_date + timedelta(days=index + 1)).isoformat() for index in range(len(forecast))]
            if forecast is not None
            else []
        )
        results.append(
            {
                "key": topic["key"],
                "label": topic["label"],
                "categories": topic.get("categories", []),
                "tags": topic.get("tags", []),
                "growth_pct_14d": round(growth, 2),
                "direction": direction,
                "data_sufficient": data_sufficient,
                "median_daily_views": median_daily,
                "forecast_note": forecast_note,
                "last14_mean_views": round(float(np.mean(recent)), 1),
                "next14_mean_views_forecast": round(forecast_mean, 1)
                if forecast_mean is not None
                else None,
                "forecast_available": forecast_available,
                "forecast_dates": forecast_dates,
                "forecast_views": [round(float(value), 2) for value in forecast]
                if forecast is not None
                else [],
                "backtest": topic.get("backtest"),
            }
        )
    return results


def clear_trend_cache() -> None:
    """Clear cached snapshot data (useful for tests with a changed snapshot)."""
    _load_snapshot.cache_clear()
    _load_forecasts.cache_clear()


def forecast_window() -> tuple[str, str]:
    as_of = date.fromisoformat(AS_OF_DATE)
    start = as_of + timedelta(days=1)
    end = as_of + timedelta(days=HORIZON_DAYS)
    return start.isoformat(), end.isoformat()


def get_trend_report() -> dict[str, Any]:
    forecasts = _load_forecasts()
    payload = _load_snapshot()
    horizon_start, horizon_end = forecast_window()
    if not forecasts:
        return {
            "as_of_date": AS_OF_DATE,
            "source": "Wikimedia Pageviews API (local snapshot)",
            "attention_proxy_only": True,
            "proxy_note": (
                "Wikipedia attention is only a proxy for creator opportunity; "
                "it is not measured creator growth."
            ),
            "topics": [],
            "warnings": ["Trend snapshot unavailable; trend signals downgraded to neutral."],
            "forecast_horizon_days": HORIZON_DAYS,
            "forecast_window_start": horizon_start,
            "forecast_window_end": horizon_end,
            "backtest_summary": None,
            "weight_assumption": TREND_WEIGHT_ASSUMPTION,
        }
    return {
        "as_of_date": AS_OF_DATE,
        "source": payload.get(
            "source",
            "Wikimedia Pageviews API (en.wikipedia daily, snapshot through as-of date)",
        ),
        "attention_proxy_only": True,
        "proxy_note": payload.get(
            "proxy_note",
            "Wikipedia attention is only a proxy for creator opportunity; "
            "it is not measured creator growth.",
        ),
        "topics": [
            {
                "topic_key": item["key"],
                "topic_label": item["label"],
                "growth_pct_14d": item["growth_pct_14d"],
                "direction": item["direction"],
                "data_sufficient": item.get("data_sufficient", True),
                "median_daily_views": item.get("median_daily_views"),
                "last14_mean_views": item["last14_mean_views"],
                "next14_mean_views_forecast": item["next14_mean_views_forecast"],
                "forecast_note": item["forecast_note"],
                "attention_proxy_only": True,
                "backtest": item.get("backtest"),
            }
            for item in forecasts
        ],
        "warnings": [],
        "forecast_horizon_days": payload.get("forecast_horizon_days", HORIZON_DAYS),
        "forecast_window_start": payload.get("forecast_window_start", horizon_start),
        "forecast_window_end": payload.get("forecast_window_end", horizon_end),
        "backtest_summary": payload.get("backtest_summary"),
        "weight_assumption": TREND_WEIGHT_ASSUMPTION,
    }


def get_topic_forecast(topic_key: str) -> dict[str, Any] | None:
    for item in _load_forecasts():
        if item["key"] == topic_key:
            return item
    return None


def trend_effect_applicable(trend: TrendOut) -> bool:
    """Whether a trend signal may affect planning weight, warnings or conflicts."""
    return (
        trend.matched
        and trend.data_sufficient
        and trend.direction != "not_enough_data"
        and trend.topic_key != "other"
    )


def trend_priority_multiplier(trend: TrendOut) -> float:
    """Bounded planning-assumption multiplier applied to optimizer priority weight."""
    if not trend_effect_applicable(trend):
        return 1.0
    adjustment = max(-TREND_WEIGHT_CAP, min(TREND_WEIGHT_CAP, trend.growth_pct_14d / 100.0))
    return round(1.0 + adjustment, 4)


def match_creator_to_trend(creator: dict[str, Any]) -> TrendOut:
    forecasts = _load_forecasts()
    if not forecasts:
        return TrendOut(
            topic_key="none",
            topic_label="No trend data",
            matched=False,
            growth_pct_14d=0.0,
            direction="stable",
            attention_proxy_only=True,
            note="Trend snapshot unavailable; trend signal treated as neutral.",
            forecast_note="",
        )
    primary_topic = str(creator.get("primary_topic", "other"))
    direct = next((item for item in forecasts if item["key"] == primary_topic), None)
    if primary_topic == "other" and direct is not None:
        return TrendOut(
            topic_key="other",
            topic_label=direct["label"],
            matched=False,
            growth_pct_14d=0.0,
            direction="stable",
            data_sufficient=False,
            median_daily_views=direct.get("median_daily_views"),
            attention_proxy_only=True,
            note=(
                "Catch-all 'other' topic has no trend effect; trend signal treated as "
                "neutral (weight 1.0, no warning or conflict)."
            ),
            forecast_note=direct["forecast_note"],
        )
    if direct is not None:
        data_sufficient = bool(
            direct.get("data_sufficient", direct["direction"] != "not_enough_data")
        )
        note = (
            "Matched by creator primary topic to a Wikipedia attention-proxy topic; "
            "attention does not equal creator follower or conversion growth."
        )
        if not data_sufficient or direct["direction"] == "not_enough_data":
            note = (
                "Matched by creator primary topic, but the topic has not enough data; "
                "trend signal is neutral (weight 1.0, no warning or conflict)."
            )
        return TrendOut(
            topic_key=direct["key"],
            topic_label=direct["label"],
            matched=True,
            growth_pct_14d=float(direct["growth_pct_14d"]),
            direction=direct["direction"],
            data_sufficient=data_sufficient,
            median_daily_views=direct.get("median_daily_views"),
            attention_proxy_only=True,
            note=note,
            forecast_note=direct["forecast_note"],
        )
    category = creator.get("category_name", "")
    tags = set(creator.get("tags", []))
    best: dict[str, Any] | None = None
    best_score = 0.0
    for item in forecasts:
        score = 0.0
        if category in item["categories"]:
            score += 2.0
        overlap = len(tags.intersection(item["tags"]))
        score += float(overlap)
        if score > best_score:
            best_score = score
            best = item
    if best is None or best_score == 0 or best["key"] == "other":
        default = forecasts[0]
        return TrendOut(
            topic_key=default["key"],
            topic_label=default["label"],
            matched=False,
            growth_pct_14d=default["growth_pct_14d"],
            direction=default["direction"],
            data_sufficient=bool(default.get("data_sufficient", True)),
            median_daily_views=default.get("median_daily_views"),
            attention_proxy_only=True,
            note="No direct topic match; trend shown for context only.",
            forecast_note=default["forecast_note"],
        )
    best_sufficient = bool(best.get("data_sufficient", best["direction"] != "not_enough_data"))
    best_note = (
        "Matched by creator category/tags to a Wikipedia attention-proxy topic; "
        "attention does not equal creator follower or conversion growth."
    )
    if not best_sufficient or best["direction"] == "not_enough_data":
        best_note = (
            "Matched by creator category/tags, but the topic has not enough data; "
            "trend signal is neutral (weight 1.0, no warning or conflict)."
        )
    return TrendOut(
        topic_key=best["key"],
        topic_label=best["label"],
        matched=True,
        growth_pct_14d=float(best["growth_pct_14d"]),
        direction=best["direction"],
        data_sufficient=best_sufficient,
        median_daily_views=best.get("median_daily_views"),
        attention_proxy_only=True,
        note=best_note,
        forecast_note=best["forecast_note"],
    )


def _resolve_forecast_path(
    topic_key: str,
    forecast_dates: list[Any] | None,
    forecast_views: list[Any] | None,
) -> tuple[list[str], list[float], bool]:
    if forecast_dates is not None or forecast_views is not None:
        dates = [
            value.isoformat() if isinstance(value, date) else str(value)
            for value in (forecast_dates or [])
        ]
        views = [float(value) for value in (forecast_views or [])]
        available = len(dates) == len(views) and len(views) >= 2
        return dates, views, available
    forecast = get_topic_forecast(topic_key)
    if not forecast:
        return [], [], False
    dates = list(forecast.get("forecast_dates") or [])
    views = [float(value) for value in (forecast.get("forecast_views") or [])]
    available = (
        bool(forecast.get("forecast_available", True))
        and len(dates) == len(views)
        and len(views) >= 2
    )
    return dates, views, available


def assess_go_live_timing(
    trend: TrendOut,
    *,
    go_live_date: date,
    horizon_end: date,
    forecast_dates: list[Any] | None = None,
    forecast_views: list[Any] | None = None,
) -> TimingAssessmentOut:
    """Assess the daily forecast path leading to go-live without inventing data."""
    as_of = date.fromisoformat(AS_OF_DATE)
    horizon_start = as_of + timedelta(days=1)
    dates, views, forecast_available = _resolve_forecast_path(
        trend.topic_key, forecast_dates, forecast_views
    )
    if trend.topic_key == "other":
        direction_evidence = (
            "Overall 14-day trend label: no trend effect for the catch-all 'other' topic."
        )
    elif trend.direction == "not_enough_data" or not trend.data_sufficient:
        direction_evidence = (
            "Overall 14-day trend label: not enough data; no rising or declining label applies."
        )
    else:
        direction_evidence = (
            f"Overall 14-day forecast direction: {trend.direction} "
            f"({trend.growth_pct_14d:+.1f}% vs last 14-day mean)."
        )
    evidence = [
        f"Forecast horizon: {horizon_start.isoformat()} to {horizon_end.isoformat()} "
        f"({HORIZON_DAYS}-day daily forecast).",
        direction_evidence,
        "Wikipedia pageviews are an attention proxy only, not measured creator growth "
        "or predicted creator view performance.",
    ]

    def result(
        status: str,
        warning: str | None,
        extra_evidence: list[str] | None = None,
        *,
        available: bool = forecast_available,
    ) -> TimingAssessmentOut:
        return TimingAssessmentOut(
            topic_key=trend.topic_key,
            topic_label=trend.topic_label,
            overall_direction=trend.direction,
            timing_status=status,
            warning=warning,
            evidence=evidence + (extra_evidence or []),
            forecast_available=available,
        )

    if trend.topic_key == "other":
        return result(
            "not_applicable",
            None,
            [
                "Catch-all 'other' topic has no trend effect; no trend weight, warning or "
                "conflict applies."
            ],
            available=False,
        )
    if trend.direction == "not_enough_data" or not trend.data_sufficient:
        return result(
            "not_enough_data",
            None,
            [
                f"'{trend.topic_label}' is marked not enough data (median daily pageviews "
                f"below {MIN_TOPIC_MEDIAN_DAILY_VIEWS:.0f} or too few observations); weight is "
                "1.0 and no trend warning or conflict applies."
            ],
            available=False,
        )

    if go_live_date <= as_of:
        label = "on or before" if go_live_date == as_of else "before"
        warning = (
            f"Go-live {go_live_date.isoformat()} is {label} the as-of date {AS_OF_DATE}; "
            "the daily trend forecast starts after the as-of date, so timing before go-live "
            "cannot be assessed from it."
        )
        return result(
            "before_as_of",
            warning,
            ["No date-specific trend prediction is made for a go-live date before the forecast."],
        )

    if go_live_date > horizon_end:
        if forecast_available:
            horizon_note = (
                f"Within the available horizon, '{trend.topic_label}' has an overall "
                f"{trend.direction} 14-day forecast ({trend.growth_pct_14d:+.1f}% vs last "
                "14-day mean; attention proxy only)."
            )
            available_evidence = [
                f"Go-live {go_live_date.isoformat()} is after the forecast horizon end; "
                "no claim is made about topic attention beyond that date."
            ]
        else:
            horizon_note = (
                f"Daily forecast data for '{trend.topic_label}' is unavailable or insufficient, "
                "so available-horizon direction is also unverified."
            )
            available_evidence = [
                "No daily forecast path is available; no date-specific prediction is made."
            ]
        warning = (
            f"Go-live {go_live_date.isoformat()} is beyond the {HORIZON_DAYS}-day Trend Scout "
            f"forecast horizon ending {horizon_end.isoformat()}; topic attention beyond that "
            f"date is not forecast. {horizon_note}"
        )
        return result("beyond_horizon", warning, available_evidence)

    if not forecast_available or not dates:
        warning = (
            f"Daily forecast data for '{trend.topic_label}' is unavailable or insufficient; "
            f"cannot assess whether topic attention may fade before go-live "
            f"{go_live_date.isoformat()}. Timing is unverified; no date-specific trend "
            "prediction is made."
        )
        return result(
            "insufficient_forecast_data",
            warning,
            ["Required at least two aligned daily forecast points; none were available."],
            available=False,
        )

    try:
        first_forecast_date = date.fromisoformat(dates[0])
        last_forecast_date = date.fromisoformat(dates[-1])
    except ValueError:
        warning = (
            f"Daily forecast dates for '{trend.topic_label}' are invalid or insufficient; "
            f"cannot assess timing for go-live {go_live_date.isoformat()}. Timing is unverified."
        )
        return result(
            "insufficient_forecast_data",
            warning,
            ["Forecast date path could not be parsed; no date-specific prediction is made."],
            available=False,
        )

    target_index = (go_live_date - first_forecast_date).days
    if target_index < 0 or target_index >= len(views):
        if go_live_date > last_forecast_date:
            reason = (
                f"Daily forecast path ends {last_forecast_date.isoformat()} before go-live "
                f"{go_live_date.isoformat()}."
            )
        else:
            reason = "Daily forecast path does not cover the go-live date."
        warning = (
            f"Daily forecast data for '{trend.topic_label}' is insufficient to cover go-live "
            f"{go_live_date.isoformat()}: {reason} Timing is unverified; no date-specific "
            "prediction is made."
        )
        return result("insufficient_forecast_data", warning, [reason], available=False)

    path_values = views[: target_index + 1]
    start_value = max(float(path_values[0]), 1e-9)
    end_value = float(path_values[-1])
    path_change_pct = ((end_value / start_value) - 1.0) * 100.0
    peak_index = int(np.argmax(path_values))
    peak_value = float(path_values[peak_index])
    fade_from_peak_pct = (
        max(0.0, (peak_value - end_value) / max(peak_value, 1e-9) * 100.0)
        if peak_value > 0
        else 0.0
    )
    peak_date = first_forecast_date + timedelta(days=peak_index)
    path_evidence = (
        f"Daily forecast path from {first_forecast_date.isoformat()} "
        f"({format_number(path_values[0], 1)}) to go-live {go_live_date.isoformat()} "
        f"({format_number(end_value, 1)}): {path_change_pct:+.1f}%."
    )
    if peak_index < len(path_values) - 1 and fade_from_peak_pct > 0.05:
        path_evidence += (
            f" Peak on the path: {peak_date.isoformat()} at {format_number(peak_value, 1)}; "
            f"go-live value is {fade_from_peak_pct:.1f}% below that peak."
        )

    if path_change_pct <= -5.0:
        status = "declining_before_go_live"
        warning = (
            f"Trend Scout daily forecast for '{trend.topic_label}' is declining "
            f"{abs(path_change_pct):.1f}% from {first_forecast_date.isoformat()} to go-live "
            f"{go_live_date.isoformat()} (overall 14-day forecast "
            f"{trend.growth_pct_14d:+.1f}%; Wikipedia attention proxy only, not predicted "
            "creator views)."
        )
    elif peak_index < len(path_values) - 1 and fade_from_peak_pct >= 5.0:
        status = "fading_before_go_live"
        warning = (
            f"Trend Scout daily forecast for '{trend.topic_label}' peaks around "
            f"{peak_date.isoformat()} and is fading {fade_from_peak_pct:.1f}% by go-live "
            f"{go_live_date.isoformat()} (overall 14-day forecast "
            f"{trend.growth_pct_14d:+.1f}%; Wikipedia attention proxy only, not predicted "
            "creator views)."
        )
    elif path_change_pct >= 5.0:
        status = "rising_into_go_live"
        warning = None
    else:
        status = "stable_into_go_live"
        warning = None

    if warning is None and trend.direction == "declining":
        path_description = (
            "rising" if status == "rising_into_go_live" else "not declining by 5% or more"
        )
        warning = (
            f"Trend Scout's overall 14-day forecast for '{trend.topic_label}' is declining "
            f"({trend.growth_pct_14d:+.1f}%), although the daily path to go-live "
            f"{go_live_date.isoformat()} is {path_change_pct:+.1f}% ({path_description}; "
            "Wikipedia attention proxy only)."
        )

    return result(status, warning, [path_evidence])


def build_go_live_warning(
    trend: TrendOut,
    *,
    go_live_date: date,
    horizon_end: date,
    forecast_dates: list[Any] | None = None,
    forecast_views: list[Any] | None = None,
) -> str | None:
    """Compatibility wrapper returning the qualified timing warning, if any."""
    return assess_go_live_timing(
        trend,
        go_live_date=go_live_date,
        horizon_end=horizon_end,
        forecast_dates=forecast_dates,
        forecast_views=forecast_views,
    ).warning


__all__ = [
    "MIN_TOPIC_MEDIAN_DAILY_VIEWS",
    "TREND_TOPIC_BY_KEY",
    "TREND_WEIGHT_ASSUMPTION",
    "TREND_WEIGHT_CAP",
    "build_go_live_warning",
    "clear_trend_cache",
    "forecast_window",
    "get_topic_forecast",
    "get_trend_report",
    "match_creator_to_trend",
    "trend_effect_applicable",
    "trend_priority_multiplier",
]
