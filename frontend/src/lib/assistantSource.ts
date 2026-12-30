import type { AssistantResponse } from '../types'

type ReplySource = Pick<AssistantResponse, 'source' | 'understanding_source'>

export function assistantResponseSourceLabel(response: ReplySource): string {
  if (response.source === 'ai') return 'AI composed reply'
  if (response.understanding_source === 'ai') return 'Gemini understood · template reply'
  return 'Deterministic fallback'
}

export function assistantReplyUsedAi(response: ReplySource): boolean {
  return response.source === 'ai' || response.understanding_source === 'ai'
}
