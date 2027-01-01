import pytest

import app.services.campaign_service as campaign_service_module
from app.services.campaign_service import CampaignService
from app.services.optimizer import OptimizerCandidate, solve_campaign
from app.services.predictor import DummyPredictor

AI_APP_SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education and technology."
)
SUNSCREEN_SENTENCE = "We are launching a sunscreen for college students and we have ₹10 lakh."


def _creator(
    creator_id: str,
    category_name: str,
    tags: list[str],
    *,
    subscribers: int = 10_000,
    topic: str = "tech",
) -> dict:
    return {
        "id": creator_id,
        "category_id": 28,
        "category_name": category_name,
        "tags": tags,
        "primary_topic": topic,
        "topic_confidence": 1.0,
        "subscribers": subscribers,
        "median_duration_seconds": 300.0,
        "median_title_chars": 30.0,
        "median_title_words": 5.0,
        "history_count": 0,
        "history_avg_views_proxy": None,
        "history_recent_avg_views_proxy": None,
        "audit_metrics": {
            "median_growth_ratio_d0_to_d6": 1.0,
            "max_day_over_day_jump": 1.0,
            "median_day_completeness_0_to_6": 1.0,
            "test_window_videos": 1,
        },
    }


def test_optimizer_allows_unsupported_spend_up_to_30_percent():
    result = solve_campaign(
        [
            OptimizerCandidate("SUPPORTED", 700, 100.0, 1.0, supported_by_metadata=True),
            OptimizerCandidate("UNSUPPORTED", 300, 900.0, 1.0, supported_by_metadata=False),
        ],
        1_000,
        minimum_creators=1,
    )
    assert set(result.selected_ids) == {"SUPPORTED", "UNSUPPORTED"}
    assert result.supported_spend_share == pytest.approx(0.7)
    assert result.supported_spend_rule_met is True
    assert result.selected_unsupported_ids == ["UNSUPPORTED"]


def test_optimizer_does_not_break_70_percent_rule_for_higher_value_unsupported():
    result = solve_campaign(
        [
            OptimizerCandidate("SUPPORTED", 500, 100.0, 1.0, supported_by_metadata=True),
            OptimizerCandidate("UNSUPPORTED", 500, 1_000.0, 1.0, supported_by_metadata=False),
        ],
        1_000,
        minimum_creators=1,
    )
    assert result.selected_ids == ["SUPPORTED"]
    assert result.supported_spend_share == pytest.approx(1.0)
    assert result.supported_spend_rule_met is True
    assert result.selected_unsupported_ids == []


def test_optimizer_maximises_attainable_supported_share_below_70_percent():
    result = solve_campaign(
        [
            OptimizerCandidate("SUPPORTED", 100, 100.0, 1.0, supported_by_metadata=True),
            OptimizerCandidate(
                "UNSUPPORTED_CHEAP_LOW", 300, 10.0, 1.0, supported_by_metadata=False
            ),
            OptimizerCandidate(
                "UNSUPPORTED_CHEAP_HIGH", 300, 500.0, 1.0, supported_by_metadata=False
            ),
            OptimizerCandidate(
                "UNSUPPORTED_EXPENSIVE", 600, 1_000.0, 1.0, supported_by_metadata=False
            ),
        ],
        1_000,
        minimum_creators=2,
    )
    assert set(result.selected_ids) == {"SUPPORTED", "UNSUPPORTED_CHEAP_HIGH"}
    assert result.supported_spend_share == pytest.approx(0.25)
    assert result.supported_spend_rule_met is False
    assert result.selected_unsupported_ids == ["UNSUPPORTED_CHEAP_HIGH"]


def test_optimizer_falls_back_when_no_supported_creators_exist():
    result = solve_campaign(
        [
            OptimizerCandidate("UNSUPPORTED_LOW", 300, 10.0, 1.0, supported_by_metadata=False),
            OptimizerCandidate("UNSUPPORTED_HIGH", 300, 500.0, 1.0, supported_by_metadata=False),
        ],
        1_000,
        minimum_creators=1,
    )
    assert set(result.selected_ids) == {"UNSUPPORTED_LOW", "UNSUPPORTED_HIGH"}
    assert result.supported_spend_share == pytest.approx(0.0)
    assert result.supported_spend_rule_met is False


def test_fallback_creator_explains_category_tags_and_supported_spend_target(monkeypatch):
    supported = _creator(
        "CP-SUPPORTED", "Science & Technology", ["science", "technology", "ai", "software"]
    )
    unsupported_high = _creator("CP-FALLBACK-A", "Gaming", ["gaming", "games"], subscribers=20_000)
    unsupported_low = _creator("CP-FALLBACK-B", "Comedy", ["comedy"], subscribers=15_000)
    monkeypatch.setattr(
        campaign_service_module,
        "list_creators",
        lambda: [supported, unsupported_high, unsupported_low],
    )
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(AI_APP_SENTENCE)
    revision = campaign.current_revision
    items = {item.creator_id: item for item in revision.items}

    assert set(revision.selected_creator_ids) == {
        "CP-SUPPORTED",
        "CP-FALLBACK-A",
        "CP-FALLBACK-B",
    }
    assert revision.supported_spend_rule_met is False
    assert revision.supported_spend_share < 0.7
    assert items["CP-SUPPORTED"].supported_by_metadata is True
    assert "Chosen only because" not in items["CP-SUPPORTED"].status_reason
    for fallback_id in ("CP-FALLBACK-A", "CP-FALLBACK-B"):
        item = items[fallback_id]
        assert item.supported_by_metadata is False
        assert "Chosen only because" in item.status_reason
        assert "cannot reach the 70% supported-spend target" in item.status_reason
        assert "category" in item.status_reason and "tags" in item.status_reason
        assert "Chosen only because" in item.recommendation.why
    assert any(
        "below the 70% target" in warning and "highest supported-spend share" in warning
        for warning in revision.shortage_warnings
    )


def test_real_briefs_meet_70_percent_supported_spend_rule_and_mark_unsupported():
    service = CampaignService(predictor=DummyPredictor())
    for sentence in (SUNSCREEN_SENTENCE, AI_APP_SENTENCE):
        campaign = service.create_campaign(sentence)
        revision = campaign.current_revision
        selected = [item for item in revision.items if item.selected]
        assert selected
        assert revision.supported_spend_rule_met is True
        assert revision.supported_spend_share >= 0.7 - 1e-9
        total = sum(item.allocation_inr for item in selected)
        supported_spend = sum(
            item.allocation_inr for item in selected if item.supported_by_metadata
        )
        assert revision.supported_spend_share == pytest.approx(supported_spend / total, abs=1e-4)
        for item in selected:
            if item.supported_by_metadata:
                assert "category/tags support" in item.auditor.brand_fit_reason
            else:
                assert "allowed unsupported-spend remainder" in item.status_reason
                assert "Verify relevance before paying" in item.status_reason
