"""Creator Pilot FastAPI application."""

from __future__ import annotations

import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

# Load backend/.env before importing services that read environment variables.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

from fastapi import FastAPI, HTTPException, Query  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.middleware.gzip import GZipMiddleware  # noqa: E402

from app.core.config import (  # noqa: E402
    AS_OF_DATE,
    PRICING_LABEL,
    frontend_origins,
)
from app.schemas.campaign import (  # noqa: E402
    AgentEffectsOut,
    CampaignApproveResponse,
    CampaignCreateRequest,
    CampaignOut,
    CampaignRefineRequest,
    ConflictOverrideRequest,
    CreatorSearchResponse,
)
from app.services import llm  # noqa: E402
from app.services.campaign_service import CampaignService  # noqa: E402


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    threading.Thread(
        target=service.warm_predictions,
        name="creator-pilot-prediction-warmup",
        daemon=True,
    ).start()
    yield


app = FastAPI(
    title="Creator Pilot API",
    description="AI-native creator campaign planning and optimisation system",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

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
        "trained_model": predictor.mode == "trained_model",
        "prediction_label": predictor.prediction_label,
        "pricing_label": PRICING_LABEL,
        "llm_available": llm.llm_available(),
        "llm_model": llm.gemini_model(),
        "llm_quota_limited": llm.llm_quota_limited(),
        "llm_fallback_notice": llm.fallback_notice(),
    }


def _api_campaign(campaign: CampaignOut) -> CampaignOut:
    return service.compact_campaign_for_api(campaign)


@app.post("/api/campaigns", response_model=CampaignOut)
def create_campaign(request: CampaignCreateRequest) -> CampaignOut:
    try:
        return _api_campaign(service.create_campaign(request.sentence))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/campaigns/{campaign_id}", response_model=CampaignOut)
def get_campaign(campaign_id: str) -> CampaignOut:
    try:
        return _api_campaign(service.get_campaign(campaign_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Campaign not found") from exc


@app.get(
    "/api/campaigns/{campaign_id}/agent-effects",
    response_model=AgentEffectsOut,
)
def get_campaign_agent_effects(campaign_id: str) -> AgentEffectsOut:
    try:
        return service.get_agent_effects(campaign_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Campaign not found") from exc


@app.get(
    "/api/campaigns/{campaign_id}/creators",
    response_model=CreatorSearchResponse,
)
def search_campaign_creators(
    campaign_id: str,
    q: str = Query(min_length=2, max_length=100),
    limit: int = Query(default=30, ge=1, le=50),
) -> CreatorSearchResponse:
    try:
        return service.search_creators(campaign_id, q, limit)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Campaign not found") from exc


@app.post("/api/campaigns/{campaign_id}/refine", response_model=CampaignOut)
def refine_campaign(campaign_id: str, request: CampaignRefineRequest) -> CampaignOut:
    try:
        return _api_campaign(service.refine_campaign(campaign_id, request.sentence))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Campaign not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post(
    "/api/campaigns/{campaign_id}/conflicts/{creator_id}/override",
    response_model=CampaignOut,
)
def override_conflict_cap(
    campaign_id: str,
    creator_id: str,
    request: ConflictOverrideRequest,
) -> CampaignOut:
    try:
        return _api_campaign(service.override_conflict(campaign_id, creator_id, request.confirm))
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
