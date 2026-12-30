"""Influencer Intel agent: trained predictor wrapper and history comparison."""

from __future__ import annotations

from typing import Any

from app.schemas.campaign import HistoryComparison, PredictionOut, RisingCreatorOut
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


RISING_MIN_POSTS = 3
RISING_VIEWS_TO_FOLLOWERS_THRESHOLD = 0.05


def assess_rising_creator(creator: dict[str, Any]) -> RisingCreatorOut:
    """Rule-based signal: unusually high historical views relative to follower count.

    This is a transparent heuristic over completed earlier posts, not a forecast
    and not an accusation. It requires at least 3 earlier completed posts.
    """
    history_count = int(creator.get("history_count", 0) or 0)
    subscribers = int(creator.get("subscribers", 0) or 0)
    history_avg = creator.get("history_avg_views_proxy")
    ratio: float | None = None
    if history_avg is not None and subscribers > 0:
        ratio = float(history_avg) / float(subscribers)
    if (
        history_count >= RISING_MIN_POSTS
        and ratio is not None
        and ratio >= RISING_VIEWS_TO_FOLLOWERS_THRESHOLD
    ):
        return RisingCreatorOut(
            flagged=True,
            label="Rising creator signal",
            ratio_views_to_followers=round(ratio, 3),
            supporting_posts=history_count,
            min_posts=RISING_MIN_POSTS,
            threshold_ratio=RISING_VIEWS_TO_FOLLOWERS_THRESHOLD,
            note=(
                f"Rising signal: historical average approximate day-7 proxy is "
                f"{history_avg:,.0f} views across {history_count} earlier completed post(s), "
                f"{ratio:.2f}x follower count (heuristic threshold >= "
                f"{RISING_VIEWS_TO_FOLLOWERS_THRESHOLD:.0%}x over >= {RISING_MIN_POSTS} "
                "posts). Review signal only; not a forecast or an accusation."
            ),
        )
    if history_count < RISING_MIN_POSTS:
        note = (
            f"Insufficient completed earlier posts ({history_count}) to support a rising-creator "
            f"signal; at least {RISING_MIN_POSTS} are required."
        )
    elif ratio is not None:
        note = (
            f"Not marked: historical average approximate day-7 proxy is {ratio:.2f}x follower "
            f"count across {history_count} earlier completed post(s), below the "
            f"{RISING_VIEWS_TO_FOLLOWERS_THRESHOLD:.0%}x heuristic threshold."
        )
    else:
        note = "Not marked: no usable historical average views or follower count."
    return RisingCreatorOut(
        flagged=False,
        label="Not marked",
        ratio_views_to_followers=round(ratio, 3) if ratio is not None else None,
        supporting_posts=history_count,
        min_posts=RISING_MIN_POSTS,
        threshold_ratio=RISING_VIEWS_TO_FOLLOWERS_THRESHOLD,
        note=note,
    )
