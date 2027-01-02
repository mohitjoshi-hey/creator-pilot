import { useState } from 'react'
import { GitCompareArrows } from 'lucide-react'
import { formatInr, formatNumber, formatViews } from '../api'
import type { WhyNotItem } from '../types'
import { plainLanguage, selectionStatusLabel } from '../lib/copy'
import { EmptyState, Panel, SectionHeading, StatusTag, inputClass } from './ui'

export function WhyNotPanel({
  whyNot,
  poolSize,
  selectedCount,
}: {
  whyNot: WhyNotItem[]
  poolSize: number
  selectedCount: number
}) {
  const [selectedId, setSelectedId] = useState('')
  const active = whyNot.find((item) => item.creator_id === selectedId) ?? whyNot[0] ?? null

  if (whyNot.length === 0) {
    return (
      <Panel className="p-5">
        <SectionHeading
          icon={<GitCompareArrows className="h-4 w-4" />}
          title="Why not this creator?"
        />
        <div className="mt-3">
          <EmptyState
            title="No ranked alternatives listed"
            description={`This revision considered ${formatNumber(poolSize, 0)} creators and selected ${formatNumber(selectedCount, 0)}. Others may be filtered out by campaign relevance or constraints, so they are not ranked as alternatives here.`}
          />
        </div>
      </Panel>
    )
  }

  return (
    <Panel className="p-5">
      <SectionHeading
        icon={<GitCompareArrows className="h-4 w-4" />}
        title="Why not this creator?"
        description="See the trade-off for creators left out of the current plan."
      />
      <div className="mt-4 grid gap-5 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.5fr)]">
        <div>
          <label htmlFor="why-not-select" className="text-xs font-medium text-slate-500">
            Choose a creator outside the plan
          </label>
          <select
            id="why-not-select"
            value={active?.creator_id ?? ''}
            onChange={(event) => setSelectedId(event.target.value)}
            className={`mt-2 ${inputClass}`}
          >
            {whyNot.map((item) => (
              <option key={item.creator_id} value={item.creator_id}>
                {item.creator_id} · {item.category_name} · {selectionStatusLabel(item.selection_status)}
              </option>
            ))}
          </select>
          <div className="mt-3 max-h-56 space-y-0.5 overflow-y-auto pr-1">
            {whyNot.map((item) => {
              const isActive = active?.creator_id === item.creator_id
              return (
                <button
                  key={item.creator_id}
                  type="button"
                  onClick={() => setSelectedId(item.creator_id)}
                  className={`flex w-full items-center justify-between gap-2 rounded px-2.5 py-2 text-left text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50 ${
                    isActive
                      ? 'bg-teal-50 font-medium text-teal-800'
                      : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                  }`}
                >
                  <span className="truncate">
                    {item.creator_id} · {item.category_name}
                  </span>
                  <span className="shrink-0 tabular-nums">{formatViews(item.predicted_views)}</span>
                </button>
              )
            })}
          </div>
        </div>

        {active && (
          <div className="border-t border-slate-200 pt-4 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-slate-950">{active.creator_id}</span>
              <StatusTag tone={active.conflict_verify ? 'warning' : 'neutral'}>
                {selectionStatusLabel(active.selection_status)}
              </StatusTag>
              {active.conflict_verify && (
                <StatusTag tone="warning">Verify before paying</StatusTag>
              )}
            </div>
            <p className="mt-2.5 leading-5 text-slate-700">{plainLanguage(active.reason)}</p>
            {active.substitution && (
              <p className="mt-2 leading-5 text-slate-600">{plainLanguage(active.substitution)}</p>
            )}
            <dl className="mt-4 grid grid-cols-3 gap-3 border-t border-slate-200 pt-3.5 text-xs">
              <div>
                <dt className="text-slate-500">Estimated views</dt>
                <dd className="mt-1 font-semibold tabular-nums text-slate-950">
                  {formatViews(active.predicted_views)}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Simulated price</dt>
                <dd className="mt-1 font-semibold tabular-nums text-slate-950">
                  {formatInr(active.simulated_price_inr)}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Value per ₹ (simulated)</dt>
                <dd className="mt-1 font-semibold tabular-nums text-slate-950">
                  {active.value_per_rupee}
                </dd>
              </div>
            </dl>
          </div>
        )}
      </div>
    </Panel>
  )
}
