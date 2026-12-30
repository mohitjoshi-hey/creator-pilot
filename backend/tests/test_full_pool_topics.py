import time

from fastapi.testclient import TestClient

from app.main import app
from app.services.campaign_auditor import audit_creator
from app.services.campaign_service import CampaignService
from app.services.catalog import list_creators
from app.services.intent_parser import extract_creator_directives
from app.services.optimizer import OptimizerCandidate, solve_campaign
from app.services.predictor import DummyPredictor

SUNSCREEN_SENTENCE = "We are launching a sunscreen for college students and we have ₹10 lakh."
AI_APP_SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education and technology."
)


def test_sunscreen_and_ai_app_briefs_produce_clearly_different_plans():
    service = CampaignService(predictor=DummyPredictor())
    sunscreen = service.create_campaign(SUNSCREEN_SENTENCE)
    ai_app = service.create_campaign(AI_APP_SENTENCE)

    sunscreen_topics = set(sunscreen.current_revision.constraints.campaign_topics)
    ai_topics = set(ai_app.current_revision.constraints.campaign_topics)
    assert "skincare" in sunscreen_topics
    assert "tech" in ai_topics
    assert sunscreen_topics != ai_topics

    sunscreen_selected = [item for item in sunscreen.current_revision.items if item.selected]
    ai_selected = [item for item in ai_app.current_revision.items if item.selected]
    assert sunscreen_selected
    assert ai_selected
    assert all(item.primary_topic in sunscreen_topics for item in sunscreen_selected)
    assert all(item.primary_topic in ai_topics for item in ai_selected)
    assert set(sunscreen.current_revision.selected_creator_ids).isdisjoint(
        set(ai_app.current_revision.selected_creator_ids)
    )

    skincare_count = sum(
        1 for creator in list_creators() if creator.get("primary_topic") == "skincare"
    )
    skincare_warnings = [
        warning for warning in sunscreen.current_revision.shortage_warnings if "skincare" in warning
    ]
    if skincare_count < 5:
        assert any("Limited data" in warning for warning in skincare_warnings)
    else:
        assert not any("Limited data" in warning for warning in skincare_warnings)
    assert "skincare" in sunscreen.current_revision.topic_coverage


def test_plan_warns_when_a_topic_has_too_few_creators(monkeypatch):
    import app.services.campaign_service as campaign_service_module

    skincare_creators = [
        creator for creator in list_creators() if creator.get("primary_topic") == "skincare"
    ]
    assert len(skincare_creators) >= 3
    monkeypatch.setattr(campaign_service_module, "list_creators", lambda: skincare_creators[:3])
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(SUNSCREEN_SENTENCE)
    warnings = campaign.current_revision.shortage_warnings
    assert any("skincare" in warning and "Limited data" in warning for warning in warnings)


def test_plan_reports_pool_filter_counts_and_solve_time():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(AI_APP_SENTENCE)
    revision = campaign.current_revision
    pool_size = len(list_creators())

    assert revision.pool_size == pool_size
    assert revision.relevant_candidates + revision.filtered_out_by_relevance == pool_size
    assert 0 < revision.relevant_candidates < pool_size
    assert revision.filtered_out_by_relevance > 0
    assert revision.eligible_candidates <= revision.relevant_candidates
    assert revision.solve_time_ms >= 0
    assert revision.plan_time_ms >= revision.solve_time_ms
    assert "Pool size" in revision.coverage_note
    assert "filtered out by relevance" in revision.coverage_note
    assert "solve time" in revision.coverage_note
    assert revision.topic_coverage.keys() == set(revision.constraints.campaign_topics)


def test_optimizer_filters_relevance_and_enforces_share_and_min_creators():
    relevance = solve_campaign(
        [
            OptimizerCandidate("OFF", 1_000, 1_000_000.0, 1.0, relevant=False),
            OptimizerCandidate("ON", 1_000, 100.0, 1.0, relevant=True),
        ],
        100_000,
    )
    assert relevance.filtered_by_relevance_ids == ["OFF"]
    assert relevance.selected_ids == ["ON"]

    mandatory_off_topic = solve_campaign(
        [
            OptimizerCandidate("FORCED", 1_000, 10.0, 1.0, mandatory=True, relevant=False),
            OptimizerCandidate("ON", 1_000, 100.0, 1.0, relevant=True),
        ],
        100_000,
    )
    assert "FORCED" in mandatory_off_topic.selected_ids
    assert mandatory_off_topic.filtered_by_relevance_ids == []

    share = solve_campaign(
        [
            OptimizerCandidate("TOO_BIG", 30_000, 9_000.0, 1.0),
            OptimizerCandidate("FITS", 20_000, 1_000.0, 1.0),
        ],
        100_000,
        max_budget_share_per_creator=0.25,
        minimum_creators=1,
    )
    assert share.blocked_by_max_share_ids == ["TOO_BIG"]
    assert "TOO_BIG" not in share.selected_ids
    assert share.selected_ids == ["FITS"]

    minimum = solve_campaign(
        [
            OptimizerCandidate("ALMOST_ALL", 95_000, 10_000.0, 1.0),
            OptimizerCandidate("SMALL_A", 10_000, 2.0, 1.0),
            OptimizerCandidate("SMALL_B", 10_000, 2.0, 1.0),
        ],
        100_000,
        max_budget_share_per_creator=1.0,
        minimum_creators=2,
    )
    assert minimum.effective_minimum_creators == 2
    assert set(minimum.selected_ids) == {"SMALL_A", "SMALL_B"}


def test_auditor_returns_brand_fit_reason_flags_and_data_completeness():
    creator = {
        "id": "CP-TEST",
        "category_name": "Science & Technology",
        "tags": ["technology", "software"],
        "primary_topic": "tech",
        "topic_confidence": 0.8,
        "history_count": 2,
        "audit_metrics": {
            "median_growth_ratio_d0_to_d6": 50.0,
            "max_day_over_day_jump": 10.0,
            "median_day_completeness_0_to_6": 0.8,
            "test_window_videos": 2,
        },
    }
    audit = audit_creator(creator, ["technology"], ["tech"])
    assert audit.primary_topic == "tech"
    assert audit.brand_relevance > 0.5
    assert "tech" in audit.brand_fit_reason
    assert audit.brand_relevance_reasons
    assert audit.flags
    assert "not an accusation" in audit.flags[0].lower()
    assert 0.0 <= audit.data_completeness <= 1.0
    assert "days 0-6" in audit.data_completeness_note

    off_topic = dict(creator, primary_topic="gaming")
    off_audit = audit_creator(off_topic, ["technology"], ["tech"])
    assert off_audit.brand_relevance < audit.brand_relevance
    assert "outside campaign topic" in off_audit.brand_fit_reason


def test_things_to_avoid_removes_creators_and_records_matching_reason():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(AI_APP_SENTENCE)
    revised = service.refine_campaign(campaign.campaign_id, "No gaming creators.")

    revision = revised.current_revision
    assert "gaming" in revision.constraints.things_to_avoid
    assert revision.excluded_by_avoid > 0
    gaming_items = [item for item in revision.items if item.primary_topic == "gaming"]
    assert gaming_items
    for item in gaming_items:
        assert item.selection_status == "excluded"
        assert item.selected is False
        assert "gaming" in item.status_reason.lower()
        assert "matches 'gaming'" in item.status_reason.lower()
    assert "excluded by avoid rules" in revision.coverage_note


def test_editable_assumptions_update_plan_and_allocations():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(AI_APP_SENTENCE)
    revised = service.refine_campaign(
        campaign.campaign_id,
        "Set max share of budget per creator to 15% and minimum creators to 5.",
    )
    revision = revised.current_revision
    assert revision.version == 2
    assert revision.constraints.max_budget_share_per_creator == 0.15
    assert revision.constraints.minimum_creators == 5
    max_allowed = revision.budget_inr * 0.15
    assert all(
        item.allocation_inr <= max_allowed + 1e-6 for item in revision.items if item.selected
    )
    assert len(revision.selected_creator_ids) >= 5
    assert any(
        "Max share of budget per creator" in change for change in revised.assistant_response.changed
    )
    assert any("Minimum creators" in change for change in revised.assistant_response.changed)


def test_creator_id_parser_accepts_expanded_pool_ids():
    excluded, included, warnings = extract_creator_directives("exclude CP-2622, include CP-1234")
    assert excluded == ["CP-2622"]
    assert included == ["CP-1234"]
    assert warnings == []


def test_plan_api_returns_under_three_seconds(monkeypatch):
    monkeypatch.setattr(
        "app.services.intent_parser.llm.llm_parse_brief", lambda *args, **kwargs: None
    )
    client = TestClient(app)
    started = time.perf_counter()
    response = client.post("/api/campaigns", json={"sentence": AI_APP_SENTENCE})
    elapsed = time.perf_counter() - started

    assert response.status_code == 200
    assert elapsed < 3.0
    revision = response.json()["current_revision"]
    assert revision["pool_size"] == len(list_creators())
    assert "solve time" in revision["coverage_note"]
