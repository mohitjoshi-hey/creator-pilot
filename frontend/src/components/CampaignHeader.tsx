import { ArrowRight, CheckCircle2, RefreshCw, SlidersHorizontal } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut } from '../types'
import {
  ESTIMATE_DISCLOSURE,
  PRICING_DISCLOSURE,
  estimateMethodNote,
  estimateTitle,
  plainLanguage,
} from '../lib/copy'
import { Alert, Button, Panel, StatusTag, inputClass } from './ui'

export function CampaignHeader({
  campaign,
  refinement,
  onRefinementChange,
  onRefine,
  onApprove,
  loading,
  error,
}: {
  campaign: CampaignOut
  refinement: string
  onRefinementChange: (value: string) => void
  onRefine: (text: string) => void
  onApprove: () => void
  loading: boolean
  error: string | null
}) {
  const revision = campaign.current_revision
  const selectedCount = revision.items.filter((item) => item.selected).length
  const approved = campaign.status === 'approved'
  const canRefine = !loading && refinement.trim().length > 0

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
          <Button
            variant={approved ? 'success' : 'primary'}
            onClick={onApprove}
            disabled={loading || approved}
            className="w-full sm:w-auto"
          >
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            {approved ? 'Plan approved' : 'Approve plan'}
          </Button>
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

      <form
        onSubmit={(event) => {
          event.preventDefault()
          if (canRefine) onRefine(refinement)
        }}
        className="border-t border-slate-100 p-4 sm:p-5"
      >
        <div className="flex items-start gap-2.5">
          <SlidersHorizontal className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
          <div className="min-w-0">
            <label
              htmlFor="refinement-sentence"
              className="text-sm font-semibold text-slate-900"
            >
              Refine this plan or ask a question
            </label>
            <p className="mt-0.5 text-xs leading-5 text-slate-500">
              Change the budget, priorities or creator rules in plain language, or ask about the
              current plan. Plan changes create a new revision; questions do not. Chat messages
              never approve a plan.
            </p>
          </div>
        </div>
        <div className="mt-3 flex flex-col gap-2 sm:flex-row">
          <input
            id="refinement-sentence"
            value={refinement}
            onChange={(event) => onRefinementChange(event.target.value)}
            disabled={loading}
            maxLength={2000}
            placeholder="e.g. Reduce to ₹6 lakh / Exclude gaming creators / Why not CP-012? / Why this creator?"
            className={`flex-1 ${inputClass}`}
          />
          <Button type="submit" variant="primary" disabled={!canRefine} className="shrink-0">
            {loading ? (
              <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            )}
            Send
          </Button>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant="secondary"
            disabled={loading || revision.budget_inr <= 600_000}
            onClick={() => onRefine('Cut to ₹6 lakh.')}
          >
            Reduce budget to ₹6 lakh
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={loading}
            onClick={() => onRefine('Why did you choose this one?')}
          >
            Why this creator?
          </Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={loading}
            onClick={() => onRefine('No gaming creators.')}
          >
            Exclude gaming creators
          </Button>
        </div>
        {error && (
          <Alert tone="danger" title="Could not update the plan" className="mt-3">
            {error}
          </Alert>
        )}
      </form>
    </Panel>
  )
}
