import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

function source(path: string): string {
  return readFileSync(new URL(`../src/${path}`, import.meta.url), 'utf8')
}

test('price-based creator figures keep a visible SIMULATED label', () => {
  const creators = source('components/CreatorsTab.tsx')
  assert.match(creators, /Simulated allocation/)
  assert.match(creators, /Simulated price/)
  assert.match(creators, /SIMULATED \$\{formatInr/)

  const history = source('components/HistoryTab.tsx')
  assert.match(history, /Planned spend \(SIMULATED\)/)
  assert.match(history, /\(SIMULATED\)/)

  const summary = source('components/RecommendationSummary.tsx')
  assert.match(summary, /SIMULATED prices/)
  assert.match(summary, /APPROXIMATE DAY-7 PROXY/)

  const planner = source('pages/PlannerPage.tsx')
  assert.match(planner, /SIMULATED prices/)
  assert.match(planner, /APPROXIMATE DAY-7 PROXY/)

  const intelligence = source('components/IntelligenceTab.tsx')
  assert.match(intelligence, /Original hold cap/)
  assert.match(intelligence, /SIMULATED\{' '\}/)

  const exportSource = source('lib/planExport.ts')
  assert.match(exportSource, /Planned spend \(SIMULATED INR\)/)
  assert.match(exportSource, /Allocation \(SIMULATED INR\)/)
  assert.match(exportSource, /Simulated price \(SIMULATED INR\)/)
})
