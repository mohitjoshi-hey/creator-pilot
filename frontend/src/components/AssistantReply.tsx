import { HelpCircle, MessageSquareText } from 'lucide-react'
import type { AssistantResponse } from '../types'
import {
  assistantReplyUsedAi,
  assistantResponseSourceLabel,
  understandingSourceLabel,
} from '../lib/assistantSource'
import { plainLanguage } from '../lib/copy'
import { StatusTag } from './ui'

const ROUTE_LABEL: Record<AssistantResponse['route'], string> = {
  change_plan: 'Plan updated',
  answer_question: 'Answer',
  ask_to_approve: 'Approval',
}

function understoodSummary(response: AssistantResponse): string {
  if (response.understood) {
    return response.understood
  }
  if (response.route === 'change_plan') {
    return 'You asked to change the plan.'
  }
  if (response.route === 'ask_to_approve') {
    return 'You asked about approval. The plan is unchanged and approval needs the Approve plan button.'
  }
  return 'You asked a question about the current plan. No plan changes were made.'
}

export function AssistantReply({
  response,
  followUp,
}: {
  response: AssistantResponse | null
  followUp: string | null
}) {
  if (!response && !followUp) return null
  const usedAi = response !== null && assistantReplyUsedAi(response)
  return (
    <div className="cp-fade-in space-y-3">
      {response && (
        <section className="flex items-start gap-3">
          <span className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-500">
            <MessageSquareText className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-medium text-slate-700">Creator Pilot</span>
                <span className="text-xs font-medium text-teal-700">
                  {ROUTE_LABEL[response.route]}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <StatusTag tone={usedAi ? 'accent' : 'neutral'}>
                  {assistantResponseSourceLabel(response)}
                </StatusTag>
                <StatusTag tone={response.understanding_source === 'ai' ? 'accent' : 'neutral'}>
                  {understandingSourceLabel(response)}
                </StatusTag>
              </div>
            </div>

            {response.fallback_notice && (
              <p className="mt-2 border-l-2 border-amber-400 pl-3 text-xs leading-5 text-amber-900">
                {response.fallback_notice}
              </p>
            )}

            <p className="mt-2 whitespace-pre-line text-sm leading-6 text-slate-700">
              {plainLanguage(response.message)}
            </p>

            <div className="mt-3 border-t border-slate-100 pt-2.5 text-xs leading-5 text-slate-500">
              <span className="font-medium text-slate-600">How I read your message:</span>{' '}
              {understoodSummary(response)}
              {response.route === 'change_plan' && response.changed.length === 0
                ? ' No plan changes were applied.'
                : ''}
              {response.changed.length > 0 && (
                <ul className="mt-2 flex flex-wrap gap-1.5">
                  {response.changed.map((change) => (
                    <li
                      key={change}
                      className="rounded border border-teal-200 bg-teal-50/60 px-2 py-0.5 text-slate-700"
                    >
                      {plainLanguage(change)}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </section>
      )}
      {followUp && (
        <div className="flex items-start gap-2.5 border-l-2 border-amber-400 pl-3 text-sm leading-5 text-amber-950">
          <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <span className="font-semibold">One follow-up:</span> {plainLanguage(followUp)}
          </div>
        </div>
      )}
    </div>
  )
}
