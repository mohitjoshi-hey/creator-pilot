import assert from 'node:assert/strict'
import test from 'node:test'

import {
  assistantReplyUsedAi,
  assistantResponseSourceLabel,
  understandingSourceLabel,
} from '../src/lib/assistantSource.ts'

test('Gemini-understood template reply is not labelled as written without AI', () => {
  const response = { source: 'fallback', understanding_source: 'ai' } as const
  assert.equal(assistantResponseSourceLabel(response), 'Gemini understood · template reply')
  assert.notEqual(assistantResponseSourceLabel(response), 'Written without AI')
  assert.equal(assistantReplyUsedAi(response), true)
})

test('Gemini-composed reply and no-AI reply keep distinct plain-word labels', () => {
  const composed = { source: 'ai', understanding_source: 'ai' } as const
  assert.equal(assistantResponseSourceLabel(composed), 'AI composed reply')
  assert.equal(assistantReplyUsedAi(composed), true)

  const fallback = { source: 'fallback', understanding_source: 'fallback' } as const
  assert.equal(assistantResponseSourceLabel(fallback), 'Written without AI')
  assert.equal(assistantReplyUsedAi(fallback), false)
  assert.equal(understandingSourceLabel(composed), 'AI (Gemini) understood')
  assert.equal(understandingSourceLabel(fallback), 'Understood without AI')
})
