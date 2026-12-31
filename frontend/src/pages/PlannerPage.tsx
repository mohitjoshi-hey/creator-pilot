import { useState } from 'react'
import { ArrowRight, CheckCircle2, ListChecks, SlidersHorizontal } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut, HealthOut } from '../types'
import type { RouteId } from '../lib/router'
import {
  ESTIMATE_DISCLOSURE,
  PRICING_DISCLOSURE,
  estimateMethodNote,
  estimateTitle,
  plainLanguage,
} from '../lib/copy'
import { AssistantReply } from '../components/AssistantReply'
import { BriefSummary } from '../components/BriefSummary'
import { BriefForm } from '../components/PlannerWorkspace'
import { CampaignHeader } from '../components/CampaignHeader'
import { PageHeader } from '../components/PageHeader'
import { EstimatedViewsChart, SelectedCreatorsList } from '../components/PlanPerformance'
import { Button, Panel, SectionHeading, StatusTag, inputClass } from '../components/ui'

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
    <Panel className="p-5">
      <SectionHeading
        icon={<SlidersHorizontal className="h-4 w-4" aria-hidden="true" />}
        title="Planning assumptions"
        description="Adjust concentration limits and re-optimise. Changes create a new revision."
      />
      <div className="mt-4 space-y-3">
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
        <Button
          type="button"
          variant="secondary"
          className="w-full"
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
          <p className="text-xs text-rose-700">Use values between 1 and 100 for both fields.</p>
        )}
      </div>

      <div className="mt-5 border-t border-slate-100 pt-4">
        <div className="text-xs font-medium text-slate-500">How the shortlist was built</div>
        <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
          <div>
            <dt className="text-slate-500">Creators considered</dt>
            <dd className="font-medium tabular-nums text-slate-800">{revision.pool_size}</dd>
          </div>
          <div>
            <dt className="text-slate-500">Relevant to brief</dt>
            <dd className="font-medium tabular-nums text-slate-800">
              {revision.relevant_candidates}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Eligible for plan</dt>
            <dd className="font-medium tabular-nums text-slate-800">
              {revision.eligible_candidates}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Selected</dt>
            <dd className="font-medium tabular-nums text-slate-800">
              {revision.items.filter((item) => item.selected).length}
            </dd>
          </div>
        </dl>
        <p className="mt-2 text-xs leading-5 text-slate-500">
          We identify suitable creators and build a campaign within your budget and constraints.
        </p>
        {!revision.relevance_filter_applied && (
          <p className="mt-2 rounded border border-slate-200 bg-slate-50 px-2.5 py-2 text-xs leading-5 text-slate-600">
            {plainLanguage(
              revision.relevance_filter_note ||
                'No campaign topic matched, so no relevance filter was applied. All creators were eligible.',
            )}
          </p>
        )}
      </div>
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
  onApprove,
  loading,
  error,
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
  onApprove: () => void
  loading: boolean
  error: string | null
  onNavigate: (route: RouteId) => void
}) {
  const [showBriefForm, setShowBriefForm] = useState(false)

  if (!campaign) {
    return (
      <div className="cp-fade-in">
        <PageHeader
          title="Campaign Planner"
          description="Describe the campaign in one sentence, then review and refine a budgeted creator plan."
        />
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1.55fr)_minmax(280px,0.75fr)]">
          <BriefForm
            sentence={sentence}
            onSentenceChange={onSentenceChange}
            onSubmit={onGenerate}
            loading={loading}
            error={error}
            hasCampaign={false}
          />

          <div className="space-y-5">
            <Panel className="p-5">
              <SectionHeading
                icon={<ListChecks className="h-4 w-4" aria-hidden="true" />}
                title="What happens next"
              />
              <ol className="mt-4 space-y-4 text-sm">
                {[
                  {
                    title: 'Review interpreted requirements',
                    body: 'We turn your brief into structured budget, topic and creator constraints for you to check.',
                  },
                  {
                    title: 'Review the first plan',
                    body: 'See selected creators, budget allocation and estimated performance in one place.',
                  },
                  {
                    title: 'Refine and approve',
                    body: 'Change budget or priorities in plain language, compare revisions and approve the plan.',
                  },
                ].map((step, index) => (
                  <li key={step.title} className="flex gap-3">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-slate-600">
                      {index + 1}
                    </span>
                    <div>
                      <div className="font-medium text-slate-900">{step.title}</div>
                      <p className="mt-0.5 text-xs leading-5 text-slate-500">{step.body}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </Panel>

            <Panel className="p-5">
              <SectionHeading
                icon={<CheckCircle2 className="h-4 w-4" aria-hidden="true" />}
                title="Good to know"
              />
              <ul className="mt-3 list-disc space-y-2 pl-4 text-xs leading-5 text-slate-500">
                <li>{ESTIMATE_DISCLOSURE}</li>
                <li>{PRICING_DISCLOSURE}</li>
                <li>
                  Data as of {health?.as_of_date ?? '2024-12-10'}. Review flags are human review
                  prompts, not fraud accusations.
                </li>
              </ul>
            </Panel>
          </div>
        </div>
      </div>
    )
  }

  const revision = campaign.current_revision
  const selected = revision.items.filter((item) => item.selected)
  const sufficientHistory = selected.filter((item) => item.history.sufficient_history).length
  const allocatedShare =
    revision.budget_inr > 0
      ? Math.min(100, Math.max(0, (revision.allocated_inr / revision.budget_inr) * 100))
      : 0

  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Campaign Planner"
        description="Review the current plan, refine the brief and approve when ready."
        actions={
          <Button
            size="sm"
            variant={showBriefForm ? 'secondary' : 'primary'}
            onClick={() => setShowBriefForm((open) => !open)}
          >
            {showBriefForm ? 'Close brief form' : 'Start a new plan'}
          </Button>
        }
      />

      {showBriefForm && (
        <div className="mb-5">
          <BriefForm
            sentence={sentence}
            onSentenceChange={onSentenceChange}
            onSubmit={onGenerate}
            loading={loading}
            error={error}
            hasCampaign
          />
        </div>
      )}

      <CampaignHeader
        campaign={campaign}
        refinement={refinement}
        onRefinementChange={onRefinementChange}
        onRefine={onRefine}
        onApprove={onApprove}
        loading={loading}
        error={error}
      />
      <AssistantReply
        response={campaign.assistant_response}
        followUp={campaign.follow_up_question}
      />

      <div className="mb-5 grid gap-4 md:grid-cols-2">
        <Panel className="p-5">
          <SectionHeading title="Budget allocation" />
          <div className="mt-4 flex items-baseline justify-between gap-3 text-sm">
            <span className="text-lg font-semibold tabular-nums text-slate-950">
              {formatInr(revision.allocated_inr)}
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
          <dl className="mt-4 grid grid-cols-3 gap-3 text-sm">
            <div>
              <dt className="text-xs text-slate-500">Budget</dt>
              <dd className="mt-0.5 font-medium tabular-nums text-slate-900">
                {formatInr(revision.budget_inr)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Planned spend</dt>
              <dd className="mt-0.5 font-medium tabular-nums text-slate-900">
                {formatInr(revision.allocated_inr)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Remaining</dt>
              <dd className="mt-0.5 font-medium tabular-nums text-slate-900">
                {formatInr(revision.remaining_inr)}
              </dd>
            </div>
          </dl>
          <p className="mt-3 text-xs leading-5 text-slate-500">
            Prices are simulated estimates, not market quotations.
          </p>
        </Panel>

        <Panel className="p-5">
          <SectionHeading
            title="Expected performance"
            description={estimateMethodNote(campaign.predictor_mode, revision.prediction_label)}
            actions={
              <StatusTag tone={campaign.predictor_mode === 'dummy' ? 'danger' : 'accent'}>
                {estimateTitle(campaign.predictor_mode, revision.prediction_label)}
              </StatusTag>
            }
          />
          <div className="mt-4 flex flex-wrap items-baseline gap-2">
            <span className="text-2xl font-semibold tracking-[-0.02em] tabular-nums text-slate-950">
              {formatViews(revision.predicted_total_views)}
            </span>
            <span className="text-xs text-slate-500">estimated total views</span>
          </div>
          <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-xs text-slate-500">80% bound sum</dt>
              <dd className="mt-0.5 font-medium tabular-nums text-slate-900">
                {formatViews(revision.lower_total_views)} – {formatViews(revision.upper_total_views)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Sufficient history</dt>
              <dd className="mt-0.5 font-medium tabular-nums text-slate-900">
                {sufficientHistory} of {selected.length} selected
              </dd>
            </div>
          </dl>
          <div className="mt-4">
            <Button size="sm" variant="secondary" onClick={() => onNavigate('insights')}>
              Open campaign insights
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </Panel>
      </div>

      <div className="mb-5">
        <Panel className="p-5">
          <SectionHeading
            title="Selected creators"
            description="Creators in the current allocation, ordered by planned spend."
            actions={
              <Button size="sm" variant="secondary" onClick={() => onNavigate('creators')}>
                Review creators
              </Button>
            }
          />
          <div className="mt-4">
            <SelectedCreatorsList
              items={revision.items}
              budgetInr={revision.budget_inr}
              onOpenCreators={() => onNavigate('creators')}
              limit={10}
            />
          </div>
        </Panel>
      </div>

      <div className="mb-5 grid gap-5 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,0.75fr)]">
        <Panel className="p-5">
          <SectionHeading
            title="Estimated views by creator"
            description="Point estimates with 80% prediction ranges for selected creators."
          />
          <div className="mt-4">
            <EstimatedViewsChart
              items={revision.items}
              predictorMode={campaign.predictor_mode}
              predictionLabel={revision.prediction_label}
            />
          </div>
        </Panel>

        <AssumptionsPanel
          key={revision.revision_id}
          campaign={campaign}
          onRefine={onRefine}
          refining={loading}
        />
      </div>

      <Panel className="p-5">
        <SectionHeading
          title="Interpreted requirements"
          description="Check what we understood from the brief. Edit any of this in plain language using the refine box above."
          actions={
            <StatusTag tone={campaign.parsed.brief_source === 'ai' ? 'accent' : 'neutral'}>
              {campaign.parsed.brief_source === 'ai'
                ? 'AI-structured brief'
                : 'Rule-based interpretation'}
            </StatusTag>
          }
        />
        <div className="mt-4">
          <BriefSummary campaign={campaign} />
        </div>
      </Panel>
    </div>
  )
}
