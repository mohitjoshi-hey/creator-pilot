import logging
import os

from fastapi.testclient import TestClient

from app.core.config import MODEL_ARTIFACT_PATH, frontend_origins
from app.main import app
from app.services import intent_parser, llm
from app.services.campaign_service import CampaignService
from app.services.predictor import DummyPredictor

SUNSCREEN_SENTENCE = "We are launching a sunscreen for college students and we have ₹10 lakh."


def test_campaigns_persist_in_sqlite_across_service_instances_and_restarts(tmp_path):
    db_path = tmp_path / "campaigns.sqlite3"
    first = CampaignService(predictor=DummyPredictor(), db_path=db_path)
    created = first.create_campaign(SUNSCREEN_SENTENCE)
    campaign_id = created.campaign_id
    assert db_path.exists()

    second = CampaignService(predictor=DummyPredictor(), db_path=db_path)
    restored = second.get_campaign(campaign_id)
    assert restored.campaign_id == campaign_id
    assert restored.current_revision.version == 1
    assert restored.current_revision.selected_creator_ids == (
        created.current_revision.selected_creator_ids
    )
    assert restored.parsed.brief.product == "sunscreen"

    refined = second.refine_campaign(campaign_id, "Reduce budget to ₹6 lakh.")
    assert refined.current_revision.version == 2
    assert refined.current_revision.budget_inr == 600_000

    third = CampaignService(predictor=DummyPredictor(), db_path=db_path)
    loaded = third.get_campaign(campaign_id)
    assert loaded.current_revision.version == 2
    assert loaded.current_revision.budget_inr == 600_000
    assert len(loaded.revisions) == 2
    assert loaded.revisions[0].version == 1

    approved = third.approve_campaign(campaign_id)
    assert approved.revisions[-1].approved is True

    fourth = CampaignService(predictor=DummyPredictor(), db_path=db_path)
    assert fourth.get_campaign(campaign_id).status == "approved"


def test_missing_campaign_raises_key_error_and_reset_clears_persistence(tmp_path):
    db_path = tmp_path / "campaigns.sqlite3"
    service = CampaignService(predictor=DummyPredictor(), db_path=db_path)
    created = service.create_campaign(SUNSCREEN_SENTENCE)

    try:
        service.get_campaign("camp-missing")
        raise AssertionError("Expected KeyError for missing campaign")
    except KeyError:
        pass

    service.reset()
    reloaded = CampaignService(predictor=DummyPredictor(), db_path=db_path)
    try:
        reloaded.get_campaign(created.campaign_id)
        raise AssertionError("Expected reset to remove persisted campaign")
    except KeyError:
        pass


def test_api_unknown_campaign_returns_404():
    client = TestClient(app)
    response = client.get("/api/campaigns/camp-does-not-exist")
    assert response.status_code == 404
    assert response.json()["detail"] == "Campaign not found"


def test_health_exposes_trained_model_status_and_llm_quota_fields():
    client = TestClient(app)
    payload = client.get("/health").json()
    assert payload["trained_model"] == (payload["predictor_mode"] == "trained_model")
    assert "llm_quota_limited" in payload
    assert "llm_fallback_notice" in payload
    if MODEL_ARTIFACT_PATH.exists() and os.environ.get("CP_FORCE_DUMMY") != "1":
        assert payload["predictor_mode"] == "trained_model"
        assert payload["trained_model"] is True


def test_frontend_origins_defaults_to_local_and_parses_configured_urls(monkeypatch):
    monkeypatch.delenv("FRONTEND_URL", raising=False)
    assert frontend_origins() == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]

    monkeypatch.setenv(
        "FRONTEND_URL",
        "https://app.example.com/, https://preview.example.com,https://app.example.com",
    )
    assert frontend_origins() == ["https://app.example.com", "https://preview.example.com"]


def test_cors_allows_configured_origin_and_rejects_unknown_origin():
    client = TestClient(app)
    allowed_origin = frontend_origins()[0]
    allowed = client.get("/health", headers={"Origin": allowed_origin})
    assert allowed.headers.get("access-control-allow-origin") == allowed_origin

    rejected = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in rejected.headers


def test_gemini_free_tier_quota_falls_back_and_skips_second_call(monkeypatch, caplog):
    from google import genai

    calls = {"count": 0}

    class QuotaModels:
        def generate_content(self, **kwargs):
            calls["count"] += 1
            raise RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded for secret-key-value")

    class QuotaClient:
        def __init__(self, api_key, **kwargs):
            assert api_key == "secret-key-value"
            self.models = QuotaModels()

    monkeypatch.setenv("GEMINI_API_KEY", "secret-key-value")
    monkeypatch.setattr(genai, "Client", QuotaClient)
    with caplog.at_level(logging.WARNING):
        first = llm.llm_interpret_message("Can you remove gaming creators?")
        second = llm.llm_compose_answer("why?", {"revision": {"budget_inr": 1000000}})

    assert first is None
    assert second is None
    assert calls["count"] == 1
    assert llm.llm_quota_limited() is True
    assert "free-tier limit" in llm.fallback_notice().lower()
    assert "secret-key-value" not in caplog.text


def test_chat_response_shows_quota_fallback_notice(monkeypatch):
    from google import genai

    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(SUNSCREEN_SENTENCE)

    calls = {"count": 0}

    class QuotaModels:
        def generate_content(self, **kwargs):
            calls["count"] += 1
            raise RuntimeError("429 RESOURCE_EXHAUSTED quota exceeded")

    class QuotaClient:
        def __init__(self, api_key, **kwargs):
            self.models = QuotaModels()

    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.setattr(genai, "Client", QuotaClient)
    revised = service.refine_campaign(campaign.campaign_id, "Reduce budget to ₹6 lakh.")

    assert revised.current_revision.version == 2
    assert revised.assistant_response is not None
    assert revised.assistant_response.source == "fallback"
    assert "free-tier limit" in revised.assistant_response.fallback_notice.lower()
    assert calls["count"] == 1
    assert "test-key-not-real" not in revised.assistant_response.message
    assert "test-key-not-real" not in revised.assistant_response.fallback_notice


def test_initial_brief_warns_when_quota_cooldown_is_active(monkeypatch):
    monkeypatch.setattr(llm, "_quota_limited_until", 10**18)
    parsed = intent_parser.parse_initial_sentence(SUNSCREEN_SENTENCE)
    assert parsed.brief_source == "fallback"
    assert llm.QUOTA_FALLBACK_NOTICE in parsed.warnings
