from datetime import date

from app.schemas.campaign import ParsedIntent
from app.services import llm
from app.services.campaign_service import CampaignService, _build_agent_effects
from app.services.catalog import list_creators
from app.services.intent_parser import extract_go_live_date, extract_go_live_date_details
from app.services.predictor import DummyPredictor
from app.services.trend_scout import (
    assess_go_live_timing,
    match_creator_to_trend,
    trend_effect_applicable,
    trend_priority_multiplier,
)

DEFAULT_SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education and technology."
)
SAVINGS_SENTENCE = (
    "Plan a YouTube campaign for a savings account campaign with a budget of ₹10 lakh, "
    "prioritising finance."
)


def test_conflict_hold_blocks_until_override_and_include_explains_hold():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(DEFAULT_SENTENCE)
    held = [item for item in campaign.current_revision.items if item.conflict.active]
    assert held
    held_item = next(item for item in held if item.primary_topic == "tech")
    assert held_item.conflict.spend_cap_inr == 0.0
    assert held_item.conflict.effective_spend_cap_inr == 0.0
    assert held_item.conflict.spend_cap_enforced is True
    assert held_item.selected is False
    assert held_item.selection_status == "blocked_by_conflict_cap"
    assert held_item.allocation_inr == 0.0
    assert "held out" in held_item.status_reason.lower()
    assert "verify before paying" in held_item.status_reason.lower()

    why_not = next(
        entry
        for entry in campaign.current_revision.explanations.why_not
        if entry.creator_id == held_item.creator_id
    )
    assert why_not.conflict_verify is True
    assert "verify before paying" in why_not.reason.lower()

    creator_id = held_item.creator_id
    included = service.refine_campaign(campaign.campaign_id, f"Include {creator_id}.")
    assert included.current_revision.version == campaign.current_revision.version
    assert included.assistant_response is not None
    assert included.assistant_response.route == "answer_question"
    message = included.assistant_response.message
    assert creator_id in message
    assert "held out" in message.lower()
    assert "₹0" in message
    assert "human review" in message.lower()
    understood = included.assistant_response.understood
    assert creator_id in understood
    assert "asked to include" in understood.lower()
    assert "asked a question" not in understood.lower()

    overridden = service.override_conflict(campaign.campaign_id, creator_id, True)
    overridden_item = next(
        item for item in overridden.current_revision.items if item.creator_id == creator_id
    )
    assert overridden_item.conflict.override_applied is True
    assert overridden_item.conflict.spend_cap_enforced is False
    assert overridden_item.conflict.effective_spend_cap_inr is None
    assert overridden_item.selection_status != "blocked_by_conflict_cap"
    if overridden_item.selected:
        assert "override" in overridden_item.status_reason.lower()
    else:
        reason = next(
            entry
            for entry in overridden.current_revision.explanations.why_not
            if entry.creator_id == creator_id
        ).reason
        assert "override" in reason.lower()
        assert "still not selected" in reason.lower()


def test_exact_include_and_exclude_commands_make_no_llm_calls(monkeypatch):
    calls: list[str] = []

    def fake_interpret(*args, **kwargs):
        calls.append("interpret")
        return None

    def fake_compose(*args, **kwargs):
        calls.append("compose")
        return None

    monkeypatch.setattr(llm, "llm_interpret_message", fake_interpret)
    monkeypatch.setattr(llm, "llm_compose_answer", fake_compose)

    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(DEFAULT_SENTENCE)
    selected_id = campaign.current_revision.selected_creator_ids[0]
    excluded = service.refine_campaign(campaign.campaign_id, f"Exclude {selected_id}.")
    assert excluded.current_revision.version == 2
    excluded_item = next(
        item for item in excluded.current_revision.items if item.creator_id == selected_id
    )
    assert excluded_item.selection_status == "excluded"
    assert excluded.assistant_response is not None
    assert excluded.assistant_response.source == "fallback"
    assert excluded.assistant_response.understanding_source == "fallback"

    fresh = service.create_campaign(DEFAULT_SENTENCE)
    budget = fresh.current_revision.budget_inr
    share = fresh.current_revision.constraints.max_budget_share_per_creator
    include_item = next(
        item
        for item in fresh.current_revision.items
        if not item.selected
        and not item.conflict.active
        and item.selection_status != "excluded"
        and item.simulated_price_inr <= budget * share
    )
    included = service.refine_campaign(fresh.campaign_id, f"Include {include_item.creator_id}.")
    assert included.current_revision.version == 2
    updated_item = next(
        item
        for item in included.current_revision.items
        if item.creator_id == include_item.creator_id
    )
    assert updated_item.selected is True
    assert included.assistant_response is not None
    assert included.assistant_response.source == "fallback"
    assert included.assistant_response.understanding_source == "fallback"
    assert calls == []


def test_include_undoes_manager_avoid_exclusion():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(DEFAULT_SENTENCE)
    excluded = service.refine_campaign(campaign.campaign_id, "No gaming creators.")
    gaming_item = next(
        item
        for item in excluded.current_revision.items
        if item.selection_status == "excluded"
        and "avoid constraint" in item.status_reason
        and not item.conflict.active
    )
    included = service.refine_campaign(campaign.campaign_id, f"Include {gaming_item.creator_id}.")
    updated = next(
        item
        for item in included.current_revision.items
        if item.creator_id == gaming_item.creator_id
    )
    assert updated.selected is True
    assert updated.selection_status == "selected"
    assert "Mandatory inclusion" in updated.status_reason


def test_counterfactuals_without_trend_or_auditor_do_not_apply_conflict_hold():
    class MainResult:
        def __init__(self) -> None:
            self.selected_ids = ["CP-OPEN"]
            self.allocations_inr = {"CP-OPEN": 10_000.0}

    entries = [
        {
            "creator_id": "CP-HELD",
            "price": 10_000.0,
            "predicted_views": 100_000.0,
            "subscribers": 100_000,
            "brand_boost": 1.0,
            "preferred_boost": 1.0,
            "trend_multiplier": 1.1,
            "priority_weight": 1.1,
            "mandatory": False,
            "excluded": False,
            "relevant": True,
            "effective_spend_cap": 0.0,
        },
        {
            "creator_id": "CP-OPEN",
            "price": 10_000.0,
            "predicted_views": 1_000.0,
            "subscribers": 100_000,
            "brand_boost": 1.0,
            "preferred_boost": 1.0,
            "trend_multiplier": 1.0,
            "priority_weight": 1.0,
            "mandatory": False,
            "excluded": False,
            "relevant": True,
            "effective_spend_cap": None,
        },
    ]
    parsed = ParsedIntent(
        original_sentence="test",
        budget_inr=100_000,
        brief={"budget_inr": 100_000},
    )
    effects = {
        effect.agent: effect for effect in _build_agent_effects(entries, MainResult(), parsed)
    }
    assert "CP-HELD" not in effects["influencer_intel"].creators_added_without_agent
    assert "CP-HELD" in effects["trend_scout"].creators_added_without_agent
    assert "CP-HELD" in effects["campaign_auditor"].creators_added_without_agent


def test_low_data_and_other_topics_are_neutral_without_warnings_or_conflicts():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(
        "Plan a YouTube campaign for student life with ₹10 lakh, go live on 2024-12-17."
    )
    report = {topic["topic_key"]: topic for topic in campaign.agents.trend_scout["topics"]}
    student = report["student life"]
    assert student["direction"] == "not_enough_data"
    assert student["data_sufficient"] is False
    assert student["median_daily_views"] < 100
    assert student["growth_pct_14d"] == 0.0
    other = report["other"]
    assert other["data_sufficient"] is False

    creators = list_creators()
    student_creator = next(
        creator for creator in creators if creator["primary_topic"] == "student life"
    )
    other_creator = next(creator for creator in creators if creator["primary_topic"] == "other")
    student_trend = match_creator_to_trend(student_creator)
    other_trend = match_creator_to_trend(other_creator)
    assert student_trend.direction == "not_enough_data"
    assert student_trend.data_sufficient is False
    assert trend_effect_applicable(student_trend) is False
    assert trend_priority_multiplier(student_trend) == 1.0
    assert other_trend.matched is False
    assert trend_effect_applicable(other_trend) is False
    assert trend_priority_multiplier(other_trend) == 1.0

    student_assessment = assess_go_live_timing(
        student_trend,
        go_live_date=date(2024, 12, 17),
        horizon_end=date(2024, 12, 24),
    )
    assert student_assessment.timing_status == "not_enough_data"
    assert student_assessment.warning is None
    other_assessment = assess_go_live_timing(
        other_trend,
        go_live_date=date(2024, 12, 17),
        horizon_end=date(2024, 12, 24),
    )
    assert other_assessment.timing_status == "not_applicable"
    assert other_assessment.warning is None

    low_data_items = [
        item for item in campaign.current_revision.items if item.primary_topic == "student life"
    ]
    assert low_data_items
    for item in low_data_items:
        assert item.trend.direction == "not_enough_data"
        assert item.trend_priority_multiplier == 1.0
        assert item.trend.go_live_warning is None
        assert item.conflict.active is False
    assert not any(
        "student life" in warning for warning in campaign.current_revision.go_live.warnings
    )
    for item in campaign.current_revision.items:
        if item.primary_topic == "other":
            assert item.trend_priority_multiplier == 1.0
            assert item.conflict.active is False


def test_go_live_date_formats_inferred_year_unreadable_and_negation():
    reference = date(2024, 12, 10)
    assert extract_go_live_date("Go live on 15 January.") == date(2025, 1, 15)
    assert extract_go_live_date("Go live on 5th Jan 2025.") == date(2025, 1, 5)
    assert extract_go_live_date("Go live on 15/01/2025.", reference_date=reference) == date(
        2025, 1, 15
    )
    assert extract_go_live_date("Go live on 20 January.") == date(2025, 1, 20)
    assert extract_go_live_date("Go live on 10 December.", reference_date=reference) == date(
        2025, 12, 10
    )

    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(
        "Plan a YouTube campaign with ₹10 lakh. Go live on 15 January."
    )
    assert campaign.current_revision.go_live.date == "2025-01-15"
    assert campaign.current_revision.go_live.source == "manager"
    for sentence, expected in (
        ("Go live on 5th Jan 2025.", "2025-01-05"),
        ("Go live on 15/01/2025.", "2025-01-15"),
        ("Go live on 20 January.", "2025-01-20"),
    ):
        refined = service.refine_campaign(campaign.campaign_id, sentence)
        assert refined.current_revision.go_live.date == expected
        assert refined.current_revision.go_live.source == "manager"

    unreadable = service.create_campaign(
        "Plan a YouTube campaign with ₹10 lakh. Go live on 31/02/2025."
    )
    assert unreadable.parsed.brief.go_live_date is None
    assert unreadable.parsed.brief.go_live_date_issue
    assert unreadable.current_revision.go_live.source == "assumed"
    note = unreadable.current_revision.go_live.assumption_note
    assert "No go-live date was stated" not in note
    assert "could not be read" in note.lower()
    assert any(
        "could not be read" in warning.lower()
        for warning in unreadable.current_revision.go_live.warnings
    )

    preserved = service.refine_campaign(campaign.campaign_id, "Go live on 31/02/2025.")
    assert preserved.current_revision.go_live.date == "2025-01-20"
    assert preserved.current_revision.go_live.source == "manager"
    assert preserved.parsed.brief.go_live_date_issue
    assert "could not be read" in preserved.current_revision.go_live.assumption_note.lower()

    assert extract_go_live_date("Don't go live on 15 January.") is None
    assert extract_go_live_date_details("Don't go live on 15 January.") == (None, None)
    negated = service.create_campaign(
        "Plan a YouTube campaign with ₹10 lakh. Don't go live on 15 January."
    )
    assert negated.parsed.brief.go_live_date is None
    assert negated.parsed.brief.go_live_date_issue is None
    assert negated.current_revision.go_live.source == "assumed"
    negated_refine = service.refine_campaign(campaign.campaign_id, "Don't go live on 20 February.")
    assert negated_refine.current_revision.go_live.date == "2025-01-20"


def test_conflicts_only_for_creators_relevant_to_campaign():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(SAVINGS_SENTENCE)
    revision = campaign.current_revision
    topics = set(revision.constraints.campaign_topics)
    assert topics == {"finance"}
    items = {item.creator_id: item for item in revision.items}
    nonrelevant_flagged_rising = [
        item
        for item in revision.items
        if item.primary_topic not in topics
        and item.auditor.review_required
        and item.trend.direction == "rising"
    ]
    assert nonrelevant_flagged_rising
    for item in nonrelevant_flagged_rising:
        assert item.conflict.active is False
        assert item.conflict.spend_cap_inr is None
    for item in revision.items:
        if item.conflict.active:
            assert (
                item.primary_topic in topics
                or item.creator_id in revision.constraints.included_creators
            )
    auditor = campaign.agents.campaign_auditor
    conflict_ids = {entry["creator_id"] for entry in auditor["conflict_resolutions"]}
    flagged_ids = {entry["creator_id"] for entry in auditor["flagged_creators"]}
    relevant_ids = {item.creator_id for item in revision.items if item.primary_topic in topics}
    assert conflict_ids <= relevant_ids
    assert flagged_ids <= relevant_ids
    assert not any(item.creator_id in flagged_ids for item in nonrelevant_flagged_rising)
    for entry in revision.explanations.why_not:
        if entry.conflict_verify:
            assert items[entry.creator_id].primary_topic in topics
