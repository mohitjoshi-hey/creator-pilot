import { useEffect, useMemo, useState } from 'react'
import {
  ChevronDown,
  ChevronUp,
  GitCompareArrows,
  RefreshCw,
  Search,
  ShieldAlert,
} from 'lucide-react'
import { formatInr, formatViews, searchCampaignCreators } from '../api'
import type {
  AgentEffectOut,
  CampaignOut,
  CreatorPlanItem,
  CreatorSearchResponse,
  WhyNotItem,
} from '../types'
import {
  REVIEW_DISCLOSURE,
  agentAffectsPhrase,
  agentInputLabel,
  featureLabel,
  plainLanguage,
  selectionStatusLabel,
} from '../lib/copy'
import {
  Alert,
  Button,
  EmptyState,
  Panel,
  SectionHeading,
  StatusTag,
  TabList,
  TabPanel,
  inputClass,
  type Tone,
} from './ui'

type CreatorsTabId = 'picked' | 'needs_review' | 'excluded' | 'why_not' | 'search'

function statusTone(status: CreatorPlanItem['selection_status']): Tone {
  if (status === 'selected') return 'success'
  if (status === 'excluded') return 'danger'
  if (status === 'blocked_by_conflict_cap') return 'warning'
  return 'neutral'
}

function historyLabel(item: CreatorPlanItem): string {
  if (item.history.sufficient_history) return `${item.history.history_count} earlier posts`
  if (item.history.history_count > 0) return `${item.history.history_count} earlier (limited)`
  return 'No usable history'
}

function effectsForCreator(effects: AgentEffectOut[], creatorId: string): AgentEffectOut[] {
  return effects.filter(
    (effect) =>
      effect.allocation_changes.some((change) => change.creator_id === creatorId) ||
      effect.creators_added_without_agent.includes(creatorId) ||
      effect.creators_dropped_without_agent.includes(creatorId),
  )
}

function CreatorRow({
  item,
  busy,
  pendingAction,
  agentEffects,
  disagreementRule,
  supportedSpendRuleMet,
  supportedSpendTargetPct,
  onExclude,
  onInclude,
  onOverrideConflict,
}: {
  item: CreatorPlanItem
  busy: boolean
  pendingAction: string | null
  agentEffects: AgentEffectOut[]
  disagreementRule: string
  supportedSpendRuleMet: boolean
  supportedSpendTargetPct: number
  onExclude: (id: string) => void
  onInclude: (id: string) => void
  onOverrideConflict: (id: string) => void
}) {
  const [expanded, setExpanded] = useState(false)
  const [confirmingOverride, setConfirmingOverride] = useState(false)
  const holdPending = item.conflict.active && !item.conflict.override_applied
  const needsReview = item.auditor.review_required
  const affectedEffects = effectsForCreator(agentEffects, item.creator_id)
  const excludePending = busy && pendingAction === `Exclude ${item.creator_id}.`
  const includePending = busy && pendingAction === `Include ${item.creator_id}.`
  const overridePending = busy && pendingAction === `Override ${item.creator_id}.`

  return (
    <div
      className={`border-b border-slate-200 last:border-b-0 ${
        item.selected ? 'bg-white' : 'bg-slate-50/40'
      }`}
    >
      <div className="px-4 py-4 sm:px-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-slate-950">{item.creator_id}</span>
              <StatusTag tone={statusTone(item.selection_status)}>
                {selectionStatusLabel(item.selection_status)}
              </StatusTag>
              {item.rising_creator.flagged && (
                <span title={item.rising_creator.note}>
                  <StatusTag tone="accent">Emerging creator to review</StatusTag>
                </span>
              )}
              {item.selected && item.supported_by_metadata === false && (
                <span title={plainLanguage(item.status_reason)}>
                  <StatusTag tone="warning">
                    {supportedSpendRuleMet
                      ? `Category/tags weak · allowed within ${supportedSpendTargetPct}% spend rule`
                      : `Category/tags weak · fallback below ${supportedSpendTargetPct}% target`}
                  </StatusTag>
                </span>
              )}
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
              <StatusTag tone="accent">{item.primary_topic}</StatusTag>
              <span>{item.category_name}</span>
              <span aria-hidden="true">·</span>
              <span>{formatViews(item.subscribers)} subscribers</span>
              <span aria-hidden="true">·</span>
              <span>topic confidence {Math.round((item.topic_confidence ?? 0) * 100)}%</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setExpanded((value) => !value)}
              aria-expanded={expanded}
              aria-controls={`creator-details-${item.creator_id}`}
            >
              {expanded ? (
                <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              Details
            </Button>
            {holdPending ? (
              <Button
                size="sm"
                variant="secondary"
                disabled={busy}
                onClick={() => setConfirmingOverride(true)}
              >
                <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                Override hold after review
              </Button>
            ) : item.selected ? (
              <Button
                size="sm"
                variant="danger"
                disabled={busy}
                aria-busy={excludePending}
                onClick={() => onExclude(item.creator_id)}
              >
                {excludePending && (
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                )}
                {excludePending ? 'Updating plan...' : 'Exclude'}
              </Button>
            ) : (
              <Button
                size="sm"
                variant="secondary"
                disabled={busy}
                aria-busy={includePending}
                onClick={() => onInclude(item.creator_id)}
              >
                {includePending && (
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                )}
                {includePending ? 'Updating plan...' : 'Include'}
              </Button>
            )}
          </div>
        </div>

        {holdPending && confirmingOverride && (
          <div className="mt-4 rounded-md border border-amber-300 bg-amber-50 p-3 text-xs leading-5 text-amber-950">
            <p>
              Confirm that a human reviewed the conflicting evidence below. Overriding creates a
              new revision, lifts the payment hold so the creator is eligible, and keeps the
              original evidence and Verify before paying note on record.
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="primary"
                disabled={busy}
                aria-busy={overridePending}
                onClick={() => onOverrideConflict(item.creator_id)}
              >
                {overridePending && (
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                )}
                {overridePending ? 'Updating plan...' : 'Confirm override after review'}
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={busy}
                onClick={() => setConfirmingOverride(false)}
              >
                Cancel
              </Button>
            </div>
          </div>
        )}

        <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 text-sm sm:grid-cols-4">
          <div>
            <dt className="text-xs text-slate-500">Brand fit</dt>
            <dd className="mt-0.5 font-semibold tabular-nums text-slate-900">
              {Math.round(item.auditor.brand_relevance * 100)}%
            </dd>
            <div className="text-xs text-slate-500">
              {Math.round((item.auditor.data_completeness ?? 0) * 100)}% data completeness
            </div>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Simulated allocation</dt>
            <dd className="mt-0.5 font-semibold tabular-nums text-slate-900">
              {formatInr(item.allocation_inr)}
            </dd>
            <div className="text-xs tabular-nums text-slate-500">
              Simulated price {formatInr(item.simulated_price_inr)} · value/₹{' '}
              {item.value_per_rupee.toFixed(2)}
            </div>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Estimated views</dt>
            <dd className="mt-0.5 font-semibold tabular-nums text-slate-900">
              {formatViews(item.predicted_views)}
            </dd>
            <div className="text-xs tabular-nums text-slate-500">
              80% {formatViews(item.lower_views)} – {formatViews(item.upper_views)}
            </div>
          </div>
          <div>
            <dt className="text-xs text-slate-500">History</dt>
            <dd className="mt-0.5">
              <StatusTag tone={item.history.sufficient_history ? 'neutral' : 'warning'}>
                {historyLabel(item)}
              </StatusTag>
            </dd>
          </div>
        </dl>

        <div className="mt-3 flex flex-wrap gap-1.5">
          <StatusTag
            tone={item.trend.direction === 'rising' && item.trend.matched ? 'accent' : 'neutral'}
          >
            {item.trend.matched
              ? `${item.trend.topic_label} signal ${item.trend.growth_pct_14d >= 0 ? '+' : ''}${item.trend.growth_pct_14d}%`
              : 'No topic signal match'}
          </StatusTag>
          {needsReview && !item.conflict.active && (
            <StatusTag tone="warning">Needs human review</StatusTag>
          )}
          {item.conflict.verify_before_paying && (
            <StatusTag tone="warning">
              <ShieldAlert className="mr-1 h-3 w-3" aria-hidden="true" />
              Verify before paying
            </StatusTag>
          )}
          {item.rising_creator.flagged && (
            <StatusTag tone="accent">
              {item.rising_creator.label} · {item.rising_creator.supporting_posts} posts
              {item.rising_creator.ratio_views_to_followers !== null
                ? ` · ${item.rising_creator.ratio_views_to_followers.toFixed(2)}x followers`
                : ''}
            </StatusTag>
          )}
          {affectedEffects.map((effect) => (
            <StatusTag key={effect.agent} tone="accent">
              {agentAffectsPhrase(effect.agent)}
            </StatusTag>
          ))}
          {item.conflict.active && <StatusTag tone="warning">Agents disagree · payment hold</StatusTag>}
        </div>
      </div>

      {item.conflict.active && (
        <div className="mx-4 mb-4 rounded-md border border-amber-200 bg-amber-50 px-3.5 py-3 text-sm text-amber-950 sm:mx-5">
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <div className="min-w-0">
              <div className="font-semibold">Payment hold: Verify before paying</div>
              <p className="mt-1 leading-5">{plainLanguage(item.conflict.message ?? '')}</p>
              {item.conflict.evidence.length > 0 && (
                <ul className="mt-2 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-900">
                  {item.conflict.evidence.map((evidence) => (
                    <li key={evidence}>{plainLanguage(evidence)}</li>
                  ))}
                </ul>
              )}
              <div className="mt-1.5 text-xs leading-5 text-amber-800">
                {item.conflict.spend_cap_inr !== null &&
                  (item.conflict.spend_cap_enforced
                    ? `Enforced hold: SIMULATED ${formatInr(item.conflict.effective_spend_cap_inr ?? item.conflict.spend_cap_inr)} until a human confirms review. `
                    : `Original hold cap: SIMULATED ${formatInr(item.conflict.spend_cap_inr)} (lifted after human review). `)}
                {item.conflict.override_applied && item.conflict.override_note
                  ? plainLanguage(item.conflict.override_note)
                  : ''}
              </div>
            </div>
          </div>
        </div>
      )}

      {expanded && (
        <div
          id={`creator-details-${item.creator_id}`}
          className="mx-4 mb-4 grid gap-4 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm sm:mx-5 md:grid-cols-2"
        >
          <div className="rounded-md border border-slate-200 bg-white p-4">
            <div className="text-xs font-medium text-slate-500">Selection rationale</div>
            <p className="mt-2 leading-5 text-slate-700">{plainLanguage(item.status_reason)}</p>

            <div className="mt-4 border-t border-slate-100 pt-3.5">
              <div className="text-xs font-medium text-slate-500">Historical comparison</div>
              <p className="mt-1.5 leading-5 text-slate-700">
                {plainLanguage(item.history.comparison)}
              </p>
            </div>
            <div className="mt-3.5">
              <div className="text-xs font-medium text-slate-500">What influenced the estimate</div>
              <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-slate-600">
                {item.prediction.feature_explanations.map((feature) => (
                  <li key={feature.feature}>
                    {featureLabel(feature.feature)}: {String(feature.value)}
                    {feature.contribution !== null
                      ? ` (contribution ${feature.contribution})`
                      : ''}
                  </li>
                ))}
              </ul>
            </div>
            {item.prediction.caveats.length > 0 && (
              <ul className="mt-2.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-800">
                {item.prediction.caveats.map((caveat) => (
                  <li key={caveat}>{plainLanguage(caveat)}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-md border border-slate-200 bg-white p-4">
            <div className="text-xs font-medium text-slate-500">Quality review</div>
            <p className="mt-2 leading-5 text-slate-700">
              {plainLanguage(item.auditor.assessment)}
            </p>
            <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-slate-600">
              {item.auditor.brand_relevance_reasons.map((reason) => (
                <li key={reason}>{plainLanguage(reason)}</li>
              ))}
              {item.auditor.data_completeness_note && (
                <li>
                  Data completeness {Math.round((item.auditor.data_completeness ?? 0) * 100)}%:{' '}
                  {plainLanguage(item.auditor.data_completeness_note)}
                </li>
              )}
              {item.auditor.flags.map((flag) => (
                <li key={flag} className="text-amber-800">
                  {plainLanguage(flag)}
                </li>
              ))}
            </ul>

            <div className="mt-4 border-t border-slate-100 pt-3.5">
              <div className="text-xs font-medium text-slate-500">Topic context</div>
              <p className="mt-1.5 leading-5 text-slate-700">
                {item.trend.direction === 'not_enough_data'
                  ? `${item.trend.topic_label}: not enough data for a topic signal`
                  : item.trend.matched
                    ? `${item.trend.topic_label}: ${item.trend.direction} (${item.trend.growth_pct_14d >= 0 ? '+' : ''}${item.trend.growth_pct_14d}% 14-day signal)`
                    : 'No direct topic match; topic context only.'}
              </p>
              <p className="mt-1 text-xs leading-5 text-slate-500">
                {plainLanguage(item.trend.note)} {plainLanguage(item.trend.forecast_note)}
              </p>
              {item.trend.matched && (
                <p className="mt-1.5 text-xs leading-5 text-slate-600">
                  Planning priority adjustment{' '}
                  <span className="font-semibold tabular-nums text-slate-900">
                    {item.trend_priority_multiplier.toFixed(2)}
                  </span>{' '}
                  (bounded ±10% planning assumption, not a views estimate; displayed views
                  are unchanged).
                </p>
              )}
              {item.trend.go_live_warning && (
                <p className="mt-1.5 rounded border border-amber-200 bg-amber-50 px-2.5 py-2 text-xs leading-5 text-amber-900">
                  {plainLanguage(item.trend.go_live_warning)}
                </p>
              )}
            </div>

            <div className="mt-4 border-t border-slate-100 pt-3.5">
              <div className="text-xs font-medium text-slate-500">Emerging creator review</div>
              <p className="mt-1.5 leading-5 text-slate-700">
                {plainLanguage(item.rising_creator.note)}
              </p>
            </div>
          </div>

          {(affectedEffects.length > 0 || item.conflict.active || needsReview) && (
            <div className="rounded-md border border-slate-200 bg-white p-4 md:col-span-2">
              <div className="text-xs font-medium text-slate-500">
                Agent effects and disagreements
              </div>
              {affectedEffects.length > 0 ? (
                <ul className="mt-2 space-y-2.5 text-sm leading-5 text-slate-700">
                  {affectedEffects.map((effect) => {
                    const change = effect.allocation_changes.find(
                      (entry) => entry.creator_id === item.creator_id,
                    )
                    return (
                      <li key={effect.agent} className="border-b border-slate-100 pb-2.5 last:border-b-0 last:pb-0">
                        <div className="font-medium text-slate-900">
                          {agentInputLabel(effect.agent)}
                        </div>
                        <p className="mt-0.5 text-xs leading-5 text-slate-600">
                          {plainLanguage(effect.summary)}
                        </p>
                        <p className="mt-0.5 text-xs leading-5 text-slate-500">
                          Without this input: {plainLanguage(effect.without_agent_assumption)}
                        </p>
                        {change && (
                          <p className="mt-0.5 text-xs tabular-nums text-slate-700">
                            Allocation with this input {formatInr(change.with_agent_inr)} → without
                            it {formatInr(change.without_agent_inr)} (SIMULATED)
                          </p>
                        )}
                        {effect.creators_added_without_agent.includes(item.creator_id) && (
                          <p className="mt-0.5 text-xs text-slate-600">
                            Would be added to the plan without this input.
                          </p>
                        )}
                        {effect.creators_dropped_without_agent.includes(item.creator_id) && (
                          <p className="mt-0.5 text-xs text-slate-600">
                            Would drop out of the plan without this input.
                          </p>
                        )}
                      </li>
                    )
                  })}
                </ul>
              ) : (
                <p className="mt-2 text-xs leading-5 text-slate-600">
                  No other agent comparison changes this pick.
                </p>
              )}
              {item.conflict.active && (
                <div className="mt-3 border-t border-amber-200 pt-3 text-xs leading-5 text-amber-950">
                  <div className="font-medium">Why the agents disagree on this pick</div>
                  <p className="mt-1">
                    {plainLanguage(disagreementRule || item.conflict.rule || '')}
                  </p>
                  {item.conflict.evidence.length > 0 && (
                    <ul className="mt-1.5 list-disc space-y-0.5 pl-4">
                      {item.conflict.evidence.map((evidence) => (
                        <li key={evidence}>{plainLanguage(evidence)}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
              {needsReview && !item.conflict.active && (
                <p className="mt-2 text-xs leading-5 text-slate-600">
                  Quality review flag only: a prompt for human review, not an accusation.
                </p>
              )}
            </div>
          )}

          <div className="rounded-md border border-slate-200 bg-white p-4 md:col-span-2">
            <div className="text-xs font-medium text-slate-500">Recommendation summary</div>
            <dl className="mt-3 grid gap-3 text-sm md:grid-cols-2">
              <div>
                <dt className="text-xs text-slate-500">Why this creator</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {plainLanguage(item.recommendation.why)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Estimated 80% range</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {plainLanguage(item.recommendation.predicted_range_text)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Earlier posts available</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {plainLanguage(item.recommendation.earlier_posts_note)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Main risk</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {plainLanguage(item.recommendation.main_risk)}
                </dd>
              </div>
              <div className="md:col-span-2">
                <dt className="text-xs text-slate-500">What would prove it wrong</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {plainLanguage(item.recommendation.what_would_prove_it_wrong)}
                </dd>
              </div>
            </dl>
          </div>
        </div>
      )}
    </div>
  )
}

function WhyNotPanel({
  whyNot,
  poolSize,
  selectedCount,
}: {
  whyNot: WhyNotItem[]
  poolSize: number
  selectedCount: number
}) {
  const [selectedId, setSelectedId] = useState('')
  const active = whyNot.find((item) => item.creator_id === selectedId) ?? whyNot[0] ?? null

  if (whyNot.length === 0) {
    return (
      <Panel className="p-5">
        <SectionHeading
          icon={<GitCompareArrows className="h-4 w-4" />}
          title="Why not this creator?"
        />
        <div className="mt-3">
          <EmptyState
            title="No ranked alternatives listed"
            description={`This revision considered ${poolSize} creators and selected ${selectedCount}. Others may be filtered out by campaign relevance or constraints, so they are not ranked as alternatives here.`}
          />
        </div>
      </Panel>
    )
  }

  return (
    <Panel className="p-5">
      <SectionHeading
        icon={<GitCompareArrows className="h-4 w-4" />}
        title="Why not this creator?"
        description="See the trade-off for creators left out of the current plan."
      />
      <div className="mt-4 grid gap-5 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.5fr)]">
        <div>
          <label htmlFor="why-not-select" className="text-xs font-medium text-slate-500">
            Choose a creator outside the plan
          </label>
          <select
            id="why-not-select"
            value={active?.creator_id ?? ''}
            onChange={(event) => setSelectedId(event.target.value)}
            className={`mt-2 ${inputClass}`}
          >
            {whyNot.map((item) => (
              <option key={item.creator_id} value={item.creator_id}>
                {item.creator_id} · {item.category_name} · {selectionStatusLabel(item.selection_status)}
              </option>
            ))}
          </select>
          <div className="mt-3 max-h-56 space-y-0.5 overflow-y-auto pr-1">
            {whyNot.map((item) => {
              const isActive = active?.creator_id === item.creator_id
              return (
                <button
                  key={item.creator_id}
                  type="button"
                  onClick={() => setSelectedId(item.creator_id)}
                  className={`flex w-full items-center justify-between gap-2 rounded px-2.5 py-2 text-left text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50 ${
                    isActive
                      ? 'bg-indigo-50 font-medium text-indigo-900'
                      : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                  }`}
                >
                  <span className="truncate">
                    {item.creator_id} · {item.category_name}
                  </span>
                  <span className="shrink-0 tabular-nums">{formatViews(item.predicted_views)}</span>
                </button>
              )
            })}
          </div>
        </div>

        {active && (
          <div className="rounded-md border border-slate-200 bg-slate-50 p-4 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-slate-950">{active.creator_id}</span>
              <StatusTag tone={active.conflict_verify ? 'warning' : 'neutral'}>
                {selectionStatusLabel(active.selection_status)}
              </StatusTag>
              {active.conflict_verify && (
                <StatusTag tone="warning">Verify before paying</StatusTag>
              )}
            </div>
            <p className="mt-2.5 leading-5 text-slate-700">{plainLanguage(active.reason)}</p>
            {active.substitution && (
              <p className="mt-2 leading-5 text-slate-600">{plainLanguage(active.substitution)}</p>
            )}
            <dl className="mt-4 grid grid-cols-3 gap-3 border-t border-slate-200 pt-3.5 text-xs">
              <div>
                <dt className="text-slate-500">Estimated views</dt>
                <dd className="mt-1 font-semibold tabular-nums text-slate-950">
                  {formatViews(active.predicted_views)}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Simulated price</dt>
                <dd className="mt-1 font-semibold tabular-nums text-slate-950">
                  {formatInr(active.simulated_price_inr)}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Value per ₹ (simulated)</dt>
                <dd className="mt-1 font-semibold tabular-nums text-slate-950">
                  {active.value_per_rupee}
                </dd>
              </div>
            </dl>
          </div>
        )}
      </div>
    </Panel>
  )
}

export function CreatorsTab({
  campaign,
  onExclude,
  onInclude,
  onOverrideConflict,
  busy,
  pendingAction,
}: {
  campaign: CampaignOut
  onExclude: (id: string) => void
  onInclude: (id: string) => void
  onOverrideConflict: (id: string) => void
  busy: boolean
  pendingAction: string | null
}) {
  const revision = campaign.current_revision
  const [tab, setTab] = useState<CreatorsTabId>('picked')
  const [searchQuery, setSearchQuery] = useState('')
  const [searchState, setSearchState] = useState<{
    query: string
    result: CreatorSearchResponse | null
    loading: boolean
    error: string | null
  }>({ query: '', result: null, loading: false, error: null })

  const selectedItems = useMemo(
    () => revision.items.filter((item) => item.selected),
    [revision.items],
  )
  const excludedItems = useMemo(
    () => revision.items.filter((item) => item.selection_status === 'excluded'),
    [revision.items],
  )
  const pendingHoldItems = useMemo(
    () =>
      revision.items.filter(
        (item) => item.conflict.active && !item.conflict.override_applied,
      ),
    [revision.items],
  )
  const reviewOnlyItems = useMemo(
    () =>
      revision.items.filter(
        (item) =>
          item.auditor.review_required &&
          !(item.conflict.active && !item.conflict.override_applied),
      ),
    [revision.items],
  )
  const needsReviewCount = pendingHoldItems.length + reviewOnlyItems.length

  const trimmedQuery = searchQuery.trim()
  const searchActive = tab === 'search' && trimmedQuery.length >= 2

  useEffect(() => {
    if (!searchActive) return
    let cancelled = false
    const timer = window.setTimeout(() => {
      if (!cancelled) {
        setSearchState({
          query: trimmedQuery,
          result: null,
          loading: true,
          error: null,
        })
      }
      searchCampaignCreators(campaign.campaign_id, trimmedQuery)
        .then((result) => {
          if (!cancelled) {
            setSearchState({
              query: trimmedQuery,
              result,
              loading: false,
              error: null,
            })
          }
        })
        .catch(() => {
          if (!cancelled) {
            setSearchState({
              query: trimmedQuery,
              result: null,
              loading: false,
              error: 'Could not search creators. Check the connection and try again.',
            })
          }
        })
    }, 250)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [campaign.campaign_id, searchActive, trimmedQuery])

  const searchReady = searchActive && searchState.query === trimmedQuery
  const searchResult = searchReady ? searchState.result : null
  const searchLoading = searchActive && (!searchReady || searchState.loading)
  const searchError = searchReady ? searchState.error : null

  const tabs: Array<{ id: CreatorsTabId; label: string; count?: number }> = [
    { id: 'picked', label: 'Picked', count: selectedItems.length },
    { id: 'needs_review', label: 'Needs review', count: needsReviewCount },
    { id: 'excluded', label: 'Excluded', count: excludedItems.length },
    {
      id: 'why_not',
      label: 'Why not others',
      count: revision.explanations.why_not.length,
    },
    { id: 'search', label: 'Search' },
  ]

  function renderCreatorRow(item: CreatorPlanItem) {
    return (
      <CreatorRow
        key={item.creator_id}
        item={item}
        busy={busy}
        pendingAction={pendingAction}
        agentEffects={revision.agent_effects}
        disagreementRule={revision.disagreement_rule}
        supportedSpendRuleMet={revision.supported_spend_rule_met}
        supportedSpendTargetPct={Math.round(revision.supported_spend_target * 100)}
        onExclude={onExclude}
        onInclude={onInclude}
        onOverrideConflict={onOverrideConflict}
      />
    )
  }

  return (
    <div className="cp-fade-in space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-950">Creator review</h2>
          <p className="mt-1 max-w-3xl text-sm leading-5 text-slate-500">
            {REVIEW_DISCLOSURE}
          </p>
        </div>
      </div>

      {needsReviewCount > 0 && (
        <Alert tone="warning" title="Payment holds and review flags">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1 text-sm leading-5">
              {pendingHoldItems.length > 0 && (
                <p>
                  <strong>{pendingHoldItems.length}</strong> creator
                  {pendingHoldItems.length === 1 ? '' : 's'} on a payment hold — verify before
                  paying and override only after human review.
                </p>
              )}
              {reviewOnlyItems.length > 0 && (
                <p>
                  <strong>{reviewOnlyItems.length}</strong> creator
                  {reviewOnlyItems.length === 1 ? '' : 's'} flagged for human review.
                </p>
              )}
              <p>{REVIEW_DISCLOSURE}</p>
            </div>
            <Button size="sm" variant="secondary" onClick={() => setTab('needs_review')}>
              Open Needs review
            </Button>
          </div>
        </Alert>
      )}

      <TabList
        label="Creator views"
        items={tabs}
        activeId={tab}
        onChange={setTab}
        idPrefix="creators"
      />

      {tab === 'picked' && (
        <TabPanel id="creators-panel-picked" labelledBy="creators-tab-picked">
          <Panel className="overflow-hidden">
            {selectedItems.length === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No picked creators"
                  description="This revision has no selected creators. Refine the brief or constraints to build a plan."
                />
              </div>
            ) : (
              <>
                <div className="border-b border-slate-200 px-4 py-3 text-xs font-medium text-slate-500 sm:px-5">
                  Picked creators ({selectedItems.length})
                </div>
                {selectedItems.map(renderCreatorRow)}
              </>
            )}
          </Panel>
        </TabPanel>
      )}

      {tab === 'needs_review' && (
        <TabPanel id="creators-panel-needs_review" labelledBy="creators-tab-needs_review">
          <Panel className="overflow-hidden">
            {needsReviewCount === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No creators need review"
                  description="No creator currently has a payment hold or human-review flag in this revision."
                />
              </div>
            ) : (
              <>
                {pendingHoldItems.length > 0 && (
                  <div>
                    <div className="border-b border-slate-200 bg-amber-50/50 px-4 py-3 text-xs font-medium text-amber-900 sm:px-5">
                      Payment holds ({pendingHoldItems.length})
                    </div>
                    {pendingHoldItems.map(renderCreatorRow)}
                  </div>
                )}
                {reviewOnlyItems.length > 0 && (
                  <div
                    className={
                      pendingHoldItems.length > 0 ? 'border-t border-slate-200' : undefined
                    }
                  >
                    <div className="border-b border-slate-200 px-4 py-3 text-xs font-medium text-slate-500 sm:px-5">
                      Review flags ({reviewOnlyItems.length})
                    </div>
                    {reviewOnlyItems.map(renderCreatorRow)}
                  </div>
                )}
              </>
            )}
          </Panel>
        </TabPanel>
      )}

      {tab === 'excluded' && (
        <TabPanel id="creators-panel-excluded" labelledBy="creators-tab-excluded">
          <Panel className="overflow-hidden">
            {excludedItems.length === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No excluded creators"
                  description="Creators excluded by a manager instruction appear here with an Include action so the exclusion can always be undone."
                />
              </div>
            ) : (
              <>
                <div className="border-b border-slate-200 px-4 py-3 text-xs font-medium text-slate-500 sm:px-5">
                  Excluded creators ({excludedItems.length})
                </div>
                {excludedItems.map(renderCreatorRow)}
              </>
            )}
          </Panel>
        </TabPanel>
      )}

      {tab === 'why_not' && (
        <TabPanel id="creators-panel-why_not" labelledBy="creators-tab-why_not">
          <WhyNotPanel
            whyNot={revision.explanations.why_not}
            poolSize={revision.pool_size}
            selectedCount={selectedItems.length}
          />
        </TabPanel>
      )}

      {tab === 'search' && (
        <TabPanel id="creators-panel-search" labelledBy="creators-tab-search">
          <div className="space-y-5">
            <Panel className="p-4">
              <label htmlFor="creator-search" className="text-xs font-medium text-slate-500">
                Search creators not currently recommended
              </label>
              <div className="relative mt-2">
                <Search
                  className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="creator-search"
                  type="search"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="Type at least 2 characters, e.g. skincare, CP-125, gaming, finance"
                  className={`pl-9 ${inputClass}`}
                />
              </div>
              <p className="mt-2 text-xs text-slate-500" role="status">
                {searchQuery.trim().length < 2
                  ? 'Search is on demand: the full creator pool is not listed by default.'
                  : searchLoading
                    ? 'Searching the remaining creator pool…'
                    : searchError
                      ? searchError
                      : searchResult
                        ? `${searchResult.total_matches} other creator${searchResult.total_matches === 1 ? '' : 's'} matched; showing ${searchResult.returned} of up to 30 results.`
                        : 'Type at least 2 characters to search.'}
              </p>
            </Panel>

            <Panel className="overflow-hidden">
              {searchResult?.items.length ? (
                searchResult.items.map(renderCreatorRow)
              ) : (
                <div className="p-4">
                  <EmptyState
                    title={
                      searchQuery.trim().length < 2
                        ? 'Search other creators on demand'
                        : searchLoading
                          ? 'Searching other creators…'
                          : searchError
                            ? 'Search unavailable'
                            : 'No other creators match this search'
                    }
                    description={
                      searchQuery.trim().length < 2
                        ? 'Enter a creator ID, topic, category or tag to inspect other creators.'
                        : searchError
                          ? searchError
                          : 'Try another ID, topic or category, or refine the campaign constraints.'
                    }
                  />
                </div>
              )}
            </Panel>
          </div>
        </TabPanel>
      )}
    </div>
  )
}
