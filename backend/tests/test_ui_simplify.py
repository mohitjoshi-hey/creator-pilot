import logging
from pathlib import Path

from app.agents import campaign_auditor
from app.core.formatting import (
    example_allowances,
    examples_phrase,
    format_inr,
    format_number,
    format_views,
)
from app.services import predictor
from app.services.campaign_service import CampaignService
from app.services.catalog import list_creators
from app.services.predictor import DummyPredictor

AI_APP_SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education and technology."
)


def test_indian_currency_grouping_for_all_plan_amounts():
    assert format_inr(400_000) == "₹4,00,000"
    assert format_inr(1_000_000) == "₹10,00,000"
    assert format_inr(99_999) == "₹99,999"
    assert format_inr(1_250_000) == "₹12,50,000"
    assert format_inr(-200_000) == "−₹2,00,000"
    assert format_views(11_717_944) == "1,17,17,944"
    assert format_views(425_613.8) == "4,25,614"
    assert format_number(12_345_678.9, 1) == "1,23,45,678.9"

    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(AI_APP_SENTENCE)
    refined = service.refine_campaign(campaign.campaign_id, "Reduce budget to ₹6 lakh.")
    message = refined.assistant_response.message
    assert "₹6,00,000" in message
    assert "₹600,000" not in message


def test_audit_flags_use_plain_headlines_with_indian_grouping():
    audit = campaign_auditor.audit_creator(
        {
            "id": "CP-TEST",
            "category_name": "Education",
            "tags": ["education"],
            "audit_metrics": {
                "median_growth_ratio_d0_to_d6": 100.0,
                "max_day_over_day_jump": 3_534.0,
                "median_day_completeness_0_to_6": 0.69,
                "test_window_videos": 1,
            },
        },
        ["education"],
    )
    assert audit.flags[0] == (
        "Views jumped 3,534x in a day. Flagged for human review; not an accusation."
    )
    assert audit.flags[1] == (
        "Daily view data is incomplete (69% of days 0-6 present). "
        "Flagged for human review; not an accusation."
    )


def test_omitted_item_counts_always_pair_with_examples():
    assert example_allowances([10, 4, 0], 5) == [4, 1, 0]
    assert examples_phrase(3, ["CP-001", "CP-002", "CP-003"]) == "examples: CP-001, CP-002, CP-003"
    assert "2 examples shown: CP-001, CP-002 (8 more not listed)" == examples_phrase(
        10, ["CP-001", "CP-002"]
    )

    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(AI_APP_SENTENCE)
    changed = service.refine_campaign(campaign.campaign_id, "Reduce budget to ₹6 lakh.")
    message = changed.assistant_response.message
    summary = changed.current_revision.explanations.what_was_given_up.summary
    for text in (message, summary):
        assert "more not listed" in text
        assert "examples" in text or "example shown" in text
        assert "not listed" not in text.replace("more not listed", "")


def test_user_facing_text_avoids_internal_candidate_label():
    predictor_source = Path(predictor.__file__).read_text()
    assert "Candidate B" not in predictor_source
    assert "fixed-age YouTube dataset" in predictor_source
    catalog = Path(__file__).resolve().parents[1] / "app" / "data" / "demo_creators.json"
    assert "Candidate B" not in catalog.read_text()


def test_brand_fit_caps_unsupported_category_metadata_and_explains():
    unsupported = {
        "id": "CP-AUTO",
        "category_name": "Autos & Vehicles",
        "tags": ["auto", "vehicles", "ev"],
        "primary_topic": "tech",
        "topic_confidence": 1.0,
        "history_count": 0,
        "audit_metrics": {},
    }
    supported = {
        "id": "CP-TECH",
        "category_name": "Science & Technology",
        "tags": ["technology", "software"],
        "primary_topic": "tech",
        "topic_confidence": 1.0,
        "history_count": 0,
        "audit_metrics": {},
    }
    unsupported_audit = campaign_auditor.audit_creator(
        unsupported, ["technology"], ["study", "tech"]
    )
    assert unsupported_audit.brand_relevance <= 0.65
    assert "category 'Autos & Vehicles' and tags do not indicate" in (
        unsupported_audit.brand_fit_reason
    )
    supported_audit = campaign_auditor.audit_creator(supported, ["technology"], ["study", "tech"])
    assert supported_audit.brand_relevance > unsupported_audit.brand_relevance
    assert "category/tags support" in supported_audit.brand_fit_reason
    # Catalog rows labelled tech inside Autos & Vehicles no longer score 91-100%.
    exact = [c for c in list_creators() if c["category_name"] == "Autos & Vehicles"]
    scores = [
        campaign_auditor.audit_creator(
            c, ["education", "technology"], ["study", "tech"]
        ).brand_relevance
        for c in exact
        if c["primary_topic"] in {"study", "tech"}
    ]
    assert scores and max(scores) <= 0.65


def test_no_topic_brief_still_plans_and_asks_one_question_that_updates_plan():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign("Plan a YouTube campaign with a budget of ₹10 lakh.")
    assert campaign.current_revision.items
    assert campaign.parsed.campaign_topics == []
    assert campaign.follow_up_question is not None
    assert campaign.follow_up_question.count("?") == 1
    assert "topic" in campaign.follow_up_question.lower()
    assert "no campaign topic matched" in campaign.follow_up_question.lower()
    clarified = service.refine_campaign(campaign.campaign_id, "education and technology")
    assert clarified.current_revision.version == 2
    assert clarified.parsed.campaign_topics == ["study", "tech"]
    assert clarified.current_revision.relevance_filter_applied is True
    assert clarified.follow_up_question is None
    assert clarified.assistant_response.route == "change_plan"
    assert clarified.assistant_response.changed


def test_initial_given_up_summary_points_to_campaign_history():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(AI_APP_SENTENCE)
    summary = campaign.current_revision.explanations.what_was_given_up.summary
    assert "top alternatives are in Campaign History" in summary
    assert "listed below" not in summary


def test_create_and_change_steps_are_timed(caplog):
    service = CampaignService(predictor=DummyPredictor())
    with caplog.at_level(logging.INFO, logger="app.services.campaign_service"):
        campaign = service.create_campaign(AI_APP_SENTENCE)
        service.refine_campaign(campaign.campaign_id, "Reduce budget to ₹6 lakh.")
    text = "\n".join(record.getMessage() for record in caplog.records)
    assert "campaign_timing action=create" in text
    for field in ("parse_ms=", "build_ms=", "solve_ms=", "plan_ms=", "persist_ms=", "total_ms="):
        assert field in text
    assert "campaign_timing action=change stage=interpret interpret_ms=" in text
    assert "campaign_timing action=change stage=apply apply_ms=" in text
    assert "campaign_timing action=change stage=commit reply_ms=" in text
    assert "persist_ms=" in text
    assert "campaign_timing action=change version=2" in text
