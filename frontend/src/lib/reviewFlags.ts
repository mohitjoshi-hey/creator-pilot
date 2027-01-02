import type { CreatorPlanItem } from '../types'
import { formatNumber } from './format.ts'

export const REVIEW_SCOPE_NOTE =
  'Counted across all selected and unselected creators in this revision.'

export function isPaymentHold(item: CreatorPlanItem): boolean {
  return item.conflict.active && !item.conflict.override_applied
}

export function isReviewFlagged(item: CreatorPlanItem): boolean {
  return item.auditor.review_required || isPaymentHold(item)
}

export interface ReviewCounts {
  total: number
  paymentHolds: number
  items: CreatorPlanItem[]
}

export function reviewCounts(items: CreatorPlanItem[]): ReviewCounts {
  const flagged = items.filter(isReviewFlagged)
  return {
    total: flagged.length,
    paymentHolds: flagged.filter(isPaymentHold).length,
    items: flagged,
  }
}

export function reviewSummarySentence({
  total,
  paymentHolds,
}: Pick<ReviewCounts, 'total' | 'paymentHolds'>): string {
  if (total === 0) return 'No creators need review'
  const creators = `${formatNumber(total, 0)} creator${total === 1 ? '' : 's'}`
  const verb = total === 1 ? 'needs' : 'need'
  const holdClause =
    paymentHolds > 0
      ? total === 1
        ? ' (on payment hold)'
        : ` (${formatNumber(paymentHolds, 0)} of them on payment hold)`
      : ''
  return `${creators} ${verb} review${holdClause}`
}
