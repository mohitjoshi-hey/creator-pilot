import { AlertTriangle, ArrowUpRight, ChartNoAxesCombined, ShieldAlert, Target, Users, Wallet } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut } from '../types'
import {
  ESTIMATE_DISCLOSURE,
  PRICING_DISCLOSURE,
  estimateMethodNote,
  estimateTitle,
  plainLanguage,
} from '../lib/copy'
import { EstimatedViewsChart, SelectedCreatorsList } from './PlanPerformance'
import { Alert, Button, Panel, SectionHeading, StatusTag } from './ui'

function MetricCard({
  label,
  value,
  detail,
  icon,
}: {
  label: string
  value: string
  detail?: string
  icon: React.ReactNode
}) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="text-xs font-medium text-slate-500">{label}</div>
        <span className="text-slate-400">{icon}</span>
      </div>
      <div className="mt-2 text-2xl font-semibold tracking-[-0.02em] tabular-nums text-slate-950">
        {value}
      </div>
      {detail && <p className="mt-1 text-xs leading-5 text-slate-500">{detail}</p>}
    </div>
  )
}

export function OverviewContent({
  campaign,
  onOpenCreators,
  onOpenInsights,
  onOpenHistory,
}: {
  campaign: CampaignOut
  onOpenCreators: () => void
  onOpenInsights: () => void
  onOpenHistory: () => void
}) {
  const revision = campaign.current_revision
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
  const dummy = campaign.predictor_mode === 'dummy'

  return (
    <div className="cp-fade-in space-y-5">
      {revision.shortage_warnings.length > 0 && (
        <Alert tone="warning" title="Data or constraint notice">
          <ul className="list-disc space-y-1 pl-4 text-sm leading-5">
            {revision.shortage_warnings.map((warning) => (
              <li key={warning}>{plainLanguage(warning)}</li>
            ))}
          </ul>
        </Alert>
      )}

      {revision.go_live.warnings.length > 0 && (
        <Alert tone="warning" title="Go-live timing notice">
          <ul className="list-disc space-y-1 pl-4 text-sm leading-5">
            {revision.go_live.warnings.map((warning) => (
              <li key={warning}>{plainLanguage(warning)}</li>
            ))}
          </ul>
        </Alert>
      )}

      {(conflictCount > 0 || reviewCount > 0) && (
        <Alert tone="warning">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-start gap-2">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                {conflictCount > 0 && (
                  <>
                    <strong>{conflictCount}</strong> creator{conflictCount === 1 ? '' : 's'} on a
                    payment hold pending human review — verify before paying.{' '}
                  </>
                )}
                {reviewCount > 0 && (
                  <>
                    <strong>{reviewCount}</strong> additional creator
                    {reviewCount === 1 ? '' : 's'} flagged for review.{' '}
                  </>
                )}
                Review flags are prompts for human review, not fraud accusations.
              </span>
            </div>
            <Button size="sm" variant="secondary" onClick={onOpenCreators}>
              Review creators
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </Alert>
      )}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Campaign budget"
          value={formatInr(revision.budget_inr)}
          detail={`${formatInr(revision.remaining_inr)} unallocated`}
          icon={<Wallet className="h-4 w-4" aria-hidden="true" />}
        />
        <MetricCard
          label="Planned spend (simulated)"
          value={formatInr(revision.allocated_inr)}
          detail={`${allocatedShare.toFixed(1)}% of budget · prices are simulated estimates`}
          icon={<Wallet className="h-4 w-4" aria-hidden="true" />}
        />
        <MetricCard
          label={estimateTitle(campaign.predictor_mode, revision.prediction_label)}
          value={formatViews(revision.predicted_total_views)}
          detail={`80% bound sum ${formatViews(revision.lower_total_views)} – ${formatViews(revision.upper_total_views)}`}
          icon={<Target className="h-4 w-4" aria-hidden="true" />}
        />
        <MetricCard
          label="Selected creators"
          value={String(selected.length)}
          detail={`${sufficientHistory} of ${selected.length} have sufficient history`}
          icon={<Users className="h-4 w-4" aria-hidden="true" />}
        />
      </div>

      <p className="text-xs leading-5 text-slate-500">
        {estimateMethodNote(campaign.predictor_mode, revision.prediction_label)}{' '}
        {ESTIMATE_DISCLOSURE} {PRICING_DISCLOSURE} The upper and lower totals are a plain sum of
        per-creator 80% bounds, not a joint campaign interval.
      </p>

      {dummy && (
        <Alert tone="warning" title="Demo values in use">
          The trained model is unavailable in this environment, so view figures are clearly marked
          DUMMY placeholder values, not model predictions.
        </Alert>
      )}

      <Panel className="p-5">
        <SectionHeading
          icon={<Users className="h-4 w-4" aria-hidden="true" />}
          title="Selected creators"
          description="Allocation and estimated performance for the current plan."
          actions={
            <Button size="sm" variant="secondary" onClick={onOpenCreators}>
              View all creators
            </Button>
          }
        />
        <div className="mt-4">
          <SelectedCreatorsList
            items={items}
            budgetInr={revision.budget_inr}
            onOpenCreators={onOpenCreators}
            limit={6}
          />
        </div>
      </Panel>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.45fr)_minmax(0,0.8fr)]">
        <Panel className="p-5">
          <SectionHeading
            icon={<ChartNoAxesCombined className="h-4 w-4" aria-hidden="true" />}
            title="Estimated views by creator"
            description="Point estimates with 80% prediction ranges for selected creators."
          />
          <div className="mt-4">
            <EstimatedViewsChart
              items={items}
              predictorMode={campaign.predictor_mode}
              predictionLabel={revision.prediction_label}
            />
          </div>
        </Panel>

        <div className="space-y-5">
          <Panel className="p-5">
            <SectionHeading title="Budget allocation" />
            <div className="mt-4">
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="font-medium text-slate-900">
                  {formatInr(revision.allocated_inr)} planned
                </span>
                <span className="text-xs tabular-nums text-slate-500">
                  {allocatedShare.toFixed(1)}% of {formatInr(revision.budget_inr)}
                </span>
              </div>
              <div
                className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100"
                role="img"
                aria-label={`${allocatedShare.toFixed(1)}% of budget allocated`}
              >
                <div
                  className="h-full rounded-full bg-indigo-600"
                  style={{ width: `${allocatedShare}%` }}
                />
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
                <div>
                  <dt className="text-xs text-slate-500">Allocated</dt>
                  <dd className="mt-0.5 font-semibold tabular-nums text-slate-950">
                    {formatInr(revision.allocated_inr)}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Remaining</dt>
                  <dd className="mt-0.5 font-semibold tabular-nums text-slate-950">
                    {formatInr(revision.remaining_inr)}
                  </dd>
                </div>
              </dl>
              <p className="mt-3 text-xs leading-5 text-slate-500">
                Creator prices are simulated estimates, not market quotations.
              </p>
            </div>
          </Panel>

          <Panel className="p-5">
            <SectionHeading title="Decision trail" />
            <div className="mt-3 space-y-3 text-sm">
              <p className="leading-5 text-slate-600">
                {plainLanguage(revision.change_summary)}
              </p>
              {campaign.revisions.length > 1 && (
                <p className="text-xs leading-5 text-slate-500">
                  {campaign.revisions.length} revisions recorded. Compare what changed and what was
                  given up in Campaign History.
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="secondary" onClick={onOpenHistory}>
                  View campaign history
                </Button>
                <Button size="sm" variant="secondary" onClick={onOpenInsights}>
                  Open insights
                </Button>
              </div>
            </div>
          </Panel>
        </div>
      </div>

      <Panel className="p-5">
        <div className="flex items-start gap-3">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
          <div className="min-w-0">
            <SectionHeading
              title="What could change this recommendation?"
              description="Evidence that would prove this plan wrong."
              actions={
                <StatusTag tone="neutral">{revision.explanations.what_could_prove_this_wrong.length} checks</StatusTag>
              }
            />
            <ul className="mt-3 list-disc space-y-2 pl-4 text-sm leading-6 text-slate-700">
              {revision.explanations.what_could_prove_this_wrong.map((item) => (
                <li key={item}>{plainLanguage(item)}</li>
              ))}
            </ul>
          </div>
        </div>
      </Panel>
    </div>
  )
}
