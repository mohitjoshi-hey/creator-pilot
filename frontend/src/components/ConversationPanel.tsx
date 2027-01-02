import { ArrowRight, RefreshCw, SlidersHorizontal } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut } from '../types'
import { plainLanguage } from '../lib/copy'
import { AssistantReply } from './AssistantReply'
import { Alert, Button, Panel, inputClass } from './ui'

export function ConversationPanel({
  campaign,
  refinement,
  onRefinementChange,
  onRefine,
  loading,
  error,
}: {
  campaign: CampaignOut
  refinement: string
  onRefinementChange: (value: string) => void
  onRefine: (text: string) => void
  loading: boolean
  error: string | null
}) {
  const revision = campaign.current_revision
  const canRefine = !loading && refinement.trim().length > 0
  const topCreator = revision.items
    .filter((item) => item.selected)
    .slice()
    .sort((a, b) => b.predicted_views - a.predicted_views || b.allocation_inr - a.allocation_inr)[0]
  const response = campaign.assistant_response
  const hasReply = Boolean(response || campaign.follow_up_question)

  return (
    <Panel className="mb-5 p-5 sm:p-6">
      <div>
        <h2 className="text-base font-semibold tracking-[-0.01em] text-slate-950">
          Change this plan
        </h2>
        <p className="mt-1 text-sm leading-5 text-slate-500">
          Ask a question or tell me what to change.
        </p>
      </div>

      {hasReply && (
        <div className="mt-5 space-y-4 border-t border-slate-200 pt-5">
          {response?.question && (
            <div className="flex justify-end">
              <div className="max-w-[88%] rounded-2xl rounded-br-sm bg-slate-100 px-4 py-2.5 text-sm leading-5 text-slate-800">
                {plainLanguage(response.question)}
              </div>
            </div>
          )}
          <AssistantReply
            response={campaign.assistant_response}
            followUp={campaign.follow_up_question}
          />
        </div>
      )}

      {error && (
        <Alert tone="danger" title="Could not update the plan" className="mt-4">
          {error}
        </Alert>
      )}

      <form
        onSubmit={(event) => {
          event.preventDefault()
          if (canRefine) onRefine(refinement)
        }}
        className="mt-5 border-t border-slate-200 pt-5"
      >
        <label htmlFor="refinement-sentence" className="sr-only">
          Change this plan or ask a question
        </label>
        <div className="flex flex-col gap-2 sm:flex-row sm:items-start">
          <SlidersHorizontal
            className="mt-2.5 hidden h-4 w-4 shrink-0 text-slate-400 sm:block"
            aria-hidden="true"
          />
          <input
            id="refinement-sentence"
            value={refinement}
            onChange={(event) => onRefinementChange(event.target.value)}
            disabled={loading}
            maxLength={2000}
            placeholder="e.g. Reduce to ₹6 lakh / Exclude gaming creators / Why not CP-012?"
            className={`min-w-0 flex-1 ${inputClass}`}
          />
          <Button
            type="submit"
            variant="primary"
            disabled={!canRefine}
            className="w-full shrink-0 sm:w-auto"
          >
            {loading ? (
              <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            )}
            Send
          </Button>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          {topCreator && (
            <Button
              size="sm"
              variant="secondary"
              disabled={loading}
              aria-label={`Why this creator? ${topCreator.creator_id}: ${formatInr(topCreator.allocation_inr)} SIMULATED allocation, about ${formatViews(topCreator.predicted_views)} estimated views`}
              title={`${topCreator.creator_id}: ${formatInr(topCreator.allocation_inr)} SIMULATED allocation, about ${formatViews(topCreator.predicted_views)} estimated views`}
              onClick={() => onRefine(`Why this creator? ${topCreator.creator_id}`)}
            >
              Why this creator? {topCreator.creator_id}
            </Button>
          )}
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
            onClick={() => onRefine('No gaming creators.')}
          >
            Exclude gaming creators
          </Button>
        </div>
      </form>
    </Panel>
  )
}
