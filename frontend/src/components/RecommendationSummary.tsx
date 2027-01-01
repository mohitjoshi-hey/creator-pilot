import { ArrowUpRight } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut } from '../types'
import {
  ESTIMATE_DISCLOSURE,
  PRICING_DISCLOSURE,
  estimateMethodNote,
  estimateTitle,
  plainLanguage,
} from '../lib/copy'
import { Button, Panel, StatusTag } from './ui'

export function RecommendationSummary({
  campaign,
  onOpenCreators,
  onOpenHistory,
}: {
  campaign: CampaignOut
  onOpenCreators: () => void
  onOpenHistory: () => void
}) {
  const revision = campaign.current_revision
  const selected = revision.items
    .filter((item) => item.selected)
    .slice()
    .sort((a, b) => b.allocation_inr - a.allocation_inr)
  const visible = selected.slice(0, 5)
  const remaining = selected.length - visible.length
  const approved = campaign.status === 'approved'

  return (
    <Panel className="cp-fade-in mb-5 border-indigo-200 p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <div className="text-xs font-medium text-indigo-700">
            Recommendation · Revision v{revision.version}
          </div>
          <h2 className="mt-1 text-xl font-semibold tracking-[-0.02em] text-slate-950">
            {selected.length > 0
              ? `Back ${selected.length} creator${selected.length === 1 ? '' : 's'} with ${formatInr(revision.allocated_inr)}`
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
                of SIMULATED spend. Expected total views are{' '}
                <span className="font-medium tabular-nums text-slate-950">
                  {formatViews(revision.predicted_total_views)}
                </span>{' '}
                (range {formatViews(revision.lower_total_views)} –{' '}
                {formatViews(revision.upper_total_views)}, a plain sum of per-creator 80% bounds).
              </>
            ) : (
              'Adjust the brief or constraints to select and fund creators.'
            )}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusTag tone={approved ? 'success' : 'neutral'}>
            {approved ? 'Approved' : 'Draft'}
          </StatusTag>
          <StatusTag tone={campaign.predictor_mode === 'dummy' ? 'danger' : 'accent'}>
            {estimateTitle(campaign.predictor_mode, revision.prediction_label)}
          </StatusTag>
          <StatusTag tone="warning">SIMULATED prices</StatusTag>
        </div>
      </div>

      {selected.length > 0 && (
        <div className="mt-4 rounded-md border border-slate-200 bg-slate-50/60 p-3">
          <div className="text-xs font-medium text-slate-500">Who to back</div>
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
                  SIMULATED · {formatViews(item.predicted_views)} views (
                  {formatViews(item.lower_views)} – {formatViews(item.upper_views)})
                </span>
              </li>
            ))}
          </ul>
          {remaining > 0 && (
            <p className="mt-1 text-xs text-slate-500">
              Plus {remaining} more selected creator{remaining === 1 ? '' : 's'} in the full plan.
            </p>
          )}
        </div>
      )}

      <p className="mt-3 text-xs leading-5 text-slate-500">
        {plainLanguage(estimateMethodNote(campaign.predictor_mode, revision.prediction_label))}{' '}
        {ESTIMATE_DISCLOSURE} {PRICING_DISCLOSURE}
      </p>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <Button size="sm" variant="primary" onClick={onOpenCreators}>
          Review creators
          <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
        <Button size="sm" variant="secondary" onClick={onOpenHistory}>
          See trade-offs and history
        </Button>
      </div>
    </Panel>
  )
}
