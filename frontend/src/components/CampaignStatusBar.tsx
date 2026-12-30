import { CheckCircle2 } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut } from '../types'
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
    <section className="cp-fade-in mb-6 overflow-hidden rounded-xl border border-slate-200/80 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.03),0_20px_40px_-32px_rgba(15,23,42,0.3)]">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-5">
        <div className="flex min-w-0 items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-xs font-semibold tracking-tight text-white">
            v{revision.version}
          </span>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold tracking-[-0.015em] text-slate-950">
                Campaign revision v{revision.version}
              </span>
              <StatusTag tone={approved ? 'success' : 'neutral'}>
                {approved ? 'Approved' : 'Draft'}
              </StatusTag>
              <StatusTag tone={revision.predictor_mode === 'dummy' ? 'danger' : 'accent'}>
                {revision.prediction_label}
              </StatusTag>
            </div>
            <p className="mt-1 text-xs leading-5 text-slate-500">
              <span className="font-medium tabular-nums text-slate-700">
                {formatInr(revision.budget_inr)}
              </span>{' '}
              budget ·{' '}
              <span className="font-medium tabular-nums text-slate-700">
                {formatInr(revision.allocated_inr)}
              </span>{' '}
              {revision.pricing_label.toLowerCase()} allocation ·{' '}
              <span className="font-medium tabular-nums text-slate-700">
                {formatViews(revision.predicted_total_views)}
              </span>{' '}
              predicted views (approximate day-7 proxy)
            </p>
          </div>
        </div>
        <Button
          size="sm"
          variant={approved ? 'success' : 'primary'}
          onClick={onApprove}
          disabled={loading || approved}
          className="w-full sm:w-auto"
        >
          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          {approved ? 'Approved' : 'Approve plan'}
        </Button>
      </div>
      {campaign.approval_message && (
        <div className="border-t border-slate-200/80 px-4 py-3 sm:px-5">
          <Alert tone="success" title="Plan approved">
            {campaign.approval_message}
          </Alert>
        </div>
      )}
      {error && (
        <div className="border-t border-slate-200/80 px-4 py-3 sm:px-5">
          <Alert tone="danger" title="Could not update the plan">
            {error}
          </Alert>
        </div>
      )}
    </section>
  )
}
