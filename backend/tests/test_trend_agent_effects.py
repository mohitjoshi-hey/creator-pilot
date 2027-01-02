import json
from copy import deepcopy
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.agents import trend_scout
from app.agents.influencer_intel import assess_rising_creator
from app.agents.trend_scout import (
    TREND_WEIGHT_CAP,
    assess_go_live_timing,
    build_go_live_warning,
    get_trend_report,
    trend_priority_multiplier,
)
from app.core.config import AS_OF_DATE, TREND_SNAPSHOT_PATH
from app.main import app
from app.schemas.campaign import TrendOut
from app.services import campaign_service
from app.services.campaign_service import (
    CampaignService,
    _build_agent_effects,
    conflict_spend_cap_inr,
)
from app.services.optimizer import OptimizerCandidate, solve_campaign
from app.services.predictor import DummyPredictor
from app.services.trend_forecast import (
    TREND_TOPICS,
    backtest_topic,
    forecast_14_day_mean,
)

DEFAULT_SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education and technology."
)


def test_trend_snapshot_covers_every_fixed_topic_through_as_of_date_with_backtest():
    snapshot = json.loads(TREND_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    expected_keys = {topic["key"] for topic in TREND_TOPICS}
    assert {topic["key"] for topic in snapshot["topics"]} == expected_keys

    for topic in snapshot["topics"]:
        assert topic["dates"]
        assert max(topic["dates"]) <= AS_OF_DATE
        assert min(topic["dates"]) < max(topic["dates"])
        assert len(topic["dates"]) == len(topic["views"])
        backtest = topic["backtest"]
        assert backtest is not None
        assert backtest["horizon_days"] == 14
        assert backtest["window_count"] >= 1
        assert backtest["last_cutoff"] <= AS_OF_DATE
        assert backtest["model_mae_log1p"] >= 0
        assert backtest["naive_mae_log1p"] >= 0
        assert backtest["model_rmse_log1p"] >= 0
        assert backtest["naive_rmse_log1p"] >= 0
        assert "last 14" in backtest["baseline"]

    summary = snapshot["backtest_summary"]
    assert summary is not None
    assert summary["topic_count"] == len(TREND_TOPICS)
    assert summary["window_count_total"] >= len(TREND_TOPICS)
    assert summary["model_wins"] + summary["naive_wins"] <= summary["window_count_total"]

    report = get_trend_report()
    assert len(report["topics"]) == len(TREND_TOPICS)
    assert all(topic["backtest"] is not None for topic in report["topics"])
    assert report["backtest_summary"] is not None
    assert "not a views prediction" in report["weight_assumption"]
    assert report["forecast_window_start"] == "2024-12-11"
    assert report["forecast_window_end"] == "2024-12-24"


def test_trend_backtest_ignores_post_as_of_observations():
    start = date(2024, 8, 1)
    dates = [date.fromordinal(start.toordinal() + index).isoformat() for index in range(100)]
    views = [100.0 + index * 2.0 for index in range(100)]
    cutoff = "2024-11-01"
    only_through_cutoff = [
        (day, value) for day, value in zip(dates, views, strict=True) if day <= cutoff
    ]
    paired_dates = [day for day, _ in only_through_cutoff]
    paired_views = [value for _, value in only_through_cutoff]

    baseline = backtest_topic(paired_dates, paired_views, cutoff)
    assert baseline is not None
    assert baseline["last_cutoff"] <= cutoff

    future_dates = dates + [
        date.fromordinal(date.fromisoformat(cutoff).toordinal() + offset).isoformat()
        for offset in range(1, 20)
    ]
    future_views = views + [10_000_000.0] * 19
    with_future = backtest_topic(future_dates, future_views, cutoff)
    assert with_future == baseline

    forecast = forecast_14_day_mean(__import__("numpy").array(paired_views[:70]), 14)
    assert len(forecast) == 14


def test_trend_priority_multiplier_is_bounded_and_matched_only():
    rising = TrendOut(
        topic_key="study",
        topic_label="Study",
        matched=True,
        growth_pct_14d=500.0,
        direction="rising",
    )
    declining = TrendOut(
        topic_key="student life",
        topic_label="Student life",
        matched=True,
        growth_pct_14d=-500.0,
        direction="declining",
    )
    unmatched = TrendOut(
        topic_key="none",
        topic_label="No trend data",
        matched=False,
        growth_pct_14d=100.0,
        direction="rising",
    )
    assert trend_priority_multiplier(rising) == 1.0 + TREND_WEIGHT_CAP
    assert trend_priority_multiplier(declining) == 1.0 - TREND_WEIGHT_CAP
    assert trend_priority_multiplier(unmatched) == 1.0


def test_changing_trend_changes_ranking_or_plan_without_changing_predictions(monkeypatch):
    base_forecasts = deepcopy(trend_scout._load_forecasts())

    def scenario(growth: dict[str, tuple[float, str]]):
        forecasts = deepcopy(base_forecasts)
        for entry in forecasts:
            if entry["key"] in growth:
                entry["growth_pct_14d"], entry["direction"] = growth[entry["key"]]
        monkeypatch.setattr(trend_scout, "_load_forecasts", lambda: forecasts)

    service = CampaignService(predictor=DummyPredictor())
    sentence = "Plan a YouTube campaign with ₹10 lakh."

    scenario(
        {
            "study": (-100.0, "declining"),
            "tech": (100.0, "rising"),
            "gaming": (100.0, "rising"),
        }
    )
    plan_a = service.create_campaign(sentence).current_revision
    scenario(
        {"study": (100.0, "rising"), "tech": (-100.0, "declining"), "gaming": (-100.0, "declining")}
    )
    plan_b = service.create_campaign(sentence).current_revision

    assert plan_a.selected_creator_ids != plan_b.selected_creator_ids
    predicted_a = {item.creator_id: item.predicted_views for item in plan_a.items}
    predicted_b = {item.creator_id: item.predicted_views for item in plan_b.items}
    assert predicted_a == predicted_b
    assert {item.creator_id: item.lower_views for item in plan_a.items} == {
        item.creator_id: item.lower_views for item in plan_b.items
    }
    assert {item.creator_id: item.upper_views for item in plan_a.items} == {
        item.creator_id: item.upper_views for item in plan_b.items
    }

    multipliers_a = {item.creator_id: item.trend_priority_multiplier for item in plan_a.items}
    multipliers_b = {item.creator_id: item.trend_priority_multiplier for item in plan_b.items}
    assert multipliers_a != multipliers_b


def test_demo_brief_has_real_explained_conflict_with_disagreement_rule():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(DEFAULT_SENTENCE)
    revision = campaign.current_revision
    conflicts = [item for item in revision.items if item.conflict.active]
    assert conflicts, "Expected at least one real computed conflict in the demo brief"
    for item in conflicts:
        assert item.trend.matched
        assert item.trend.direction == "rising"
        assert item.auditor.review_required
        assert item.auditor.flags
        assert item.conflict.verify_before_paying is True
        assert item.conflict.rule
        assert "rising topic" in item.conflict.rule.lower()
        assert "not an accusation" in item.conflict.rule.lower()
        assert len(item.conflict.evidence) >= 2
        assert any("Trend Scout" in evidence for evidence in item.conflict.evidence)
        assert any("Campaign Auditor" in evidence for evidence in item.conflict.evidence)
        assert item.conflict.message is not None
        assert "Verify before paying" in item.conflict.message
        assert "not an accusation" in item.conflict.message.lower()
        assert item.conflict.spend_cap_inr == 0.0
        if not item.conflict.override_applied:
            assert item.conflict.spend_cap_enforced is True
            assert item.conflict.effective_spend_cap_inr == 0.0
            assert item.selected is False
            assert item.selection_status == "blocked_by_conflict_cap"
            assert item.allocation_inr == 0.0


def test_conflict_override_requires_confirmation_and_preserves_evidence():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(DEFAULT_SENTENCE)
    target = next(item for item in campaign.current_revision.items if item.conflict.active)
    assert target.conflict.override_applied is False

    with pytest.raises(ValueError, match="confirmation"):
        service.override_conflict(campaign.campaign_id, target.creator_id, False)

    original_message = target.conflict.message
    original_evidence = list(target.conflict.evidence)
    overridden = service.override_conflict(campaign.campaign_id, target.creator_id, True)
    new_revision = overridden.current_revision
    assert new_revision.version == campaign.current_revision.version + 1
    assert new_revision.revision_id != campaign.current_revision.revision_id
    item = next(entry for entry in new_revision.items if entry.creator_id == target.creator_id)
    assert item.conflict.active is True
    assert item.conflict.override_applied is True
    assert item.conflict.spend_cap_enforced is False
    assert item.conflict.verify_before_paying is True
    assert item.conflict.evidence == original_evidence
    assert item.conflict.override_note is not None
    assert "confirmed an override" in item.conflict.override_note
    assert item.conflict.message is not None
    assert "Verify before paying" in item.conflict.message
    assert "Original guidance" in item.conflict.message
    assert original_message is not None
    assert len(overridden.revisions) == 2
    assert new_revision.agent_effects == []
    effects_response = service.get_agent_effects(overridden.campaign_id)
    assert effects_response.revision_id == new_revision.revision_id
    assert any(effect.agent == "trend_scout" for effect in effects_response.agent_effects)


def test_agent_effects_show_counterfactual_plan_differences():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(DEFAULT_SENTENCE)
    revision = campaign.current_revision
    assert revision.agent_effects == []
    effects_response = service.get_agent_effects(campaign.campaign_id)
    assert effects_response.revision_id == revision.revision_id
    effects = {effect.agent: effect for effect in effects_response.agent_effects}
    assert set(effects) == {"trend_scout", "influencer_intel", "campaign_auditor"}
    for effect in effects.values():
        assert effect.label
        assert effect.without_agent_assumption
        assert effect.summary
        assert effect.summary.startswith("Without ") or not effect.feasible
        if effect.feasible:
            assert effect.added_count == len(effect.creators_added_without_agent)
            assert effect.dropped_count == len(effect.creators_dropped_without_agent)
            assert effect.spend_shifted_inr >= 0
            assert "SIMULATED" in effect.summary or "unchanged" in effect.summary
    intel = effects["influencer_intel"]
    assert intel.summary.startswith("Without Influencer Intel")
    assert intel.added_count > 0 or intel.dropped_count > 0
    assert intel.spend_shifted_inr > 0
    assert intel.allocation_changes
    assert all(
        {"creator_id", "with_agent_inr", "without_agent_inr"} <= set(change)
        for change in intel.allocation_changes
    )
    assert "subscriber" in intel.without_agent_assumption.lower()


def test_every_recommendation_has_why_range_history_risk_and_falsifier():
    service = CampaignService(predictor=DummyPredictor())
    revision = service.create_campaign(DEFAULT_SENTENCE).current_revision
    assert revision.items
    for item in revision.items:
        rec = item.recommendation
        assert rec.why
        assert rec.predicted_range_low_views == item.lower_views
        assert rec.predicted_range_high_views == item.upper_views
        assert "80%" in rec.predicted_range_text
        assert rec.earlier_posts == item.history.history_count
        assert str(item.history.history_count) in rec.earlier_posts_note
        assert rec.main_risk
        assert "lower bound" in rec.what_would_prove_it_wrong
        assert item.prediction.target_label in rec.predicted_range_text
    conflict_item = next(item for item in revision.items if item.conflict.active)
    assert "Disagreement rule" in conflict_item.recommendation.main_risk or (
        "override" in conflict_item.recommendation.main_risk.lower()
    )
    assert "not an accusation" in conflict_item.recommendation.main_risk.lower()


def test_rising_creator_requires_three_posts_and_high_views_for_followers():
    flagged = assess_rising_creator(
        {
            "history_count": 3,
            "history_avg_views_proxy": 6_000,
            "subscribers": 100_000,
        }
    )
    assert flagged.flagged is True
    assert flagged.supporting_posts == 3
    assert flagged.ratio_views_to_followers == pytest.approx(0.06)
    assert "3 earlier completed post(s)" in flagged.note
    assert "not a forecast or an accusation" in flagged.note

    too_few = assess_rising_creator(
        {
            "history_count": 2,
            "history_avg_views_proxy": 20_000,
            "subscribers": 100_000,
        }
    )
    assert too_few.flagged is False
    assert "Insufficient completed earlier posts (2)" in too_few.note

    below = assess_rising_creator(
        {
            "history_count": 10,
            "history_avg_views_proxy": 3_000,
            "subscribers": 100_000,
        }
    )
    assert below.flagged is False
    assert "below" in below.note.lower()

    service = CampaignService(predictor=DummyPredictor())
    revision = service.create_campaign(DEFAULT_SENTENCE).current_revision
    marked = [item for item in revision.items if item.rising_creator.flagged]
    assert marked
    assert all(item.rising_creator.supporting_posts >= 3 for item in marked)
    assert all(
        item.rising_creator.ratio_views_to_followers is not None
        and item.rising_creator.ratio_views_to_followers >= item.rising_creator.threshold_ratio
        for item in marked
    )


def test_go_live_is_assumed_or_parsed_and_warns_on_horizon_and_fading_topic():
    service = CampaignService(predictor=DummyPredictor())
    default = service.create_campaign(DEFAULT_SENTENCE)
    go_live = default.current_revision.go_live
    assert go_live.date == "2024-12-17"
    assert go_live.source == "assumed"
    assert "No go-live date was stated" in go_live.assumption_note
    assert go_live.forecast_window_start == "2024-12-11"
    assert go_live.forecast_window_end == "2024-12-24"
    assert go_live.warnings == []

    beyond = service.create_campaign(
        "Plan a YouTube campaign with ₹10 lakh. Go live on 2024-12-30."
    )
    beyond_rev = beyond.current_revision
    assert beyond_rev.go_live.date == "2024-12-30"
    assert beyond_rev.go_live.source == "manager"
    assert any("beyond the 14-day" in warning for warning in beyond_rev.go_live.warnings)

    refined = service.refine_campaign(default.campaign_id, "Go live on 2025-01-15.")
    assert refined.current_revision.go_live.date == "2025-01-15"
    assert refined.current_revision.go_live.source == "manager"
    assert any(
        "beyond the 14-day" in warning for warning in refined.current_revision.go_live.warnings
    )

    low_data = service.create_campaign(
        "Plan a YouTube campaign for student life with ₹10 lakh, go live on 2024-12-17."
    )
    low_data_rev = low_data.current_revision
    assert "student life" in low_data_rev.constraints.campaign_topics
    assert not any("declining" in warning for warning in low_data_rev.go_live.warnings)
    low_data_items = [item for item in low_data_rev.items if item.primary_topic == "student life"]
    assert low_data_items
    for item in low_data_items:
        assert item.trend.direction == "not_enough_data"
        assert item.trend.data_sufficient is False
        assert item.trend_priority_multiplier == 1.0
        assert item.trend.go_live_warning is None
        assert item.conflict.active is False
    assessment = next(
        item for item in low_data_rev.go_live.timing_assessments if item.topic_key == "student life"
    )
    assert assessment.timing_status == "not_enough_data"
    assert assessment.warning is None

    direct = build_go_live_warning(
        TrendOut(
            topic_key="study",
            topic_label="Study",
            matched=True,
            growth_pct_14d=-20.0,
            direction="declining",
        ),
        go_live_date=date(2024, 12, 17),
        horizon_end=date(2024, 12, 24),
        forecast_dates=[
            "2024-12-11",
            "2024-12-12",
            "2024-12-13",
            "2024-12-14",
            "2024-12-15",
            "2024-12-16",
            "2024-12-17",
        ],
        forecast_views=[200.0, 190.0, 180.0, 170.0, 160.0, 155.0, 150.0],
    )
    assert direct is not None and "declining" in direct


def test_override_conflict_api_requires_explicit_confirmation():
    client = TestClient(app)
    created = client.post("/api/campaigns", json={"sentence": DEFAULT_SENTENCE})
    assert created.status_code == 200
    payload = created.json()
    campaign_id = payload["campaign_id"]
    conflict_item = next(
        item for item in payload["current_revision"]["items"] if item["conflict"]["active"]
    )
    creator_id = conflict_item["creator_id"]
    previous_version = payload["current_revision"]["version"]

    refused = client.post(
        f"/api/campaigns/{campaign_id}/conflicts/{creator_id}/override",
        json={"confirm": False},
    )
    assert refused.status_code == 400
    assert "confirmation" in refused.json()["detail"].lower()

    confirmed = client.post(
        f"/api/campaigns/{campaign_id}/conflicts/{creator_id}/override",
        json={"confirm": True},
    )
    assert confirmed.status_code == 200
    updated = confirmed.json()["current_revision"]
    assert updated["version"] == previous_version + 1
    updated_item = next(item for item in updated["items"] if item["creator_id"] == creator_id)
    assert updated_item["conflict"]["override_applied"] is True
    assert updated_item["conflict"]["spend_cap_enforced"] is False
    assert updated_item["conflict"]["effective_spend_cap_inr"] is None
    assert updated_item["conflict"]["spend_cap_inr"] == conflict_item["conflict"]["spend_cap_inr"]
    assert updated_item["conflict"]["evidence"] == conflict_item["conflict"]["evidence"]
    assert "Verify before paying" in updated_item["conflict"]["message"]


def test_conflict_hold_cap_is_zero_and_blocks_until_override():
    for budget in (15_000, 25_000, 99_999, 200_000, 1_000_000, 123_457, 0):
        assert conflict_spend_cap_inr(budget) == 0.0

    held = [
        OptimizerCandidate("A", 2_000, 1_000.0, 1.0, spend_cap_inr=0.0),
        OptimizerCandidate("B", 1_000, 500.0, 1.0),
    ]
    result = solve_campaign(held, 100_000)
    assert "A" in result.blocked_ids
    assert "A" not in result.selected_ids
    assert "B" in result.selected_ids

    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(
        "Plan a YouTube campaign for an AI productivity app with a budget of ₹99,999."
    )
    revision = campaign.current_revision
    conflicts = [item for item in revision.items if item.conflict.active]
    assert conflicts
    for item in conflicts:
        assert item.conflict.spend_cap_inr == 0.0
        if item.conflict.spend_cap_enforced:
            assert item.conflict.effective_spend_cap_inr == 0.0
            assert item.selected is False
        else:
            assert item.conflict.effective_spend_cap_inr is None

    client = TestClient(app)
    response = client.post("/api/campaigns", json={"sentence": DEFAULT_SENTENCE})
    assert response.status_code == 200
    payload = response.json()
    api_conflicts = [
        item["conflict"]
        for item in payload["current_revision"]["items"]
        if item["conflict"]["active"]
    ]
    assert api_conflicts
    for conflict in api_conflicts:
        assert conflict["spend_cap_inr"] == 0.0
        if conflict["spend_cap_enforced"]:
            assert conflict["effective_spend_cap_inr"] == 0.0
    resolutions = payload["agents"]["campaign_auditor"]["conflict_resolutions"]
    assert resolutions
    for conflict in resolutions:
        assert conflict["spend_cap_inr"] == 0.0
        if conflict["spend_cap_enforced"]:
            assert conflict["effective_spend_cap_inr"] == 0.0


def test_go_live_timing_assessment_distinguishes_forecast_paths():
    rising = TrendOut(
        topic_key="study",
        topic_label="Study",
        matched=True,
        growth_pct_14d=36.0,
        direction="rising",
    )
    rising_assessment = assess_go_live_timing(
        rising,
        go_live_date=date(2024, 12, 14),
        horizon_end=date(2024, 12, 24),
        forecast_dates=["2024-12-11", "2024-12-12", "2024-12-13", "2024-12-14"],
        forecast_views=[100.0, 102.0, 105.0, 110.0],
    )
    assert rising_assessment.timing_status == "rising_into_go_live"
    assert rising_assessment.warning is None
    assert any("Daily forecast path" in line for line in rising_assessment.evidence)
    assert any("proxy only" in line for line in rising_assessment.evidence)

    declining = TrendOut(
        topic_key="student life",
        topic_label="Student life",
        matched=True,
        growth_pct_14d=-20.0,
        direction="declining",
    )
    declining_assessment = assess_go_live_timing(
        declining,
        go_live_date=date(2024, 12, 14),
        horizon_end=date(2024, 12, 24),
        forecast_dates=["2024-12-11", "2024-12-12", "2024-12-13", "2024-12-14"],
        forecast_views=[200.0, 190.0, 170.0, 150.0],
    )
    assert declining_assessment.timing_status == "declining_before_go_live"
    assert declining_assessment.warning is not None
    assert "declining" in declining_assessment.warning.lower()
    assert "proxy only" in declining_assessment.warning.lower()

    fading = TrendOut(
        topic_key="tech",
        topic_label="Technology & AI",
        matched=True,
        growth_pct_14d=12.0,
        direction="rising",
    )
    fading_assessment = assess_go_live_timing(
        fading,
        go_live_date=date(2024, 12, 14),
        horizon_end=date(2024, 12, 24),
        forecast_dates=["2024-12-11", "2024-12-12", "2024-12-13", "2024-12-14"],
        forecast_views=[100.0, 200.0, 190.0, 180.0],
    )
    assert fading_assessment.timing_status == "fading_before_go_live"
    assert fading_assessment.warning is not None
    assert "peaks" in fading_assessment.warning.lower()
    assert "fading" in fading_assessment.warning.lower()

    overall_declining_but_path_up = assess_go_live_timing(
        declining,
        go_live_date=date(2024, 12, 14),
        horizon_end=date(2024, 12, 24),
        forecast_dates=["2024-12-11", "2024-12-12", "2024-12-13", "2024-12-14"],
        forecast_views=[100.0, 102.0, 104.0, 108.0],
    )
    assert overall_declining_but_path_up.timing_status == "rising_into_go_live"
    assert overall_declining_but_path_up.warning is not None
    assert "overall 14-day forecast" in overall_declining_but_path_up.warning.lower()


def test_go_live_timing_beyond_horizon_and_missing_forecast_are_qualified():
    trend = TrendOut(
        topic_key="study",
        topic_label="Study",
        matched=True,
        growth_pct_14d=36.0,
        direction="rising",
    )
    beyond = assess_go_live_timing(
        trend,
        go_live_date=date(2024, 12, 30),
        horizon_end=date(2024, 12, 24),
        forecast_dates=["2024-12-11", "2024-12-12"],
        forecast_views=[100.0, 105.0],
    )
    assert beyond.timing_status == "beyond_horizon"
    assert beyond.warning is not None
    assert "beyond the 14-day" in beyond.warning
    assert "not forecast" in beyond.warning
    assert any("no claim is made" in line for line in beyond.evidence)
    assert all(
        "2024-12-30" not in line or "after the forecast horizon" in line for line in beyond.evidence
    )

    missing = assess_go_live_timing(
        trend,
        go_live_date=date(2024, 12, 17),
        horizon_end=date(2024, 12, 24),
        forecast_dates=[],
        forecast_views=[],
    )
    assert missing.timing_status == "insufficient_forecast_data"
    assert missing.forecast_available is False
    assert missing.warning is not None
    assert "unavailable or insufficient" in missing.warning
    assert "unverified" in missing.warning
    assert "no date-specific" in missing.warning

    short_path = assess_go_live_timing(
        trend,
        go_live_date=date(2024, 12, 17),
        horizon_end=date(2024, 12, 24),
        forecast_dates=["2024-12-11", "2024-12-12"],
        forecast_views=[100.0, 105.0],
    )
    assert short_path.timing_status == "insufficient_forecast_data"
    assert short_path.forecast_available is False
    assert short_path.warning is not None
    assert "insufficient to cover go-live" in short_path.warning


def test_missing_daily_forecast_in_trend_data_produces_qualified_warning(monkeypatch):
    forecasts = deepcopy(trend_scout._load_forecasts())
    for entry in forecasts:
        if entry["key"] == "tech":
            entry["forecast_available"] = False
            entry["forecast_dates"] = []
            entry["forecast_views"] = []
    monkeypatch.setattr(trend_scout, "_load_forecasts", lambda: forecasts)
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(
        DEFAULT_SENTENCE.replace("₹10 lakh", "₹10 lakh, go live on 2024-12-17")
    )
    go_live = campaign.current_revision.go_live
    assessment = next(item for item in go_live.timing_assessments if item.topic_key == "tech")
    assert assessment.timing_status == "insufficient_forecast_data"
    assert assessment.forecast_available is False
    assert assessment.warning is not None
    assert any("unavailable or insufficient" in warning for warning in go_live.warnings)
    assert assessment.evidence


def test_unchanged_agent_effect_is_reported_honestly(monkeypatch):
    class DummyResult:
        def __init__(self) -> None:
            self.selected_ids = ["CP-001"]
            self.allocations_inr = {"CP-001": 10_000.0}

    monkeypatch.setattr(campaign_service, "solve_campaign", lambda *a, **k: DummyResult())
    entries = [
        {
            "creator_id": "CP-001",
            "price": 10_000.0,
            "predicted_views": 5_000.0,
            "subscribers": 100_000,
            "brand_boost": 1.2,
            "preferred_boost": 1.0,
            "trend_multiplier": 1.1,
            "priority_weight": 1.32,
            "mandatory": False,
            "excluded": False,
            "relevant": True,
            "effective_spend_cap": None,
        }
    ]
    effects = _build_agent_effects(entries, DummyResult(), simple_parsed_intent())
    assert len(effects) == 3
    for effect in effects:
        assert effect.feasible is True
        assert effect.added_count == 0
        assert effect.dropped_count == 0
        assert effect.spend_shifted_inr == 0.0
        assert "would be unchanged" in effect.summary


def simple_parsed_intent():
    from app.schemas.campaign import ParsedIntent

    return ParsedIntent(
        original_sentence="test",
        budget_inr=100_000,
        brief={"budget_inr": 100_000},
    )
