export const EXPIRED_CAMPAIGN_MESSAGE = 'Your earlier plan has expired. Please create it again.'

export function isNotFoundError(err: unknown): boolean {
  if (typeof err !== 'object' || err === null || !('response' in err)) return false
  const response = (err as { response?: { status?: number } }).response
  return response?.status === 404
}
