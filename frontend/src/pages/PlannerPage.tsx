import { useState } from 'react'
import { ArrowRight, SlidersHorizontal } from 'lucide-react'
import { formatInr, formatNumber, formatViews } from '../api'
import type { CampaignOut, HealthOut } from '../types'
import type { RouteId } from '../lib/router'
import {
  ESTIMATE_DISCLOSURE,
  PRICING_DISCLOSURE,
  estimateMethodNote,
  estimateTitle,
  plainLanguage,
} from '../lib/copy'
import { BriefSummary } from '../components/BriefSummary'
import { ConversationPanel } from '../components/ConversationPanel'
import { BriefForm } from '../components/PlannerWorkspace'
import { PageHeader } from '../components/PageHeader'
import { Alert, Button, Panel, SectionHeading, StatusTag, inputClass } from '../components/ui'

function AssumptionsPanel({
  campaign,
  onRefine,
  refining,
}: {
  campaign: CampaignOut
  onRefine: (text: string) => void
  refining: boolean
}) {
  const revision = campaign.current_revision
  const [sharePercent, setSharePercent] = useState(
    Math.round(revision.constraints.max_budget_share_per_creator * 100),
  )
  const [minimumCreators, setMinimumCreators] = useState(revision.constraints.minimum_creators)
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

  return (
    <Panel className="mb-5 p-5 sm:p-6">
      <details>
        <summary className="flex cursor-pointer list-none items-center gap-2 text-base font-semibold text-slate-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50">
          <SlidersHorizontal className="h-4 w-4 text-slate-500" aria-hidden="true" />
          Assumptions
          <span className="text-xs font-normal text-slate-500">Closed by default</span>
        </summary>
        <p className="mt-2 max-w-2xl text-sm leading-5 text-slate-500">
          Adjust concentration limits and re-optimise. Changes create a new revision.
        </p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="max-share" className="text-xs font-medium text-slate-600">
              Max budget share per creator (%)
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
            <label htmlFor="min-creators" className="text-xs font-medium text-slate-600">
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
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3">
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
          {!assumptionsValid && (
            <p className="text-xs text-amber-800">Use values between 1 and 100 for both fields.</p>
          )}
        </div>

        <div className="mt-5 border-t border-slate-200 pt-4">
          <div className="text-xs font-medium text-slate-500">How the shortlist was built</div>
          <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 text-xs sm:grid-cols-4">
            <div>
              <dt className="text-slate-500">Creators considered</dt>
              <dd className="font-medium tabular-nums text-slate-800">
                {formatNumber(revision.pool_size, 0)}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Relevant to brief</dt>
              <dd className="font-medium tabular-nums text-slate-800">
                {formatNumber(revision.relevant_candidates, 0)}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Eligible for plan</dt>
              <dd className="font-medium tabular-nums text-slate-800">
                {formatNumber(revision.eligible_candidates, 0)}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Selected</dt>
              <dd className="font-medium tabular-nums text-slate-800">
                {formatNumber(revision.items.filter((item) => item.selected).length, 0)}
              </dd>
            </div>
          </dl>
          <p className="mt-2 text-xs leading-5 text-slate-500">
            We identify suitable creators and build a campaign within your budget and constraints.
          </p>
          {!revision.relevance_filter_applied && (
            <p className="mt-2 border-l-2 border-slate-300 pl-3 text-xs leading-5 text-slate-600">
              {plainLanguage(
                revision.relevance_filter_note ||
                  'No campaign topic matched, so no relevance filter was applied. All creators were considered for relevance.',
              )}
            </p>
          )}
        </div>
      </details>
    </Panel>
  )
}

export function PlannerPage({
  campaign,
  health,
  sentence,
  onSentenceChange,
  onGenerate,
  refinement,
  onRefinementChange,
  onRefine,
  loading,
  error,
  onClearError,
  onNavigate,
}: {
  campaign: CampaignOut | null
  health: HealthOut | null
  sentence: string
  onSentenceChange: (value: string) => void
  onGenerate: () => void
  refinement: string
  onRefinementChange: (value: string) => void
  onRefine: (text: string) => void
  loading: boolean
  error: string | null
  onClearError: () => void
  onNavigate: (route: RouteId) => void
}) {
  const [showBriefForm, setShowBriefForm] = useState(false)

  function openBriefForm() {
    onClearError()
    onSentenceChange('')
    setShowBriefForm(true)
  }

  function cancelBriefForm() {
    onClearError()
    setShowBriefForm(false)
  }

  if (!campaign) {
    return (
      <div className="cp-fade-in">
        <PageHeader
          title="Campaign Planner"
          description="State your campaign goal to get a budgeted creator plan."
        />
        <div className="max-w-4xl">
          <BriefForm
            sentence={sentence}
            onSentenceChange={onSentenceChange}
            onSubmit={onGenerate}
            loading={loading}
            error={error}
            hasCampaign={false}
          />
        </div>
      </div>
    )
  }

  const revision = campaign.current_revision
  const selected = revision.items.filter((item) => item.selected)
  const sufficientHistory = selected.filter((item) => item.history.sufficient_history).length
  const approved = campaign.status === 'approved'
  const allocatedShare =
    revision.budget_inr > 0
      ? Math.min(100, Math.max(0, (revision.allocated_inr / revision.budget_inr) * 100))
      : 0
  const healthAsOf = health?.as_of_date ?? campaign.as_of_date

  if (showBriefForm) {
    return (
      <div className="cp-fade-in">
        <PageHeader
          title="Campaign Planner"
          description="Start a new campaign brief."
          actions={
            <Button size="sm" variant="secondary" onClick={cancelBriefForm}>
              Cancel
            </Button>
          }
        />
        <div className="max-w-4xl space-y-3">
          <Alert tone="warning" title="Replace current plan">
            Generating a new campaign replaces the current plan across Overview, Creators, Insights
            and History. Your current plan stays available until the new one is ready.
          </Alert>
          <BriefForm
            sentence={sentence}
            onSentenceChange={onSentenceChange}
            onSubmit={onGenerate}
            loading={loading}
            error={error}
            hasCampaign
          />
        </div>
      </div>
    )
  }

  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Campaign Planner"
        description="Review the goal and plan, then change it below."
        actions={
          <Button size="sm" variant="primary" onClick={openBriefForm}>
            New campaign
          </Button>
        }
      />

      <Panel className="mb-5 p-5 sm:p-6">
        <div className="flex flex-col gap-4 xl:flex-row xl:items-start xl:justify-between">
          <div className="min-w-0">
            <div className="text-xs font-medium text-slate-500">
              Current plan · Revision v{revision.version}
            </div>
            <h2 className="mt-1 text-xl font-semibold tracking-[-0.02em] text-slate-950">
              {campaign.parsed.brief.product || 'Campaign plan'}
            </h2>
            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              <StatusTag tone={approved ? 'success' : 'neutral'}>
                {approved ? 'Approved' : 'Draft'}
              </StatusTag>
              <StatusTag tone={campaign.predictor_mode === 'dummy' ? 'warning' : 'accent'}>
                {estimateTitle(campaign.predictor_mode, revision.prediction_label)}
              </StatusTag>
              <StatusTag tone="accent">APPROXIMATE DAY-7 PROXY</StatusTag>
              <StatusTag tone="warning">SIMULATED prices</StatusTag>
            </div>
          </div>
          <Button
            variant="primary"
            onClick={() => onNavigate('overview')}
            className="w-full shrink-0 sm:w-auto"
          >
            Review and approve in Overview
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>

        <dl className="mt-5 grid grid-cols-2 gap-x-6 gap-y-4 border-y border-slate-200 py-4 lg:grid-cols-4">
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
              {sufficientHistory} with enough history (≥3 earlier outcomes)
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

        <details className="mt-3 text-xs leading-5 text-slate-500">
          <summary className="cursor-pointer font-medium text-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50">
            Show details
          </summary>
          <p className="mt-2">
            {estimateMethodNote(campaign.predictor_mode, revision.prediction_label)}{' '}
            {ESTIMATE_DISCLOSURE} {PRICING_DISCLOSURE}
          </p>
        </details>
      </Panel>

      <Panel className="mb-5 p-5 sm:p-6">
        <SectionHeading
          title="What I understood"
          description="What I read from your brief. Use Change this plan to edit it."
          actions={
            <StatusTag tone={campaign.parsed.brief_source === 'ai' ? 'accent' : 'neutral'}>
              {campaign.parsed.brief_source === 'ai'
                ? 'AI understood brief'
                : 'Brief understood without AI'}
            </StatusTag>
          }
        />
        <div className="mt-4">
          <BriefSummary campaign={campaign} />
        </div>
      </Panel>

      <ConversationPanel
        campaign={campaign}
        refinement={refinement}
        onRefinementChange={onRefinementChange}
        onRefine={onRefine}
        loading={loading}
        error={error}
      />

      <AssumptionsPanel
        key={revision.revision_id}
        campaign={campaign}
        onRefine={onRefine}
        refining={loading}
      />

      <p className="text-xs leading-5 text-slate-500">
        Data as of {healthAsOf}. Review flags are human review prompts, not fraud accusations.
      </p>
    </div>
  )
}
