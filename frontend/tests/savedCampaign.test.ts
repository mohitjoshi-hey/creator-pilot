import assert from 'node:assert/strict'
import test from 'node:test'

import { EXPIRED_CAMPAIGN_MESSAGE, isNotFoundError } from '../src/lib/savedCampaign.ts'

test('only a 404 response is treated as an expired saved campaign', () => {
  assert.equal(isNotFoundError({ response: { status: 404 } }), true)
  assert.equal(isNotFoundError({ response: { status: 500 } }), false)
  assert.equal(isNotFoundError({ response: { status: 408 } }), false)
  assert.equal(isNotFoundError({ code: 'ECONNABORTED' }), false)
  assert.equal(isNotFoundError(new Error('Network Error')), false)
  assert.equal(isNotFoundError(null), false)
  assert.equal(
    EXPIRED_CAMPAIGN_MESSAGE,
    'Your earlier plan has expired. Please create it again.',
  )
})
