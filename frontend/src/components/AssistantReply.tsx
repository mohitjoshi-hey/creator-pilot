import { HelpCircle, MessageSquareText } from 'lucide-react'
import type { AssistantResponse } from '../types'
import {
  assistantReplyUsedAi,
  assistantResponseSourceLabel,
  understandingSourceLabel,
} from '../lib/assistantSource'
import { plainLanguage } from '../lib/copy'
import { Alert, StatusTag } from './ui'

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
        <section className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="flex items-start gap-2.5">
              <span className="mt-0.5 text-slate-400">
                <MessageSquareText className="h-4 w-4" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <div className="text-xs font-medium text-indigo-600">
                  {ROUTE_LABEL[response.route]}
                </div>
                {response.question && (
                  <p className="mt-0.5 text-xs text-slate-500">“{plainLanguage(response.question)}”</p>
                )}
              </div>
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
            <Alert tone="warning" className="mt-3">
              {response.fallback_notice}
            </Alert>
          )}

          <div className="mt-3 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs leading-5 text-slate-600">
            <div className="font-medium text-slate-700">How I read your message</div>
            <p className="mt-0.5">
              {understoodSummary(response)}
              {response.route === 'change_plan' && response.changed.length === 0
                ? ' No plan changes were applied.'
                : ''}
            </p>
            {response.changed.length > 0 && (
              <ul className="mt-2 flex flex-wrap gap-1.5">
                {response.changed.map((change) => (
                  <li
                    key={change}
                    className="rounded border border-indigo-200 bg-white px-2 py-0.5 text-slate-700"
                  >
                    {plainLanguage(change)}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <p className="mt-3 whitespace-pre-line text-sm leading-6 text-slate-700">
            {plainLanguage(response.message)}
          </p>
        </section>
      )}
      {followUp && (
        <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-950">
          <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <span className="font-semibold">One follow-up:</span> {plainLanguage(followUp)}
          </div>
        </div>
      )}
    </div>
  )
}
