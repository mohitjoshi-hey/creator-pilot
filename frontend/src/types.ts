export interface CampaignBrief {
  product: string
  audience: string
  goal_metric: string
  budget_inr: number | null
  topics: string[]
  creator_categories: string[]
  things_to_avoid: string[]
  include_creators: string[]
  exclude_creators: string[]
  go_live_date: string | null
  go_live_date_issue?: string | null
  assumptions: string[]
}

export interface AssistantResponse {
  route: 'change_plan' | 'answer_question' | 'ask_to_approve'
  message: string
  source: 'ai' | 'fallback'
  understanding_source: 'ai' | 'fallback'
  question: string
  understood: string
  changed: string[]
  approved: boolean
  fallback_notice?: string
}

export interface ParsedIntent {
  original_sentence: string
  goal: string
  budget_inr: number
  platform: string
  priorities: string[]
  campaign_topics: string[]
  preferred_categories: string[]
  excluded_creators: string[]
  included_creators: string[]
  max_budget_share_per_creator: number
  minimum_creators: number
  brief: CampaignBrief
  brief_source: 'ai' | 'fallback'
  parse_method: string
  warnings: string[]
}

export interface FeatureContribution {
  feature: string
  value: number | string
  contribution: number | null
}

export interface PredictionOut {
  predicted_views: number
  lower_views: number
  upper_views: number
  log_prediction: number
  log_lower: number
  log_upper: number
  interval_level: number
  predictor_mode: string
  prediction_label: string
  target_label: string
  feature_explanations: FeatureContribution[]
  caveats: string[]
}

export interface HistoryComparison {
  history_count: number
  historical_avg_views_proxy: number | null
  sufficient_history: boolean
  comparison: string
}

export interface AuditorOut {
  content_classification: string
  primary_topic: string
  topic_confidence: number
  brand_relevance: number
  brand_relevance_reasons: string[]
  brand_fit_reason: string
  flags: string[]
  review_required: boolean
  assessment: string
  data_completeness: number
  data_completeness_note: string
  metrics: Record<string, number>
}

export interface TrendOut {
  topic_key: string
  topic_label: string
  matched: boolean
  growth_pct_14d: number
  direction: string
  data_sufficient?: boolean
  median_daily_views?: number | null
  attention_proxy_only: boolean
  note: string
  forecast_note: string
  priority_weight_multiplier: number
  go_live_warning: string | null
}

export interface ConflictOut {
  active: boolean
  topic_label: string | null
  message: string | null
  rule: string
  spend_cap_inr: number | null
  effective_spend_cap_inr: number | null
  spend_cap_enforced: boolean
  verify_before_paying: boolean
  override_applied: boolean
  override_note: string | null
  evidence: string[]
}

export interface RisingCreatorOut {
  flagged: boolean
  label: string
  ratio_views_to_followers: number | null
  supporting_posts: number
  min_posts: number
  threshold_ratio: number
  note: string
}

export interface RecommendationOut {
  why: string
  predicted_range_low_views: number
  predicted_range_high_views: number
  predicted_range_text: string
  earlier_posts: number
  earlier_posts_note: string
  main_risk: string
  what_would_prove_it_wrong: string
}

export interface AgentEffectOut {
  agent: 'trend_scout' | 'influencer_intel' | 'campaign_auditor'
  label: string
  without_agent_assumption: string
  summary: string
  creators_added_without_agent: string[]
  creators_dropped_without_agent: string[]
  added_count: number
  dropped_count: number
  spend_shifted_inr: number
  allocation_changes: Array<{
    creator_id: string
    with_agent_inr: number
    without_agent_inr: number
  }>
  feasible: boolean
  note: string
}

export interface BacktestOut {
  window_count: number
  horizon_days: number
  min_train_days: number
  step_days: number
  first_cutoff: string
  last_cutoff: string
  model_mae_log1p: number
  naive_mae_log1p: number
  model_rmse_log1p: number
  naive_rmse_log1p: number
  model_mae_views: number
  naive_mae_views: number
  model_wins: number
  naive_wins: number
  baseline: string
  note: string
}

export interface BacktestSummary {
  topic_count: number
  window_count_total: number
  mean_model_mae_log1p: number
  mean_naive_mae_log1p: number
  mean_model_rmse_log1p: number
  mean_naive_rmse_log1p: number
  model_wins: number
  naive_wins: number
  horizon_days: number
  min_train_days: number
  step_days: number
  min_recent_days: number
  note: string
}

export interface TimingAssessmentOut {
  topic_key: string
  topic_label: string
  overall_direction: string
  timing_status:
    | 'rising_into_go_live'
    | 'declining_before_go_live'
    | 'fading_before_go_live'
    | 'stable_into_go_live'
    | 'beyond_horizon'
    | 'before_as_of'
    | 'insufficient_forecast_data'
    | 'not_enough_data'
    | 'not_applicable'
  warning: string | null
  evidence: string[]
  forecast_available: boolean
}

export interface GoLiveOut {
  date: string
  source: 'manager' | 'assumed'
  assumption_note: string
  forecast_window_start: string
  forecast_window_end: string
  forecast_horizon_days: number
  warnings: string[]
  timing_assessments: TimingAssessmentOut[]
}

export interface CreatorPlanItem {
  creator_id: string
  category_id: number
  category_name: string
  tags: string[]
  primary_topic: string
  topic_confidence: number
  supported_by_metadata?: boolean
  subscribers: number
  selected: boolean
  allocation_inr: number
  simulated_price_inr: number
  pricing_label: string
  predicted_views: number
  lower_views: number
  upper_views: number
  prediction: PredictionOut
  history: HistoryComparison
  auditor: AuditorOut
  trend: TrendOut
  conflict: ConflictOut
  value_per_rupee: number
  priority_weight: number
  trend_priority_multiplier: number
  rising_creator: RisingCreatorOut
  recommendation: RecommendationOut
  selection_status: string
  status_reason: string
}

export interface WhyNotItem {
  creator_id: string
  category_name: string
  reason: string
  selection_status: string
  predicted_views: number
  simulated_price_inr: number
  value_per_rupee: number
  substitution: string | null
  conflict_verify: boolean
}

export interface OpportunityCostItem {
  creator_id: string
  category_name: string
  predicted_views: number
  simulated_price_inr: number
  why: string
}

export interface GivenUpOut {
  summary: string
  dropped_creators: Array<Record<string, string | number>>
  added_creators: Array<Record<string, string | number>>
  dropped_count: number
  added_count: number
  budget_delta_inr: number
  predicted_views_delta: number
  opportunity_cost: OpportunityCostItem[]
}

export interface ExplanationsOut {
  why_not: WhyNotItem[]
  what_was_given_up: GivenUpOut
  what_could_prove_this_wrong: string[]
}

export interface PlanRevision {
  revision_id: string
  version: number
  created_at: string
  budget_inr: number
  allocated_inr: number
  remaining_inr: number
  predicted_total_views: number
  lower_total_views: number
  upper_total_views: number
  total_range_note: string
  selected_creator_ids: string[]
  items: CreatorPlanItem[]
  constraints: {
    budget_inr: number
    platform: string
    priorities: string[]
    campaign_topics: string[]
    excluded_creators: string[]
    included_creators: string[]
    things_to_avoid: string[]
    preferred_categories: string[]
    max_budget_share_per_creator: number
    minimum_creators: number
  }
  explanations: ExplanationsOut
  objective_score: number
  solver_status: string
  predictor_mode: string
  prediction_label: string
  pricing_label: string
  approved: boolean
  approved_at: string | null
  change_summary: string
  pool_size: number
  relevant_candidates: number
  filtered_out_by_relevance: number
  excluded_by_avoid: number
  eligible_candidates: number
  solve_time_ms: number
  plan_time_ms: number
  coverage_note: string
  shortage_warnings: string[]
  supported_spend_share: number
  supported_spend_target: number
  supported_spend_rule_met: boolean
  topic_coverage: Record<string, number>
  relevance_filter_applied: boolean
  relevance_filter_note: string
  disagreement_rule: string
  go_live: GoLiveOut
  agent_effects: AgentEffectOut[]
}

export interface AgentEffectsOut {
  revision_id: string
  agent_effects: AgentEffectOut[]
}

export interface CreatorSearchResponse {
  query: string
  total_alternatives: number
  total_matches: number
  returned: number
  items: CreatorPlanItem[]
}

export interface RevisionSummary {
  revision_id: string
  version: number
  created_at: string
  budget_inr: number
  allocated_inr: number
  selected_creator_ids: string[]
  predicted_total_views: number
  approved: boolean
  change_summary: string
}

export interface TrendTopic {
  topic_key: string
  topic_label: string
  growth_pct_14d: number
  direction: string
  data_sufficient?: boolean
  median_daily_views?: number | null
  last14_mean_views: number
  next14_mean_views_forecast: number | null
  forecast_note: string
  attention_proxy_only: boolean
  backtest: BacktestOut | null
}

export interface CampaignOut {
  campaign_id: string
  as_of_date: string
  as_of_note: string
  status: string
  predictor_mode: string
  prediction_label: string
  pricing_label: string
  current_revision: PlanRevision
  revisions: RevisionSummary[]
  agents: {
    trend_scout: {
      as_of_date: string
      source: string
      attention_proxy_only: boolean
      proxy_note: string
      topics: TrendTopic[]
      warnings: string[]
      forecast_horizon_days: number
      forecast_window_start: string
      forecast_window_end: string
      backtest_summary: BacktestSummary | null
      weight_assumption: string
    }
    influencer_intel: Record<string, unknown>
    campaign_auditor: {
      flagged_creators: Array<{
        creator_id: string
        review_required: boolean
        flags: string[]
        conflict_active: boolean
      }>
      conflict_resolutions: Array<{
        creator_id: string
        topic_label: string | null
        message: string | null
        rule: string
        spend_cap_inr: number | null
        effective_spend_cap_inr?: number | null
        spend_cap_enforced: boolean
        verify_before_paying: boolean
        override_applied: boolean
        override_note: string | null
        evidence: string[]
      }>
      disagreement_rule: string
      assessment_note: string
    }
  }
  parsed: ParsedIntent
  approval_message: string | null
  assistant_response: AssistantResponse | null
  follow_up_question: string | null
}

export interface HealthOut {
  status: string
  as_of_date: string
  predictor_mode: string
  trained_model?: boolean
  prediction_label: string
  pricing_label: string
  llm_available: boolean
  llm_model?: string
  llm_quota_limited?: boolean
  llm_fallback_notice?: string
}
