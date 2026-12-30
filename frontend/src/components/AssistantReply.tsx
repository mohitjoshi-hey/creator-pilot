import { HelpCircle, MessageSquareText } from 'lucide-react'
import type { AssistantResponse } from '../types'
import { assistantReplyUsedAi, assistantResponseSourceLabel } from '../lib/assistantSource'
import { Panel, StatusTag } from './ui'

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
    <div className="cp-fade-in mb-6 space-y-3">
      {response && (
        <Panel className="p-4 sm:p-5">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div className="flex items-start gap-2.5">
              <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-600">
                <MessageSquareText className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <div className="cp-eyebrow text-indigo-600">{ROUTE_LABEL[response.route]}</div>
                {response.question && (
                  <p className="mt-0.5 text-xs text-slate-500">“{response.question}”</p>
                )}
              </div>
            </div>
            <StatusTag tone={usedAi ? 'accent' : 'neutral'}>
              {assistantResponseSourceLabel(response)}
            </StatusTag>
          </div>
          <p className="mt-3 text-sm leading-6 text-slate-700">{response.message}</p>
          {response.changed.length > 0 && (
            <ul className="mt-3 flex flex-wrap gap-1.5 border-t border-slate-100 pt-3">
              {response.changed.map((change) => (
                <li
                  key={change}
                  className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-600"
                >
                  {change}
                </li>
              ))}
            </ul>
          )}
        </Panel>
      )}
      {followUp && (
        <Panel className="border-amber-200/80 bg-amber-50/50 p-4">
          <div className="flex items-start gap-2.5 text-sm leading-6 text-amber-950">
            <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <div>
              <span className="font-semibold">One follow-up:</span> {followUp}
            </div>
          </div>
        </Panel>
      )}
    </div>
  )
}
