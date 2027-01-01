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

export function CampaignHeader({
  campaign,
  onApprove,
  loading,
}: {
  campaign: CampaignOut
  onApprove: () => void
  loading: boolean
}) {
  const revision = campaign.current_revision
  const selectedCount = revision.items.filter((item) => item.selected).length
  const approved = campaign.status === 'approved'

  return (
    <Panel className="cp-fade-in mb-5">
      <div className="p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="text-xs font-medium text-slate-500">
              Current plan · Revision v{revision.version}
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <h2 className="text-xl font-semibold tracking-[-0.02em] text-slate-950">
                {campaign.parsed.brief.product || 'Campaign plan'}
              </h2>
              <StatusTag tone={approved ? 'success' : 'neutral'}>
                {approved ? 'Approved' : 'Draft'}
              </StatusTag>
              <StatusTag tone={campaign.predictor_mode === 'dummy' ? 'danger' : 'accent'}>
                {estimateTitle(campaign.predictor_mode, revision.prediction_label)}
              </StatusTag>
              <StatusTag tone="warning">Simulated prices</StatusTag>
            </div>
            {revision.change_summary && (
              <p className="mt-2 max-w-3xl text-sm leading-5 text-slate-500">
                {plainLanguage(revision.change_summary)}
              </p>
            )}
          </div>
          <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-center">
            <Button
              variant={approved ? 'success' : 'primary'}
              onClick={onApprove}
              disabled={loading || approved}
              className="w-full sm:w-auto"
            >
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              {approved ? 'Plan approved' : 'Approve plan'}
            </Button>
            <DownloadPlanButton campaign={campaign} size="md" className="w-full sm:w-auto" />
          </div>
        </div>

        <dl className="mt-5 grid grid-cols-2 gap-x-6 gap-y-4 border-t border-slate-100 pt-4 sm:grid-cols-4">
          <div>
            <dt className="text-xs text-slate-500">Campaign budget</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {formatInr(revision.budget_inr)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Planned spend (simulated)</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {formatInr(revision.allocated_inr)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Estimated total views</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">
              {formatViews(revision.predicted_total_views)}
            </dd>
            <div className="mt-0.5 text-[11px] leading-4 text-slate-500">
              80% bound sum {formatViews(revision.lower_total_views)} –{' '}
              {formatViews(revision.upper_total_views)}
            </div>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Selected creators</dt>
            <dd className="mt-1 font-semibold tabular-nums text-slate-950">{selectedCount}</dd>
          </div>
        </dl>

        <p className="mt-3 text-xs leading-5 text-slate-500">
          {estimateMethodNote(campaign.predictor_mode, revision.prediction_label)}{' '}
          {ESTIMATE_DISCLOSURE} {PRICING_DISCLOSURE}
        </p>
      </div>

      {campaign.approval_message && (
        <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
          <Alert tone="success" title="Plan approved">
            {plainLanguage(campaign.approval_message)}
          </Alert>
        </div>
      )}
    </Panel>
  )
}
