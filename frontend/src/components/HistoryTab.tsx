import { CheckCircle2, Clock3, GitCompareArrows, History } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut, RevisionSummary } from '../types'
import { plainLanguage } from '../lib/copy'
import { EmptyState, Panel, SectionHeading, StatusTag } from './ui'

function signedInr(value: number): string {
  const sign = value > 0 ? '+' : value < 0 ? '−' : ''
  return `${sign}${formatInr(Math.abs(value))}`
}

function signedViews(value: number): string {
  const sign = value > 0 ? '+' : value < 0 ? '−' : ''
  return `${sign}${formatViews(Math.abs(value))}`
}

function deltaClass(value: number): string {
  if (value > 0) return 'text-emerald-700'
  if (value < 0) return 'text-rose-700'
  return 'text-slate-500'
}

function RevisionDiff({
  previous,
  current,
}: {
  previous: RevisionSummary
  current: RevisionSummary
}) {
  const budgetDelta = current.budget_inr - previous.budget_inr
  const allocatedDelta = current.allocated_inr - previous.allocated_inr
  const creatorDelta =
    current.selected_creator_ids.length - previous.selected_creator_ids.length
  const viewsDelta = current.predicted_total_views - previous.predicted_total_views

  const rows = [
    {
      label: 'Campaign budget',
      before: formatInr(previous.budget_inr),
      after: formatInr(current.budget_inr),
      delta: signedInr(budgetDelta),
      deltaValue: budgetDelta,
    },
    {
      label: 'Planned spend (SIMULATED)',
      before: formatInr(previous.allocated_inr),
      after: formatInr(current.allocated_inr),
      delta: signedInr(allocatedDelta),
      deltaValue: allocatedDelta,
    },
    {
      label: 'Creators selected',
      before: String(previous.selected_creator_ids.length),
      after: String(current.selected_creator_ids.length),
      delta: `${creatorDelta >= 0 ? '+' : '−'}${Math.abs(creatorDelta)}`,
      deltaValue: creatorDelta,
    },
    {
      label: 'Estimated total views',
      before: formatViews(previous.predicted_total_views),
      after: formatViews(current.predicted_total_views),
      delta: signedViews(viewsDelta),
      deltaValue: viewsDelta,
    },
  ]

  return (
    <div className="overflow-x-auto rounded-md border border-slate-200">
      <table className="w-full min-w-[520px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-slate-200 bg-slate-50">
            <th className="px-4 py-2.5 text-xs font-medium text-slate-500">Metric</th>
            <th className="px-4 py-2.5 text-xs font-medium text-slate-500">
              v{previous.version}
            </th>
            <th className="px-4 py-2.5 text-xs font-medium text-slate-500">
              v{current.version}
            </th>
            <th className="px-4 py-2.5 text-xs font-medium text-slate-500">Change</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label} className="border-b border-slate-100 last:border-b-0">
              <td className="px-4 py-3 text-slate-600">{row.label}</td>
              <td className="px-4 py-3 tabular-nums text-slate-600">{row.before}</td>
              <td className="px-4 py-3 font-semibold tabular-nums text-slate-950">{row.after}</td>
              <td className={`px-4 py-3 font-semibold tabular-nums ${deltaClass(row.deltaValue)}`}>
                {row.delta}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function HistoryTab({ campaign }: { campaign: CampaignOut }) {
  const revision = campaign.current_revision
  const givenUp = revision.explanations.what_was_given_up
  const summaries = campaign.revisions
  const previous = summaries.length >= 2 ? summaries[summaries.length - 2] : null
  const currentSummary = summaries[summaries.length - 1]

  return (
    <div className="cp-fade-in space-y-5">
      <Panel className="p-5">
        <SectionHeading
          icon={
            revision.approved ? (
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Clock3 className="h-4 w-4" aria-hidden="true" />
            )
          }
          title="Approval status"
          actions={
            <StatusTag tone={revision.approved ? 'success' : 'neutral'}>
              {revision.approved ? 'Approved' : 'Draft'}
            </StatusTag>
          }
        />
        <p className="mt-3 text-sm leading-6 text-slate-700">
          {revision.approved ? (
            <>
              Revision v{revision.version} is approved
              {revision.approved_at
                ? ` (${new Date(revision.approved_at).toLocaleString()})`
                : ''}
              . Approval applies to this revision; earlier history is preserved.
            </>
          ) : (
            <>
              Revision v{revision.version} is a draft. Use the “Approve plan” button in Overview
              to confirm the current allocation.
            </>
          )}
        </p>
      </Panel>

      {previous && currentSummary ? (
        <Panel className="p-5">
          <SectionHeading
            icon={<GitCompareArrows className="h-4 w-4" aria-hidden="true" />}
            title={`What changed from v${previous.version} to v${currentSummary.version}`}
            description={plainLanguage(givenUp.summary)}
          />
          <div className="mt-4">
            <RevisionDiff previous={previous} current={currentSummary} />
          </div>

          <div className="mt-5 grid gap-5 border-t border-slate-100 pt-4 md:grid-cols-2">
            <div>
              <h3 className="text-xs font-medium text-slate-500">
                Dropped in this revision ({givenUp.dropped_count})
              </h3>
              {givenUp.dropped_creators.length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">No creators were dropped.</p>
              ) : (
                <>
                  <ul className="mt-2.5 divide-y divide-slate-100 overflow-hidden rounded-md border border-slate-200 bg-rose-50/30">
                    {givenUp.dropped_creators.map((item) => (
                      <li
                        key={String(item.creator_id)}
                        className="flex items-center justify-between gap-3 px-3.5 py-2.5 text-sm"
                      >
                        <span className="font-medium text-slate-950">
                          {String(item.creator_id)}
                        </span>
                        <span className="text-right text-xs text-slate-500">
                          {String(item.category_name)} ·{' '}
                          <span className="tabular-nums">
                            {formatInr(Number(item.allocation_inr))} (SIMULATED)
                          </span>
                        </span>
                      </li>
                    ))}
                  </ul>
                  {givenUp.dropped_count > givenUp.dropped_creators.length && (
                    <p className="mt-2 text-xs text-slate-500">
                      Showing {givenUp.dropped_creators.length} example IDs of{' '}
                      {givenUp.dropped_count} dropped creators.
                    </p>
                  )}
                </>
              )}
            </div>
            <div>
              <h3 className="text-xs font-medium text-slate-500">
                Added in this revision ({givenUp.added_count})
              </h3>
              {givenUp.added_creators.length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">No creators were added.</p>
              ) : (
                <>
                  <ul className="mt-2.5 divide-y divide-slate-100 overflow-hidden rounded-md border border-slate-200 bg-emerald-50/30">
                    {givenUp.added_creators.map((item) => (
                      <li
                        key={String(item.creator_id)}
                        className="flex items-center justify-between gap-3 px-3.5 py-2.5 text-sm"
                      >
                        <span className="font-medium text-slate-950">
                          {String(item.creator_id)}
                        </span>
                        <span className="text-right text-xs text-slate-500">
                          {String(item.category_name)} ·{' '}
                          <span className="tabular-nums">
                            {formatInr(Number(item.allocation_inr))} (SIMULATED)
                          </span>
                        </span>
                      </li>
                    ))}
                  </ul>
                  {givenUp.added_count > givenUp.added_creators.length && (
                    <p className="mt-2 text-xs text-slate-500">
                      Showing {givenUp.added_creators.length} example IDs of {givenUp.added_count}{' '}
                      added creators.
                    </p>
                  )}
                </>
              )}
            </div>
          </div>
        </Panel>
      ) : (
        <Panel className="p-5">
          <SectionHeading
            icon={<GitCompareArrows className="h-4 w-4" aria-hidden="true" />}
            title="Initial allocation"
            description={plainLanguage(givenUp.summary)}
          />
          <p className="mt-3 text-sm leading-6 text-slate-600">
            Refine the plan in Campaign Planner (for example, reduce the budget to ₹6 lakh) to
            create a second revision with a full before-and-after comparison.
          </p>
        </Panel>
      )}

      <Panel className="p-5">
        <SectionHeading
          icon={<History className="h-4 w-4" aria-hidden="true" />}
          title="What was given up?"
          description="Alternatives left out of the current allocation and their opportunity cost."
        />
        {givenUp.opportunity_cost.length === 0 ? (
          <div className="mt-4">
            <EmptyState
              title="No opportunity-cost alternatives listed"
              description={`This revision considered ${revision.pool_size} creators and selected ${revision.selected_creator_ids.length}. Others may be filtered out by campaign relevance or constraints rather than ranked as alternatives.`}
            />
          </div>
        ) : (
          <ul className="mt-4 divide-y divide-slate-100 border-t border-slate-200">
            {givenUp.opportunity_cost.map((item) => (
              <li
                key={item.creator_id}
                className="flex flex-col gap-1 py-3 text-sm sm:flex-row sm:items-baseline sm:justify-between sm:gap-4"
              >
                <div className="min-w-0">
                  <span className="font-medium text-slate-950">{item.creator_id}</span>
                  <span className="text-slate-500"> · {item.category_name}</span>
                </div>
                <div className="text-xs leading-5 text-slate-500 sm:max-w-xl sm:text-right">
                  <span className="tabular-nums text-slate-700">
                    {formatViews(item.predicted_views)}
                  </span>{' '}
                  estimated views ·{' '}
                  <span className="tabular-nums text-slate-700">
                    {formatInr(item.simulated_price_inr)}
                  </span>{' '}
                  simulated price — {plainLanguage(item.why)}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel className="overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-4">
          <SectionHeading
            icon={<History className="h-4 w-4" aria-hidden="true" />}
            title="All revisions"
            description={`${summaries.length} revision${summaries.length === 1 ? '' : 's'} recorded for this campaign.`}
          />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50">
                <th className="px-5 py-2.5 text-xs font-medium text-slate-500">Version</th>
                <th className="px-4 py-2.5 text-xs font-medium text-slate-500">Budget</th>
                <th className="px-4 py-2.5 text-xs font-medium text-slate-500">
                  Planned spend (SIMULATED)
                </th>
                <th className="px-4 py-2.5 text-xs font-medium text-slate-500">Creators</th>
                <th className="px-4 py-2.5 text-xs font-medium text-slate-500">
                  Estimated views
                </th>
                <th className="px-4 py-2.5 text-xs font-medium text-slate-500">Status</th>
                <th className="px-5 py-2.5 text-xs font-medium text-slate-500">What changed</th>
              </tr>
            </thead>
            <tbody>
              {summaries.map((item) => {
                const isCurrent = item.revision_id === revision.revision_id
                return (
                  <tr
                    key={item.revision_id}
                    className={`border-b border-slate-100 align-top last:border-b-0 ${
                      isCurrent ? 'bg-indigo-50/40' : 'hover:bg-slate-50/60'
                    }`}
                  >
                    <td className="px-5 py-3 font-semibold text-slate-950">
                      v{item.version}
                      {isCurrent && (
                        <span className="ml-2 rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-indigo-700">
                          current
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-700">
                      {formatInr(item.budget_inr)}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-700">
                      {formatInr(item.allocated_inr)} (SIMULATED)
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-700">
                      {item.selected_creator_ids.length}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-700">
                      {formatViews(item.predicted_total_views)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusTag tone={item.approved ? 'success' : 'neutral'}>
                        {item.approved ? 'Approved' : 'Draft'}
                      </StatusTag>
                    </td>
                    <td className="max-w-xs px-5 py-3 text-xs leading-5 text-slate-600">
                      {plainLanguage(item.change_summary)}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  )
}
