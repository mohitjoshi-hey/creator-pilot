export const REQUEST_TIMEOUT_MS = 90_000
export const SLOW_REQUEST_MS = 5_000
export const WAKE_MESSAGE = 'This is taking longer than usual. The server may be waking up.'

export interface RequestTracker {
  subscribe: (listener: () => void) => () => void
  isSlow: () => boolean
  begin: () => void
  end: () => void
  reset: () => void
}

export function createRequestTracker(slowAfterMs = SLOW_REQUEST_MS): RequestTracker {
  let pending = 0
  let slow = false
  let timer: ReturnType<typeof setTimeout> | null = null
  const listeners = new Set<() => void>()

  function emit() {
    for (const listener of listeners) listener()
  }

  function clearTimer() {
    if (timer !== null) {
      clearTimeout(timer)
      timer = null
    }
  }

  function setSlow(next: boolean) {
    if (slow === next) return
    slow = next
    emit()
  }

  return {
    subscribe(listener) {
      listeners.add(listener)
      return () => {
        listeners.delete(listener)
      }
    },
    isSlow: () => slow,
    begin() {
      pending += 1
      if (pending === 1 && !slow) {
        timer = setTimeout(() => {
          timer = null
          if (pending > 0) setSlow(true)
        }, slowAfterMs)
      }
    },
    end() {
      pending = Math.max(0, pending - 1)
      if (pending === 0) {
        clearTimer()
        setSlow(false)
      }
    },
    reset() {
      pending = 0
      clearTimer()
      setSlow(false)
    },
  }
}

const tracker = createRequestTracker()

export function subscribeToSlowRequests(listener: () => void): () => void {
  return tracker.subscribe(listener)
}

export function isServerSlow(): boolean {
  return tracker.isSlow()
}

export function beginRequest(): void {
  tracker.begin()
}

export function endRequest(): void {
  tracker.end()
}
