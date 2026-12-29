from app.schemas.campaign import FeatureContribution, PredictionOut
from app.services.campaign_service import CampaignService
from app.services.optimizer import OptimizerCandidate, solve_campaign
from app.services.predictor import Predictor


class MutablePredictor(Predictor):
    mode = "dummy"
    prediction_label = "DUMMY"

    def __init__(self, high_id: str) -> None:
        self.high_id = high_id

    def predict(self, creator: dict) -> PredictionOut:
        value = 100_000.0 if creator["id"] == self.high_id else 1_000.0
        return PredictionOut(
            predicted_views=value,
            lower_views=value * 0.5,
            upper_views=value * 1.5,
            log_prediction=value,
            log_lower=value * 0.5,
            log_upper=value * 1.5,
            predictor_mode="dummy",
            prediction_label="DUMMY",
            feature_explanations=[FeatureContribution(feature="test", value=1)],
        )


def test_changing_predictions_changes_plan():
    candidates = [
        OptimizerCandidate("CP-001", 10_000, 5_000.0, 1.0),
        OptimizerCandidate("CP-002", 10_000, 4_000.0, 1.0),
    ]
    first = solve_campaign(candidates, 10_000)
    assert first.selected_ids == ["CP-001"]

    flipped = [
        OptimizerCandidate("CP-001", 10_000, 1_000.0, 1.0),
        OptimizerCandidate("CP-002", 10_000, 9_000.0, 1.0),
    ]
    second = solve_campaign(flipped, 10_000)
    assert second.selected_ids == ["CP-002"]


def test_service_plan_changes_when_predictor_predictions_change():
    sentence = "Plan a YouTube campaign with ₹10 lakh for education creators."
    service_a = CampaignService(predictor=MutablePredictor("CP-010"))
    plan_a = service_a.create_campaign(sentence)
    service_b = CampaignService(predictor=MutablePredictor("CP-011"))
    plan_b = service_b.create_campaign(sentence)
    assert "CP-010" in plan_a.current_revision.selected_creator_ids
    assert "CP-011" in plan_b.current_revision.selected_creator_ids
    assert (
        plan_a.current_revision.selected_creator_ids != plan_b.current_revision.selected_creator_ids
    )


def test_optimizer_budget_mandatory_excluded_and_conflict_cap():
    candidates = [
        OptimizerCandidate("A", 60_000, 1000.0, 1.0),
        OptimizerCandidate("B", 40_000, 500.0, 1.0),
        OptimizerCandidate("C", 50_000, 900.0, 1.0),
    ]
    result = solve_campaign(candidates, 100_000)
    assert result.total_allocated_inr <= 100_000
    assert result.selected_ids == ["A", "B"]

    forced = [
        OptimizerCandidate("A", 60_000, 1000.0, 1.0, mandatory=True),
        OptimizerCandidate("B", 40_000, 500.0, 1.0),
        OptimizerCandidate("C", 10_000, 900.0, 1.0),
    ]
    forced_result = solve_campaign(forced, 70_000)
    assert "A" in forced_result.selected_ids
    assert "C" in forced_result.selected_ids
    excluded = [
        OptimizerCandidate("A", 60_000, 1000.0, 1.0, excluded=True),
        OptimizerCandidate("B", 40_000, 500.0, 1.0),
    ]
    assert "A" not in solve_campaign(excluded, 100_000).selected_ids

    capped = [
        OptimizerCandidate("A", 60_000, 1000.0, 1.0, spend_cap_inr=20_000),
        OptimizerCandidate("B", 30_000, 500.0, 1.0),
    ]
    cap_result = solve_campaign(capped, 100_000)
    assert "A" in cap_result.blocked_ids
    assert "A" not in cap_result.selected_ids
    assert "B" in cap_result.selected_ids
