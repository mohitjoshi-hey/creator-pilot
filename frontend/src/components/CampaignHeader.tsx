import {
  ArrowRight,
  CheckCircle2,
  RefreshCw,
  SlidersHorizontal,
} from 'lucide-react'
import { formatInr } from '../api'
import type { CampaignOut } from '../types'
import { Alert, Button, DarkTag, inputClass } from './ui'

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
  const approved = campaign.status === 'approved'
  const canRefine = !loading && refinement.trim().length > 0

  return (
    <section className="cp-fade-in mb-6 overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.03),0_28px_56px_-38px_rgba(15,23,42,0.45)]">
      <div className="cp-ink-panel relative overflow-hidden px-5 py-5 sm:px-6 sm:py-6">
        <div
          className="cp-grid-lines pointer-events-none absolute inset-0 opacity-50"
          style={{
            maskImage: 'linear-gradient(to bottom right, black, transparent 82%)',
            WebkitMaskImage: 'linear-gradient(to bottom right, black, transparent 82%)',
          }}
          aria-hidden="true"
        />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="cp-eyebrow flex items-center gap-2 text-indigo-200/80">
              <span className="h-1.5 w-1.5 rounded-full bg-indigo-400" aria-hidden="true" />
              Campaign workspace
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-semibold tracking-[-0.03em] text-white sm:text-2xl">
                Campaign revision v{revision.version}
              </h1>
              <DarkTag tone={approved ? 'success' : 'neutral'}>
                {approved ? 'Approved' : 'Draft'}
              </DarkTag>
              <DarkTag tone={revision.predictor_mode === 'dummy' ? 'danger' : 'accent'}>
                {revision.prediction_label}
              </DarkTag>
            </div>
            <dl className="mt-5 grid grid-cols-2 gap-x-6 gap-y-3 text-xs sm:grid-cols-4">
              <div>
                <dt className="cp-eyebrow text-white/50">Budget</dt>
                <dd className="mt-1 font-medium tabular-nums text-white/90">
                  {formatInr(revision.budget_inr)}
                </dd>
              </div>
              <div>
                <dt className="cp-eyebrow text-white/50">Allocated</dt>
                <dd className="mt-1 font-medium tabular-nums text-white/90">
                  {formatInr(revision.allocated_inr)}
                </dd>
              </div>
              <div>
                <dt className="cp-eyebrow text-white/50">Prices</dt>
                <dd className="mt-1 font-medium text-white/90">{revision.pricing_label}</dd>
              </div>
              <div>
                <dt className="cp-eyebrow text-white/50">As of</dt>
                <dd className="mt-1 font-medium text-white/90">{campaign.as_of_date}</dd>
              </div>
            </dl>
            {revision.change_summary && (
              <p className="mt-4 max-w-3xl border-l-2 border-indigo-400/40 pl-3 text-xs leading-5 text-slate-300/80">
                {revision.change_summary}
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
            {approved ? 'Approved' : 'Approve plan'}
          </Button>
        </div>
      </div>

      {campaign.approval_message && (
        <div className="border-b border-slate-200/80 px-4 py-3 sm:px-6">
          <Alert tone="success" title="Plan approved">
            {campaign.approval_message}
          </Alert>
        </div>
      )}

      <form
        onSubmit={(event) => {
          event.preventDefault()
          if (canRefine) onRefine(refinement)
        }}
        className="px-4 py-4 sm:px-6 sm:py-5"
      >
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-600">
            <SlidersHorizontal className="h-4 w-4" aria-hidden="true" />
          </span>
          <div className="min-w-0">
            <label
              htmlFor="refinement-sentence"
              className="text-sm font-semibold tracking-[-0.01em] text-slate-900"
            >
              Refine this plan or ask a question
            </label>
            <p className="mt-0.5 text-xs leading-5 text-slate-500">
              Change the brief in plain language or ask a question about the current plan. Plan
              changes create a new revision; questions do not. Chat messages never approve a
              plan — use the Approve plan button.
            </p>
          </div>
        </div>
        <div className="mt-3 flex flex-col gap-2 md:flex-row">
          <input
            id="refinement-sentence"
            value={refinement}
            onChange={(event) => onRefinementChange(event.target.value)}
            disabled={loading}
            maxLength={2000}
            placeholder="e.g. Cut to ₹6 lakh / No gaming creators / Why not CP-012? / Why did you choose this one?"
            className={`flex-1 ${inputClass}`}
          />
          <Button type="submit" variant="secondary" disabled={!canRefine} className="shrink-0">
            {loading ? (
              <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            )}
            Send message
          </Button>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant="secondary"
            disabled={loading || revision.budget_inr <= 600_000}
            onClick={() => onRefine('Cut to ₹6 lakh.')}
            className="border-indigo-200 bg-indigo-50/60 text-indigo-700 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-800"
          >
            Demo: cut to ₹6 lakh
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
            No gaming creators
          </Button>
          <span className="text-xs text-slate-500">
            Plan changes create a revision; questions are answered from computed values.
          </span>
        </div>
        {error && (
          <Alert tone="danger" title="Could not update the plan" className="mt-3">
            {error}
          </Alert>
        )}
      </form>
    </section>
  )
}
