import { CheckCircle2 } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut } from '../types'
import {
  ESTIMATE_DISCLOSURE,
  PRICING_DISCLOSURE,
  estimateMethodNote,
  estimateTitle,
  plainLanguage,
} from '../lib/copy'
import { DownloadPlanButton } from './DownloadPlanButton'
import { Alert, Button, Panel, StatusTag } from './ui'

export function RecommendationSummary({
  campaign,
  onOpenCreators,
  onOpenHistory,
  onOpenInsights,
  onApprove,
  loading,
  error,
}: {
  campaign: CampaignOut
  onOpenCreators: () => void
  onOpenHistory: () => void
  onOpenInsights: () => void
  onApprove: () => void
  loading: boolean
  error: string | null
}) {
  const revision = campaign.current_revision
  const selected = revision.items
    .filter((item) => item.selected)
    .slice()
    .sort((a, b) => b.allocation_inr - a.allocation_inr)
  const visible = selected.slice(0, 3)
  const remaining = selected.length - visible.length
  const remainingExamples = selected
    .slice(visible.length, visible.length + 3)
    .map((item) => item.creator_id)
  const remainingLabel =
    remaining <= 0
      ? ''
      : remainingExamples.length === 0
        ? `Plus ${remaining} more selected creator${remaining === 1 ? '' : 's'} in the full plan.`
        : remainingExamples.length < remaining
          ? `Plus ${remaining} more selected creator${remaining === 1 ? '' : 's'}; ${remainingExamples.length} example${remainingExamples.length === 1 ? '' : 's'} shown: ${remainingExamples.join(', ')} (${remaining - remainingExamples.length} more not listed).`
          : `Plus ${remaining} more selected creator${remaining === 1 ? '' : 's'}: ${remainingExamples.join(', ')}.`
  const approved = campaign.status === 'approved'
  const allocatedShare =
    revision.budget_inr > 0
      ? Math.min(100, Math.max(0, (revision.allocated_inr / revision.budget_inr) * 100))
      : 0
  const sufficientHistory = selected.filter((item) => item.history.sufficient_history).length
  const givenUp = revision.explanations.what_was_given_up
  const checks = revision.explanations.what_could_prove_this_wrong
  const briefTopics = Array.from(
    new Set((campaign.parsed.brief.topics ?? []).map((topic) => topic.trim()).filter(Boolean)),
  )
  const priorities = Array.from(
    new Set(
      (revision.constraints.priorities ?? []).map((priority) => priority.trim()).filter(Boolean),
    ),
  )
  const focusLine =
    briefTopics.length > 0 && priorities.length > 0
      ? briefTopics.length === priorities.length &&
        briefTopics.every((topic) =>
          priorities.some((priority) => priority.toLowerCase() === topic.toLowerCase()),
        )
        ? `Brief topics and priorities: ${briefTopics.join(', ')}.`
        : `Brief topics: ${briefTopics.join(', ')}; priorities: ${priorities.join(', ')}.`
      : briefTopics.length > 0
        ? `Brief topics: ${briefTopics.join(', ')}.`
        : priorities.length > 0
          ? `Brief priorities: ${priorities.join(', ')}.`
          : ''
  const share = revision.constraints.max_budget_share_per_creator
  const sharePercent =
    Number.isFinite(share) && share > 0 && share <= 1 ? Math.round(share * 1000) / 10 : null
  const budgetLabel =
    Number.isFinite(revision.budget_inr) && revision.budget_inr > 0
      ? `Budget ${formatInr(revision.budget_inr)}`
      : ''
  const budgetLine =
    budgetLabel && sharePercent !== null
      ? `${budgetLabel} with max ${sharePercent}% per creator.`
      : budgetLabel
        ? `${budgetLabel}.`
        : sharePercent !== null
          ? `Max ${sharePercent}% of budget per creator.`
          : ''
  const historyLine =
    selected.length > 0
      ? `${sufficientHistory} of ${selected.length} picks have enough history.`
      : ''
  const budgetAndHistoryLine = [budgetLine, historyLine].filter(Boolean).join(' ')
  const effectSummaries = revision.agent_effects
    .filter(
      (effect) =>
        effect.feasible &&
        (effect.added_count > 0 || effect.dropped_count > 0 || effect.spend_shifted_inr > 0),
    )
    .map((effect) => plainLanguage(effect.summary.trim()))
    .filter(Boolean)
  const effectLine =
    effectSummaries.length > 0 ? `What shaped it: ${effectSummaries.join(' ')}` : ''
  const supportedSharePercent = (revision.supported_spend_share * 100).toFixed(1)
  const supportedTargetPercent = Math.round(revision.supported_spend_target * 100)
  const supportedSpendLine =
    selected.length > 0
      ? revision.supported_spend_rule_met
        ? `Category/tag-supported creators: ${supportedSharePercent}% of planned spend (target ≥${supportedTargetPercent}%).`
        : `Category/tag-supported creators: ${supportedSharePercent}% of planned spend, below the ${supportedTargetPercent}% target; this is the highest share attainable under current constraints.`
      : ''
  const whyLines = [focusLine, budgetAndHistoryLine, supportedSpendLine, effectLine].filter(
    Boolean,
  )

  return (
    <Panel className="cp-fade-in mb-5 border-indigo-200 p-5">
      <div className="flex flex-col gap-4 xl:flex-row xl:items-start xl:justify-between">
        <div className="min-w-0 flex-1">
          <div className="text-xs font-medium text-indigo-700">
            Recommendation · Revision v{revision.version}
          </div>
          <h2 className="mt-1 text-xl font-semibold tracking-[-0.02em] text-slate-950">
            {selected.length > 0
              ? `Back ${selected.length} creator${selected.length === 1 ? '' : 's'} with ${formatInr(revision.allocated_inr)} in planned spend`
              : 'No creators selected in this revision'}
          </h2>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-700">
            {selected.length > 0 ? (
              <>
                Your {formatInr(revision.budget_inr)} budget supports{' '}
                {selected.length === 1 ? 'this creator' : `these ${selected.length} creators`} with{' '}
                <span className="font-medium tabular-nums text-slate-950">
                  {formatInr(revision.allocated_inr)}
                </span>{' '}
                of planned spend ({allocatedShare.toFixed(1)}% used;{' '}
                <span className="font-medium tabular-nums text-slate-950">
                  {formatInr(revision.remaining_inr)}
                </span>{' '}
                unallocated). Expected total views are{' '}
                <span className="font-medium tabular-nums text-slate-950">
                  {formatViews(revision.predicted_total_views)}
                </span>{' '}
                (range {formatViews(revision.lower_total_views)} –{' '}
                {formatViews(revision.upper_total_views)}, a plain sum of per-creator 80% bounds).{' '}
                {sufficientHistory} of {selected.length} selected creators have enough history
                (≥3 earlier outcomes).
              </>
            ) : (
              'Adjust the brief or constraints to select and fund creators.'
            )}
          </p>
        </div>
        <div className="flex shrink-0 flex-col items-start gap-2 xl:items-end">
          <div className="flex flex-wrap items-center gap-2">
            <StatusTag tone={approved ? 'success' : 'neutral'}>
              {approved ? 'Approved' : 'Draft'}
            </StatusTag>
            <StatusTag tone={campaign.predictor_mode === 'dummy' ? 'danger' : 'accent'}>
              {estimateTitle(campaign.predictor_mode, revision.prediction_label)}
            </StatusTag>
            <StatusTag tone="accent">APPROXIMATE DAY-7 PROXY</StatusTag>
            <StatusTag tone="warning">SIMULATED prices</StatusTag>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant={approved ? 'success' : 'primary'}
              onClick={onApprove}
              disabled={loading || approved}
            >
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              {approved ? 'Plan approved' : 'Approve plan'}
            </Button>
            <DownloadPlanButton campaign={campaign} />
          </div>
        </div>
      </div>

      {campaign.approval_message && (
        <div className="mt-4">
          <Alert tone="success" title="Plan approved">
            {plainLanguage(campaign.approval_message)}
          </Alert>
        </div>
      )}
      {error && (
        <div className="mt-4">
          <Alert tone="danger" title="Could not update the plan">
            {error}
          </Alert>
        </div>
      )}

      {selected.length > 0 && (
        <div className="mt-4 rounded-md border border-slate-200 bg-slate-50/60 p-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs font-medium text-slate-500">Who to back</div>
            <button
              type="button"
              onClick={onOpenCreators}
              className="text-xs font-medium text-indigo-600 hover:text-indigo-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50"
            >
              Full list in Creators
            </button>
          </div>
          <ul className="mt-2 divide-y divide-slate-200/70">
            {visible.map((item) => (
              <li
                key={item.creator_id}
                className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-2 text-sm"
              >
                <span className="min-w-0">
                  <span className="font-semibold text-slate-950">{item.creator_id}</span>
                  <span className="text-xs text-slate-500">
                    {' '}
                    · {item.primary_topic} · {item.category_name}
                  </span>
                </span>
                <span className="text-xs tabular-nums text-slate-700">
                  <span className="font-medium text-slate-950">
                    {formatInr(item.allocation_inr)}
                  </span>{' '}
                  · {formatViews(item.predicted_views)} views (
                  {formatViews(item.lower_views)} – {formatViews(item.upper_views)})
                </span>
              </li>
            ))}
          </ul>
          {remainingLabel && <p className="mt-1 text-xs text-slate-500">{remainingLabel}</p>}
        </div>
      )}

      <div className="mt-4 grid gap-3 md:grid-cols-3">
        <div className="rounded-md border border-slate-200 bg-white p-3">
          <div className="text-xs font-medium text-slate-500">Why this plan</div>
          {whyLines.length > 0 && (
            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs leading-5 text-slate-700">
              {whyLines.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          )}
          {revision.version >= 2 && revision.change_summary.trim() && (
            <p className="mt-2 border-t border-slate-100 pt-2 text-xs leading-5 text-slate-700">
              <span className="font-medium text-slate-500">What changed:</span>{' '}
              {plainLanguage(revision.change_summary)}
            </p>
          )}
        </div>
        <div className="rounded-md border border-slate-200 bg-white p-3">
          <div className="text-xs font-medium text-slate-500">What was given up</div>
          <p className="mt-1.5 text-xs leading-5 text-slate-700">
            {plainLanguage(givenUp.summary)}
          </p>
          <button
            type="button"
            onClick={onOpenHistory}
            className="mt-2 text-xs font-medium text-indigo-600 hover:text-indigo-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50"
          >
            Full trade-offs in History
          </button>
        </div>
        <div className="rounded-md border border-slate-200 bg-white p-3">
          <div className="text-xs font-medium text-slate-500">What could prove this wrong</div>
          {checks.length > 0 ? (
            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs leading-5 text-slate-700">
              {checks.slice(0, 2).map((item) => (
                <li key={item}>{plainLanguage(item)}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-1.5 text-xs leading-5 text-slate-700">
              No invalidating checks were recorded for this revision.
            </p>
          )}
          <button
            type="button"
            onClick={onOpenInsights}
            className="mt-2 text-xs font-medium text-indigo-600 hover:text-indigo-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50"
          >
            {checks.length > 2
              ? `All ${checks.length} checks in Insights`
              : 'Full checks in Insights'}
          </button>
        </div>
      </div>

      <details className="mt-3 rounded-md border border-slate-200 bg-slate-50 px-4 py-3">
        <summary className="cursor-pointer text-xs font-medium text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50">
          Show details
        </summary>
        <p className="mt-2 text-xs leading-5 text-slate-500">
          {plainLanguage(estimateMethodNote(campaign.predictor_mode, revision.prediction_label))}{' '}
          {ESTIMATE_DISCLOSURE} {PRICING_DISCLOSURE} The upper and lower totals are a plain sum of
          per-creator 80% bounds, not a joint campaign interval.
        </p>
      </details>
    </Panel>
  )
}
