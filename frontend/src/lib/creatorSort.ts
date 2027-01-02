import type { CreatorPlanItem } from '../types'
import { creatorFlag } from './copy.ts'

export type CreatorSortKey =
  | 'creator_id'
  | 'primary_topic'
  | 'subscribers'
  | 'fit'
  | 'spend'
  | 'views'
  | 'history'
  | 'flag'

export type SortDirection = 'asc' | 'desc'

function sortValue(item: CreatorPlanItem, key: CreatorSortKey): string | number {
  switch (key) {
    case 'creator_id':
      return item.creator_id
    case 'primary_topic':
      return item.primary_topic
    case 'subscribers':
      return item.subscribers
    case 'fit':
      return item.auditor.brand_relevance
    case 'spend':
      return item.allocation_inr
    case 'views':
      return item.predicted_views
    case 'history':
      return item.history.history_count
    case 'flag':
      return creatorFlag(item)?.text ?? 'zzzz'
  }
}

export function sortCreatorItems(
  items: CreatorPlanItem[],
  key: CreatorSortKey,
  direction: SortDirection,
): CreatorPlanItem[] {
  const factor = direction === 'asc' ? 1 : -1
  return items.slice().sort((a, b) => {
    const left = sortValue(a, key)
    const right = sortValue(b, key)
    const result =
      typeof left === 'number' && typeof right === 'number'
        ? left - right
        : String(left).localeCompare(String(right))
    if (result !== 0) return result * factor
    return a.creator_id.localeCompare(b.creator_id)
  })
}
