import { HelpCircle, MessageSquareText } from 'lucide-react'
import type { AssistantResponse } from '../types'
import { assistantReplyUsedAi, assistantResponseSourceLabel } from '../lib/assistantSource'
import { plainLanguage } from '../lib/copy'
import { StatusTag } from './ui'

const ROUTE_LABEL: Record<AssistantResponse['route'], string> = {
  change_plan: 'Plan updated',
  answer_question: 'Answer',
  ask_to_approve: 'Approval',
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
    <div className="cp-fade-in mb-5 space-y-3">
      {response && (
        <section className="rounded-lg border border-slate-200 bg-white p-4 sm:p-5">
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
                  <p className="mt-0.5 text-xs text-slate-500">“{response.question}”</p>
                )}
              </div>
            </div>
            <StatusTag tone={usedAi ? 'accent' : 'neutral'}>
              {assistantResponseSourceLabel(response)}
            </StatusTag>
          </div>
          <p className="mt-3 whitespace-pre-line text-sm leading-6 text-slate-700">
            {plainLanguage(response.message)}
          </p>
          {response.changed.length > 0 && (
            <ul className="mt-3 flex flex-wrap gap-1.5 border-t border-slate-100 pt-3">
              {response.changed.map((change) => (
                <li
                  key={change}
                  className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-600"
                >
                  {plainLanguage(change)}
                </li>
              ))}
            </ul>
          )}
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
