"""Predictor interface with dummy and trained-model implementations."""

from __future__ import annotations

import math
import os
from abc import ABC, abstractmethod
from functools import lru_cache
from typing import Any

from app.core.config import (
    APPROXIMATE_TARGET_LABEL,
    INTERVAL_LEVEL,
    MODEL_ARTIFACT_PATH,
)
from app.ml.blend import (
    DEFAULT_BLEND_WEIGHT,
    apply_blend,
    recent_average_log1p_from_creator,
)
from app.ml.features import FEATURE_NAMES, feature_matrix, features_from_catalog_creator
from app.schemas.campaign import FeatureContribution, PredictionOut


class Predictor(ABC):
    mode: str
    prediction_label: str

    @abstractmethod
    def predict(self, creator: dict[str, Any]) -> PredictionOut:
        raise NotImplementedError

    def predict_many(self, creators: list[dict[str, Any]]) -> list[PredictionOut]:
        """Predict for a batch; subclasses may override with a vectorised path."""
        return [self.predict(creator) for creator in creators]


class DummyPredictor(Predictor):
    """Clearly labelled DUMMY predictor used when no trained model is present."""

    mode = "dummy"
    prediction_label = "DUMMY"

    _CATEGORY_MULTIPLIER = {
        27: 1.10,
        28: 1.20,
        26: 1.05,
        20: 1.15,
        17: 1.05,
        2: 0.95,
        24: 1.00,
        25: 1.00,
    }

    def predict(self, creator: dict[str, Any]) -> PredictionOut:
        subscribers = max(float(creator.get("subscribers", 0.0)), 0.0)
        category_id = int(creator.get("category_id", 0))
        multiplier = self._CATEGORY_MULTIPLIER.get(category_id, 1.0)
        numeric_id = sum(ord(ch) for ch in str(creator.get("id", ""))) % 17
        predicted = max(250.0, subscribers * 0.04 * multiplier + 300.0 + numeric_id * 37.0)
        lower = predicted * 0.65
        upper = predicted * 1.45
        log_pred = math.log1p(predicted)
        return PredictionOut(
            predicted_views=round(predicted, 1),
            lower_views=round(lower, 1),
            upper_views=round(upper, 1),
            log_prediction=round(log_pred, 6),
            log_lower=round(math.log1p(lower), 6),
            log_upper=round(math.log1p(upper), 6),
            interval_level=INTERVAL_LEVEL,
            predictor_mode="dummy",
            prediction_label="DUMMY",
            target_label=APPROXIMATE_TARGET_LABEL,
            feature_explanations=[
                FeatureContribution(
                    feature="subscribers (SIMULATED profile input)",
                    value=subscribers,
                    contribution=None,
                ),
                FeatureContribution(
                    feature="category multiplier (DUMMY)",
                    value=multiplier,
                    contribution=None,
                ),
            ],
            caveats=[
                "DUMMY prediction: deterministic placeholder, not model output.",
                "Replace with trained model through the predictor interface.",
            ],
        )


class TrainedPredictor(Predictor):
    """LightGBM model with split-conformal 80% intervals from calibration data."""

    mode = "trained_model"
    prediction_label = "MODEL (APPROXIMATE DAY-7 PROXY)"

    def __init__(self, artifact: dict[str, Any]) -> None:
        self.model = artifact["model"]
        self.conformal_quantile = float(artifact["conformal_quantile"])
        self.metadata = artifact.get("metadata", {})
        self.global_importance = artifact.get("global_importance", {})
        blend = artifact.get("blend") or {}
        raw_weight = blend.get("weight", self.metadata.get("blend_weight", DEFAULT_BLEND_WEIGHT))
        self.blend_weight = float(raw_weight)

    def predict(self, creator: dict[str, Any]) -> PredictionOut:
        return self.predict_many([creator])[0]

    def predict_many(self, creators: list[dict[str, Any]]) -> list[PredictionOut]:
        if not creators:
            return []
        rows = [features_from_catalog_creator(creator) for creator in creators]
        x = feature_matrix(rows)
        import pandas as pd

        frame = pd.DataFrame(x, columns=FEATURE_NAMES)
        log_predictions = self.model.predict(frame)
        try:
            contrib_rows = self.model.booster_.predict(x, pred_contrib=True)
        except Exception:
            contrib_rows = None
        predictions: list[PredictionOut] = []
        for index, (row, creator) in enumerate(zip(rows, creators, strict=True)):
            history_count = int(creator.get("history_count", 0) or 0)
            recent_log = recent_average_log1p_from_creator(creator)
            log_pred = apply_blend(
                float(log_predictions[index]),
                recent_log,
                history_count,
                weight_for_history=self.blend_weight,
            )
            predictions.append(
                self._build_prediction(
                    row,
                    log_pred,
                    contrib_rows[index] if contrib_rows is not None else None,
                    blended=history_count > 0 and recent_log is not None and self.blend_weight > 0,
                )
            )
        return predictions

    def _build_prediction(
        self,
        row: dict[str, float],
        log_pred: float,
        contrib: Any | None,
        *,
        blended: bool = False,
    ) -> PredictionOut:
        log_lower = log_pred - self.conformal_quantile
        log_upper = log_pred + self.conformal_quantile
        predicted = max(0.0, math.expm1(log_pred))
        lower = max(0.0, math.expm1(log_lower))
        upper = max(0.0, math.expm1(log_upper))

        contributions: list[FeatureContribution] = []
        try:
            if contrib is None:
                raise ValueError("No batch contributions available")
            pairs = list(zip(FEATURE_NAMES, contrib[:-1], strict=False))
            pairs.sort(key=lambda item: abs(float(item[1])), reverse=True)
            for name, value in pairs[:4]:
                contributions.append(
                    FeatureContribution(
                        feature=name,
                        value=round(row[name], 4),
                        contribution=round(float(value), 5),
                    )
                )
        except Exception:
            for name, importance in sorted(
                self.global_importance.items(), key=lambda item: item[1], reverse=True
            )[:4]:
                contributions.append(
                    FeatureContribution(
                        feature=name,
                        value=round(row[name], 4),
                        contribution=round(float(importance), 5),
                    )
                )

        return PredictionOut(
            predicted_views=round(predicted, 1),
            lower_views=round(lower, 1),
            upper_views=round(upper, 1),
            log_prediction=round(log_pred, 6),
            log_lower=round(log_lower, 6),
            log_upper=round(log_upper, 6),
            interval_level=INTERVAL_LEVEL,
            predictor_mode="trained_model",
            prediction_label=self.prediction_label,
            target_label=APPROXIMATE_TARGET_LABEL,
            feature_explanations=contributions,
            caveats=[
                "Trained on the fixed-age YouTube dataset with an APPROXIMATE day-7 proxy, "
                "not verified day-7 views.",
                "Subscriber counts were captured after upload, not at a historical "
                "as-of-upload snapshot.",
                (
                    f"Point estimate blends the model with the creator's recent completed-post "
                    f"average in log1p space (w={self.blend_weight:.2f} when history exists; "
                    "model only at n=0)."
                    + (" This creator's point estimate uses that blend." if blended else "")
                ),
                "80% intervals are split-conformal on the calibration period; coverage "
                "on a later test period is reported honestly.",
            ],
        )


def load_trained_artifact() -> dict[str, Any] | None:
    if not MODEL_ARTIFACT_PATH.exists():
        return None
    try:
        import joblib

        return joblib.load(MODEL_ARTIFACT_PATH)
    except Exception:
        return None


@lru_cache(maxsize=1)
def get_predictor() -> Predictor:
    if os.environ.get("CP_FORCE_DUMMY") == "1":
        return DummyPredictor()
    artifact = load_trained_artifact()
    if artifact is not None:
        try:
            return TrainedPredictor(artifact)
        except Exception:
            return DummyPredictor()
    return DummyPredictor()
