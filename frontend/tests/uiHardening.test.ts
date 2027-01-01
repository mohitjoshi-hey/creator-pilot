import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

function source(path: string): string {
  return readFileSync(new URL(`../${path}`, import.meta.url), 'utf8')
}

test('CI runs frontend Node tests alongside lint and build', () => {
  const ci = source('../.github/workflows/ci.yml')
  assert.match(ci, /- name: Tests\s+run: npm test/)
})

test('root without a campaign opens the planner brief while campaign pages stay available', () => {
  const app = source('src/App.tsx')
  assert.match(app, /useAppRouter\(Boolean\(campaign\)\)/)
  assert.match(app, /route === 'planner'/)
})

test('chart-heavy insights page is loaded lazily behind Suspense', () => {
  const app = source('src/App.tsx')
  assert.match(app, /lazy\(\(\) =>\s*import\('\.\/pages\/InsightsPage'\)/)
  assert.match(app, /<Suspense fallback=/)
  assert.doesNotMatch(app, /^import \{ InsightsPage \}/m)
})

test('conversation panel starts collapsed on narrow screens and keeps new errors visible', () => {
  const panel = source('src/components/ConversationPanel.tsx')
  assert.match(panel, /shouldStartConversationCollapsed/)
  assert.match(panel, /\{error && \(/)
  assert.doesNotMatch(panel, /!collapsed && \(hasReply \|\| error\)/)
  const shell = source('src/components/AppShell.tsx')
  assert.match(shell, /conversationDockPadding\(dockHeight\)/)
})
