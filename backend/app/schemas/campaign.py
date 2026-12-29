"""Pydantic schemas for the campaign planning API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ParsedIntent(BaseModel):
    original_sentence: str
    goal: str = ""
    budget_inr: float = Field(ge=0)
    platform: str = "YouTube"
    priorities: list[str] = []
    excluded_creators: list[str] = []
    included_creators: list[str] = []
    parse_method: str = "deterministic_fallback"
    warnings: list[str] = []


class FeatureContribution(BaseModel):
    feature: str
    value: float | str
    contribution: float | None = None


class PredictionOut(BaseModel):
    predicted_views: float
    lower_views: float
    upper_views: float
    log_prediction: float
    log_lower: float
    log_upper: float
    interval_level: float = 0.8
    predictor_mode: Literal["trained_model", "dummy"]
    prediction_label: str
    target_label: str = "APPROXIMATE DAY-7 PROXY"
    feature_explanations: list[FeatureContribution] = []
    caveats: list[str] = []


class HistoryComparison(BaseModel):
    history_count: int
    historical_avg_views_proxy: float | None = None
    sufficient_history: bool = False
    comparison: str


class AuditorOut(BaseModel):
    content_classification: str
    brand_relevance: float = Field(ge=0, le=1)
    brand_relevance_reasons: list[str] = []
    flags: list[str] = []
    review_required: bool = False
    assessment: str
    metrics: dict[str, float | int] = {}


class TrendOut(BaseModel):
    topic_key: str
    topic_label: str
    matched: bool
    growth_pct_14d: float
    direction: Literal["rising", "stable", "declining"]
    attention_proxy_only: bool = True
    note: str = ""
    forecast_note: str = ""


class ConflictOut(BaseModel):
    active: bool = False
    topic_label: str | None = None
    message: str | None = None
    spend_cap_inr: float | None = None
    verify_before_paying: bool = False
    evidence: list[str] = []


class CreatorPlanItem(BaseModel):
    creator_id: str
    category_id: int
    category_name: str
    tags: list[str]
    subscribers: int
    selected: bool
    allocation_inr: float
    simulated_price_inr: float
    pricing_label: str = "SIMULATED"
    predicted_views: float
    lower_views: float
    upper_views: float
    prediction: PredictionOut
    history: HistoryComparison
    auditor: AuditorOut
    trend: TrendOut
    conflict: ConflictOut
    value_per_rupee: float
    priority_weight: float
    selection_status: Literal["selected", "not_selected", "excluded", "blocked_by_conflict_cap"]
    status_reason: str


class WhyNotItem(BaseModel):
    creator_id: str
    category_name: str
    reason: str
    selection_status: str
    predicted_views: float
    simulated_price_inr: float
    value_per_rupee: float
    substitution: str | None = None
    conflict_verify: bool = False


class OpportunityCostItem(BaseModel):
    creator_id: str
    category_name: str
    predicted_views: float
    simulated_price_inr: float
    why: str


class GivenUpOut(BaseModel):
    summary: str
    dropped_creators: list[dict] = []
    added_creators: list[dict] = []
    budget_delta_inr: float = 0.0
    predicted_views_delta: float = 0.0
    opportunity_cost: list[OpportunityCostItem] = []


class ExplanationsOut(BaseModel):
    why_not: list[WhyNotItem] = []
    what_was_given_up: GivenUpOut
    what_could_prove_this_wrong: list[str] = []


class PlanConstraints(BaseModel):
    budget_inr: float
    platform: str
    priorities: list[str]
    excluded_creators: list[str]
    included_creators: list[str]


class PlanRevision(BaseModel):
    revision_id: str
    version: int
    created_at: datetime
    budget_inr: float
    allocated_inr: float
    remaining_inr: float
    predicted_total_views: float
    lower_total_views: float
    upper_total_views: float
    selected_creator_ids: list[str]
    items: list[CreatorPlanItem]
    constraints: PlanConstraints
    explanations: ExplanationsOut
    objective_score: float
    solver_status: str
    predictor_mode: str
    prediction_label: str
    pricing_label: str = "SIMULATED"
    approved: bool = False
    approved_at: datetime | None = None
    change_summary: str = ""


class RevisionSummary(BaseModel):
    revision_id: str
    version: int
    created_at: datetime
    budget_inr: float
    allocated_inr: float
    selected_creator_ids: list[str]
    predicted_total_views: float
    approved: bool
    change_summary: str = ""


class AgentReports(BaseModel):
    trend_scout: dict
    influencer_intel: dict
    campaign_auditor: dict


class CampaignOut(BaseModel):
    campaign_id: str
    as_of_date: str
    as_of_note: str
    status: str
    predictor_mode: str
    prediction_label: str
    pricing_label: str = "SIMULATED"
    current_revision: PlanRevision
    revisions: list[RevisionSummary]
    agents: AgentReports
    parsed: ParsedIntent
    approval_message: str | None = None


class CampaignCreateRequest(BaseModel):
    sentence: str = Field(min_length=3, max_length=2000)


class CampaignRefineRequest(BaseModel):
    sentence: str = Field(min_length=1, max_length=2000)


class CampaignApproveResponse(BaseModel):
    campaign_id: str
    approved_revision_id: str
    message: str
    revisions: list[RevisionSummary]
