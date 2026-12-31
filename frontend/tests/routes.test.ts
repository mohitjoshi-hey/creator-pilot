import assert from 'node:assert/strict'
import test from 'node:test'

import {
  ROUTES,
  isCampaignRoute,
  pathForRoute,
  routeFromPath,
  routeMeta,
} from '../src/lib/router.ts'

test('the six product routes are registered in navigation order', () => {
  assert.deepEqual(
    ROUTES.map((route) => route.label),
    [
      'Overview',
      'Campaign Planner',
      'Creators',
      'Campaign Insights',
      'Campaign History',
      'Methodology',
    ],
  )
})

test('every route round-trips through its path and knows whether it needs a campaign', () => {
  for (const route of ROUTES) {
    const path = pathForRoute(route.id)
    assert.equal(routeFromPath(path), route.id)
    assert.equal(routeFromPath(`${path}/`), route.id)
    assert.equal(routeMeta(route.id).path, path)
  }
  assert.equal(isCampaignRoute('overview'), false)
  assert.equal(isCampaignRoute('planner'), false)
  assert.equal(isCampaignRoute('methodology'), false)
  assert.equal(isCampaignRoute('creators'), true)
  assert.equal(isCampaignRoute('insights'), true)
  assert.equal(isCampaignRoute('history'), true)
})

test('root and short aliases resolve to the expected pages, unknown paths fall back to overview', () => {
  assert.equal(routeFromPath('/'), 'overview')
  assert.equal(routeFromPath('/planner'), 'planner')
  assert.equal(routeFromPath('/insights'), 'insights')
  assert.equal(routeFromPath('/history'), 'history')
  assert.equal(routeFromPath('/not-a-page'), 'overview')
})
