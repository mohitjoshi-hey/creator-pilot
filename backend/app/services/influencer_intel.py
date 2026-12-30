"""Influencer Intel agent: trained predictor wrapper and history comparison."""

from __future__ import annotations

from typing import Any

from app.schemas.campaign import HistoryComparison, PredictionOut
from app.services.predictor import Predictor


def predict_creator(predictor: Predictor, creator: dict[str, Any]) -> PredictionOut:
    return predictor.predict(creator)


def predict_creators(predictor: Predictor, creators: list[dict[str, Any]]) -> list[PredictionOut]:
    return predictor.predict_many(creators)


def compare_with_history(creator: dict[str, Any], prediction: PredictionOut) -> HistoryComparison:
    history_count = int(creator.get("history_count", 0))
    history_avg = creator.get("history_avg_views_proxy")
    sufficient = history_count >= 3 and history_avg is not None
    if sufficient:
        diff_pct = (prediction.predicted_views / max(float(history_avg), 1.0) - 1.0) * 100.0
        direction = "above" if diff_pct >= 0 else "below"
        comparison = (
            f"Model prediction is {abs(diff_pct):.1f}% {direction} the creator's recent "
            f"historical approximate day-7 proxy average ({history_avg:,.0f} views over "
            f"{history_count} earlier videos)."
        )
    elif history_count > 0 and history_avg is not None:
        comparison = (
            f"Limited history ({history_count} earlier video"
            f"{'s' if history_count != 1 else ''}; approximate day-7 proxy average "
            f"{history_avg:,.0f} views). Not enough for a reliable history comparison."
        )
    else:
        comparison = (
            "Insufficient creator history: no earlier completed approximate day-7 "
            "outcomes available. Prediction relies on metadata features only."
        )
    return HistoryComparison(
        history_count=history_count,
        historical_avg_views_proxy=history_avg,
        sufficient_history=sufficient,
        comparison=comparison,
    )
