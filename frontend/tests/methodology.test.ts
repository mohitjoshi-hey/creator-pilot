import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const page =
  readFileSync(new URL('../src/pages/MethodologyPage.tsx', import.meta.url), 'utf8') +
  readFileSync(new URL('../src/components/MethodologySections.tsx', import.meta.url), 'utf8')

test('methodology page includes the negative single-campaign result and 500-pool win rates', () => {
  for (const expected of [
    '1,17,17,944',
    '7,04,85,469',
    '11 creators',
    '6 creators',
    '55.8%',
    '0.558',
    '23.6%',
    '0.236',
    '20.6%',
    '0.206',
    '18,50,178',
    '16,25,308',
    '369 wins / 131 losses / 0 ties',
    'Negative result',
  ]) {
    assert.ok(page.includes(expected), `missing ${expected}`)
  }
})

test('methodology page states history weight sensitivity and trend backtest limits', () => {
  for (const expected of [
    'w = 0.85',
    '212 history rows',
    'w = 0.40',
    '0.1684',
    '0.1648',
    '0.2106',
    '0.2070',
    '18',
    '15',
    'did not beat it on mean error',
  ]) {
    assert.ok(page.includes(expected), `missing ${expected}`)
  }
})

test('methodology measured numbers match the report values', () => {
  for (const expected of [
    'n = 5,954',
    '1.376',
    '1.571',
    '83.0%',
    '78.4%',
    '91.0%',
    '88.0%',
    '1.523',
    '1.118',
    '1.035',
    '1.221',
    '1.258',
    '1.729',
    '1.341',
    '2,622',
    '62,389',
    '99.1%',
    '2024-12-10',
  ]) {
    assert.ok(page.includes(expected), `missing ${expected}`)
  }
})

test('methodology copy avoids internal dataset labels and uses Indian currency grouping', () => {
  assert.doesNotMatch(page, /Candidate B/)
  assert.match(page, /fixed-age YouTube dataset/)
  assert.ok(page.includes('₹9,92,000'))
  assert.ok(page.includes('₹9,99,000'))
  assert.doesNotMatch(page, /₹992,000|₹999,000/)
  assert.match(page, /<ChangePlanLink/)
})
