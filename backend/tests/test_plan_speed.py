from fastapi.testclient import TestClient

import app.main as main_module
import app.services.campaign_service as campaign_service_module
from app.services import llm
from app.services.campaign_service import CampaignService
from app.services.catalog import list_creators
from app.services.predictor import DummyPredictor

SENTENCE = (
    "Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, "
    "prioritising education and technology."
)


def test_predictions_are_reused_and_recomputed_when_catalog_changes(monkeypatch):
    predictor = DummyPredictor()
    original_predict_many = predictor.predict_many
    calls = {"count": 0}

    def counting_predict_many(creators):
        calls["count"] += 1
        return original_predict_many(creators)

    predictor.predict_many = counting_predict_many
    service = CampaignService(predictor=predictor)

    first = service.create_campaign(SENTENCE)
    assert calls["count"] == 1

    second = service.create_campaign(SENTENCE)
    assert calls["count"] == 1
    assert second.current_revision.selected_creator_ids == (
        first.current_revision.selected_creator_ids
    )
    assert second.current_revision.allocated_inr == first.current_revision.allocated_inr
    assert second.current_revision.predicted_total_views == (
        first.current_revision.predicted_total_views
    )

    smaller_pool = list_creators()[:50]
    monkeypatch.setattr(campaign_service_module, "list_creators", lambda: smaller_pool)
    service.create_campaign("Plan a YouTube campaign with a budget of ₹10 lakh.")
    assert calls["count"] == 2


def test_agent_effects_are_lazy_cached_per_revision(monkeypatch):
    service = CampaignService(predictor=DummyPredictor())
    original_build_effects = campaign_service_module._build_agent_effects
    calls = {"count": 0}

    def counting_build_effects(*args, **kwargs):
        calls["count"] += 1
        return original_build_effects(*args, **kwargs)

    monkeypatch.setattr(campaign_service_module, "_build_agent_effects", counting_build_effects)

    campaign = service.create_campaign(SENTENCE)
    assert campaign.current_revision.agent_effects == []
    assert calls["count"] == 0

    first = service.get_agent_effects(campaign.campaign_id)
    assert calls["count"] == 1
    assert first.revision_id == campaign.current_revision.revision_id
    assert {effect.agent for effect in first.agent_effects} == {
        "trend_scout",
        "influencer_intel",
        "campaign_auditor",
    }
    assert all(
        "SIMULATED" in effect.summary or "unchanged" in effect.summary
        for effect in first.agent_effects
        if effect.feasible
    )

    second = service.get_agent_effects(campaign.campaign_id)
    assert calls["count"] == 1
    assert second.model_dump() == first.model_dump()

    refined = service.refine_campaign(campaign.campaign_id, "Reduce budget to ₹6 lakh.")
    assert refined.current_revision.agent_effects == []
    assert calls["count"] == 1

    revised = service.get_agent_effects(campaign.campaign_id)
    assert calls["count"] == 2
    assert revised.revision_id == refined.current_revision.revision_id
    assert revised.agent_effects


def test_agent_effects_api_is_lazy_and_returns_404_for_unknown_campaign(monkeypatch):
    monkeypatch.setattr(main_module, "service", CampaignService(predictor=DummyPredictor()))
    client = TestClient(main_module.app)
    created = client.post("/api/campaigns", json={"sentence": SENTENCE})
    assert created.status_code == 200
    payload = created.json()
    campaign_id = payload["campaign_id"]
    assert payload["current_revision"]["agent_effects"] == []

    response = client.get(f"/api/campaigns/{campaign_id}/agent-effects")
    assert response.status_code == 200
    effects = response.json()
    assert effects["revision_id"] == payload["current_revision"]["revision_id"]
    assert len(effects["agent_effects"]) == 3
    assert client.get(f"/api/campaigns/{campaign_id}/agent-effects").json() == effects

    missing = client.get("/api/campaigns/camp-missing/agent-effects")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Campaign not found"


def test_plan_and_agent_effects_still_work_without_gemini(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(llm, "llm_parse_brief", lambda *args, **kwargs: None)
    monkeypatch.setattr(llm, "llm_compose_answer", lambda *args, **kwargs: None)
    service = CampaignService(predictor=DummyPredictor())
    campaign = service.create_campaign(SENTENCE)
    revision = campaign.current_revision
    assert campaign.parsed.brief_source == "fallback"
    assert revision.prediction_label == "DUMMY"
    assert revision.pricing_label == "SIMULATED"
    effects = service.get_agent_effects(campaign.campaign_id)
    assert len(effects.agent_effects) == 3
