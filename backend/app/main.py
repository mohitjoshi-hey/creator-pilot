"""Creator Pilot FastAPI application."""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

# Load backend/.env before importing services that read environment variables.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.core.config import AS_OF_DATE, PRICING_LABEL  # noqa: E402
from app.schemas.campaign import (  # noqa: E402
    CampaignApproveResponse,
    CampaignCreateRequest,
    CampaignOut,
    CampaignRefineRequest,
)
from app.services import llm  # noqa: E402
from app.services.campaign_service import CampaignService  # noqa: E402

app = FastAPI(
    title="Creator Pilot API",
    description="AI-native creator campaign planning and optimisation system",
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

service = CampaignService()


@app.get("/")
def home() -> dict:
    return {"message": "Creator Pilot API is running", "version": "0.2.0"}


@app.get("/health")
def health() -> dict:
    predictor = service.predictor
    return {
        "status": "healthy",
        "as_of_date": AS_OF_DATE,
        "predictor_mode": predictor.mode,
        "prediction_label": predictor.prediction_label,
        "pricing_label": PRICING_LABEL,
        "llm_available": llm.llm_available(),
        "llm_model": llm.gemini_model(),
    }


@app.post("/api/campaigns", response_model=CampaignOut)
def create_campaign(request: CampaignCreateRequest) -> CampaignOut:
    try:
        return service.create_campaign(request.sentence)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/campaigns/{campaign_id}", response_model=CampaignOut)
def get_campaign(campaign_id: str) -> CampaignOut:
    try:
        return service.get_campaign(campaign_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Campaign not found") from exc


@app.post("/api/campaigns/{campaign_id}/refine", response_model=CampaignOut)
def refine_campaign(campaign_id: str, request: CampaignRefineRequest) -> CampaignOut:
    try:
        return service.refine_campaign(campaign_id, request.sentence)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Campaign not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post(
    "/api/campaigns/{campaign_id}/approve",
    response_model=CampaignApproveResponse,
)
def approve_campaign(campaign_id: str) -> CampaignApproveResponse:
    try:
        return service.approve_campaign(campaign_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Campaign not found") from exc
