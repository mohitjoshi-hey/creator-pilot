import {
  Bar,
  BarChart,
  CartesianGrid,
  ErrorBar,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatInr, formatViews } from '../api'
import type { CreatorPlanItem } from '../types'
import { estimateTitle, selectionStatusLabel } from '../lib/copy'
import { EmptyState, StatusTag } from './ui'

interface ChartDatum {
  creator_id: string
  predicted: number
  lower: number
  upper: number
  error: [number, number]
  allocation: number
}

function compactViews(value: number): string {
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`
  if (value >= 1_000) return `${(value / 1_000).toFixed(0)}k`
  return String(Math.round(value))
}

function ChartTooltip({
  active,
  payload,
}: {
  active?: boolean
  payload?: Array<{ payload?: ChartDatum }>
}) {
  const datum = payload?.[0]?.payload
  if (!active || !datum) return null
  return (
    <div className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs shadow-sm">
      <div className="font-semibold text-slate-950">{datum.creator_id}</div>
      <div className="mt-1 space-y-0.5 text-slate-600">
        <div>
          Estimated:{' '}
          <span className="font-medium tabular-nums text-slate-900">
            {formatViews(datum.predicted)}
          </span>{' '}
          views
        </div>
        <div>
          80% range: {formatViews(datum.lower)} – {formatViews(datum.upper)}
        </div>
        <div>Simulated allocation: {formatInr(datum.allocation)}</div>
      </div>
    </div>
  )
}

export function EstimatedViewsChart({
  items,
  predictorMode,
  predictionLabel,
}: {
  items: CreatorPlanItem[]
  predictorMode: string
  predictionLabel: string
}) {
  const data: ChartDatum[] = items
    .filter((item) => item.selected)
    .slice()
    .sort((a, b) => b.predicted_views - a.predicted_views)
    .slice(0, 12)
    .map((item) => ({
      creator_id: item.creator_id,
      predicted: item.predicted_views,
      lower: item.lower_views,
      upper: item.upper_views,
      error: [
        Math.max(0, item.predicted_views - item.lower_views),
        Math.max(0, item.upper_views - item.predicted_views),
      ],
      allocation: item.allocation_inr,
    }))

  if (data.length === 0) {
    return (
      <EmptyState
        title="No selected creators"
        description="There are no selected creators to show for this revision."
      />
    )
  }

  const selectedCount = items.filter((item) => item.selected).length
  const height = Math.max(220, data.length * 30 + 48)

  return (
    <div>
      <div className="flex flex-wrap items-center gap-4 text-xs text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-3 rounded-sm bg-indigo-600" aria-hidden="true" />
          {estimateTitle(predictorMode, predictionLabel)}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-px w-3 bg-slate-500" aria-hidden="true" />
          80% prediction range
        </span>
      </div>
      <div style={{ height }} className="mt-2 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 4, right: 20, bottom: 22, left: 4 }}
            barCategoryGap={8}
            accessibilityLayer
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
            <XAxis
              type="number"
              tick={{ fontSize: 11, fill: '#64748b' }}
              tickFormatter={compactViews}
              axisLine={false}
              tickLine={false}
              label={{
                value: 'Estimated views (approximate day-7 proxy)',
                position: 'insideBottom',
                offset: -14,
                fill: '#64748b',
                fontSize: 10,
              }}
            />
            <YAxis
              type="category"
              dataKey="creator_id"
              width={64}
              tick={{ fontSize: 11, fill: '#334155' }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip content={<ChartTooltip />} cursor={{ fill: '#f1f5f9' }} />
            <Bar dataKey="predicted" name="Estimated views" fill="#4f46e5" radius={[0, 3, 3, 0]}>
              <ErrorBar dataKey="error" direction="x" width={4} stroke="#475569" />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-2 text-xs leading-5 text-slate-500">
        Top {data.length} selected creators by estimated views
        {selectedCount > data.length ? ` (of ${selectedCount} selected)` : ''}. Bars show point
        estimates; whiskers show the 80% prediction range.
      </p>
    </div>
  )
}

export function SelectedCreatorsList({
  items,
  budgetInr,
  onOpenCreators,
  limit,
}: {
  items: CreatorPlanItem[]
  budgetInr: number
  onOpenCreators?: () => void
  limit?: number
}) {
  const selected = items
    .filter((item) => item.selected)
    .slice()
    .sort((a, b) => b.allocation_inr - a.allocation_inr)
  const visible = limit ? selected.slice(0, limit) : selected

  if (selected.length === 0) {
    return (
      <EmptyState
        title="No creators selected"
        description="This revision has no selected creators. Adjust the brief or constraints to build a plan."
      />
    )
  }

  return (
    <div>
      <div className="hidden grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.15fr)] gap-4 border-b border-slate-100 pb-2 text-xs font-medium text-slate-500 sm:grid">
        <span>Creator</span>
        <span>Allocation</span>
        <span>Estimated views</span>
        <span>Status</span>
      </div>
      <ul className="divide-y divide-slate-100">
        {visible.map((item) => {
          const share = budgetInr > 0 ? (item.allocation_inr / budgetInr) * 100 : 0
          return (
            <li
              key={item.creator_id}
              className="grid gap-2 py-3 text-sm sm:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1fr)_minmax(0,1.15fr)] sm:items-center sm:gap-4"
            >
              <div className="min-w-0">
                <div className="font-medium text-slate-950">{item.creator_id}</div>
                <div className="mt-0.5 text-xs text-slate-500">
                  {item.primary_topic} · {item.category_name}
                </div>
              </div>
              <div>
                <div className="font-medium tabular-nums text-slate-900">
                  {formatInr(item.allocation_inr)}
                </div>
                <div className="text-xs tabular-nums text-slate-500">
                  {share.toFixed(1)}% of budget · simulated price {formatInr(item.simulated_price_inr)}
                </div>
              </div>
              <div>
                <div className="font-medium tabular-nums text-slate-900">
                  {formatViews(item.predicted_views)}
                </div>
                <div className="text-xs tabular-nums text-slate-500">
                  80% {formatViews(item.lower_views)} – {formatViews(item.upper_views)}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <StatusTag tone="success">{selectionStatusLabel(item.selection_status)}</StatusTag>
                {item.conflict.verify_before_paying && (
                  <StatusTag tone="warning">Verify before paying</StatusTag>
                )}
                {item.auditor.review_required && !item.conflict.active && (
                  <StatusTag tone="warning">Needs review</StatusTag>
                )}
              </div>
            </li>
          )
        })}
      </ul>
      {onOpenCreators && (
        <div className="mt-4 border-t border-slate-100 pt-3">
          <button
            type="button"
            onClick={onOpenCreators}
            className="text-sm font-medium text-indigo-600 hover:text-indigo-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50"
          >
            {limit && selected.length > limit
              ? `View all ${selected.length} selected creators`
              : 'Review creators and trade-offs'}
          </button>
        </div>
      )}
    </div>
  )
}
