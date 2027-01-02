import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import test from 'node:test'

import { creatorFlag, flagSummary, sentences } from '../src/lib/copy.ts'
import { sortCreatorItems } from '../src/lib/creatorSort.ts'
import { formatInr, formatNumber, formatViews, formatViewsCompact } from '../src/lib/format.ts'
import {
  REVIEW_SCOPE_NOTE,
  reviewCounts,
  reviewSummarySentence,
} from '../src/lib/reviewFlags.ts'
import type { CreatorPlanItem } from '../src/types.ts'

function source(path: string): string {
  return readFileSync(new URL(`../src/${path}`, import.meta.url), 'utf8')
}

function creatorItem(
  id: string,
  overrides: {
    spend?: number
    views?: number
    subscribers?: number
    topic?: string
    flags?: string[]
    conflictActive?: boolean
    conflictOverride?: boolean
    reviewRequired?: boolean
    selected?: boolean
    rising?: boolean
  } = {},
): CreatorPlanItem {
  return {
    creator_id: id,
    primary_topic: overrides.topic ?? 'Education',
    subscribers: overrides.subscribers ?? 10_000,
    allocation_inr: overrides.spend ?? 50_000,
    predicted_views: overrides.views ?? 10_000,
    selected: overrides.selected ?? true,
    history: { history_count: 3 },
    conflict: {
      active: overrides.conflictActive ?? false,
      override_applied: overrides.conflictOverride ?? false,
    },
    rising_creator: { flagged: overrides.rising ?? false },
    auditor: {
      flags: overrides.flags ?? [],
      review_required: overrides.reviewRequired ?? false,
      brand_relevance: 0.7,
    },
  } as unknown as CreatorPlanItem
}

test('frontend views and money use Indian digit grouping', () => {
  assert.equal(formatViews(425_613.8), '4,25,614')
  assert.equal(formatViews(11_717_944), '1,17,17,944')
  assert.equal(formatNumber(11_717_944, 0), '1,17,17,944')
  assert.equal(formatViewsCompact(425_613.8), '4.3L')
  assert.equal(formatInr(999_000), '₹9,99,000')
})

test('review flags become short plain headlines with Indian grouping', () => {
  assert.equal(
    flagSummary('Views jumped 3,534x in a day. Flagged for human review; not an accusation.'),
    'Views jumped 3,534x in a day',
  )
  assert.equal(
    flagSummary(
      'Views grew 1,234x over six days. Flagged for human review; not an accusation.',
    ),
    'Views grew 1,234x over six days',
  )
  assert.equal(
    flagSummary(
      'Daily view data is incomplete (71% of days 0-6 present). Flagged for human review; not an accusation.',
    ),
    'Daily view data is incomplete (71% of days 0-6 present)',
  )
  assert.equal(
    flagSummary(
      'Unusual view-count trajectory (median growth 100.0x; max day-over-day jump 12.0x). Flagged.',
    ),
    'Views jumped 12.0x in a day',
  )
})

test('short summary sentences keep decimals intact', () => {
  assert.deepEqual(sentences('Views rose 1.5x. Next sentence wins.'), [
    'Views rose 1.5x.',
    'Next sentence wins.',
  ])
})

test('creator row flag prefers payment holds, then review flags, then emerging review', () => {
  assert.deepEqual(
    creatorFlag(
      creatorItem('CP-001', {
        conflictActive: true,
        flags: ['Views jumped 3,534x in a day.'],
        rising: true,
      }),
    ),
    { text: 'Verify before paying · payment hold', tone: 'warning' },
  )
  assert.deepEqual(
    creatorFlag(
      creatorItem('CP-002', {
        flags: ['Views jumped 3,534x in a day. Flagged.'],
        rising: true,
      }),
    ),
    { text: 'Views jumped 3,534x in a day', tone: 'warning' },
  )
  assert.deepEqual(creatorFlag(creatorItem('CP-003', { rising: true })), {
    text: 'Emerging creator · review',
    tone: 'accent',
  })
  assert.deepEqual(
    creatorFlag(creatorItem('CP-004', { conflictActive: true, conflictOverride: true })),
    { text: 'Review override recorded', tone: 'accent' },
  )
  assert.equal(creatorFlag(creatorItem('CP-005')), null)
})

test('creator sorting orders numeric columns and falls back to creator ID', () => {
  const first = creatorItem('CP-002', { spend: 80_000, views: 20_000 })
  const second = creatorItem('CP-001', { spend: 80_000, views: 30_000 })
  const third = creatorItem('CP-003', { spend: 40_000, views: 10_000 })
  const items = [first, second, third]

  assert.deepEqual(
    sortCreatorItems(items, 'spend', 'desc').map((item) => item.creator_id),
    ['CP-001', 'CP-002', 'CP-003'],
  )
  assert.deepEqual(
    sortCreatorItems(items, 'views', 'asc').map((item) => item.creator_id),
    ['CP-003', 'CP-002', 'CP-001'],
  )
  assert.deepEqual(
    sortCreatorItems(items, 'subscribers', 'asc').map((item) => item.creator_id),
    ['CP-001', 'CP-002', 'CP-003'],
  )
})

test('creators table is sortable, paged and has compact mobile rows', () => {
  const table = source('components/CreatorTable.tsx')
  assert.match(table, /const PAGE_SIZE = 10/)
  assert.match(table, /aria-sort=/)
  assert.match(table, /slice\(start, start \+ PAGE_SIZE\)/)
  assert.match(table, /Page \{currentPage\} of \{totalPages\}/)
  assert.match(table, /Previous/)
  assert.match(table, /Next/)
  assert.match(table, /<CreatorMobileRow/)
  for (const column of [
    'Creator',
    'Topic',
    'Followers',
    'Fit',
    'Spend',
    'Expected views',
    'History',
    'Flag',
    'Actions',
  ]) {
    assert.match(table, new RegExp(column))
  }
})

test('each page keeps one review warning and shared estimate labels', () => {
  for (const panel of [
    'components/OverviewTab.tsx',
    'components/CreatorsTab.tsx',
    'components/IntelligenceTab.tsx',
  ]) {
    const text = source(panel)
    assert.equal((text.match(/title="Review flags"/g) ?? []).length, 1)
  }
  const statusLine = source('components/RevisionStatusLine.tsx')
  assert.match(statusLine, /<PlanLabels/)
  for (const page of [
    'pages/CreatorsPage.tsx',
    'pages/InsightsPage.tsx',
    'pages/HistoryPage.tsx',
  ]) {
    assert.match(source(page), /<RevisionStatusLine/)
  }
})

test('review counts include selected and unselected creators with identical wording everywhere', () => {
  const items = [
    creatorItem('CP-001', { reviewRequired: true, conflictActive: true, selected: true }),
    creatorItem('CP-002', { reviewRequired: true, conflictActive: true, selected: false }),
    creatorItem('CP-003', { reviewRequired: true, selected: false }),
    creatorItem('CP-004', { reviewRequired: true, conflictActive: true, conflictOverride: true }),
    creatorItem('CP-005', { selected: false }),
  ]
  const counts = reviewCounts(items)
  assert.equal(counts.total, 4)
  assert.equal(counts.paymentHolds, 2)
  assert.equal(reviewSummarySentence(counts), '4 creators need review (2 of them on payment hold)')
  assert.equal(
    REVIEW_SCOPE_NOTE,
    'Counted across all selected and unselected creators in this revision.',
  )
  for (const panel of [
    'components/OverviewTab.tsx',
    'components/CreatorsTab.tsx',
    'components/IntelligenceTab.tsx',
  ]) {
    const text = source(panel)
    assert.match(text, /reviewSummarySentence\(review\)/)
    assert.match(text, /REVIEW_SCOPE_NOTE/)
  }
})

test('creator table hides the list price when it matches the spend', () => {
  const row = source('components/CreatorRow.tsx')
  assert.match(
    row,
    /formatInr\(item\.simulated_price_inr\) !== formatInr\(item\.allocation_inr\)[\s\S]*?list \{formatInr\(item\.simulated_price_inr\)\}/,
  )
})

test('indigo and violet are replaced by the dark teal accent across the app', () => {
  const srcRoot = new URL('../src/', import.meta.url)
  const files = readdirSync(srcRoot, { recursive: true })
    .map(String)
    .filter((entry) => /\.(tsx?|css)$/.test(entry))
  assert.ok(files.length > 0)
  for (const file of files) {
    const text = readFileSync(new URL(file, srcRoot), 'utf8')
    assert.doesNotMatch(text, /indigo|violet|#4f46e5|#4338ca|#6366f1/, file)
  }
  const ui = source('components/ui.tsx')
  assert.match(ui, /bg-teal-700/)
  assert.match(ui, /hover:bg-teal-800/)
  const chart = source('components/PlanPerformance.tsx')
  assert.match(chart, /#0f766e/)
})
