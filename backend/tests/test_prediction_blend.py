import math

import numpy as np

from app.ml.blend import (
    apply_blend,
    blend_weight_for_history_count,
    recent_average_log1p_from_creator,
    recent_creator_average_log1p,
    select_blend_weight,
    split_conformal_quantile,
)
from app.services.assistant import build_question_answer
from app.services.campaign_service import CampaignService
from app.services.predictor import DummyPredictor, TrainedPredictor


class _ConstantModel:
    def __init__(self, value: float) -> None:
        self.value = value

    def predict(self, frame) -> np.ndarray:
        return np.full(len(frame), self.value, dtype=float)


def test_blend_math_window_n0_and_catalog_recent_average():
    assert recent_creator_average_log1p([]) is None
    assert recent_creator_average_log1p([0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0]) == 4.0
    assert blend_weight_for_history_count(0, weight_for_history=0.4) == 0.0
    assert blend_weight_for_history_count(3, weight_for_history=0.4) == 0.4
    assert apply_blend(5.0, 8.0, 0, weight_for_history=0.4) == 5.0
    assert apply_blend(5.0, None, 3, weight_for_history=0.4) == 5.0
    assert math.isclose(apply_blend(5.0, 8.0, 3, weight_for_history=0.4), 6.2)

    recent = {"history_count": 3, "history_recent_avg_views_proxy": math.expm1(8.0)}
    assert math.isclose(recent_average_log1p_from_creator(recent), 8.0, abs_tol=1e-9)
    fallback = {"history_count": 1, "history_avg_views_proxy": math.expm1(7.0)}
    assert math.isclose(recent_average_log1p_from_creator(fallback), 7.0, abs_tol=1e-9)
    assert recent_average_log1p_from_creator({"history_count": 0}) is None


def test_weight_selection_uses_history_rows_only_and_conformal_quantile():
    selection = select_blend_weight(
        np.array([8.0, 0.0, 0.0]),
        [None, 10.0, 10.0],
        np.array([0, 1, 2]),
        np.array([8.0, 10.0, 10.0]),
        weight_grid=(0.0, 0.5, 1.0),
    )
    assert selection["weight"] == 1.0
    assert selection["selection_rows"] == 2
    assert selection["mae_log1p"] == 0.0

    residuals = np.arange(1.0, 10.0)
    quantile, level = split_conformal_quantile(residuals, level=0.8)
    assert math.isclose(level, math.ceil(10 * 0.8) / 9)
    assert quantile >= 8.0


def test_trained_predictor_uses_evaluated_blend_and_conformal_interval():
    artifact = {
        "model": _ConstantModel(5.0),
        "conformal_quantile": 1.2,
        "blend": {"weight": 0.4},
        "metadata": {},
        "global_importance": {"log_subscribers": 1.0},
    }
    predictor = TrainedPredictor(artifact)
    creator = {
        "id": "CP-TEST",
        "subscribers": 1000,
        "median_duration_seconds": 60,
        "category_id": 27,
        "median_title_chars": 10,
        "median_title_words": 2,
        "history_count": 3,
        "history_recent_avg_views_proxy": math.expm1(8.0),
    }
    prediction = predictor.predict(creator)
    assert prediction.predictor_mode == "trained_model"
    assert prediction.prediction_label == "MODEL (APPROXIMATE DAY-7 PROXY)"
    assert math.isclose(prediction.log_prediction, 6.2, abs_tol=1e-5)
    assert math.isclose(prediction.log_lower, 5.0, abs_tol=1e-5)
    assert math.isclose(prediction.log_upper, 7.4, abs_tol=1e-5)
    assert prediction.lower_views == round(math.expm1(5.0), 1)
    assert prediction.upper_views == round(math.expm1(7.4), 1)
    assert any("w=0.40" in caveat for caveat in prediction.caveats)
    assert any("This creator's point estimate uses that blend." in c for c in prediction.caveats)

    no_history = {**creator, "history_count": 0, "history_recent_avg_views_proxy": None}
    model_only = predictor.predict(no_history)
    assert math.isclose(model_only.log_prediction, 5.0, abs_tol=1e-5)
    assert not any(
        "This creator's point estimate uses that blend." in c for c in model_only.caveats
    )


def test_plan_total_range_is_labelled_plain_sum_not_joint_interval():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign("Plan a YouTube campaign with ₹10 lakh.")
    revision = campaign.current_revision
    expected = "Plain sum of per-creator 80% bounds; not a joint 80% plan interval."
    assert revision.total_range_note == expected
    assert campaign.revisions[0].total_range_note == expected
    assert campaign.revisions[0].lower_total_views == revision.lower_total_views
    assert campaign.revisions[0].upper_total_views == revision.upper_total_views
    _, fallback, _ = build_question_answer(
        revision, campaign.parsed.brief, "What is the predicted reach?"
    )
    assert "plain sum of per-creator 80% bounds" in fallback.lower()
    assert "not a joint 80% plan interval" in fallback.lower()
