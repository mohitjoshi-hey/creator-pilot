import { CheckCircle2 } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut } from '../types'
import { estimateShortLabel, plainLanguage } from '../lib/copy'
import { DownloadPlanButton } from './DownloadPlanButton'
import { Alert, Button, StatusTag } from './ui'

export function CampaignStatusBar({
  campaign,
  onApprove,
  loading,
  error,
}: {
  campaign: CampaignOut
  onApprove: () => void
  loading: boolean
  error: string | null
}) {
  const revision = campaign.current_revision
  const approved = campaign.status === 'approved'

  return (
    <section className="cp-fade-in mb-5 rounded-lg border border-slate-200 bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-slate-900 text-xs font-semibold text-white">
            v{revision.version}
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-slate-950">
                {campaign.parsed.brief.product || 'Campaign plan'}
              </span>
              <StatusTag tone={approved ? 'success' : 'neutral'}>
                {approved ? 'Approved' : 'Draft'}
              </StatusTag>
              <StatusTag tone={campaign.predictor_mode === 'dummy' ? 'danger' : 'accent'}>
                {estimateShortLabel(campaign.predictor_mode, revision.prediction_label)}
              </StatusTag>
              <StatusTag tone="warning">Simulated prices</StatusTag>
            </div>
            <p className="mt-1 text-xs leading-5 text-slate-500">
              <span className="font-medium tabular-nums text-slate-700">
                {formatInr(revision.budget_inr)}
              </span>{' '}
              budget ·{' '}
              <span className="font-medium tabular-nums text-slate-700">
                {formatInr(revision.allocated_inr)}
              </span>{' '}
              planned spend ·{' '}
              <span className="font-medium tabular-nums text-slate-700">
                {formatViews(revision.predicted_total_views)}
              </span>{' '}
              estimated views
            </p>
          </div>
        </div>
        <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
          <Button
            size="sm"
            variant={approved ? 'success' : 'primary'}
            onClick={onApprove}
            disabled={loading || approved}
            className="w-full sm:w-auto"
          >
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            {approved ? 'Plan approved' : 'Approve plan'}
          </Button>
          <DownloadPlanButton campaign={campaign} />
        </div>
      </div>
      {campaign.approval_message && (
        <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
          <Alert tone="success" title="Plan approved">
            {plainLanguage(campaign.approval_message)}
          </Alert>
        </div>
      )}
      {error && (
        <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
          <Alert tone="danger" title="Could not update the plan">
            {error}
          </Alert>
        </div>
      )}
    </section>
  )
}
