"""Pydantic schemas for the campaign planning API."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class CampaignBrief(BaseModel):
    product: str = Field(default="", max_length=200)
    audience: str = Field(default="", max_length=200)
    goal_metric: str = Field(default="views", max_length=80)
    budget_inr: float | None = Field(default=None, ge=0)
    topics: list[str] = Field(default_factory=list, max_length=12)
    creator_categories: list[str] = Field(default_factory=list, max_length=12)
    things_to_avoid: list[str] = Field(default_factory=list, max_length=12)
    include_creators: list[str] = Field(default_factory=list, max_length=20)
    exclude_creators: list[str] = Field(default_factory=list, max_length=20)
    go_live_date: date | None = None
    go_live_date_issue: str | None = None
    assumptions: list[str] = Field(default_factory=list, max_length=12)


class ParsedIntent(BaseModel):
    original_sentence: str
    goal: str = ""
    budget_inr: float = Field(ge=0)
    platform: str = "YouTube"
    priorities: list[str] = []
    campaign_topics: list[str] = []
    preferred_categories: list[str] = []
    excluded_creators: list[str] = []
    included_creators: list[str] = []
    max_budget_share_per_creator: float = Field(default=0.25, ge=0.01, le=1.0)
    minimum_creators: int = Field(default=3, ge=1, le=100)
    brief: CampaignBrief = Field(default_factory=CampaignBrief)
    conflict_overrides: list[str] = Field(default_factory=list, max_length=20)
    brief_source: Literal["ai", "fallback"] = "fallback"
    parse_method: str = "deterministic_fallback"
    warnings: list[str] = []


MessageAction = Literal[
    "change_budget",
    "exclude_categories",
    "allow_categories",
    "change_priorities",
    "add_categories",
    "update_brief",
    "ask_for_budget",
    "hypothetical_budget",
    "what_if_go_live",
    "approval_mention",
    "not_ready_to_approve",
    "explain_limitation",
    "ask_question",
    "no_change",
]


class MessageInterpretation(BaseModel):
    action: MessageAction = "ask_question"
    budget_inr: float | None = Field(default=None, ge=0)
    budget_delta_inr: float | None = Field(
        default=None,
        description=(
            "Signed relative budget change stated by the manager. Negative means reduce/cut, "
            "positive means increase/add. Python applies it to the current budget."
        ),
    )
    avoid_add: list[str] = Field(default_factory=list, max_length=12)
    avoid_remove: list[str] = Field(default_factory=list, max_length=12)
    priorities_add: list[str] = Field(default_factory=list, max_length=12)
    priorities_remove: list[str] = Field(default_factory=list, max_length=12)
    topics_add: list[str] = Field(default_factory=list, max_length=12)
    creator_categories_add: list[str] = Field(default_factory=list, max_length=12)
    include_creator_ids: list[str] = Field(default_factory=list, max_length=20)
    exclude_creator_ids: list[str] = Field(default_factory=list, max_length=20)
    max_budget_share_per_creator: float | None = Field(default=None, ge=0.01, le=1.0)
    minimum_creators: int | None = Field(default=None, ge=1, le=100)
    product: str = Field(default="", max_length=200)
    audience: str = Field(default="", max_length=200)
    goal_metric: str = Field(default="", max_length=80)
    topics: list[str] | None = Field(default=None, max_length=12)
    creator_categories: list[str] | None = Field(default=None, max_length=12)
    notes: list[str] = Field(default_factory=list, max_length=8)


class AssistantResponse(BaseModel):
    route: Literal["change_plan", "answer_question", "ask_to_approve"]
    message: str
    source: Literal["ai", "fallback"] = "fallback"
    understanding_source: Literal["ai", "fallback"] = "fallback"
    question: str = ""
    understood: str = ""
    changed: list[str] = []
    approved: bool = False
    fallback_notice: str = ""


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
    primary_topic: str = "other"
    topic_confidence: float = Field(default=0.0, ge=0, le=1)
    brand_relevance: float = Field(ge=0, le=1)
    brand_relevance_reasons: list[str] = []
    brand_fit_reason: str = ""
    flags: list[str] = []
    review_required: bool = False
    assessment: str
    data_completeness: float = Field(default=0.0, ge=0, le=1)
    data_completeness_note: str = ""
    metrics: dict[str, float | int] = {}


class TrendOut(BaseModel):
    topic_key: str
    topic_label: str
    matched: bool
    growth_pct_14d: float
    direction: Literal["rising", "stable", "declining", "not_enough_data"]
    data_sufficient: bool = True
    median_daily_views: float | None = None
    attention_proxy_only: bool = True
    note: str = ""
    forecast_note: str = ""
    priority_weight_multiplier: float = 1.0
    go_live_warning: str | None = None


class ConflictOut(BaseModel):
    active: bool = False
    topic_label: str | None = None
    message: str | None = None
    rule: str = ""
    spend_cap_inr: float | None = None
    effective_spend_cap_inr: float | None = None
    spend_cap_enforced: bool = False
    verify_before_paying: bool = False
    override_applied: bool = False
    override_note: str | None = None
    evidence: list[str] = []


class RisingCreatorOut(BaseModel):
    flagged: bool = False
    label: str = "Not marked"
    ratio_views_to_followers: float | None = None
    supporting_posts: int = 0
    min_posts: int = 3
    threshold_ratio: float = 0.05
    note: str = ""


class RecommendationOut(BaseModel):
    why: str
    predicted_range_low_views: float
    predicted_range_high_views: float
    predicted_range_text: str
    earlier_posts: int
    earlier_posts_note: str
    main_risk: str
    what_would_prove_it_wrong: str


class AgentEffectOut(BaseModel):
    agent: Literal["trend_scout", "influencer_intel", "campaign_auditor"]
    label: str
    without_agent_assumption: str
    summary: str
    creators_added_without_agent: list[str] = []
    creators_dropped_without_agent: list[str] = []
    added_count: int = 0
    dropped_count: int = 0
    spend_shifted_inr: float = 0.0
    allocation_changes: list[dict[str, float | str]] = []
    feasible: bool = True
    note: str = ""


class BacktestOut(BaseModel):
    window_count: int
    horizon_days: int
    min_train_days: int
    step_days: int
    first_cutoff: str
    last_cutoff: str
    model_mae_log1p: float
    naive_mae_log1p: float
    model_rmse_log1p: float
    naive_rmse_log1p: float
    model_mae_views: float
    naive_mae_views: float
    model_wins: int
    naive_wins: int
    baseline: str
    note: str


class TimingAssessmentOut(BaseModel):
    topic_key: str
    topic_label: str
    overall_direction: Literal["rising", "stable", "declining", "not_enough_data"]
    timing_status: Literal[
        "rising_into_go_live",
        "declining_before_go_live",
        "fading_before_go_live",
        "stable_into_go_live",
        "beyond_horizon",
        "before_as_of",
        "insufficient_forecast_data",
        "not_enough_data",
        "not_applicable",
    ]
    warning: str | None = None
    evidence: list[str] = []
    forecast_available: bool = True


class GoLiveOut(BaseModel):
    date: str
    source: Literal["manager", "assumed"]
    assumption_note: str
    forecast_window_start: str
    forecast_window_end: str
    forecast_horizon_days: int = 14
    warnings: list[str] = []
    timing_assessments: list[TimingAssessmentOut] = []


class CreatorPlanItem(BaseModel):
    creator_id: str
    category_id: int
    category_name: str
    tags: list[str]
    primary_topic: str = "other"
    topic_confidence: float = 0.0
    supported_by_metadata: bool = True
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
    trend_priority_multiplier: float = 1.0
    rising_creator: RisingCreatorOut = Field(default_factory=RisingCreatorOut)
    recommendation: RecommendationOut
    selection_status: Literal[
        "selected",
        "not_selected",
        "excluded",
        "blocked_by_conflict_cap",
        "filtered_out_by_relevance",
    ]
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
    dropped_count: int = 0
    added_count: int = 0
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
    campaign_topics: list[str] = []
    excluded_creators: list[str]
    included_creators: list[str]
    things_to_avoid: list[str] = []
    preferred_categories: list[str] = []
    max_budget_share_per_creator: float = 0.25
    minimum_creators: int = 3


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
    total_range_note: str = "Plain sum of per-creator 80% bounds; not a joint 80% plan interval."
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
    pool_size: int = 0
    relevant_candidates: int = 0
    filtered_out_by_relevance: int = 0
    excluded_by_avoid: int = 0
    eligible_candidates: int = 0
    solve_time_ms: float = 0.0
    plan_time_ms: float = 0.0
    coverage_note: str = ""
    shortage_warnings: list[str] = []
    supported_spend_share: float = 0.0
    supported_spend_target: float = 0.7
    supported_spend_rule_met: bool = True
    topic_coverage: dict[str, int] = {}
    relevance_filter_applied: bool = True
    relevance_filter_note: str = ""
    disagreement_rule: str = ""
    go_live: GoLiveOut
    agent_effects: list[AgentEffectOut] = []


class RevisionSummary(BaseModel):
    revision_id: str
    version: int
    created_at: datetime
    budget_inr: float
    allocated_inr: float
    selected_creator_ids: list[str]
    predicted_total_views: float
    lower_total_views: float = 0.0
    upper_total_views: float = 0.0
    total_range_note: str = "Plain sum of per-creator 80% bounds; not a joint 80% plan interval."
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
    assistant_response: AssistantResponse | None = None
    follow_up_question: str | None = None


class CampaignCreateRequest(BaseModel):
    sentence: str = Field(min_length=3, max_length=2000)


class CampaignRefineRequest(BaseModel):
    sentence: str = Field(min_length=1, max_length=2000)


class CampaignApproveResponse(BaseModel):
    campaign_id: str
    approved_revision_id: str
    message: str
    revisions: list[RevisionSummary]


class ConflictOverrideRequest(BaseModel):
    confirm: bool = False


class CreatorSearchResponse(BaseModel):
    query: str
    total_alternatives: int
    total_matches: int
    returned: int
    items: list[CreatorPlanItem] = []
