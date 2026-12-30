from app.services.campaign_auditor import audit_creator
from app.services.campaign_service import CampaignService
from app.services.influencer_intel import compare_with_history
from app.services.predictor import DummyPredictor

DEFAULT_SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education and technology."
)


def test_conflict_resolution_holds_creator_at_zero_without_accusation():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(DEFAULT_SENTENCE)
    conflicts = [item for item in campaign.current_revision.items if item.conflict.active]
    assert conflicts, "Expected at least one rising-topic + auditor-flag conflict"
    for item in conflicts:
        assert item.conflict.verify_before_paying is True
        assert item.conflict.spend_cap_inr == 0.0
        assert item.conflict.message is not None
        assert "Verify before paying" in item.conflict.message
        assert "not an accusation" in item.conflict.message.lower()
        if not item.conflict.override_applied:
            assert item.conflict.spend_cap_enforced is True
            assert item.conflict.effective_spend_cap_inr == 0.0
            assert item.selected is False
            assert item.selection_status == "blocked_by_conflict_cap"
            assert item.allocation_inr == 0.0


def test_auditor_flags_are_review_only_and_brand_relevance_scored():
    flagged = {
        "id": "CP-TEST",
        "category_name": "Education",
        "tags": ["education", "howto"],
        "audit_metrics": {
            "median_growth_ratio_d0_to_d6": 100.0,
            "max_day_over_day_jump": 12.0,
            "median_day_completeness_0_to_6": 0.5,
            "test_window_videos": 1,
        },
    }
    audit = audit_creator(flagged, ["education"])
    assert audit.review_required is True
    assert audit.flags
    assert (
        "not an accusation" in audit.flags[0].lower()
        or "not an accusation" in audit.assessment.lower()
    )
    assert audit.brand_relevance > 0.5
    assert audit.content_classification.startswith("Education")


def test_history_comparison_handles_insufficient_history():
    creator = {"history_count": 0, "history_avg_views_proxy": None}
    prediction = DummyPredictor().predict(
        {"id": "CP-TEST", "subscribers": 100_000, "category_id": 27}
    )
    comparison = compare_with_history(creator, prediction)
    assert comparison.sufficient_history is False
    assert "Insufficient creator history" in comparison.comparison


def test_revisions_explanations_and_approval():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(DEFAULT_SENTENCE)
    revision = campaign.current_revision
    assert revision.budget_inr == 1_000_000
    assert revision.pricing_label == "SIMULATED"
    assert revision.explanations.why_not
    assert revision.explanations.what_was_given_up.summary
    assert any("SIMULATED" in text for text in revision.explanations.what_could_prove_this_wrong)
    assert any(
        "APPROXIMATE day-7" in text or "DUMMY" in text
        for text in revision.explanations.what_could_prove_this_wrong
    )
    revised = service.refine_campaign(campaign.campaign_id, "Reduce budget to ₹6 lakh.")
    new_rev = revised.current_revision
    assert new_rev.version == 2
    assert new_rev.budget_inr == 600_000
    assert new_rev.allocated_inr <= 600_000
    given_up = new_rev.explanations.what_was_given_up
    assert given_up.budget_delta_inr == -400_000
    assert given_up.dropped_creators
    assert "Budget reduced" in given_up.summary

    excluded = service.refine_campaign(campaign.campaign_id, "Exclude CP-010.")
    excluded_item = next(
        item for item in excluded.current_revision.items if item.creator_id == "CP-010"
    )
    assert excluded_item.selection_status == "excluded"
    assert excluded_item.selected is False
    assert any(
        item.creator_id == "CP-010" and item.selection_status == "excluded"
        for item in excluded.current_revision.explanations.why_not
    )

    included = service.refine_campaign(campaign.campaign_id, "Include CP-012.")
    included_item = next(
        item for item in included.current_revision.items if item.creator_id == "CP-012"
    )
    assert included_item.selected is True
    assert included_item.allocation_inr == included_item.simulated_price_inr

    approval = service.approve_campaign(campaign.campaign_id)
    assert approval.approved_revision_id == included.current_revision.revision_id
    assert approval.revisions[-1].approved is True
    assert len(approval.revisions) == 4
