import assert from 'node:assert/strict'
import test from 'node:test'

import { buildApprovedPlanCsv } from '../src/lib/planExport.ts'
import type { CampaignOut } from '../src/types.ts'

function campaignFixture(overrides: Record<string, unknown> = {}): CampaignOut {
  return {
    campaign_id: 'camp-test',
    as_of_date: '2024-12-10',
    status: 'approved',
    predictor_mode: 'trained_model',
    current_revision: {
      version: 2,
      approved: true,
      budget_inr: 1_000_000,
      allocated_inr: 600_000,
      predicted_total_views: 123_456,
      lower_total_views: 100_000,
      upper_total_views: 150_000,
      prediction_label: 'MODEL (APPROXIMATE DAY-7 PROXY)',
      items: [
        {
          creator_id: 'CP-012',
          category_name: 'Education',
          primary_topic: 'education',
          allocation_inr: 250_000,
          simulated_price_inr: 250_000,
          predicted_views: 50_000,
          lower_views: 40_000,
          upper_views: 65_000,
          selected: true,
          selection_status: 'selected',
        },
        {
          creator_id: 'CP-099',
          category_name: 'Gaming',
          primary_topic: 'gaming',
          allocation_inr: 0,
          simulated_price_inr: 100_000,
          predicted_views: 10_000,
          lower_views: 5_000,
          upper_views: 15_000,
          selected: false,
          selection_status: 'excluded',
        },
      ],
    },
    ...overrides,
  } as unknown as CampaignOut
}

test('approved plan CSV carries explicit SIMULATED and proxy labels', () => {
  const csv = buildApprovedPlanCsv(campaignFixture())
  assert.match(csv, /Plan status,APPROVED/)
  assert.match(csv, /Pricing,"SIMULATED estimates, not market quotations"/)
  assert.match(csv, /APPROXIMATE DAY-7 PROXY/)
  assert.match(csv, /Allocation \(SIMULATED INR\)/)
  assert.match(csv, /Simulated price \(SIMULATED INR\)/)
  assert.match(csv, /CP-012,Education,education,250000,250000,50000,40000,65000,selected/)
  assert.doesNotMatch(csv, /CP-099/)
})

test('dummy predictor CSV keeps DUMMY placeholder disclosure', () => {
  const csv = buildApprovedPlanCsv(
    campaignFixture({ predictor_mode: 'dummy' }),
  )
  assert.match(csv, /DUMMY \(APPROXIMATE DAY-7 PROXY placeholder\)/)
})
