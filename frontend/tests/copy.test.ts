import assert from 'node:assert/strict'
import test from 'node:test'

import {
  agentInputLabel,
  estimateMethodNote,
  estimateTitle,
  plainLanguage,
  selectionStatusLabel,
  timingStatusLabel,
} from '../src/lib/copy.ts'

test('model and dummy labels stay customer-facing without hiding dummy status', () => {
  assert.equal(
    estimateTitle('model', 'MODEL (APPROXIMATE DAY-7 PROXY)'),
    'Estimated creator views',
  )
  assert.equal(estimateTitle('dummy', 'DUMMY'), 'Demo view estimates (DUMMY)')
  assert.match(estimateMethodNote('model', 'MODEL (APPROXIMATE DAY-7 PROXY)'), /approximate day-7 proxy/i)
  assert.match(estimateMethodNote('dummy', 'DUMMY'), /trained model is unavailable/i)
})

test('backend prose is softened while keeping material limitations visible', () => {
  assert.equal(
    plainLanguage('MODEL (APPROXIMATE DAY-7 PROXY) spend is SIMULATED'),
    'estimated views (approximate day-7 proxy) spend is simulated',
  )
})

test('technical model and optimiser jargon is replaced with plain words', () => {
  assert.equal(
    plainLanguage('MAE and RMSE in log1p space from split-conformal intervals via PuLP'),
    'average error and typical error in log-scaled space from calibrated intervals via budget optimiser',
  )
})

test('technical status and input names map to plain labels', () => {
  assert.equal(timingStatusLabel('rising_into_go_live'), 'Rising into go-live')
  assert.equal(agentInputLabel('trend_scout'), 'Topic trends')
  assert.equal(selectionStatusLabel('blocked_by_conflict_cap'), 'Payment hold pending review')
})
