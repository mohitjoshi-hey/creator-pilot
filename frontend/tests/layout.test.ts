import assert from 'node:assert/strict'
import test from 'node:test'

import {
  NARROW_SCREEN_MAX_WIDTH,
  conversationDockPadding,
  shouldStartConversationCollapsed,
} from '../src/lib/layout.ts'

test('conversation starts collapsed only on narrow screens', () => {
  assert.equal(shouldStartConversationCollapsed(360), true)
  assert.equal(shouldStartConversationCollapsed(NARROW_SCREEN_MAX_WIDTH), true)
  assert.equal(shouldStartConversationCollapsed(768), false)
  assert.equal(shouldStartConversationCollapsed(1440), false)
})

test('fixed conversation dock always reserves space below page content', () => {
  assert.equal(conversationDockPadding(0), 96)
  assert.equal(conversationDockPadding(120), 144)
  assert.equal(conversationDockPadding(420), 444)
})
