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
  assumptions: string[]
}

export interface AssistantResponse {
  route: 'change_plan' | 'answer_question' | 'ask_to_approve'
  message: string
  source: 'ai' | 'fallback'
  understanding_source: 'ai' | 'fallback'
  question: string
  changed: string[]
  approved: boolean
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
  attention_proxy_only: boolean
  note: string
  forecast_note: string
}

export interface ConflictOut {
  active: boolean
  topic_label: string | null
  message: string | null
  spend_cap_inr: number | null
  verify_before_paying: boolean
  evidence: string[]
}

export interface CreatorPlanItem {
  creator_id: string
  category_id: number
  category_name: string
  tags: string[]
  primary_topic: string
  topic_confidence: number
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
  topic_coverage: Record<string, number>
  relevance_filter_applied: boolean
  relevance_filter_note: string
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
  last14_mean_views: number
  next14_mean_views_forecast: number | null
  forecast_note: string
  attention_proxy_only: boolean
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
    }
    influencer_intel: Record<string, unknown>
    campaign_auditor: {
      flagged_creators: Array<{
        creator_id: string
        review_required: boolean
        flags: string[]
        conflict_active: boolean
      }>
      conflict_resolutions: Array<Record<string, unknown>>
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
  prediction_label: string
  pricing_label: string
  llm_available: boolean
  llm_model?: string
}
