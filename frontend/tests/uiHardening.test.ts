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

test('conversation panel lives in the planner and keeps errors visible without a global dock', () => {
  const panel = source('src/components/ConversationPanel.tsx')
  assert.match(panel, /Change this plan/)
  assert.match(panel, /\{error && \(/)
  assert.doesNotMatch(panel, /shouldStartConversationCollapsed/)
  const app = source('src/App.tsx')
  assert.doesNotMatch(app, /ConversationPanel/)
  const shell = source('src/components/AppShell.tsx')
  assert.doesNotMatch(shell, /conversationDockPadding/)
})

test('the planner keeps the brief-only view without a plan and hides the brief form behind New campaign with a plan', () => {
  const planner = source('src/pages/PlannerPage.tsx')
  assert.match(planner, /if \(!campaign\) \{/)
  assert.match(planner, /<BriefForm[\s\S]*?hasCampaign=\{false\}/)
  assert.match(planner, /Show details/)
  assert.match(planner, /New campaign/)
  assert.match(planner, /Cancel/)
  assert.match(planner, /Replace current plan/)
  assert.match(planner, /hasCampaign/)
  assert.match(planner, /What I understood/)
  assert.match(planner, /<ConversationPanel/)
  assert.doesNotMatch(planner, /What I understood[\s\S]*What I understood/)
})

test('New campaign mode hides the current plan and starts with an empty brief until cancel or success', () => {
  const planner = source('src/pages/PlannerPage.tsx')
  const start = planner.indexOf('if (showBriefForm) {')
  const end = planner.indexOf('\n  return (', start)
  assert.ok(start >= 0 && end > start)
  const briefOnly = planner.slice(start, end)
  assert.match(briefOnly, /Replace current plan/)
  assert.match(briefOnly, /Cancel/)
  assert.match(briefOnly, /<BriefForm[\s\S]*?hasCampaign/)
  assert.doesNotMatch(briefOnly, /Current plan ·/)
  assert.doesNotMatch(briefOnly, /What I understood/)
  assert.doesNotMatch(briefOnly, /<ConversationPanel/)
  assert.doesNotMatch(briefOnly, /<AssumptionsPanel/)
  assert.match(planner, /function openBriefForm\(\)[\s\S]*?onSentenceChange\(''\)/)
  assert.match(planner, /function cancelBriefForm\(\)[\s\S]*?setShowBriefForm\(false\)/)
  const app = source('src/App.tsx')
  assert.match(app, /key=\{campaign\?\.campaign_id \?\? 'new-campaign'\}/)
  assert.match(app, /const \[sentence, setSentence\] = useState\(''\)/)
  const form = source('src/components/PlannerWorkspace.tsx')
  assert.match(form, /placeholder=/)
  assert.match(form, /Try a brief:/)
  assert.match(form, /EXAMPLE_PROMPTS/)
})

test('server status retries health checks every 5 seconds until connected and clears the timer', () => {
  const app = source('src/App.tsx')
  assert.match(app, /HEALTH_RETRY_MS = 5_000/)
  assert.match(app, /window\.setTimeout\(pollHealth, HEALTH_RETRY_MS\)/)
  assert.match(app, /window\.clearTimeout\(timer\)/)
  const shell = source('src/components/AppShell.tsx')
  assert.match(shell, /Starting server\.\.\./)
  assert.match(shell, /Connected/)
})

test('overview points to Campaign History for the alternatives left out', () => {
  const summary = source('src/components/RecommendationSummary.tsx')
  assert.match(summary, /Full trade-offs in Campaign History/)
})

test('other pages show a single Change plan link and keep plan actions available', () => {
  for (const page of [
    'src/pages/OverviewPage.tsx',
    'src/pages/CreatorsPage.tsx',
    'src/pages/InsightsPage.tsx',
    'src/pages/HistoryPage.tsx',
    'src/pages/MethodologyPage.tsx',
  ]) {
    const text = source(page)
    assert.match(text, /<ChangePlanLink/)
    assert.doesNotMatch(text, /<ConversationPanel/)
  }
  const credentials = source('src/components/ChangePlanLink.tsx')
  assert.match(credentials, /Change plan/)
})

test('creator actions show a confirmation on the same page', () => {
  const page = source('src/pages/CreatorsPage.tsx')
  assert.match(page, /notice &&/)
  assert.match(page, /Plan updated/)
  assert.match(page, /error &&/)
})

test('brief summary shows one consolidated Topics field', () => {
  const brief = source('src/components/BriefSummary.tsx')
  assert.equal((brief.match(/label="Topics"/g) ?? []).length, 1)
  assert.doesNotMatch(brief, /label="(Campaign topics|Brief topics)"/)
})

test('creator action tags use the agreed grammar helper', () => {
  const creators = source('src/components/CreatorRow.tsx')
  const details = source('src/components/CreatorDetails.tsx')
  assert.match(creators, /agentAffectsPhrase\(effect\.agent\)/)
  assert.match(details, /Quality review/)
  assert.doesNotMatch(creators, /Performance estimates affects this pick/)
})

test('supported-spend rule and unsupported fallback creators are visibly labelled', () => {
  const creators = source('src/components/CreatorRow.tsx')
  assert.match(creators, /Category\/tags weak · allowed within/)
  assert.match(creators, /Category\/tags weak · fallback below/)
  const summary = source('src/components/RecommendationSummary.tsx')
  assert.match(summary, /Category\/tag-supported creators:/)
  assert.match(summary, /highest share attainable under current constraints/)
})
