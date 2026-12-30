import { useState } from 'react'
import {
  AlertTriangle,
  ArrowUpRight,
  ChartNoAxesCombined,
  FileCheck2,
  ShieldAlert,
  Target,
  Wallet,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ErrorBar,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatInr, formatViews } from '../api'
import type { CampaignOut, CreatorPlanItem } from '../types'
import { Alert, Button, EmptyState, Panel, SectionHeading, StatusTag, inputClass } from './ui'

interface ChartDatum {
  creator_id: string
  predicted: number
  lower: number
  upper: number
  error: [number, number]
  allocation: number
}

function compactViews(value: number): string {
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`
  if (value >= 1_000) return `${(value / 1_000).toFixed(0)}k`
  return String(Math.round(value))
}

function ChartTooltip({
  active,
  payload,
}: {
  active?: boolean
  payload?: Array<{ payload?: ChartDatum }>
}) {
  const datum = payload?.[0]?.payload
  if (!active || !datum) return null
  return (
    <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-[0_12px_28px_-16px_rgba(15,23,42,0.45)]">
      <div className="font-semibold text-slate-950">{datum.creator_id}</div>
      <div className="mt-1 space-y-0.5 text-slate-600">
        <div>
          Predicted: <span className="font-medium tabular-nums text-slate-900">{formatViews(datum.predicted)}</span> views
        </div>
        <div>
          80% range: {formatViews(datum.lower)} – {formatViews(datum.upper)}
        </div>
        <div>Simulated allocation: {formatInr(datum.allocation)}</div>
      </div>
    </div>
  )
}

function PredictedViewsChart({ items }: { items: CreatorPlanItem[] }) {
  const data: ChartDatum[] = items
    .filter((item) => item.selected)
    .slice()
    .sort((a, b) => b.predicted_views - a.predicted_views)
    .slice(0, 12)
    .map((item) => ({
      creator_id: item.creator_id,
      predicted: item.predicted_views,
      lower: item.lower_views,
      upper: item.upper_views,
      error: [
        Math.max(0, item.predicted_views - item.lower_views),
        Math.max(0, item.upper_views - item.predicted_views),
      ],
      allocation: item.allocation_inr,
    }))

  if (data.length === 0) {
    return (
      <div className="mt-4">
        <EmptyState
          title="No selected creators"
          description="There are no selected creators to chart for this revision."
        />
      </div>
    )
  }

  const height = Math.max(220, data.length * 30 + 40)

  return (
    <div className="mt-4">
      <div className="flex flex-wrap items-center gap-4 text-[11px] text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-3 rounded-sm bg-indigo-600" aria-hidden="true" />
          Predicted views
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-px w-3 bg-slate-500" aria-hidden="true" />
          80% interval
        </span>
      </div>
      <div style={{ height }} className="mt-2 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 4, right: 20, bottom: 18, left: 4 }}
            barCategoryGap={8}
            accessibilityLayer
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
            <XAxis
              type="number"
              tick={{ fontSize: 11, fill: '#64748b' }}
              tickFormatter={compactViews}
              axisLine={false}
              tickLine={false}
              label={{
                value: 'Views (approximate day-7 proxy)',
                position: 'insideBottom',
                offset: -10,
                fill: '#64748b',
                fontSize: 10,
              }}
            />
            <YAxis
              type="category"
              dataKey="creator_id"
              width={64}
              tick={{ fontSize: 11, fill: '#334155' }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip content={<ChartTooltip />} cursor={{ fill: '#f1f5f9' }} />
            <Bar dataKey="predicted" name="Predicted views" fill="#4f46e5" radius={[0, 4, 4, 0]}>
              <ErrorBar dataKey="error" direction="x" width={4} stroke="#475569" />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 text-xs leading-5 text-slate-500">
        Top {data.length} selected creators by predicted views
        {items.length > data.length ? ` (of ${items.filter((i) => i.selected).length} selected)` : ''}.
        Bars show model point estimates; whiskers show the 80% prediction interval.
      </p>
    </div>
  )
}

function MetricLabel({ children }: { children: React.ReactNode }) {
  return <dt className="cp-eyebrow text-slate-500">{children}</dt>
}

function ConstraintLabel({ children }: { children: React.ReactNode }) {
  return <dt className="cp-eyebrow text-slate-500">{children}</dt>
}

export function OverviewTab({
  campaign,
  onOpenCreators,
  onRefine,
  refining,
}: {
  campaign: CampaignOut
  onOpenCreators: () => void
  onRefine: (text: string) => void
  refining: boolean
}) {
  const revision = campaign.current_revision
  const [sharePercent, setSharePercent] = useState(
    Math.round(revision.constraints.max_budget_share_per_creator * 100),
  )
  const [minimumCreators, setMinimumCreators] = useState(
    revision.constraints.minimum_creators,
  )
  const assumptionsValid =
    Number.isFinite(sharePercent) &&
    sharePercent >= 1 &&
    sharePercent <= 100 &&
    Number.isFinite(minimumCreators) &&
    minimumCreators >= 1 &&
    minimumCreators <= 100
  const assumptionsChanged =
    sharePercent !== Math.round(revision.constraints.max_budget_share_per_creator * 100) ||
    minimumCreators !== revision.constraints.minimum_creators
  const items = revision.items
  const selected = items.filter((item) => item.selected)
  const sufficientHistory = selected.filter((item) => item.history.sufficient_history).length
  const conflictCount = items.filter((item) => item.conflict.active).length
  const reviewCount = items.filter(
    (item) => item.auditor.review_required && !item.conflict.active,
  ).length
  const allocatedShare =
    revision.budget_inr > 0
      ? Math.min(100, Math.max(0, (revision.allocated_inr / revision.budget_inr) * 100))
      : 0
  const constraints = revision.constraints

  return (
    <div className="cp-fade-in space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="cp-eyebrow text-indigo-600">Plan intelligence</div>
          <h2 className="mt-1 text-xl font-semibold tracking-[-0.025em] text-slate-950">
            Campaign overview
          </h2>
          <p className="mt-1.5 max-w-3xl text-sm leading-5 text-slate-500">
            Predicted outcomes are model estimates on an{' '}
            {revision.items[0]?.prediction.target_label ?? 'APPROXIMATE DAY-7 PROXY'}. Prices and
            allocations are {revision.pricing_label}.
          </p>
        </div>
        <StatusTag tone="neutral">Solver: {revision.solver_status}</StatusTag>
      </div>

      {revision.shortage_warnings.length > 0 && (
        <Alert tone="warning" title="Data or constraint shortage">
          <ul className="list-disc space-y-1 pl-4 text-sm leading-5">
            {revision.shortage_warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </Alert>
      )}

      {revision.go_live.warnings.length > 0 && (
        <Alert tone="warning" title="Trend timing warning">
          <ul className="list-disc space-y-1 pl-4 text-sm leading-5">
            {revision.go_live.warnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </Alert>
      )}

      {(conflictCount > 0 || reviewCount > 0) && (
        <Alert tone="warning" className="border-amber-200/80 bg-amber-50/70 shadow-[0_14px_34px_-28px_rgba(180,83,9,0.55)]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-start gap-2">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                {conflictCount > 0 && (
                  <>
                    <strong>{conflictCount}</strong> creator{conflictCount === 1 ? '' : 's'} held
                    out by a rising-topic ₹0 conflict hold until human review — verify before
                    paying.{' '}
                  </>
                )}
                {reviewCount > 0 && (
                  <>
                    <strong>{reviewCount}</strong> additional creator
                    {reviewCount === 1 ? '' : 's'} flagged for human review.
                  </>
                )}{' '}
                Flags are review signals, not fraud accusations.
              </span>
            </div>
            <button
              type="button"
              onClick={onOpenCreators}
              className="inline-flex items-center gap-1 rounded-md border border-amber-300 bg-white px-2.5 py-1 text-xs font-medium text-amber-900 transition-colors hover:bg-amber-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-500 focus-visible:ring-offset-2"
            >
              Review creators
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </Alert>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Panel className="border-t-2 border-t-slate-900 p-5">
          <div className="flex items-center justify-between gap-3">
            <MetricLabel>Total campaign budget</MetricLabel>
            <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-slate-600">
              <Wallet className="h-4 w-4" aria-hidden="true" />
            </span>
          </div>
          <div className="mt-2 text-3xl font-semibold tracking-[-0.035em] tabular-nums text-slate-950">
            {formatInr(revision.budget_inr)}
          </div>
          <p className="mt-1 text-xs text-slate-500">Manager-defined budget constraint</p>

          <dl className="mt-5 grid grid-cols-2 gap-4 border-t border-slate-100 pt-4">
            <div>
              <MetricLabel>Simulated allocated</MetricLabel>
              <dd className="mt-1 text-base font-semibold tabular-nums text-slate-950">
                {formatInr(revision.allocated_inr)}
              </dd>
            </div>
            <div>
              <MetricLabel>Remaining</MetricLabel>
              <dd className="mt-1 text-base font-semibold tabular-nums text-slate-950">
                {formatInr(revision.remaining_inr)}
              </dd>
            </div>
          </dl>
          <div className="mt-4">
            <div
              className="h-2 w-full overflow-hidden rounded-full bg-slate-100"
              role="img"
              aria-label={`${allocatedShare.toFixed(1)}% of budget allocated`}
            >
              <div
                className="h-full rounded-full bg-indigo-600"
                style={{ width: `${allocatedShare}%` }}
              />
            </div>
            <div className="mt-2 flex justify-between text-[11px] text-slate-500">
              <span className="font-medium tabular-nums text-slate-600">
                {allocatedShare.toFixed(1)}% allocated
              </span>
              <span>SIMULATED prices</span>
            </div>
          </div>
        </Panel>

        <Panel className="border-t-2 border-t-indigo-500 p-5">
          <div className="flex items-center justify-between gap-3">
            <MetricLabel>Predicted total views</MetricLabel>
            <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-600">
              <Target className="h-4 w-4" aria-hidden="true" />
            </span>
          </div>
          <div className="mt-2 flex flex-wrap items-baseline gap-2">
            <span className="text-3xl font-semibold tracking-[-0.035em] tabular-nums text-slate-950">
              {formatViews(revision.predicted_total_views)}
            </span>
            <StatusTag tone={revision.predictor_mode === 'dummy' ? 'danger' : 'accent'}>
              {revision.prediction_label}
            </StatusTag>
          </div>
          <p className="mt-1 text-xs leading-5 text-slate-500">
            Plain sum of per-creator 80% bounds{' '}
            <span className="tabular-nums text-slate-600">
              {formatViews(revision.lower_total_views)} – {formatViews(revision.upper_total_views)}
            </span>{' '}
            — not a joint 80% plan interval (approximate day-7 proxy, not realised views)
          </p>

          <dl className="mt-5 grid grid-cols-2 gap-4 border-t border-slate-100 pt-4">
            <div>
              <MetricLabel>Creators selected</MetricLabel>
              <dd className="mt-1 text-base font-semibold tabular-nums text-slate-950">
                {selected.length}
              </dd>
            </div>
            <div>
              <MetricLabel>Sufficient history</MetricLabel>
              <dd className="mt-1 text-base font-semibold tabular-nums text-slate-950">
                {sufficientHistory}
                <span className="text-sm font-normal text-slate-500"> / {selected.length}</span>
              </dd>
            </div>
          </dl>
          <p className="mt-4 text-[11px] leading-4 text-slate-500">
            Sufficient history means ≥3 completed earlier approximate day-7 outcomes.
          </p>
        </Panel>
      </div>

      <Panel className="p-5">
        <SectionHeading
          eyebrow="Timing assumption"
          icon={<FileCheck2 className="h-4 w-4" />}
          title="Go-live timing"
          description={revision.go_live.assumption_note}
          actions={
            <StatusTag tone={revision.go_live.source === 'assumed' ? 'warning' : 'accent'}>
              {revision.go_live.source === 'assumed' ? 'ASSUMED' : 'Manager-stated'}
            </StatusTag>
          }
        />
        <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-3">
          <div>
            <dt className="cp-eyebrow text-slate-500">Go-live date</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {revision.go_live.date}
            </dd>
          </div>
          <div>
            <dt className="cp-eyebrow text-slate-500">Forecast window</dt>
            <dd className="mt-1 text-slate-800">
              {revision.go_live.forecast_window_start} to {revision.go_live.forecast_window_end}{' '}
              ({revision.go_live.forecast_horizon_days}-day horizon)
            </dd>
          </div>
          <div>
            <dt className="cp-eyebrow text-slate-500">Go-live source</dt>
            <dd className="mt-1 text-slate-800">
              {revision.go_live.source === 'manager'
                ? 'Stated by manager in the request or refinement'
                : 'Assumed: 7 days after the as-of date'}
            </dd>
          </div>
        </dl>
        <p className="mt-3 text-xs leading-5 text-slate-500">
          Topic forecasts only cover the {revision.go_live.forecast_horizon_days}-day window
          after the as-of date ({campaign.as_of_date}). Wikipedia pageviews are an attention
          proxy only.
        </p>
        {revision.go_live.timing_assessments.length > 0 && (
          <div className="mt-4 border-t border-slate-100 pt-4">
            <div className="cp-eyebrow text-slate-500">Daily forecast path to go-live</div>
            <ul className="mt-2 space-y-3">
              {revision.go_live.timing_assessments.map((assessment) => (
                <li
                  key={assessment.topic_key}
                  className="rounded-lg border border-slate-200 bg-slate-50/70 px-3.5 py-3 text-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-950">
                      {assessment.topic_label}
                    </span>
                    <StatusTag
                      tone={
                        assessment.timing_status === 'rising_into_go_live'
                          ? 'accent'
                          : assessment.timing_status === 'stable_into_go_live' ||
                              assessment.timing_status === 'not_enough_data' ||
                              assessment.timing_status === 'not_applicable'
                            ? 'neutral'
                            : 'warning'
                      }
                    >
                      {assessment.timing_status.replaceAll('_', ' ')}
                    </StatusTag>
                  </div>
                  {assessment.warning ? (
                    <p className="mt-1.5 text-xs leading-5 text-amber-900">
                      {assessment.warning}
                    </p>
                  ) : assessment.timing_status === 'not_enough_data' ||
                    assessment.timing_status === 'not_applicable' ? (
                    <p className="mt-1.5 text-xs leading-5 text-slate-600">
                      No trend timing warning applies for this topic (not enough data or no
                      trend effect).
                    </p>
                  ) : (
                    <p className="mt-1.5 text-xs leading-5 text-slate-600">
                      No date-specific declining-path warning applies to the selected topic at
                      this go-live date. This is not a guarantee of creator growth.
                    </p>
                  )}
                  {assessment.evidence.length > 0 && (
                    <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-slate-600">
                      {assessment.evidence.map((line) => (
                        <li key={line}>{line}</li>
                      ))}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </Panel>

      <Panel className="p-5">
        <SectionHeading
          eyebrow="Agent contributions"
          icon={<ChartNoAxesCombined className="h-4 w-4" />}
          title="How each agent shaped this plan"
          description="Each counterfactual re-runs PuLP under the same constraints without one agent. Spend figures are SIMULATED."
        />
        <div className="mt-4 grid gap-3 lg:grid-cols-3">
          {revision.agent_effects.map((effect) => {
            const changesPlan =
              effect.added_count > 0 || effect.dropped_count > 0 || effect.spend_shifted_inr > 0
            return (
              <div
                key={effect.agent}
                className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-slate-950">{effect.label}</span>
                  <StatusTag
                    tone={!effect.feasible ? 'warning' : changesPlan ? 'accent' : 'neutral'}
                  >
                    {!effect.feasible
                      ? 'No feasible counterfactual'
                      : changesPlan
                        ? 'Shapes plan'
                        : 'No change'}
                  </StatusTag>
                </div>
                <p className="mt-1.5 text-xs leading-5 text-slate-500">
                  {effect.without_agent_assumption}
                </p>
                <p className="mt-2 text-sm leading-5 text-slate-800">{effect.summary}</p>
                {effect.allocation_changes.length > 0 && (
                  <div className="mt-2 border-t border-slate-200/80 pt-2">
                    <div className="cp-eyebrow text-slate-500">
                      With → without agent (SIMULATED)
                    </div>
                    <ul className="mt-1 space-y-0.5 text-xs leading-5 text-slate-600">
                      {effect.allocation_changes.slice(0, 3).map((change) => (
                        <li
                          key={change.creator_id}
                          className="flex flex-wrap justify-between gap-2"
                        >
                          <span>{change.creator_id}</span>
                          <span className="tabular-nums">
                            {formatInr(change.with_agent_inr)} →{' '}
                            {formatInr(change.without_agent_inr)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )
          })}
        </div>
        <p className="mt-4 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5 text-xs leading-5 text-slate-600">
          <span className="font-semibold text-slate-800">Disagreement rule.</span>{' '}
          {revision.disagreement_rule}
        </p>
      </Panel>

      <Panel className="p-5">
        <SectionHeading
          eyebrow="Decision controls"
          icon={<FileCheck2 className="h-4 w-4" />}
          title="Pool diagnostics and editable assumptions"
          description="Relevance filtering runs first, then PuLP optimises within budget, max share per creator and minimum creator count."
        />
        <dl className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
          <div>
            <dt className="cp-eyebrow text-slate-500">Pool size</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {revision.pool_size}
            </dd>
          </div>
          <div>
            <dt className="cp-eyebrow text-slate-500">Relevant candidates</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {revision.relevant_candidates}
            </dd>
          </div>
          <div>
            <dt className="cp-eyebrow text-slate-500">Filtered by relevance</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {revision.filtered_out_by_relevance}
            </dd>
          </div>
          <div>
            <dt className="cp-eyebrow text-slate-500">Excluded by avoid</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {revision.excluded_by_avoid}
            </dd>
          </div>
          <div>
            <dt className="cp-eyebrow text-slate-500">Eligible for solver</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {revision.eligible_candidates}
            </dd>
          </div>
          <div>
            <dt className="cp-eyebrow text-slate-500">Selected</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {selected.length}
            </dd>
          </div>
          <div>
            <dt className="cp-eyebrow text-slate-500">Solve time</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {revision.solve_time_ms.toFixed(1)} ms
            </dd>
          </div>
          <div>
            <dt className="cp-eyebrow text-slate-500">Plan generation</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {revision.plan_time_ms.toFixed(0)} ms
            </dd>
          </div>
        </dl>
        <p className="mt-3 text-xs leading-5 text-slate-500">{revision.coverage_note}</p>
        {!revision.relevance_filter_applied && (
          <p className="mt-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs leading-5 text-slate-600">
            {revision.relevance_filter_note ||
              'No campaign topic matched the request; no relevance filter was applied (all creators eligible).'}
          </p>
        )}
        {Object.keys(revision.topic_coverage).length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            <span className="cp-eyebrow text-slate-500">Topic coverage</span>
            {Object.entries(revision.topic_coverage).map(([topic, count]) => (
              <StatusTag key={topic} tone={count < 5 ? 'warning' : 'neutral'}>
                {topic}: {count}
              </StatusTag>
            ))}
          </div>
        )}

        <div className="mt-5 border-t border-slate-100 pt-4">
          <div className="cp-eyebrow text-slate-500">Editable assumptions</div>
          <div className="mt-2 grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end">
            <div>
              <label htmlFor="max-share" className="text-xs font-medium text-slate-700">
                Max share of budget per creator (%)
              </label>
              <input
                id="max-share"
                type="number"
                min={1}
                max={100}
                step={1}
                value={sharePercent}
                onChange={(event) => setSharePercent(Number(event.target.value))}
                className={`mt-1 ${inputClass}`}
              />
            </div>
            <div>
              <label htmlFor="min-creators" className="text-xs font-medium text-slate-700">
                Minimum creators
              </label>
              <input
                id="min-creators"
                type="number"
                min={1}
                max={100}
                step={1}
                value={minimumCreators}
                onChange={(event) => setMinimumCreators(Number(event.target.value))}
                className={`mt-1 ${inputClass}`}
              />
            </div>
            <Button
              type="button"
              variant="secondary"
              disabled={refining || !assumptionsValid || !assumptionsChanged}
              onClick={() =>
                onRefine(
                  `Set max share of budget per creator to ${sharePercent}% and minimum creators to ${minimumCreators}.`,
                )
              }
            >
              Apply assumptions
            </Button>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            Current plan assumes at most{' '}
            {Math.round(revision.constraints.max_budget_share_per_creator * 100)}% of budget per
            creator and at least {revision.constraints.minimum_creators} creators. Changes create
            a new revision and re-optimise with the relevant pool.
          </p>
        </div>
      </Panel>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Panel className="p-5">
          <SectionHeading
            eyebrow="Reach model"
            icon={<ChartNoAxesCombined className="h-4 w-4" />}
            title="Predicted reach by selected creator"
            description="Compare point estimates across the current allocation."
          />
          <PredictedViewsChart items={items} />
        </Panel>

        <Panel className="p-5">
          <SectionHeading
            eyebrow="Brief"
            icon={<FileCheck2 className="h-4 w-4" />}
            title="What I understood"
            description="Edit any of this in plain language using the message box above; plan changes create a new revision."
            actions={
              <StatusTag tone={campaign.parsed.brief_source === 'ai' ? 'accent' : 'neutral'}>
                {campaign.parsed.brief_source === 'ai'
                  ? 'AI structured brief'
                  : 'Deterministic fallback'}
              </StatusTag>
            }
          />
          <dl className="mt-4 space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <ConstraintLabel>Product</ConstraintLabel>
                <dd className="mt-1 leading-5 text-slate-700">
                  {campaign.parsed.brief.product || 'Not stated'}
                </dd>
              </div>
              <div>
                <ConstraintLabel>Audience</ConstraintLabel>
                <dd className="mt-1 leading-5 text-slate-700">
                  {campaign.parsed.brief.audience || 'Not stated'}
                </dd>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 border-t border-slate-100 pt-3.5">
              <div>
                <ConstraintLabel>Goal metric</ConstraintLabel>
                <dd className="mt-1 text-slate-700">{campaign.parsed.brief.goal_metric}</dd>
              </div>
              <div>
                <ConstraintLabel>Budget</ConstraintLabel>
                <dd className="mt-1 tabular-nums text-slate-700">
                  {formatInr(campaign.parsed.brief.budget_inr ?? revision.budget_inr)}
                </dd>
              </div>
            </div>
            <div className="border-t border-slate-100 pt-3.5">
              <ConstraintLabel>Go-live date</ConstraintLabel>
              <dd className="mt-1 text-slate-700">
                {campaign.parsed.brief.go_live_date ?? revision.go_live.date}{' '}
                <span className="text-xs text-slate-500">
                  ({campaign.parsed.brief.go_live_date ? 'stated by manager' : 'ASSUMED, 7 days after as-of date'})
                </span>
              </dd>
            </div>
            <div className="border-t border-slate-100 pt-3.5">
              <ConstraintLabel>Catalog topics</ConstraintLabel>
              <dd className="mt-1.5 flex flex-wrap gap-1.5">
                {campaign.parsed.brief.topics.length > 0 ? (
                  campaign.parsed.brief.topics.map((topic) => (
                    <StatusTag key={topic} tone="accent">
                      {topic}
                    </StatusTag>
                  ))
                ) : (
                  <span className="text-slate-500">None mapped</span>
                )}
              </dd>
            </div>
            <div className="border-t border-slate-100 pt-3.5">
              <ConstraintLabel>Campaign topic filter</ConstraintLabel>
              <dd className="mt-1.5 flex flex-wrap gap-1.5">
                {constraints.campaign_topics.length > 0 ? (
                  constraints.campaign_topics.map((topic) => (
                    <StatusTag key={topic} tone="accent">
                      {topic}
                    </StatusTag>
                  ))
                ) : (
                  <span className="text-slate-500">
                    {revision.relevance_filter_note ||
                      'No topic matched - no relevance filter applied (all creators eligible)'}
                  </span>
                )}
              </dd>
            </div>
            <div className="border-t border-slate-100 pt-3.5">
              <ConstraintLabel>Creator categories</ConstraintLabel>
              <dd className="mt-1.5 flex flex-wrap gap-1.5">
                {campaign.parsed.brief.creator_categories.length > 0 ? (
                  campaign.parsed.brief.creator_categories.map((category) => (
                    <StatusTag key={category} tone="neutral">
                      {category}
                    </StatusTag>
                  ))
                ) : (
                  <span className="text-slate-500">No specific categories</span>
                )}
              </dd>
            </div>
            <div className="border-t border-slate-100 pt-3.5">
              <ConstraintLabel>Priorities</ConstraintLabel>
              <dd className="mt-1.5 flex flex-wrap gap-1.5">
                {constraints.priorities.length > 0 ? (
                  constraints.priorities.map((priority) => (
                    <StatusTag key={priority} tone="accent">
                      {priority}
                    </StatusTag>
                  ))
                ) : (
                  <span className="text-slate-500">None specified</span>
                )}
              </dd>
            </div>
            <div className="border-t border-slate-100 pt-3.5">
              <ConstraintLabel>Things to avoid</ConstraintLabel>
              <dd className="mt-1 text-slate-700">
                {campaign.parsed.brief.things_to_avoid.length > 0
                  ? campaign.parsed.brief.things_to_avoid.join(', ')
                  : 'None'}
              </dd>
            </div>
            <div className="grid grid-cols-2 gap-3 border-t border-slate-100 pt-3.5">
              <div>
                <ConstraintLabel>Mandatory</ConstraintLabel>
                <dd className="mt-1 text-slate-700">
                  {constraints.included_creators.length > 0
                    ? constraints.included_creators.join(', ')
                    : 'None'}
                </dd>
              </div>
              <div>
                <ConstraintLabel>Excluded</ConstraintLabel>
                <dd className="mt-1 text-slate-700">
                  {constraints.excluded_creators.length > 0
                    ? constraints.excluded_creators.join(', ')
                    : 'None'}
                </dd>
              </div>
            </div>
            {campaign.parsed.brief.assumptions.length > 0 && (
              <div className="border-t border-slate-100 pt-3.5">
                <ConstraintLabel>Assumptions</ConstraintLabel>
                <ul className="mt-1 list-disc space-y-1 pl-4 text-xs leading-5 text-slate-600">
                  {campaign.parsed.brief.assumptions.map((assumption) => (
                    <li key={assumption}>{assumption}</li>
                  ))}
                </ul>
              </div>
            )}
            {campaign.parsed.warnings.length > 0 && (
              <div className="border-t border-slate-100 pt-3.5">
                <ConstraintLabel>Parser warnings</ConstraintLabel>
                <dd className="mt-1">
                  <ul className="list-disc space-y-1 pl-4 text-xs text-amber-700">
                    {campaign.parsed.warnings.map((warning) => (
                      <li key={warning}>{warning}</li>
                    ))}
                  </ul>
                </dd>
              </div>
            )}
            <div className="border-t border-slate-100 pt-3.5">
              <ConstraintLabel>Source</ConstraintLabel>
              <dd className="mt-1 text-slate-700">
                {campaign.parsed.parse_method} · Platform {constraints.platform}
              </dd>
            </div>
          </dl>
        </Panel>
      </div>

      <Panel className="relative overflow-hidden border-amber-200/80 bg-amber-50/50 p-5">
        <div
          className="absolute inset-y-0 left-0 w-1 bg-amber-400"
          aria-hidden="true"
        />
        <div className="flex items-start gap-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-amber-200 bg-amber-100/80 text-amber-800">
            <AlertTriangle className="h-4 w-4" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <div className="cp-eyebrow text-amber-700/80">Falsifiability</div>
            <h2 className="mt-1 text-base font-semibold tracking-[-0.015em] text-amber-950">
              What could prove this plan wrong?
            </h2>
            <ul className="mt-3 list-disc space-y-2 pl-4 text-sm leading-6 text-amber-950/90">
              {revision.explanations.what_could_prove_this_wrong.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </div>
      </Panel>
    </div>
  )
}
