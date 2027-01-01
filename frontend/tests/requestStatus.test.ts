import assert from 'node:assert/strict'
import test from 'node:test'

import {
  createRequestTracker,
  REQUEST_TIMEOUT_MS,
  SLOW_REQUEST_MS,
  WAKE_MESSAGE,
} from '../src/lib/requestStatus.ts'

test('request timeout and wake notice constants match deployment settings', () => {
  assert.equal(REQUEST_TIMEOUT_MS, 90_000)
  assert.equal(SLOW_REQUEST_MS, 5_000)
  assert.equal(
    WAKE_MESSAGE,
    'This is taking longer than usual. The server may be waking up.',
  )
})

test('slow notice appears after the threshold and clears when requests finish', async () => {
  const tracker = createRequestTracker(20)
  let changes = 0
  const unsubscribe = tracker.subscribe(() => {
    changes += 1
  })
  try {
    tracker.begin()
    tracker.begin()
    assert.equal(tracker.isSlow(), false)
    await new Promise((resolve) => setTimeout(resolve, 35))
    assert.equal(tracker.isSlow(), true)
    assert.equal(changes, 1)

    tracker.end()
    assert.equal(tracker.isSlow(), true)
    tracker.end()
    assert.equal(tracker.isSlow(), false)
    assert.equal(changes, 2)

    tracker.begin()
    tracker.end()
    await new Promise((resolve) => setTimeout(resolve, 35))
    assert.equal(tracker.isSlow(), false)
    assert.equal(changes, 2)
  } finally {
    unsubscribe()
    tracker.reset()
  }
})
