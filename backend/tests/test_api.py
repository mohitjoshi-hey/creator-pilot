from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["as_of_date"] == "2024-12-10"
    assert payload["pricing_label"] == "SIMULATED"
    assert payload["predictor_mode"] in ("trained_model", "dummy")


def test_campaign_flow_budget_reduction_and_approval():
    client = TestClient(app)
    response = client.post(
        "/api/campaigns",
        json={
            "sentence": (
                "Plan a YouTube campaign for an AI productivity app with a budget of "
                "₹10 lakh, prioritising education and technology."
            )
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["parsed"]["budget_inr"] == 1_000_000
    assert data["pricing_label"] == "SIMULATED"
    assert data["current_revision"]["budget_inr"] == 1_000_000
    assert data["current_revision"]["version"] == 1
    assert data["as_of_date"] == "2024-12-10"
    campaign_id = data["campaign_id"]

    refine = client.post(
        f"/api/campaigns/{campaign_id}/refine",
        json={"sentence": "Reduce budget to ₹6 lakh."},
    )
    assert refine.status_code == 200
    revised = refine.json()
    assert revised["current_revision"]["version"] == 2
    assert revised["current_revision"]["budget_inr"] == 600_000
    assert revised["current_revision"]["allocated_inr"] <= 600_000
    assert len(revised["revisions"]) == 2
    given_up = revised["current_revision"]["explanations"]["what_was_given_up"]
    assert given_up["budget_delta_inr"] == -400_000

    approve = client.post(f"/api/campaigns/{campaign_id}/approve")
    assert approve.status_code == 200
    approved = approve.json()
    assert approved["revisions"][-1]["approved"] is True
    assert len(approved["revisions"]) == 2

    fetched = client.get(f"/api/campaigns/{campaign_id}")
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "approved"


def test_invalid_constraints_return_400():
    client = TestClient(app)
    response = client.post(
        "/api/campaigns",
        json={"sentence": "Plan a campaign with ₹5 lakh and exclude CP-9999."},
    )
    assert response.status_code == 400
    assert "Unknown creator" in response.json()["detail"]
