import { useMemo, useState } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react'
import { formatViews } from '../api'
import type { CreatorPlanItem } from '../types'
import {
  sortCreatorItems,
  type CreatorSortKey,
  type SortDirection,
} from '../lib/creatorSort'
import { Button } from './ui'
import { CreatorMobileRow, CreatorRow, type CreatorRowProps } from './CreatorRow'

const PAGE_SIZE = 10

const COLUMNS: Array<{ key: CreatorSortKey; label: string }> = [
  { key: 'creator_id', label: 'Creator ID' },
  { key: 'primary_topic', label: 'Topic' },
  { key: 'subscribers', label: 'Followers' },
  { key: 'fit', label: 'Fit' },
  { key: 'spend', label: 'Spend' },
  { key: 'views', label: 'Expected views' },
  { key: 'history', label: 'History' },
  { key: 'flag', label: 'Flag' },
]

type CreatorTableProps = Omit<CreatorRowProps, 'detailIdPrefix' | 'item'> & {
  items: CreatorPlanItem[]
  defaultSortKey?: CreatorSortKey
  defaultSortDirection?: SortDirection
}

export function CreatorTable({
  items,
  defaultSortKey = 'spend',
  defaultSortDirection = 'desc',
  ...rowProps
}: CreatorTableProps) {
  const [sortKey, setSortKey] = useState<CreatorSortKey>(defaultSortKey)
  const [sortDirection, setSortDirection] = useState<SortDirection>(defaultSortDirection)
  const [page, setPage] = useState(1)

  const sorted = useMemo(
    () => sortCreatorItems(items, sortKey, sortDirection),
    [items, sortKey, sortDirection],
  )
  const totalPages = Math.max(1, Math.ceil(sorted.length / PAGE_SIZE))
  const currentPage = Math.min(page, totalPages)
  const start = (currentPage - 1) * PAGE_SIZE
  const pageItems = sorted.slice(start, start + PAGE_SIZE)
  const end = Math.min(start + PAGE_SIZE, sorted.length)

  function changeSort(key: CreatorSortKey) {
    if (key === sortKey) {
      setSortDirection((current) => (current === 'asc' ? 'desc' : 'asc'))
    } else {
      setSortKey(key)
      setSortDirection(key === 'creator_id' || key === 'primary_topic' ? 'asc' : 'desc')
    }
    setPage(1)
  }

  return (
    <div>
      <div className="hidden overflow-x-auto md:block">
        <table className="w-full min-w-[1020px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50/80">
              {COLUMNS.map((column) => {
                const active = sortKey === column.key
                return (
                  <th
                    key={column.key}
                    scope="col"
                    aria-sort={
                      active ? (sortDirection === 'asc' ? 'ascending' : 'descending') : 'none'
                    }
                    className="px-4 py-2.5 text-xs font-medium text-slate-500"
                  >
                    <button
                      type="button"
                      onClick={() => changeSort(column.key)}
                      className={`inline-flex items-center gap-1 rounded-sm text-left hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50 ${
                        active ? 'font-semibold text-slate-800' : ''
                      }`}
                    >
                      {column.label}
                      {active ? (
                        sortDirection === 'asc' ? (
                          <ArrowUp className="h-3 w-3" aria-hidden="true" />
                        ) : (
                          <ArrowDown className="h-3 w-3" aria-hidden="true" />
                        )
                      ) : (
                        <ArrowUpDown className="h-3 w-3 text-slate-300" aria-hidden="true" />
                      )}
                    </button>
                  </th>
                )
              })}
              <th scope="col" className="px-4 py-2.5 text-right text-xs font-medium text-slate-500">
                Actions
              </th>
            </tr>
          </thead>
          <tbody>
            {pageItems.map((item) => (
              <CreatorRow key={item.creator_id} item={item} {...rowProps} />
            ))}
          </tbody>
        </table>
      </div>

      <ul className="divide-y divide-slate-200 md:hidden">
        {pageItems.map((item) => (
          <CreatorMobileRow key={item.creator_id} item={item} {...rowProps} />
        ))}
      </ul>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 px-4 py-3 text-xs text-slate-500">
        <span className="tabular-nums">
          Showing {formatViews(start + 1)}–{formatViews(end)} of {formatViews(sorted.length)}
        </span>
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            variant="secondary"
            disabled={currentPage <= 1}
            onClick={() => setPage(Math.max(1, currentPage - 1))}
          >
            Previous
          </Button>
          <span className="px-1 tabular-nums">
            Page {currentPage} of {totalPages}
          </span>
          <Button
            size="sm"
            variant="secondary"
            disabled={currentPage >= totalPages}
            onClick={() => setPage(Math.min(totalPages, currentPage + 1))}
          >
            Next
          </Button>
        </div>
      </div>
    </div>
  )
}
