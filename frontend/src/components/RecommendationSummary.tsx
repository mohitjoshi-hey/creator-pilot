import { CheckCircle2 } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut } from '../types'
import {
  ESTIMATE_DISCLOSURE,
  PRICING_DISCLOSURE,
  estimateMethodNote,
  estimateTitle,
  firstSentence,
  plainLanguage,
  sentences,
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
  const budgetLine =
    sharePercent !== null
      ? `Budget ${formatInr(revision.budget_inr)} with max ${sharePercent}% per creator.`
      : `Budget ${formatInr(revision.budget_inr)}.`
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
  const whyLines = [focusLine, budgetAndHistoryLine].filter(Boolean)
  const givenUpSentences = sentences(plainLanguage(givenUp.summary))
  const shortGivenUp = givenUpSentences.slice(0, 2)
  const proveWrongItems = checks.slice(0, 2).map((item) => firstSentence(plainLanguage(item)))
  const detailsLines = [
    plainLanguage(estimateMethodNote(campaign.predictor_mode, revision.prediction_label)),
    ESTIMATE_DISCLOSURE,
    PRICING_DISCLOSURE,
    'Total range is a plain sum of per-creator 80% bounds, not a joint campaign interval.',
    supportedSpendLine,
    effectLine,
    revision.version >= 2 && revision.change_summary.trim()
      ? `What changed: ${plainLanguage(revision.change_summary)}`
      : '',
    givenUpSentences.length > shortGivenUp.length
      ? `What was given up: ${givenUpSentences.join(' ')}`
      : '',
  ].filter(Boolean)

  return (
    <Panel className="cp-fade-in mb-6 p-5 sm:p-6">
      <div className="flex flex-col gap-4 xl:flex-row xl:items-start xl:justify-between">
        <div className="min-w-0 flex-1">
          <div className="text-xs font-medium text-slate-500">
            Current plan · Revision v{revision.version}
          </div>
          <h2 className="mt-1 text-xl font-semibold tracking-[-0.02em] text-slate-950">
            {selected.length > 0
              ? `Back ${selected.length} creator${selected.length === 1 ? '' : 's'} with ${formatInr(revision.allocated_inr)} in planned spend`
              : 'No creators selected in this revision'}
          </h2>
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            <StatusTag tone={campaign.predictor_mode === 'dummy' ? 'warning' : 'accent'}>
              {estimateTitle(campaign.predictor_mode, revision.prediction_label)}
            </StatusTag>
            <StatusTag tone="accent">APPROXIMATE DAY-7 PROXY</StatusTag>
            <StatusTag tone="warning">SIMULATED prices</StatusTag>
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap items-center gap-2">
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

      <dl className="mt-6 grid grid-cols-2 gap-x-6 gap-y-4 border-y border-slate-200 py-4 lg:grid-cols-4">
        <div>
          <dt className="text-xs font-medium text-slate-500">Planned spend</dt>
          <dd className="mt-1 text-xl font-semibold tabular-nums tracking-[-0.02em] text-slate-950">
            {formatInr(revision.allocated_inr)}
          </dd>
          <div className="mt-1 text-xs text-slate-500">
            {allocatedShare.toFixed(0)}% of {formatInr(revision.budget_inr)} ·{' '}
            {formatInr(revision.remaining_inr)} left
          </div>
        </div>
        <div>
          <dt className="text-xs font-medium text-slate-500">Expected views</dt>
          <dd className="mt-1 text-xl font-semibold tabular-nums tracking-[-0.02em] text-slate-950">
            {formatViews(revision.predicted_total_views)}
          </dd>
          <div className="mt-1 text-xs tabular-nums text-slate-500">
            {formatViews(revision.lower_total_views)} – {formatViews(revision.upper_total_views)}{' '}
            range
          </div>
        </div>
        <div>
          <dt className="text-xs font-medium text-slate-500">Creators</dt>
          <dd className="mt-1 text-xl font-semibold tabular-nums tracking-[-0.02em] text-slate-950">
            {selected.length}
          </dd>
          <div className="mt-1 text-xs text-slate-500">
            {selected.length > 0 ? `${sufficientHistory} with enough history` : 'None selected'}
          </div>
        </div>
        <div>
          <dt className="text-xs font-medium text-slate-500">Status</dt>
          <dd className="mt-1.5">
            <StatusTag tone={approved ? 'success' : 'neutral'}>
              {approved ? 'Approved' : 'Draft'}
            </StatusTag>
          </dd>
          <div className="mt-1.5 text-xs text-slate-500">Revision v{revision.version}</div>
        </div>
      </dl>

      {selected.length > 0 && (
        <section className="mt-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-950">Top creators</h3>
            <button
              type="button"
              onClick={onOpenCreators}
              className="text-xs font-medium text-teal-700 hover:text-teal-800 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50"
            >
              All {selected.length} selected in Creators
            </button>
          </div>
          <ul className="mt-1 divide-y divide-slate-100">
            {visible.map((item) => (
              <li
                key={item.creator_id}
                className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 py-2.5 text-sm"
              >
                <span className="min-w-0">
                  <span className="font-semibold text-slate-950">{item.creator_id}</span>
                  <span className="text-xs text-slate-500"> · {item.primary_topic}</span>
                </span>
                <span className="text-xs tabular-nums text-slate-600">
                  <span className="font-medium text-slate-950">
                    {formatInr(item.allocation_inr)}
                  </span>
                  {' · '}
                  {formatViews(item.predicted_views)} expected views (
                  {formatViews(item.lower_views)} – {formatViews(item.upper_views)})
                </span>
              </li>
            ))}
          </ul>
          {remaining > 0 && (
            <p className="mt-1 text-xs text-slate-500">
              + {remaining} more selected creator{remaining === 1 ? '' : 's'} in Creators.
            </p>
          )}
        </section>
      )}

      <div className="mt-5 grid gap-3 md:grid-cols-3">
        <div className="border-t border-slate-200 pt-4 first:border-t-0 first:pt-0 md:border-t-0 md:border-l md:border-slate-200 md:pt-0 md:pl-5 md:first:border-l-0 md:first:pl-0">
          <h3 className="text-sm font-semibold text-slate-950">Why this plan</h3>
          {whyLines.length > 0 ? (
            <ul className="mt-1.5 space-y-1.5 text-xs leading-5 text-slate-600">
              {whyLines.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-1.5 text-xs leading-5 text-slate-600">
              Start with a campaign brief to see the reasoning.
            </p>
          )}
        </div>
        <div className="border-t border-slate-200 pt-4 md:border-t-0 md:border-l md:border-slate-200 md:pt-0 md:pl-5">
          <h3 className="text-sm font-semibold text-slate-950">What was given up</h3>
          {shortGivenUp.length > 0 ? (
            <ul className="mt-1.5 space-y-1.5 text-xs leading-5 text-slate-600">
              {shortGivenUp.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-1.5 text-xs leading-5 text-slate-600">
              No trade-offs recorded for this revision.
            </p>
          )}
          <button
            type="button"
            onClick={onOpenHistory}
            className="mt-2 text-xs font-medium text-teal-700 hover:text-teal-800 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50"
          >
            Full trade-offs in Campaign History
          </button>
        </div>
        <div className="border-t border-slate-200 pt-4 md:border-t-0 md:border-l md:border-slate-200 md:pt-0 md:pl-5">
          <h3 className="text-sm font-semibold text-slate-950">What could prove this wrong</h3>
          {proveWrongItems.length > 0 ? (
            <ul className="mt-1.5 space-y-1.5 text-xs leading-5 text-slate-600">
              {proveWrongItems.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-1.5 text-xs leading-5 text-slate-600">
              No invalidating checks were recorded for this revision.
            </p>
          )}
          <button
            type="button"
            onClick={onOpenInsights}
            className="mt-2 text-xs font-medium text-teal-700 hover:text-teal-800 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50"
          >
            {checks.length > 2
              ? `All ${checks.length} checks in Insights`
              : 'Full checks in Insights'}
          </button>
        </div>
      </div>

      <details className="mt-6 border-t border-slate-200 pt-4 text-xs leading-5 text-slate-500">
        <summary className="cursor-pointer font-medium text-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50">
          Show details and limits
        </summary>
        <ul className="mt-3 list-disc space-y-1.5 pl-4">
          {detailsLines.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </details>
    </Panel>
  )
}
