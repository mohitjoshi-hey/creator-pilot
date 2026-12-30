import { useEffect, useMemo, useState } from 'react'
import {
  ChevronDown,
  ChevronUp,
  GitCompareArrows,
  Search,
  ShieldAlert,
} from 'lucide-react'
import { formatInr, formatViews, searchCampaignCreators } from '../api'
import type {
  CampaignOut,
  CreatorPlanItem,
  CreatorSearchResponse,
  WhyNotItem,
} from '../types'
import { AgentMark } from './AgentIdentity'
import { Button, EmptyState, Panel, SectionHeading, StatusTag, inputClass, type Tone } from './ui'

type Filter = 'selected' | 'search' | 'flagged'

function statusTone(status: CreatorPlanItem['selection_status']): Tone {
  if (status === 'selected') return 'success'
  if (status === 'excluded') return 'danger'
  if (status === 'blocked_by_conflict_cap') return 'warning'
  if (status === 'filtered_out_by_relevance') return 'neutral'
  return 'neutral'
}

function statusLabel(item: CreatorPlanItem): string {
  if (item.selection_status === 'selected') return 'Recommended'
  if (item.selection_status === 'excluded') return 'Excluded'
  if (item.selection_status === 'blocked_by_conflict_cap') return 'Held pending human review'
  if (item.selection_status === 'filtered_out_by_relevance') return 'Low brand fit'
  return 'Not selected'
}

function CreatorRow({
  item,
  busy,
  onExclude,
  onInclude,
  onOverrideConflict,
}: {
  item: CreatorPlanItem
  busy: boolean
  onExclude: (id: string) => void
  onInclude: (id: string) => void
  onOverrideConflict: (id: string) => void
}) {
  const [expanded, setExpanded] = useState(false)
  const [confirmingOverride, setConfirmingOverride] = useState(false)
  const blocked = item.selection_status === 'blocked_by_conflict_cap'
  const needsReview = item.auditor.review_required

  return (
    <div
      className={`border-b border-slate-200/80 transition-colors last:border-b-0 ${
        item.selected ? 'bg-white hover:bg-slate-50/60' : 'bg-slate-50/50 hover:bg-slate-50/80'
      }`}
    >
      <div className="grid gap-3 px-4 py-4 sm:px-5 lg:grid-cols-[minmax(0,1.45fr)_minmax(0,0.75fr)_minmax(0,1.15fr)_minmax(0,1.05fr)_minmax(0,1.35fr)_auto] lg:items-center lg:gap-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold tracking-[-0.01em] text-slate-950">
              {item.creator_id}
            </span>
            <StatusTag tone={statusTone(item.selection_status)}>
              {statusLabel(item)}
            </StatusTag>
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-slate-600">
            <StatusTag tone="accent">{item.primary_topic}</StatusTag>
            <span>{item.category_name}</span>
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
            <span>
              {formatViews(item.subscribers)} subscribers · topic confidence{' '}
              {Math.round((item.topic_confidence ?? 0) * 100)}%
            </span>
            {item.rising_creator.flagged && (
              <span title={item.rising_creator.note}>
                <StatusTag tone="accent">
                  {item.rising_creator.label} · {item.rising_creator.supporting_posts} posts
                  {item.rising_creator.ratio_views_to_followers !== null
                    ? ` · ${item.rising_creator.ratio_views_to_followers.toFixed(2)}x followers`
                    : ''}
                </StatusTag>
              </span>
            )}
          </div>
        </div>

        <div className="text-sm">
          <div className="cp-eyebrow text-slate-500 lg:hidden">Brand fit</div>
          <div className="font-semibold tabular-nums text-slate-900">
            {Math.round(item.auditor.brand_relevance * 100)}%
          </div>
          <div className="text-xs text-slate-500">
            brand fit · {Math.round((item.auditor.data_completeness ?? 0) * 100)}% data
          </div>
        </div>

        <div className="text-sm">
          <div className="cp-eyebrow text-slate-500 lg:hidden">Predicted views</div>
          <div className="font-semibold tabular-nums text-slate-900">
            {formatViews(item.predicted_views)}
          </div>
          <div className="text-xs tabular-nums text-slate-500">
            80% {formatViews(item.lower_views)} – {formatViews(item.upper_views)}
          </div>
        </div>

        <div className="text-sm">
          <div className="cp-eyebrow text-slate-500 lg:hidden">Allocation · SIMULATED</div>
          <div className="font-semibold tabular-nums text-slate-900">
            {formatInr(item.allocation_inr)}
          </div>
          <div className="text-xs tabular-nums text-slate-500">
            price {formatInr(item.simulated_price_inr)} · value/₹{' '}
            {item.value_per_rupee.toFixed(2)}
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5 text-[11px]">
          <StatusTag tone={item.history.sufficient_history ? 'neutral' : 'warning'}>
            {item.history.sufficient_history
              ? `${item.history.history_count} earlier outcomes`
              : item.history.history_count > 0
                ? `${item.history.history_count} earlier (limited)`
                : 'No usable history'}
          </StatusTag>
          <StatusTag
            tone={item.trend.direction === 'rising' && item.trend.matched ? 'accent' : 'neutral'}
          >
            {item.trend.matched
              ? `${item.trend.topic_label} ${item.trend.growth_pct_14d >= 0 ? '+' : ''}${item.trend.growth_pct_14d}%`
              : 'No trend match'}
          </StatusTag>
          {needsReview && !item.conflict.active && (
            <StatusTag tone="warning">Review flagged</StatusTag>
          )}
          {item.conflict.verify_before_paying && (
            <StatusTag tone="warning">
              <ShieldAlert className="mr-1 h-3 w-3" aria-hidden="true" />
              Verify before paying
            </StatusTag>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2 lg:justify-end">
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
          {item.selected ? (
            <Button
              size="sm"
              variant="danger"
              disabled={busy}
              onClick={() => onExclude(item.creator_id)}
            >
              Exclude
            </Button>
          ) : (
            <Button
              size="sm"
              variant="secondary"
              disabled={busy}
              title={
                blocked
                  ? 'Held out by the ₹0 conflict hold. Include will explain the human-review requirement.'
                  : undefined
              }
              onClick={() => onInclude(item.creator_id)}
            >
              Include
            </Button>
          )}
        </div>
      </div>

      {item.conflict.active && (
        <div className="mx-4 mb-4 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-3 text-sm text-amber-950 sm:mx-5">
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <div className="min-w-0">
              <div className="font-semibold">Conflict hold: Verify before paying</div>
              <p className="mt-1 leading-5">{item.conflict.message}</p>
              {item.conflict.evidence.length > 0 && (
                <ul className="mt-2 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-900">
                  {item.conflict.evidence.map((evidence) => (
                    <li key={evidence}>{evidence}</li>
                  ))}
                </ul>
              )}
              <div className="mt-1.5 text-xs text-amber-800">
                {item.conflict.spend_cap_inr !== null &&
                  (item.conflict.spend_cap_enforced
                    ? `Enforced spend cap: ${formatInr(item.conflict.effective_spend_cap_inr ?? item.conflict.spend_cap_inr)} (held out of the plan until the manager confirms a human review). `
                    : `Original hold cap: ${formatInr(item.conflict.spend_cap_inr)} (not enforced after override; creator is eligible). `)}
                {item.conflict.override_applied && item.conflict.override_note
                  ? item.conflict.override_note
                  : ''}
              </div>
              {!item.conflict.override_applied && item.conflict.spend_cap_inr !== null && (
                <div className="mt-3">
                  {!confirmingOverride ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={busy}
                      onClick={() => setConfirmingOverride(true)}
                    >
                      Override ₹0 hold after review...
                    </Button>
                  ) : (
                    <div className="rounded-md border border-amber-300 bg-white/70 p-3 text-xs leading-5 text-amber-950">
                      <p>
                        Confirm that a human reviewed the conflicting evidence above. Overriding
                        creates a new revision, lifts the ₹0 hold so the creator is eligible, and
                        keeps the original evidence and Verify before paying note on record.
                      </p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        <Button
                          size="sm"
                          variant="primary"
                          disabled={busy}
                          onClick={() => {
                            setConfirmingOverride(false)
                            onOverrideConflict(item.creator_id)
                          }}
                        >
                          Confirm override after review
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
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {expanded && (
        <div
          id={`creator-details-${item.creator_id}`}
          className="mx-4 mb-4 grid gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-sm sm:mx-5 sm:p-4 md:grid-cols-2"
        >
          <div className="rounded-lg border border-slate-200/80 bg-white p-4">
            <div className="flex items-center gap-2">
              <AgentMark agent="intel" size="sm" />
              <div className="cp-eyebrow text-slate-500">Selection rationale · Influencer Intel</div>
            </div>
            <p className="mt-2.5 leading-5 text-slate-700">{item.status_reason}</p>

            <div className="mt-4 border-t border-slate-100 pt-3.5">
              <div className="cp-eyebrow text-slate-500">Historical comparison</div>
              <p className="mt-1.5 leading-5 text-slate-700">{item.history.comparison}</p>
            </div>
            <div className="mt-3.5">
              <div className="cp-eyebrow text-slate-500">Top feature contributions</div>
              <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-slate-600">
                {item.prediction.feature_explanations.map((feature) => (
                  <li key={feature.feature}>
                    {feature.feature}: {String(feature.value)}
                    {feature.contribution !== null
                      ? ` (contribution ${feature.contribution})`
                      : ''}
                  </li>
                ))}
              </ul>
            </div>
            {item.prediction.caveats.length > 0 && (
              <ul className="mt-2.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-700">
                {item.prediction.caveats.map((caveat) => (
                  <li key={caveat}>{caveat}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-lg border border-slate-200/80 bg-white p-4">
            <div className="flex items-center gap-2">
              <AgentMark agent="auditor" size="sm" />
              <div className="cp-eyebrow text-slate-500">Campaign Auditor</div>
            </div>
            <p className="mt-2.5 leading-5 text-slate-700">{item.auditor.assessment}</p>
            <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-slate-600">
              {item.auditor.brand_relevance_reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
              {item.auditor.data_completeness_note && (
                <li>
                  Data completeness {Math.round((item.auditor.data_completeness ?? 0) * 100)}%:{' '}
                  {item.auditor.data_completeness_note}
                </li>
              )}
              {item.auditor.flags.map((flag) => (
                <li key={flag} className="text-amber-700">
                  {flag}
                </li>
              ))}
            </ul>

            <div className="mt-4 border-t border-slate-100 pt-3.5">
              <div className="flex items-center gap-2">
                <AgentMark agent="trend" size="sm" />
                <div className="cp-eyebrow text-slate-500">Trend context</div>
              </div>
              <p className="mt-2 leading-5 text-slate-700">
                {item.trend.direction === 'not_enough_data'
                  ? `${item.trend.topic_label}: not enough data (weight 1.0, no trend effect)`
                  : item.trend.matched
                    ? `${item.trend.topic_label}: ${item.trend.direction} (${item.trend.growth_pct_14d >= 0 ? '+' : ''}${item.trend.growth_pct_14d}% 14-day forecast)`
                    : 'No direct topic match; trend context only.'}
              </p>
              <p className="mt-1 text-xs leading-5 text-slate-500">
                {item.trend.note} {item.trend.forecast_note}
              </p>
              {item.trend.matched && (
                <p className="mt-1.5 text-xs leading-5 text-slate-600">
                  Priority-weight planning multiplier{' '}
                  <span className="font-semibold tabular-nums text-slate-900">
                    {item.trend_priority_multiplier.toFixed(2)}
                  </span>{' '}
                  (bounded ±10% planning assumption, not a views prediction; displayed predicted
                  views are unchanged).
                </p>
              )}
              {item.trend.go_live_warning && (
                <p className="mt-1.5 rounded-md border border-amber-200 bg-amber-50 px-2.5 py-2 text-xs leading-5 text-amber-900">
                  {item.trend.go_live_warning}
                </p>
              )}
            </div>

            <div className="mt-4 border-t border-slate-100 pt-3.5">
              <div className="cp-eyebrow text-slate-500">Rising-creator heuristic</div>
              <p className="mt-1.5 leading-5 text-slate-700">{item.rising_creator.note}</p>
            </div>
          </div>

          <div className="rounded-lg border border-slate-200/80 bg-white p-4 md:col-span-2">
            <div className="flex items-center gap-2">
              <AgentMark agent="intel" size="sm" />
              <div className="cp-eyebrow text-slate-500">Recommendation explanation</div>
            </div>
            <dl className="mt-3 grid gap-3 text-sm md:grid-cols-2">
              <div>
                <dt className="cp-eyebrow text-slate-500">Why</dt>
                <dd className="mt-1 leading-5 text-slate-700">{item.recommendation.why}</dd>
              </div>
              <div>
                <dt className="cp-eyebrow text-slate-500">Predicted 80% range</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {item.recommendation.predicted_range_text}
                </dd>
              </div>
              <div>
                <dt className="cp-eyebrow text-slate-500">Earlier posts we have</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {item.recommendation.earlier_posts_note}
                </dd>
              </div>
              <div>
                <dt className="cp-eyebrow text-slate-500">Main risk</dt>
                <dd className="mt-1 leading-5 text-slate-700">{item.recommendation.main_risk}</dd>
              </div>
              <div className="md:col-span-2">
                <dt className="cp-eyebrow text-slate-500">What would prove it wrong</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {item.recommendation.what_would_prove_it_wrong}
                </dd>
              </div>
            </dl>
          </div>
        </div>
      )}
    </div>
  )
}

function WhyNotPanel({ whyNot }: { whyNot: WhyNotItem[] }) {
  const [selectedId, setSelectedId] = useState('')
  const active =
    whyNot.find((item) => item.creator_id === selectedId) ?? whyNot[0] ?? null

  if (whyNot.length === 0) {
    return (
      <Panel className="mt-5 p-5">
        <SectionHeading
          eyebrow="Trade-offs"
          icon={<GitCompareArrows className="h-4 w-4" />}
          title="Why not this creator?"
        />
        <div className="mt-3">
          <EmptyState
            title="Every creator in the catalog is selected"
            description="There are no unselected alternatives to explain in this revision."
          />
        </div>
      </Panel>
    )
  }

  return (
    <Panel className="mt-5 p-5">
      <SectionHeading
        eyebrow="Trade-offs"
        icon={<GitCompareArrows className="h-4 w-4" />}
        title="Why not this creator?"
        description="Inspect the trade-off for any creator left out of the current allocation."
      />
      <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.4fr)]">
        <div>
          <label htmlFor="why-not-select" className="cp-eyebrow text-slate-500">
            Choose an unselected or excluded creator
          </label>
          <select
            id="why-not-select"
            value={active?.creator_id ?? ''}
            onChange={(event) => setSelectedId(event.target.value)}
            className={`mt-2 ${inputClass}`}
          >
            {whyNot.map((item) => (
              <option key={item.creator_id} value={item.creator_id}>
                {item.creator_id} · {item.category_name} · {item.selection_status.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
          <div className="mt-3 max-h-56 space-y-1 overflow-y-auto pr-1">
            {whyNot.map((item) => {
              const isActive = active?.creator_id === item.creator_id
              return (
                <button
                  key={item.creator_id}
                  type="button"
                  onClick={() => setSelectedId(item.creator_id)}
                  className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-1 ${
                    isActive
                      ? 'bg-indigo-50 font-semibold text-indigo-900 ring-1 ring-indigo-100'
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
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-slate-950">{active.creator_id}</span>
              <StatusTag tone={active.conflict_verify ? 'warning' : 'neutral'}>
                {active.selection_status.replaceAll('_', ' ')}
              </StatusTag>
              {active.conflict_verify && (
                <StatusTag tone="warning">Verify before paying</StatusTag>
              )}
            </div>
            <p className="mt-2.5 leading-5 text-slate-700">{active.reason}</p>
            {active.substitution && (
              <p className="mt-2 leading-5 text-slate-600">{active.substitution}</p>
            )}
            <dl className="mt-4 grid grid-cols-3 gap-3 border-t border-slate-200 pt-3.5 text-xs">
              <div>
                <dt className="cp-eyebrow text-slate-500">Predicted views</dt>
                <dd className="mt-1 font-semibold tabular-nums text-slate-950">
                  {formatViews(active.predicted_views)}
                </dd>
              </div>
              <div>
                <dt className="cp-eyebrow text-slate-500">SIMULATED price</dt>
                <dd className="mt-1 font-semibold tabular-nums text-slate-950">
                  {formatInr(active.simulated_price_inr)}
                </dd>
              </div>
              <div>
                <dt className="cp-eyebrow text-slate-500">Value / ₹</dt>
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
}: {
  campaign: CampaignOut
  onExclude: (id: string) => void
  onInclude: (id: string) => void
  onOverrideConflict: (id: string) => void
  busy: boolean
}) {
  const revision = campaign.current_revision
  const [filter, setFilter] = useState<Filter>('selected')
  const [searchQuery, setSearchQuery] = useState('')
  const [searchState, setSearchState] = useState<{
    query: string
    result: CreatorSearchResponse | null
    loading: boolean
    error: string | null
  }>({ query: '', result: null, loading: false, error: null })

  const counts = useMemo(() => {
    const selected = revision.items.filter((item) => item.selected).length
    const flagged = revision.items.filter(
      (item) => item.auditor.review_required || item.conflict.active,
    ).length
    return {
      selected,
      other: Math.max(0, revision.pool_size - selected),
      flagged,
    }
  }, [revision.items, revision.pool_size])

  const trimmedQuery = searchQuery.trim()
  const searchActive = filter === 'search' && trimmedQuery.length >= 2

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
              error: 'Could not search creators. Check the backend connection and try again.',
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

  const filtered = useMemo(() => {
    if (filter === 'selected') return revision.items.filter((item) => item.selected)
    if (filter === 'flagged') {
      return revision.items.filter(
        (item) => item.auditor.review_required || item.conflict.active,
      )
    }
    return searchResult?.items ?? []
  }, [filter, revision.items, searchResult])

  const filters: Array<{ id: Filter; label: string; count: number }> = [
    { id: 'selected', label: 'Recommended', count: counts.selected },
    { id: 'flagged', label: 'Review flags', count: counts.flagged },
    { id: 'search', label: 'Search other creators', count: counts.other },
  ]

  return (
    <div className="cp-fade-in space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="cp-eyebrow text-indigo-600">Allocation workspace</div>
          <h2 className="mt-1 text-xl font-semibold tracking-[-0.025em] text-slate-950">
            Recommended creators
          </h2>
          <p className="mt-1.5 max-w-3xl text-sm leading-5 text-slate-500">
            Recommended creators for this brief appear first. Other eligible creators are
            searchable on demand by creator ID, topic, category or tag. Predictions are{' '}
            {revision.prediction_label}; prices are {revision.pricing_label}.
          </p>
        </div>
        <div
          role="group"
          aria-label="Filter creators"
          className="inline-flex flex-wrap gap-1 rounded-lg border border-slate-200 bg-slate-100/80 p-1"
        >
          {filters.map((item) => {
            const active = filter === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setFilter(item.id)}
                aria-pressed={active}
                className={`inline-flex min-h-8 items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-1 ${
                  active
                    ? 'bg-white text-slate-950 shadow-sm ring-1 ring-slate-200'
                    : 'text-slate-500 hover:bg-white/60 hover:text-slate-900'
                }`}
              >
                {item.label}
                <span
                  className={`tabular-nums ${active ? 'text-indigo-600' : 'text-slate-400'}`}
                >
                  {item.count}
                </span>
              </button>
            )
          })}
        </div>
      </div>

      {filter === 'search' && (
        <Panel className="p-4">
          <label htmlFor="creator-search" className="cp-eyebrow text-slate-500">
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
          <p className="mt-2 text-xs text-slate-500">
            {searchQuery.trim().length < 2
              ? 'Search is on demand: no list of the full creator pool is shown by default.'
              : searchLoading
                ? 'Searching the remaining creator pool…'
                : searchError
                  ? searchError
                  : searchResult
                    ? `${searchResult.total_matches} other creator${searchResult.total_matches === 1 ? '' : 's'} matched; showing ${searchResult.returned} of up to 30 results.`
                    : 'Type at least 2 characters to search.'}
          </p>
        </Panel>
      )}

      <Panel className="overflow-hidden">
        <div className="hidden grid-cols-[minmax(0,1.45fr)_minmax(0,0.75fr)_minmax(0,1.15fr)_minmax(0,1.05fr)_minmax(0,1.35fr)_auto] gap-4 border-b border-slate-200 bg-slate-50/80 px-5 py-3 lg:grid">
          <span className="cp-eyebrow text-slate-500">Creator</span>
          <span className="cp-eyebrow text-slate-500">Brand fit</span>
          <span className="cp-eyebrow text-slate-500">Predicted views</span>
          <span className="cp-eyebrow text-slate-500">Allocation</span>
          <span className="cp-eyebrow text-slate-500">Signals</span>
          <span className="cp-eyebrow text-right text-slate-500">Actions</span>
        </div>
        {filtered.length === 0 ? (
          <div className="p-4">
            <EmptyState
              title={
                filter === 'search'
                  ? searchQuery.trim().length < 2
                    ? 'Search other creators on demand'
                    : searchLoading
                      ? 'Searching other creators…'
                      : searchError
                        ? 'Search unavailable'
                        : 'No other creators match this search'
                  : 'No creators match this view'
              }
              description={
                filter === 'search'
                  ? searchQuery.trim().length < 2
                    ? 'Enter a creator ID, topic, category or tag to inspect other creators without turning the planner into a creator directory.'
                    : searchError
                      ? searchError
                      : 'Try another ID, topic or category, or refine the campaign constraints.'
                  : 'Try another filter or refine the campaign constraints.'
              }
            />
          </div>
        ) : (
          filtered.map((item) => (
            <CreatorRow
              key={item.creator_id}
              item={item}
              busy={busy}
              onExclude={onExclude}
              onInclude={onInclude}
              onOverrideConflict={onOverrideConflict}
            />
          ))
        )}
      </Panel>

      <WhyNotPanel whyNot={revision.explanations.why_not} />
    </div>
  )
}
