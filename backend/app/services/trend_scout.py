"""Trend Scout: Wikipedia pageview attention proxy + Statsmodels forecasts."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import numpy as np
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from app.core.config import AS_OF_DATE, TREND_SNAPSHOT_PATH
from app.schemas.campaign import TrendOut


@lru_cache(maxsize=1)
def _load_forecasts() -> list[dict[str, Any]]:
    if not TREND_SNAPSHOT_PATH.exists():
        return []
    payload = json.loads(TREND_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    as_of = AS_OF_DATE
    results = []
    for topic in payload.get("topics", []):
        dates = topic.get("dates", [])
        views = topic.get("views", [])
        paired = [(d, float(v)) for d, v in zip(dates, views, strict=False) if d <= as_of]
        if len(paired) < 28:
            continue
        series = np.array([v for _, v in paired], dtype=float)
        recent = series[-14:]
        forecast_mean: float | None = None
        try:
            model = ExponentialSmoothing(
                np.log1p(series),
                trend="add",
                seasonal=None,
                initialization_method="estimated",
            ).fit(optimized=True)
            forecast = np.maximum(np.expm1(model.forecast(14)), 0.0)
            forecast_mean = float(np.mean(forecast))
            last_mean = float(np.mean(recent))
            growth = ((forecast_mean / max(last_mean, 1e-9)) - 1.0) * 100.0
            forecast_note = (
                f"Statsmodels ExponentialSmoothing on log1p daily pageviews; "
                f"14-day forecast mean {forecast_mean:,.0f} vs last-14-day mean {last_mean:,.0f}."
            )
        except Exception:
            growth = 0.0
            forecast_note = "Forecast failed; treated as stable attention proxy."
        direction = "rising" if growth >= 5.0 else "declining" if growth <= -5.0 else "stable"
        results.append(
            {
                "key": topic["key"],
                "label": topic["label"],
                "categories": topic.get("categories", []),
                "tags": topic.get("tags", []),
                "growth_pct_14d": round(growth, 2),
                "direction": direction,
                "forecast_note": forecast_note,
                "last14_mean_views": round(float(np.mean(recent)), 1),
                "next14_mean_views_forecast": round(forecast_mean, 1)
                if forecast_mean is not None
                else None,
            }
        )
    return results


def get_trend_report() -> dict[str, Any]:
    forecasts = _load_forecasts()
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
        }
    return {
        "as_of_date": AS_OF_DATE,
        "source": "Wikimedia Pageviews API (en.wikipedia daily, snapshot through as-of date)",
        "attention_proxy_only": True,
        "proxy_note": (
            "Wikipedia attention is only a proxy for creator opportunity; "
            "it is not measured creator growth."
        ),
        "topics": [
            {
                "topic_key": item["key"],
                "topic_label": item["label"],
                "growth_pct_14d": item["growth_pct_14d"],
                "direction": item["direction"],
                "last14_mean_views": item["last14_mean_views"],
                "next14_mean_views_forecast": item["next14_mean_views_forecast"],
                "forecast_note": item["forecast_note"],
                "attention_proxy_only": True,
            }
            for item in forecasts
        ],
        "warnings": [],
    }


def match_creator_to_trend(creator: dict[str, Any]) -> TrendOut:
    forecasts = _load_forecasts()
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
    if best is None or best_score == 0:
        default = forecasts[0] if forecasts else None
        return TrendOut(
            topic_key=default["key"] if default else "none",
            topic_label=default["label"] if default else "No trend data",
            matched=False,
            growth_pct_14d=default["growth_pct_14d"] if default else 0.0,
            direction=default["direction"] if default else "stable",
            attention_proxy_only=True,
            note="No direct topic match; trend shown for context only.",
            forecast_note=default["forecast_note"] if default else "",
        )
    return TrendOut(
        topic_key=best["key"],
        topic_label=best["label"],
        matched=True,
        growth_pct_14d=best["growth_pct_14d"],
        direction=best["direction"],
        attention_proxy_only=True,
        note=(
            "Matched by creator category/tags to a Wikipedia attention-proxy topic; "
            "attention does not equal creator follower or conversion growth."
        ),
        forecast_note=best["forecast_note"],
    )
