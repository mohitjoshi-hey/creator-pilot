import logging
from types import SimpleNamespace

import pytest

from app.core.formatting import format_inr, format_views
from app.schemas.campaign import MessageInterpretation
from app.services import intent_parser, llm
from app.services.campaign_service import CampaignService
from app.services.predictor import DummyPredictor

INITIAL_SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education, technology and reach."
)


def _campaign() -> tuple[CampaignService, str]:
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(INITIAL_SENTENCE)
    return service, campaign.campaign_id


def _gaming_ids(campaign) -> list[str]:
    return [
        item.creator_id
        for item in campaign.current_revision.items
        if item.category_name == "Gaming" or "gaming" in item.tags
    ]


def test_chat_approval_mention_never_approves_and_shows_summary():
    service, campaign_id = _campaign()

    reply = service.refine_campaign(campaign_id, "approve the plan")
    assert reply.status == "draft"
    assert reply.current_revision.version == 1
    assert reply.current_revision.approved is False
    assert len(reply.revisions) == 1
    assert reply.assistant_response.route == "ask_to_approve"
    assert reply.assistant_response.approved is False
    assert reply.assistant_response.changed == []
    message = reply.assistant_response.message
    assert "Approve plan" in message
    assert "chat messages cannot approve" in message.lower()
    assert "Revision v1" in message
    assert "₹10,00,000" in message
    assert "selected creators" in message

    approved = service.approve_campaign(campaign_id)
    assert approved.approved_revision_id == reply.current_revision.revision_id
    assert service.get_campaign(campaign_id).status == "approved"


def test_can_you_remove_gaming_creators_is_actionable():
    service, campaign_id = _campaign()
    gaming_ids = _gaming_ids(service.get_campaign(campaign_id))
    assert gaming_ids

    revised = service.refine_campaign(campaign_id, "Can you remove gaming creators?")
    assert revised.current_revision.version == 2
    assert revised.assistant_response.route == "change_plan"
    assert "gaming" in revised.parsed.brief.things_to_avoid
    assert "gaming" in revised.current_revision.constraints.things_to_avoid
    assert "Avoiding gaming." in revised.assistant_response.changed
    gaming_items = [
        item for item in revised.current_revision.items if item.creator_id in gaming_ids
    ]
    assert all(item.selection_status == "excluded" and not item.selected for item in gaming_items)
    assert not set(gaming_ids).intersection(revised.current_revision.selected_creator_ids)


def test_gemini_interpretation_used_first_and_keywords_only_as_fallback(monkeypatch):
    service, campaign_id = _campaign()
    calls: list[str] = []

    def fake_interpret(sentence, current_brief=None, **kwargs):
        calls.append(sentence)
        return MessageInterpretation(action="exclude_categories", avoid_add=["gaming"])

    monkeypatch.setattr(intent_parser.llm, "llm_interpret_message", fake_interpret)
    revised = service.refine_campaign(campaign_id, "Please make the roster less gamey")
    assert calls == ["Please make the roster less gamey"]
    assert revised.current_revision.version == 2
    assert revised.assistant_response.route == "change_plan"
    assert revised.parsed.brief_source == "ai"
    assert revised.parsed.parse_method == "llm_structured"
    assert "gaming" in revised.parsed.brief.things_to_avoid
    gaming_ids = _gaming_ids(revised)
    assert not set(gaming_ids).intersection(revised.current_revision.selected_creator_ids)

    fallback_service, fallback_id = _campaign()
    monkeypatch.setattr(intent_parser.llm, "llm_interpret_message", lambda *a, **k: None)
    fallback = fallback_service.refine_campaign(fallback_id, "Can you remove gaming creators?")
    assert fallback.current_revision.version == 2
    assert fallback.parsed.brief_source == "fallback"
    assert fallback.parsed.parse_method == "deterministic_fallback"
    assert "gaming" in fallback.parsed.brief.things_to_avoid


def test_gemini_message_interpretation_request_uses_schema(monkeypatch):
    from google import genai

    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    captured = {}
    expected = MessageInterpretation(
        action="exclude_categories",
        avoid_add=["gaming"],
    )

    class FakeModels:
        def generate_content(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(parsed=expected)

    class FakeClient:
        def __init__(self, api_key, **kwargs):
            assert api_key == "test-key-not-real"
            self.models = FakeModels()

    monkeypatch.setattr(genai, "Client", FakeClient)
    result = llm.llm_interpret_message("Can you remove gaming creators?")
    assert result == expected
    assert captured["config"].response_schema is MessageInterpretation
    assert captured["config"].response_mime_type == "application/json"


def test_gemini_interpretation_failure_logs_without_key(monkeypatch, caplog):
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
        result = llm.llm_interpret_message("Can you remove gaming creators?")
    assert result is None
    assert "Gemini message interpretation failed (RuntimeError)" in caplog.text
    assert "secret-key-value" not in caplog.text


def test_allow_gaming_creators_again_undoes_removal():
    service, campaign_id = _campaign()
    gaming_ids = _gaming_ids(service.get_campaign(campaign_id))

    removed = service.refine_campaign(campaign_id, "Can you remove gaming creators?")
    assert removed.current_revision.version == 2
    assert "gaming" in removed.parsed.brief.things_to_avoid

    restored = service.refine_campaign(campaign_id, "Allow gaming creators again")
    assert restored.current_revision.version == 3
    assert restored.assistant_response.route == "change_plan"
    assert "gaming" not in restored.parsed.brief.things_to_avoid
    assert "gaming" not in restored.current_revision.constraints.things_to_avoid
    assert any("Allowing gaming" in change for change in restored.assistant_response.changed)
    gaming_items = [
        item for item in restored.current_revision.items if item.creator_id in gaming_ids
    ]
    assert all(
        item.selection_status != "excluded"
        or not item.status_reason.startswith("Excluded by manager's avoid constraint")
        for item in gaming_items
    )
    assert any(not item.supported_by_metadata for item in gaming_items)

    no_op = service.refine_campaign(campaign_id, "Allow gaming creators again")
    assert no_op.current_revision.version == 3
    assert len(no_op.revisions) == 3
    assert no_op.assistant_response.route == "answer_question"
    assert "not currently excluded" in no_op.assistant_response.message
    assert "unchanged" in no_op.assistant_response.message


def test_make_it_cheaper_asks_for_new_budget_without_changing_plan():
    service, campaign_id = _campaign()

    reply = service.refine_campaign(campaign_id, "Make it cheaper")
    assert reply.current_revision.version == 1
    assert reply.current_revision.budget_inr == 1_000_000
    assert len(reply.revisions) == 1
    assert reply.assistant_response.route == "answer_question"
    assert reply.assistant_response.changed == []
    assert "?" in reply.assistant_response.message
    assert "budget" in reply.assistant_response.message.lower()
    assert reply.follow_up_question is not None
    assert "?" in reply.follow_up_question
    assert "budget" in reply.follow_up_question.lower()


def test_add_more_tech_creators_changes_plan_or_explains_why_not():
    service, campaign_id = _campaign()
    before = service.get_campaign(campaign_id)
    before_selected = set(before.current_revision.selected_creator_ids)
    before_tech_selected = {
        item.creator_id
        for item in before.current_revision.items
        if item.selected and item.category_name == "Science & Technology"
    }

    revised = service.refine_campaign(campaign_id, "Add more tech creators")
    if revised.current_revision.version == 1:
        assert revised.assistant_response.route == "answer_question"
        assert revised.assistant_response.changed == []
        message = revised.assistant_response.message.lower()
        assert "could not" in message
        assert "unchanged" in message or "not changed" in message
    else:
        assert revised.current_revision.version == 2
        assert revised.assistant_response.route == "change_plan"
        assert revised.parsed.preferred_categories
        assert set(revised.current_revision.selected_creator_ids) != before_selected
        after_tech_selected = {
            item.creator_id
            for item in revised.current_revision.items
            if item.selected and item.category_name == "Science & Technology"
        }
        assert len(after_tech_selected) > len(before_tech_selected)


def test_what_if_budget_answers_without_changing_saved_plan():
    service, campaign_id = _campaign()
    before = service.get_campaign(campaign_id)
    before_selected = list(before.current_revision.selected_creator_ids)

    reply = service.refine_campaign(campaign_id, "What if the budget was 6 lakh?")
    assert reply.current_revision.version == 1
    assert reply.current_revision.budget_inr == 1_000_000
    assert reply.parsed.budget_inr == 1_000_000
    assert reply.parsed.brief.budget_inr == 1_000_000
    assert reply.current_revision.selected_creator_ids == before_selected
    assert len(reply.revisions) == 1
    assert reply.assistant_response.route == "answer_question"
    assert reply.assistant_response.changed == []
    message = reply.assistant_response.message
    assert "Hypothetical" in message
    assert "₹6,00,000" in message
    assert "unchanged" in message
    assert "₹10,00,000" in message


def test_trust_cannot_be_measured_and_plan_change_not_claimed():
    service, campaign_id = _campaign()
    before = service.get_campaign(campaign_id)
    before_priorities = list(before.current_revision.constraints.priorities)

    reply = service.refine_campaign(campaign_id, "I care more about trust than reach")
    assert reply.current_revision.version == 1
    assert len(reply.revisions) == 1
    assert reply.current_revision.constraints.priorities == before_priorities
    assert "trust" not in reply.current_revision.constraints.priorities
    assert reply.assistant_response.route == "answer_question"
    assert reply.assistant_response.changed == []
    message = reply.assistant_response.message
    assert "cannot measure trust" in message.lower()
    assert "not changed" in message.lower() or "unchanged" in message.lower()
    assert "plan updated" not in message.lower()


def test_not_ready_to_approve_keeps_plan_in_draft():
    service, campaign_id = _campaign()

    reply = service.refine_campaign(campaign_id, "I am not ready to approve this")
    assert reply.current_revision.version == 1
    assert reply.status == "draft"
    assert reply.current_revision.approved is False
    assert len(reply.revisions) == 1
    assert reply.assistant_response.route == "ask_to_approve"
    assert reply.assistant_response.approved is False
    assert reply.assistant_response.changed == []
    message = reply.assistant_response.message.lower()
    assert "not approved" in message
    assert "approve plan" in message
    assert "draft" in message


def test_before_approve_budget_cut_changes_budget_but_never_approves():
    service, campaign_id = _campaign()

    reply = service.refine_campaign(campaign_id, "Before I approve, cut the budget to 6 lakh")
    assert reply.current_revision.version == 2
    assert reply.current_revision.budget_inr == 600_000
    assert reply.current_revision.allocated_inr <= 600_000
    assert reply.status == "draft"
    assert reply.current_revision.approved is False
    assert all(not revision.approved for revision in reply.revisions)
    assert reply.assistant_response.route == "change_plan"
    assert reply.assistant_response.approved is False
    assert any("Budget" in change for change in reply.assistant_response.changed)
    message = reply.assistant_response.message
    assert "₹6,00,000" in message
    assert "Approve plan" in message
    assert "not approved" in message.lower() or "cannot approve" in message.lower()


def test_relative_budget_changes_do_arithmetic_with_fallback():
    service, campaign_id = _campaign()

    reduced = service.refine_campaign(campaign_id, "Reduce the budget by 2 lakh")
    assert reduced.current_revision.version == 2
    assert reduced.current_revision.budget_inr == 800_000
    assert reduced.assistant_response.route == "change_plan"
    assert any(
        "Budget decreased by ₹2,00,000" in change for change in reduced.assistant_response.changed
    )

    increased = service.refine_campaign(campaign_id, "Increase the budget by 1 lakh")
    assert increased.current_revision.version == 3
    assert increased.current_revision.budget_inr == 900_000
    assert any(
        "Budget increased by ₹1,00,000" in change for change in increased.assistant_response.changed
    )

    added = service.refine_campaign(campaign_id, "Add 50,000 to the budget")
    assert added.current_revision.version == 4
    assert added.current_revision.budget_inr == 950_000
    assert any(
        "Budget increased by ₹50,000" in change for change in added.assistant_response.changed
    )


def test_relative_budget_delta_from_gemini_is_applied_by_python(monkeypatch):
    service, campaign_id = _campaign()
    monkeypatch.setattr(
        intent_parser.llm,
        "llm_interpret_message",
        lambda sentence, current_brief=None, **kwargs: MessageInterpretation(
            action="change_budget",
            budget_delta_inr=250_000,
        ),
    )

    reply = service.refine_campaign(campaign_id, "Please spend a bit more overall")
    assert reply.current_revision.version == 2
    assert reply.current_revision.budget_inr == 1_250_000
    assert reply.parsed.brief_source == "ai"
    assert any(
        "Budget increased by ₹2,50,000" in change for change in reply.assistant_response.changed
    )


def test_relative_budget_phrase_uses_python_arithmetic_even_if_gemini_returns_total(monkeypatch):
    service, campaign_id = _campaign()
    monkeypatch.setattr(
        intent_parser.llm,
        "llm_interpret_message",
        lambda sentence, current_brief=None, **kwargs: MessageInterpretation(
            action="change_budget",
            budget_inr=111_111,
        ),
    )

    reply = service.refine_campaign(campaign_id, "Reduce the budget by 2 lakh")
    assert reply.current_revision.version == 2
    assert reply.current_revision.budget_inr == 800_000
    assert "₹1,11,111" not in reply.assistant_response.message


@pytest.mark.parametrize(
    "sentence",
    [
        "Why should I remove gaming creators?",
        "What happens if we cut the budget to 6 lakh?",
        "How much of the 10 lakh budget is used?",
        "Should I increase the budget by 2 lakh?",
        "Is it better to exclude gaming creators?",
    ],
)
def test_informational_questions_never_change_the_plan(sentence):
    service, campaign_id = _campaign()
    before = service.get_campaign(campaign_id)

    reply = service.refine_campaign(campaign_id, sentence)
    assert reply.current_revision.version == 1
    assert len(reply.revisions) == 1
    assert reply.current_revision.budget_inr == before.current_revision.budget_inr
    assert (
        reply.current_revision.selected_creator_ids == before.current_revision.selected_creator_ids
    )
    assert reply.parsed.brief.things_to_avoid == []
    assert reply.assistant_response.route == "answer_question"
    assert reply.assistant_response.changed == []


def test_question_guard_overrides_gemini_plan_change(monkeypatch):
    service, campaign_id = _campaign()
    monkeypatch.setattr(
        intent_parser.llm,
        "llm_interpret_message",
        lambda sentence, current_brief=None, **kwargs: MessageInterpretation(
            action="change_budget",
            budget_inr=600_000,
        ),
    )

    reply = service.refine_campaign(campaign_id, "Should we cut the budget to 6 lakh?")
    assert reply.current_revision.version == 1
    assert reply.current_revision.budget_inr == 1_000_000
    assert len(reply.revisions) == 1
    assert reply.assistant_response.route == "answer_question"
    assert reply.assistant_response.changed == []


def test_dont_remove_gaming_creators_does_not_remove_them():
    service, campaign_id = _campaign()
    before = service.get_campaign(campaign_id)
    gaming_ids = set(_gaming_ids(before))
    gaming_items = [item for item in before.current_revision.items if item.creator_id in gaming_ids]
    assert gaming_items
    assert all(item.selection_status != "excluded" for item in gaming_items)

    reply = service.refine_campaign(campaign_id, "Don't remove gaming creators")
    assert reply.current_revision.version == 1
    assert len(reply.revisions) == 1
    assert "gaming" not in reply.parsed.brief.things_to_avoid
    assert "gaming" not in reply.current_revision.constraints.things_to_avoid
    assert (
        reply.current_revision.selected_creator_ids == before.current_revision.selected_creator_ids
    )
    assert all(
        item.selection_status != "excluded"
        for item in reply.current_revision.items
        if item.creator_id in gaming_ids
    )
    assert reply.assistant_response.route == "answer_question"


def test_negated_removal_cannot_be_overridden_by_gemini(monkeypatch):
    service, campaign_id = _campaign()
    monkeypatch.setattr(
        intent_parser.llm,
        "llm_interpret_message",
        lambda sentence, current_brief=None, **kwargs: MessageInterpretation(
            action="exclude_categories",
            avoid_add=["gaming"],
        ),
    )

    reply = service.refine_campaign(campaign_id, "Don't remove gaming creators")
    assert reply.current_revision.version == 1
    assert "gaming" not in reply.parsed.brief.things_to_avoid
    assert reply.assistant_response.changed == []


def test_budget_usage_question_answers_instead_of_raising():
    service, campaign_id = _campaign()

    reply = service.refine_campaign(campaign_id, "How much of the 10 lakh budget is used?")
    assert reply.current_revision.version == 1
    assert reply.current_revision.budget_inr == 1_000_000
    assert reply.assistant_response.route == "answer_question"
    assert reply.assistant_response.changed == []
    message = reply.assistant_response.message
    revision = reply.current_revision
    assert (
        f"uses {format_inr(revision.allocated_inr)} of its {format_inr(revision.budget_inr)} budget"
        in message
    )
    assert "unallocated" in message
    assert "SIMULATED" in message


def test_gemini_trust_priority_is_never_added_or_claimed(monkeypatch):
    service, campaign_id = _campaign()
    before = service.get_campaign(campaign_id)
    monkeypatch.setattr(
        intent_parser.llm,
        "llm_interpret_message",
        lambda sentence, current_brief=None, **kwargs: MessageInterpretation(
            action="change_priorities",
            priorities_add=["trust"],
            priorities_remove=["awareness"],
        ),
    )

    reply = service.refine_campaign(campaign_id, "I care more about trust than reach")
    assert reply.current_revision.version == 1
    assert len(reply.revisions) == 1
    assert (
        reply.current_revision.constraints.priorities
        == before.current_revision.constraints.priorities
    )
    assert "trust" not in reply.current_revision.constraints.priorities
    assert reply.assistant_response.route == "answer_question"
    assert reply.assistant_response.changed == []
    message = reply.assistant_response.message.lower()
    assert "cannot measure trust" in message
    assert "added trust" not in message
    assert "priorities updated: added trust" not in message


def test_gemini_understood_template_reply_is_not_labelled_unavailable(monkeypatch):
    service, campaign_id = _campaign()
    monkeypatch.setattr(
        intent_parser.llm,
        "llm_interpret_message",
        lambda sentence, current_brief=None, **kwargs: MessageInterpretation(
            action="ask_for_budget"
        ),
    )
    monkeypatch.setattr(
        "app.services.campaign_service.llm.llm_compose_answer", lambda *a, **k: None
    )

    reply = service.refine_campaign(campaign_id, "Make it cheaper")
    assert reply.current_revision.version == 1
    assert reply.assistant_response.source == "fallback"
    assert reply.assistant_response.understanding_source == "ai"

    monkeypatch.setattr(
        intent_parser.llm,
        "llm_interpret_message",
        lambda sentence, current_brief=None, **kwargs: None,
    )
    fallback_service, fallback_id = _campaign()
    fallback = fallback_service.refine_campaign(fallback_id, "Make it cheaper")
    assert fallback.assistant_response.source == "fallback"
    assert fallback.assistant_response.understanding_source == "fallback"


def test_classify_message_routes_new_phrases():
    assert intent_parser.classify_message("Can you remove gaming creators?") == "change_plan"
    assert intent_parser.classify_message("Allow gaming creators again") == "change_plan"
    assert intent_parser.classify_message("Add more tech creators") == "change_plan"
    assert intent_parser.classify_message("Make it cheaper") == "answer_question"
    assert intent_parser.classify_message("What if the budget was 6 lakh?") == "answer_question"
    assert intent_parser.classify_message("I care more about trust than reach") == "answer_question"
    assert intent_parser.classify_message("approve the plan") == "ask_to_approve"
    assert intent_parser.classify_message("I am not ready to approve this") == "ask_to_approve"


def test_approval_replies_mention_chat_cannot_approve_only_once():
    service, campaign_id = _campaign()

    mention = service.refine_campaign(campaign_id, "approve the plan")
    assert mention.assistant_response.message.lower().count("cannot approve") == 1

    not_ready = service.refine_campaign(campaign_id, "I am not ready to approve this plan")
    assert not_ready.assistant_response.message.lower().count("cannot approve") == 1

    mixed = service.refine_campaign(campaign_id, "Approve the plan and cut to 6 lakh")
    assert mixed.assistant_response.message.lower().count("cannot approve") == 1
    assert mixed.status == "draft"


def test_why_this_creator_names_id_and_numbers():
    service, campaign_id = _campaign()
    campaign = service.get_campaign(campaign_id)
    item = next(entry for entry in campaign.current_revision.items if entry.selected)

    reply = service.refine_campaign(campaign_id, f"Why this creator? {item.creator_id}")
    message = reply.assistant_response.message
    assert item.creator_id in message
    assert format_views(item.predicted_views) in message
    assert format_inr(item.allocation_inr) in message
    assert format_views(item.lower_views) in message
    assert format_views(item.upper_views) in message
