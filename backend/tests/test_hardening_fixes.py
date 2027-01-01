from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import app
from app.services import intent_parser, llm
from app.services.campaign_service import CampaignService
from app.services.predictor import DummyPredictor

INITIAL_SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education, technology and reach."
)


def _service_and_campaign() -> tuple[CampaignService, str]:
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(INITIAL_SENTENCE)
    return service, campaign.campaign_id


def test_gemini_client_uses_short_configurable_timeout(monkeypatch):
    monkeypatch.setenv("GEMINI_TIMEOUT_MS", "1200")
    assert llm.gemini_timeout_ms() == 1200
    monkeypatch.setenv("GEMINI_TIMEOUT_MS", "not-a-number")
    assert llm.gemini_timeout_ms() == llm.DEFAULT_GEMINI_TIMEOUT_MS
    monkeypatch.delenv("GEMINI_TIMEOUT_MS")
    assert llm.gemini_timeout_ms() == llm.DEFAULT_GEMINI_TIMEOUT_MS
    assert llm.DEFAULT_GEMINI_TIMEOUT_MS == 6000

    from google import genai

    captured: dict = {}

    class FakeModels:
        def generate_content(self, **kwargs):
            return SimpleNamespace(text="Plain reply")

    class FakeClient:
        def __init__(self, api_key, **kwargs):
            captured["api_key"] = api_key
            captured["kwargs"] = kwargs
            self.models = FakeModels()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("GEMINI_TIMEOUT_MS", "900")
    monkeypatch.setattr(llm, "_quota_limited_until", 0.0)
    monkeypatch.setattr(genai, "Client", FakeClient)

    result = llm.llm_compose_answer("why?", {"revision": {"budget_inr": 1000000}})
    assert result == "Plain reply"
    import time

    assert captured["api_key"] == "test-key-not-real"
    assert llm.MIN_HTTP_TIMEOUT_MS == 10_000
    assert captured["kwargs"]["http_options"].timeout == 10_000

    class SlowModels:
        def generate_content(self, **kwargs):
            time.sleep(0.4)
            return SimpleNamespace(text="Too late")

    class SlowClient:
        def __init__(self, api_key, **kwargs):
            self.models = SlowModels()

    monkeypatch.setattr(genai, "Client", SlowClient)
    monkeypatch.setenv("GEMINI_TIMEOUT_MS", "100")
    started = time.monotonic()
    timed_out = llm.llm_compose_answer("why?", {"revision": {"budget_inr": 1000000}})
    assert timed_out is None
    assert time.monotonic() - started < 0.35


def test_api_payload_is_gzip_compressed_when_accepted():
    client = TestClient(app)
    response = client.post(
        "/api/campaigns",
        json={"sentence": INITIAL_SENTENCE},
        headers={"Accept-Encoding": "gzip"},
    )
    assert response.status_code == 200
    assert response.headers.get("content-encoding") == "gzip"
    assert len(response.content) < 1_000_000
    wire_bytes = int(response.headers["content-length"])
    assert wire_bytes < 50_000
    assert wire_bytes < len(response.content) / 4


def test_go_live_what_if_answers_both_timing_outcomes_without_changing_plan():
    service, campaign_id = _service_and_campaign()
    before = service.get_campaign(campaign_id)

    reply = service.refine_campaign(campaign_id, "What if we go live on 5 January?")
    assert reply.current_revision.version == 1
    assert len(reply.revisions) == 1
    assert reply.current_revision.budget_inr == before.current_revision.budget_inr
    assert (
        reply.current_revision.selected_creator_ids == before.current_revision.selected_creator_ids
    )
    assert reply.current_revision.go_live.date == before.current_revision.go_live.date
    assert reply.parsed.brief.go_live_date is None
    assert reply.assistant_response.route == "answer_question"
    assert reply.assistant_response.changed == []
    message = reply.assistant_response.message
    assert "unchanged" in message.lower()
    assert before.current_revision.go_live.date in message
    assert "2025-01-05" in message
    assert "Current timing outcome" in message
    assert "Requested timing outcome" in message
    assert "proxy only" in message.lower()

    unreadable = service.refine_campaign(campaign_id, "What if we go live on 32 January?")
    assert unreadable.current_revision.version == 1
    assert unreadable.assistant_response.route == "answer_question"
    assert "could not be read" in unreadable.assistant_response.message.lower()
    assert "unchanged" in unreadable.assistant_response.message.lower()

    actual = service.refine_campaign(campaign_id, "Go live on 5 January.")
    assert actual.current_revision.version == 2
    assert actual.current_revision.go_live.date == "2025-01-05"
    assert actual.current_revision.go_live.source == "manager"


def test_reduce_gaming_creators_without_ai_changes_plan_or_explains_no_op():
    service, campaign_id = _service_and_campaign()
    first = service.refine_campaign(campaign_id, "I want to reduce gaming creators")
    assert first.current_revision.version == 2
    assert "gaming" in first.parsed.brief.things_to_avoid
    assert first.assistant_response.route == "change_plan"

    second = service.refine_campaign(campaign_id, "I want to reduce gaming creators")
    assert second.current_revision.version == 2
    assert len(second.revisions) == 2
    assert second.assistant_response.route == "answer_question"
    assert second.assistant_response.changed == []
    message = second.assistant_response.message.lower()
    assert "no plan change" in message
    assert "already excluded" in message
    assert "unchanged" in message


def test_zero_change_revision_uses_plain_language():
    service, campaign_id = _service_and_campaign()
    reply = service.refine_campaign(campaign_id, "Go live on 5 January.")
    summary = reply.current_revision.explanations.what_was_given_up.summary
    assert "Predicted total views are unchanged at" in summary
    assert "delta of 0.0" not in summary.lower()
    assert "+0" not in summary


def test_include_held_creator_with_budget_change_applies_budget_and_explains_hold():
    service, campaign_id = _service_and_campaign()
    campaign = service.get_campaign(campaign_id)
    held = next(item for item in campaign.current_revision.items if item.conflict.active)

    reply = service.refine_campaign(
        campaign_id, f"Include {held.creator_id} and cut the budget to 6 lakh"
    )
    assert reply.current_revision.version == 2
    assert len(reply.revisions) == 2
    assert reply.current_revision.budget_inr == 600_000
    assert reply.assistant_response.route == "change_plan"
    assert any("Budget" in change for change in reply.assistant_response.changed)
    message = reply.assistant_response.message
    assert held.creator_id in message
    assert "held out" in message.lower()
    assert "₹0" in message
    assert "verify before paying" in message.lower()
    assert "6,00,000" in message
    updated_held = next(
        item for item in reply.current_revision.items if item.creator_id == held.creator_id
    )
    assert updated_held.selected is False


def test_deterministic_go_live_and_avoid_parsing():
    assert (
        intent_parser.deterministic_interpret_message("What if we go live on 5 January?").action
        == "what_if_go_live"
    )
    assert (
        intent_parser.deterministic_interpret_message("Go live on 5 January.").action
        == "update_brief"
    )
    parsed = intent_parser.deterministic_interpret_message("I want to reduce gaming creators")
    assert parsed.action == "exclude_categories"
    assert parsed.avoid_add == ["gaming"]
