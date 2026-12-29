"""Shared feature definitions for training and inference."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

FEATURE_NAMES = [
    "log_subscribers",
    "log_duration",
    "duration_missing",
    "category_id",
    "title_chars",
    "title_words",
]


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        result = float(value)
        if math.isnan(result) or math.isinf(result):
            return default
        return result
    except TypeError, ValueError:
        return default


def features_from_catalog_creator(creator: dict[str, Any]) -> dict[str, float]:
    subscribers = max(_safe_float(creator.get("subscribers")), 0.0)
    duration = max(_safe_float(creator.get("median_duration_seconds")), 0.0)
    duration_missing = 1.0 if duration <= 0 else 0.0
    return {
        "log_subscribers": math.log1p(subscribers),
        "log_duration": math.log1p(duration),
        "duration_missing": duration_missing,
        "category_id": _safe_float(creator.get("category_id")),
        "title_chars": _safe_float(creator.get("median_title_chars")),
        "title_words": _safe_float(creator.get("median_title_words")),
    }


def feature_matrix(rows: list[dict[str, float]]) -> np.ndarray:
    return np.array([[row[name] for name in FEATURE_NAMES] for row in rows], dtype=float)
