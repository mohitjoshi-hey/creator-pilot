import { useState } from 'react'
import { ArrowRight, ChevronDown, ChevronUp, RefreshCw, SlidersHorizontal } from 'lucide-react'
import { formatInr } from '../api'
import type { CampaignOut } from '../types'
import { assistantResponseSourceLabel } from '../lib/assistantSource'
import { plainLanguage } from '../lib/copy'
import { shouldStartConversationCollapsed } from '../lib/layout'
import { AssistantReply } from './AssistantReply'
import { Alert, Button, StatusTag, inputClass } from './ui'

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
  const [collapsed, setCollapsed] = useState(() =>
    shouldStartConversationCollapsed(typeof window === 'undefined' ? 1024 : window.innerWidth),
  )
  const revision = campaign.current_revision
  const brief = campaign.parsed.brief
  const canRefine = !loading && refinement.trim().length > 0
  const topCreator = revision.items
    .filter((item) => item.selected)
    .slice()
    .sort(
      (a, b) =>
        b.predicted_views - a.predicted_views || b.allocation_inr - a.allocation_inr,
    )[0]
  const hasReply = Boolean(campaign.assistant_response || campaign.follow_up_question)
  const briefUnderstanding = [
    brief.product || 'Campaign plan',
    formatInr(brief.budget_inr ?? revision.budget_inr),
    brief.topics.length > 0 ? brief.topics.join(', ') : null,
    revision.constraints.priorities.length > 0
      ? `priorities: ${revision.constraints.priorities.join(', ')}`
      : null,
  ]
    .filter(Boolean)
    .join(' · ')

  return (
    <div className="pointer-events-auto border-t border-slate-200 bg-white/95 px-0 shadow-[0_-8px_30px_rgba(15,23,42,0.08)] backdrop-blur">
      <div className="mx-auto w-full max-w-[1240px] px-4 py-3 sm:px-6 lg:px-8">
          {!collapsed && hasReply && (
            <div className="mb-3 max-h-[36vh] overflow-y-auto pr-1">
              <AssistantReply
                response={campaign.assistant_response}
                followUp={campaign.follow_up_question}
              />
            </div>
          )}
          {error && (
            <div className="mb-3">
              <Alert tone="danger" title="Could not update the plan">
                {error}
              </Alert>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-[11px] leading-4 text-slate-500">
              <span className="font-medium text-slate-700">What I understood</span>
              <span className="truncate">{plainLanguage(briefUnderstanding)}</span>
              <StatusTag tone={campaign.parsed.brief_source === 'ai' ? 'accent' : 'neutral'}>
                {campaign.parsed.brief_source === 'ai'
                  ? 'AI-structured brief'
                  : 'Fallback understood'}
              </StatusTag>
              {campaign.assistant_response && (
                <StatusTag
                  tone={campaign.assistant_response.source === 'ai' ? 'accent' : 'neutral'}
                >
                  Last reply: {assistantResponseSourceLabel(campaign.assistant_response)}
                </StatusTag>
              )}
            </div>
            <button
              type="button"
              onClick={() => setCollapsed((value) => !value)}
              aria-expanded={!collapsed}
              className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50"
            >
              {collapsed ? (
                <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              {collapsed ? 'Show conversation' : 'Hide conversation'}
            </button>
          </div>

          <form
            onSubmit={(event) => {
              event.preventDefault()
              if (canRefine) onRefine(refinement)
            }}
            className="mt-2"
          >
            <label htmlFor="refinement-sentence" className="sr-only">
              Refine this plan or ask a question
            </label>
            <div className="flex items-start gap-2">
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
                placeholder="Refine or ask in plain language, e.g. Reduce to ₹6 lakh / Exclude gaming creators / Why not CP-012?"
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
            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              {topCreator && (
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={loading}
                  aria-label={`Why this creator? ${topCreator.creator_id}: ${formatInr(topCreator.allocation_inr)} SIMULATED allocation, about ${Math.round(topCreator.predicted_views).toLocaleString('en-IN')} estimated views`}
                  title={`${topCreator.creator_id}: ${formatInr(topCreator.allocation_inr)} SIMULATED allocation, about ${Math.round(topCreator.predicted_views).toLocaleString('en-IN')} estimated views`}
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
      </div>
    </div>
  )
}
