import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

function source(path: string): string {
  return readFileSync(new URL(`../src/${path}`, import.meta.url), 'utf8')
}

test('planner refinement controls stack on narrow screens and wrap on wider screens', () => {
  const panel = source('components/ConversationPanel.tsx')
  assert.match(panel, /flex flex-col gap-2 sm:flex-row sm:items-start/)
  assert.match(panel, /w-full shrink-0 sm:w-auto/)
  assert.match(panel, /flex flex-wrap items-center gap-1\.5/)
})

test('planner no-plan view stays compact while the with-plan view keeps result first', () => {
  const planner = source('pages/PlannerPage.tsx')
  const withPlanStart = planner.lastIndexOf('  const revision = campaign.current_revision')
  const noPlan = planner.slice(planner.indexOf('if (!campaign)'), withPlanStart)
  assert.match(noPlan, /BriefForm/)
  assert.doesNotMatch(noPlan, /BriefSummary/)
  assert.doesNotMatch(noPlan, /ConversationPanel/)
  assert.doesNotMatch(noPlan, /AssumptionsPanel/)
  const withPlan = planner.slice(withPlanStart)
  const resultIndex = withPlan.indexOf('Current plan')
  const understoodIndex = withPlan.indexOf('What I understood')
  const conversationIndex = withPlan.indexOf('<ConversationPanel')
  assert.ok(resultIndex >= 0 && understoodIndex > resultIndex)
  assert.ok(conversationIndex > understoodIndex)
})

test('summary and detail grids stay responsive on mobile', () => {
  const summary = source('components/RecommendationSummary.tsx')
  assert.match(summary, /grid gap-3 md:grid-cols-3/)
  assert.match(summary, /flex flex-col gap-4 xl:flex-row/)
  const brief = source('components/BriefSummary.tsx')
  assert.match(brief, /grid gap-x-6 gap-y-5 sm:grid-cols-2 lg:grid-cols-3/)
})

test('app shell uses the shared responsive page container without a fixed dock', () => {
  const shell = source('components/AppShell.tsx')
  assert.match(shell, /max-w-\[1240px\]/)
  assert.doesNotMatch(shell, /conversationDockPadding|dockHeight/)
})
