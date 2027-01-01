import logging
import re
from types import SimpleNamespace

from app.schemas.campaign import CampaignBrief, MessageInterpretation
from app.services import intent_parser, llm
from app.services.campaign_service import CampaignService
from app.services.catalog import list_creators
from app.services.intent_parser import catalog_categories, catalog_tags, parse_initial_sentence
from app.services.predictor import DummyPredictor

SUNSCREEN_SENTENCE = "We are launching a sunscreen for college students and we have ₹10 lakh."
INITIAL_SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education, technology and reach."
)


def test_sunscreen_sentence_builds_brief_and_plan_without_form():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(SUNSCREEN_SENTENCE)
    brief = campaign.parsed.brief

    assert campaign.parsed.brief_source == "fallback"
    assert brief.product == "sunscreen"
    assert brief.audience == "college students"
    assert brief.budget_inr == 1_000_000
    assert brief.topics
    assert set(brief.topics) <= set(catalog_tags())
    assert set(brief.creator_categories) <= set(catalog_categories())
    assert "Howto & Style" in brief.creator_categories
    assert any("Deterministic fallback" in assumption for assumption in brief.assumptions)

    revision = campaign.current_revision
    assert revision.selected_creator_ids
    assert revision.pricing_label == "SIMULATED"
    assert any(
        item.category_name in brief.creator_categories for item in revision.items if item.selected
    )
    assert campaign.follow_up_question is None


def test_structured_brief_is_mapped_validated_and_used(monkeypatch):
    raw_brief = CampaignBrief(
        product="AI study app",
        audience="college students",
        goal_metric="conversions",
        budget_inr=9_999_999,
        topics=["AI", "software", "madeup"],
        creator_categories=["Science & Technology", "Space"],
        things_to_avoid=["no gambling", "gaming"],
        include_creators=["CP-012", "CP-9999"],
        exclude_creators=["CP-001"],
        assumptions=["Parsed by a mocked structured response."],
    )
    monkeypatch.setattr(
        intent_parser.llm,
        "llm_parse_brief",
        lambda sentence, current_brief=None: raw_brief,
    )
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(
        "Plan a YouTube campaign for an AI study app for college students with a budget of ₹8 lakh."
    )
    brief = campaign.parsed.brief

    assert campaign.parsed.brief_source == "ai"
    assert campaign.parsed.parse_method == "llm_structured"
    assert brief.product == "AI study app"
    assert brief.audience == "college students"
    assert brief.goal_metric == "conversions"
    assert brief.budget_inr == 800_000
    assert set(brief.topics) <= set(catalog_tags())
    assert "technology" in brief.topics
    assert "madeup" not in brief.topics
    assert set(brief.creator_categories) <= set(catalog_categories())
    assert "Science & Technology" in brief.creator_categories
    assert "gaming" in brief.things_to_avoid
    assert "gambling" not in brief.things_to_avoid
    assert "CP-012" in brief.include_creators
    assert "CP-9999" not in brief.include_creators
    assert brief.exclude_creators == ["CP-001"]
    assert any("unmapped" in note.lower() for note in brief.assumptions)
    assert any("unrecognized" in note.lower() for note in brief.assumptions)

    selected_ids = set(campaign.current_revision.selected_creator_ids)
    assert "CP-012" in selected_ids
    assert "CP-001" not in selected_ids
    assert not any(
        item.selected
        for item in campaign.current_revision.items
        if item.category_name == "Gaming" or "gaming" in item.tags
    )


def test_refinement_llm_brief_is_shared_and_catalog_mapped(monkeypatch):
    interpretation = MessageInterpretation(
        action="update_brief",
        budget_inr=800_000,
        avoid_add=["gaming"],
        include_creator_ids=["CP-012"],
        product="sunscreen",
        audience="working professionals",
        goal_metric="conversions",
        topics=["skincare"],
        creator_categories=["Beauty"],
        notes=["Refined by a mocked structured response."],
    )

    def fake_interpret_message(sentence, current_brief=None, **kwargs):
        if current_brief is None:
            return None
        return interpretation

    monkeypatch.setattr(intent_parser.llm, "llm_interpret_message", fake_interpret_message)
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(INITIAL_SENTENCE)
    revised = service.refine_campaign(
        campaign.campaign_id, "cut to 8 lakh and make it for working professionals"
    )
    brief = revised.parsed.brief

    assert revised.current_revision.version == 2
    assert revised.current_revision.budget_inr == 800_000
    assert revised.parsed.brief_source == "ai"
    assert revised.parsed.parse_method == "llm_structured"
    assert brief.product == "sunscreen"
    assert brief.audience == "working professionals"
    assert brief.goal_metric == "conversions"
    assert set(brief.topics) <= set(catalog_tags())
    assert set(brief.topics) == {"style", "lifestyle"}
    assert set(brief.creator_categories) <= set(catalog_categories())
    assert "gaming" in brief.things_to_avoid
    assert "CP-012" in revised.parsed.included_creators
    assert any("Included CP-012" in change for change in revised.assistant_response.changed)


def test_refinement_routes_and_avoid_gaming_updates_plan():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(INITIAL_SENTENCE)
    campaign_id = campaign.campaign_id
    assert "awareness" in campaign.current_revision.constraints.priorities

    revised = service.refine_campaign(campaign_id, "cut to 6 lakh")
    assert revised.current_revision.version == 2
    assert revised.current_revision.budget_inr == 600_000
    assert revised.assistant_response.route == "change_plan"
    assert revised.assistant_response.source == "fallback"
    assert any("Budget" in change for change in revised.assistant_response.changed)

    no_gaming = service.refine_campaign(campaign_id, "no gaming creators")
    assert no_gaming.current_revision.version == 3
    assert no_gaming.assistant_response.route == "change_plan"
    assert no_gaming.assistant_response.source == "fallback"
    gaming_ids = [
        item.creator_id
        for item in no_gaming.current_revision.items
        if item.category_name == "Gaming" or "gaming" in item.tags
    ]
    assert gaming_ids
    assert not set(gaming_ids).intersection(no_gaming.current_revision.selected_creator_ids)
    gaming_items = [
        item for item in no_gaming.current_revision.items if item.creator_id in gaming_ids
    ]
    assert all(item.selection_status == "excluded" and not item.selected for item in gaming_items)
    assert "Avoiding gaming." in no_gaming.assistant_response.changed
    avoided_ids = [
        item.creator_id
        for item in no_gaming.current_revision.items
        if item.selection_status == "excluded"
        and item.status_reason.startswith("Excluded by manager's avoid constraint")
    ]
    assert set(gaming_ids) <= set(avoided_ids)
    assert len(avoided_ids) > 5
    assert "Excluded by the avoid constraint" in no_gaming.assistant_response.message
    assert (
        f"Excluded by the avoid constraint: {len(avoided_ids)} creator(s)"
        in no_gaming.assistant_response.message
    )
    assert len(re.findall(r"CP-\d+", no_gaming.assistant_response.message)) <= 5

    why_not = service.refine_campaign(campaign_id, "why not CP-012?")
    assert why_not.current_revision.version == 3
    assert len(why_not.revisions) == 3
    assert why_not.assistant_response.route == "answer_question"
    assert why_not.assistant_response.source == "fallback"
    assert "CP-012" in why_not.assistant_response.message

    why_this = service.refine_campaign(campaign_id, "why did you choose this one?")
    assert why_this.current_revision.version == 3
    assert len(why_this.revisions) == 3
    assert why_this.assistant_response.route == "answer_question"
    assert "Assuming you mean" in why_this.assistant_response.message
    assert any(
        creator_id in why_this.assistant_response.message
        for creator_id in why_this.current_revision.selected_creator_ids
    )

    trust = service.refine_campaign(campaign_id, "I care more about trust than reach")
    assert trust.current_revision.version == 3
    assert len(trust.revisions) == 3
    assert trust.assistant_response.route == "answer_question"
    assert "trust" not in trust.current_revision.constraints.priorities
    assert "awareness" in trust.current_revision.constraints.priorities
    assert "cannot measure trust" in trust.assistant_response.message.lower()
    assert trust.assistant_response.changed == []


def test_questions_and_approval_routing():
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(INITIAL_SENTENCE)
    campaign_id = campaign.campaign_id

    ask = service.refine_campaign(campaign_id, "should I approve?")
    assert ask.current_revision.version == 1
    assert ask.status == "draft"
    assert ask.assistant_response.route == "ask_to_approve"
    assert ask.assistant_response.approved is False
    assert "ready for approval" in ask.assistant_response.message

    approve = service.refine_campaign(campaign_id, "approve the plan")
    assert approve.current_revision.version == 1
    assert approve.status == "draft"
    assert approve.assistant_response.route == "ask_to_approve"
    assert approve.assistant_response.approved is False
    assert "Approve plan" in approve.assistant_response.message
    assert "Revision v1" in approve.assistant_response.message

    assert intent_parser.classify_message("why not CP-012?") == "answer_question"
    assert intent_parser.classify_message("why did you choose this one?") == "answer_question"
    assert intent_parser.classify_message("cut to 6 lakh") == "change_plan"
    assert intent_parser.classify_message("no gaming creators") == "change_plan"
    assert intent_parser.classify_message("I care more about trust than reach") == "answer_question"


def test_answer_rejects_ungrounded_numbers_and_accepts_grounded_ai_answer(monkeypatch):
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(INITIAL_SENTENCE)
    campaign_id = campaign.campaign_id
    item = next(entry for entry in campaign.current_revision.items if entry.creator_id == "CP-012")

    monkeypatch.setattr(
        "app.services.campaign_service.llm.llm_compose_answer",
        lambda question, context: "CP-012 is predicted to get 123456789 views.",
    )
    rejected = service.refine_campaign(campaign_id, "why not CP-012?")
    assert rejected.current_revision.version == 1
    assert rejected.assistant_response.source == "fallback"
    assert "123456789" not in rejected.assistant_response.message

    grounded_answer = (
        f"{item.creator_id} has a SIMULATED price of ₹{item.simulated_price_inr:,.0f}."
    )
    monkeypatch.setattr(
        "app.services.campaign_service.llm.llm_compose_answer",
        lambda question, context: grounded_answer,
    )
    accepted = service.refine_campaign(campaign_id, "why not CP-012?")
    assert accepted.current_revision.version == 1
    assert accepted.assistant_response.source == "ai"
    assert accepted.assistant_response.message == grounded_answer


def test_follow_up_is_single_and_only_when_budget_missing():
    service = CampaignService(predictor=DummyPredictor())
    with_budget = service.create_campaign(INITIAL_SENTENCE)
    assert with_budget.follow_up_question is None

    no_budget = service.create_campaign("Plan a YouTube campaign for a skincare brand.")
    assert no_budget.follow_up_question is not None
    assert no_budget.follow_up_question.count("?") == 1
    assert "budget" in no_budget.follow_up_question.lower()

    clarified = service.refine_campaign(no_budget.campaign_id, "cut to 6 lakh")
    assert clarified.current_revision.budget_inr == 600_000
    assert clarified.follow_up_question is None


def test_gemini_model_config_and_structured_request(monkeypatch):
    from google import genai

    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert llm.gemini_model() == "gemini-3.5-flash-lite"
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test-model")
    assert llm.gemini_model() == "gemini-test-model"

    captured = {}
    expected = CampaignBrief(
        product="sunscreen",
        audience="college students",
        budget_inr=100_000,
        topics=["style"],
        creator_categories=["Howto & Style"],
    )

    class FakeModels:
        def generate_content(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(parsed=expected)

    class FakeClient:
        def __init__(self, api_key, **kwargs):
            assert api_key == "test-key-not-real"
            self.models = FakeModels()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.setattr(genai, "Client", FakeClient)
    result = llm.llm_parse_brief("sunscreen for college students, 1 lakh")

    assert result == expected
    assert captured["model"] == "gemini-test-model"
    config = captured["config"]
    assert config.response_mime_type == "application/json"
    assert config.response_schema is CampaignBrief
    assert config.temperature == 0.1


def test_gemini_failure_logs_without_key_and_falls_back(monkeypatch, caplog):
    from google import genai

    class FailingModels:
        def generate_content(self, **kwargs):
            raise RuntimeError("secret-key-value should never be logged")

    class FakeClient:
        def __init__(self, api_key, **kwargs):
            assert api_key == "secret-key-value"
            self.models = FailingModels()

    monkeypatch.setenv("GEMINI_API_KEY", "secret-key-value")
    monkeypatch.setattr(genai, "Client", FakeClient)
    with caplog.at_level(logging.WARNING):
        result = llm.llm_compose_answer("why this creator?", {"creator_id": "CP-012"})

    assert result is None
    assert "Gemini answer generation failed (RuntimeError)" in caplog.text
    assert "secret-key-value" not in caplog.text

    brief = parse_initial_sentence(SUNSCREEN_SENTENCE)
    assert brief.brief_source == "fallback"


def test_catalog_reference_ids_are_pseudonymous_only():
    assert all(creator["id"].startswith("CP-") for creator in list_creators())
