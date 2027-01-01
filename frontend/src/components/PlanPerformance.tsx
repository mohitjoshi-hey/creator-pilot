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
import { estimateTitle } from '../lib/copy'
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
        <div>SIMULATED allocation: {formatInr(datum.allocation)}</div>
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
      <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2 w-3 rounded-sm bg-indigo-600" aria-hidden="true" />
          {estimateTitle(predictorMode, predictionLabel)}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-px w-3 bg-slate-500" aria-hidden="true" />
          80% prediction range
        </span>
        <StatusTag tone="accent">APPROXIMATE DAY-7 PROXY</StatusTag>
        <StatusTag tone="warning">SIMULATED allocations</StatusTag>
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
                value: 'Estimated views (APPROXIMATE DAY-7 PROXY)',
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
