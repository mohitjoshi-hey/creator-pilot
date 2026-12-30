import {
  CheckCircle2,
  Clock3,
  GitCompareArrows,
  History,
} from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut, RevisionSummary } from '../types'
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
      label: 'Budget',
      before: formatInr(previous.budget_inr),
      after: formatInr(current.budget_inr),
      delta: signedInr(budgetDelta),
      deltaValue: budgetDelta,
    },
    {
      label: 'Simulated allocated',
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
      label: 'Predicted total views',
      before: formatViews(previous.predicted_total_views),
      after: formatViews(current.predicted_total_views),
      delta: signedViews(viewsDelta),
      deltaValue: viewsDelta,
    },
  ]

  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200/80">
      <table className="w-full min-w-[520px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-slate-200 bg-slate-50/80">
            <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">Metric</th>
            <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">
              v{previous.version}
            </th>
            <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">
              v{current.version}
            </th>
            <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">Change</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={row.label}
              className="border-b border-slate-100 transition-colors last:border-b-0 hover:bg-slate-50/60"
            >
              <td className="px-4 py-3 text-slate-600">{row.label}</td>
              <td className="px-4 py-3 tabular-nums text-slate-600">{row.before}</td>
              <td className="px-4 py-3 font-semibold tabular-nums text-slate-950">{row.after}</td>
              <td
                className={`px-4 py-3 font-semibold tabular-nums ${deltaClass(row.deltaValue)}`}
              >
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
    <div className="cp-fade-in space-y-6">
      <div>
        <div className="cp-eyebrow text-indigo-600">Decision trail</div>
        <h2 className="mt-1 text-xl font-semibold tracking-[-0.025em] text-slate-950">
          Revision history
        </h2>
        <p className="mt-1.5 max-w-3xl text-sm leading-5 text-slate-500">
          Every refinement creates an immutable revision. Compare changes, review what was
          sacrificed and track approval status.
        </p>
      </div>

      <Panel className="p-5">
        <SectionHeading
          eyebrow="Governance"
          icon={
            revision.approved ? (
              <CheckCircle2 className="h-4 w-4" />
            ) : (
              <Clock3 className="h-4 w-4" />
            )
          }
          iconWrapClassName={
            revision.approved
              ? 'border-emerald-200 bg-emerald-50 text-emerald-600'
              : 'border-slate-200 bg-slate-50 text-slate-500'
          }
          title="Approval status"
          actions={
            <StatusTag tone={revision.approved ? 'success' : 'neutral'}>
              {revision.approved ? 'Approved' : 'Draft'}
            </StatusTag>
          }
        />
        <div className="mt-3 rounded-lg border border-slate-200/80 bg-slate-50/60 px-4 py-3 text-sm leading-6 text-slate-700">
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
              Revision v{revision.version} is a draft. Use “Approve plan” above to confirm the
              current allocation.
            </>
          )}
        </div>
      </Panel>

      {previous && currentSummary ? (
        <Panel className="p-5">
          <SectionHeading
            eyebrow="Comparison"
            icon={<GitCompareArrows className="h-4 w-4" />}
            title={`What changed from v${previous.version} to v${currentSummary.version}`}
            description={givenUp.summary}
          />
          <div className="mt-4">
            <RevisionDiff previous={previous} current={currentSummary} />
          </div>

          <div className="mt-5 grid gap-4 border-t border-slate-100 pt-4 md:grid-cols-2">
            <div>
              <h3 className="cp-eyebrow text-slate-500">
                Dropped in this revision ({givenUp.dropped_count})
              </h3>
              {givenUp.dropped_creators.length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">No creators were dropped.</p>
              ) : (
                <>
                  <ul className="mt-2.5 divide-y divide-rose-100 overflow-hidden rounded-lg border border-rose-200/80 bg-rose-50/30">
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
                          <span className="tabular-nums">{formatInr(Number(item.allocation_inr))}</span>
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
              <h3 className="cp-eyebrow text-slate-500">
                Added in this revision ({givenUp.added_count})
              </h3>
              {givenUp.added_creators.length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">No creators were added.</p>
              ) : (
                <>
                  <ul className="mt-2.5 divide-y divide-emerald-100 overflow-hidden rounded-lg border border-emerald-200/80 bg-emerald-50/30">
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
                          <span className="tabular-nums">{formatInr(Number(item.allocation_inr))}</span>
                        </span>
                      </li>
                    ))}
                  </ul>
                  {givenUp.added_count > givenUp.added_creators.length && (
                    <p className="mt-2 text-xs text-slate-500">
                      Showing {givenUp.added_creators.length} example IDs of{' '}
                      {givenUp.added_count} added creators.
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
            eyebrow="Comparison"
            icon={<GitCompareArrows className="h-4 w-4" />}
            title="Initial allocation"
            description={givenUp.summary}
          />
          <p className="mt-3 rounded-lg border border-slate-200/80 bg-slate-50/60 px-4 py-3 text-sm leading-6 text-slate-600">
            Refine the plan above (for example, reduce the budget to ₹6 lakh) to create a second
            revision with a full before-and-after comparison.
          </p>
        </Panel>
      )}

      <Panel className="p-5">
        <SectionHeading
          eyebrow="Opportunity cost"
          icon={<History className="h-4 w-4" />}
          title="What was given up?"
          description="Top alternatives left out of the current allocation and their opportunity cost."
        />
        {givenUp.opportunity_cost.length === 0 ? (
          <div className="mt-4">
            <EmptyState
              title="No unselected alternatives"
              description="All catalog creators are selected in this revision."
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
                <div className="text-xs leading-5 text-slate-500 sm:text-right">
                  <span className="tabular-nums text-slate-700">
                    {formatViews(item.predicted_views)}
                  </span>{' '}
                  predicted views ·{' '}
                  <span className="tabular-nums text-slate-700">
                    {formatInr(item.simulated_price_inr)}
                  </span>{' '}
                  SIMULATED — {item.why}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <Panel className="overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-4">
          <SectionHeading
            eyebrow="Archive"
            icon={<History className="h-4 w-4" />}
            title="All revisions"
            description={`${summaries.length} revision${summaries.length === 1 ? '' : 's'} recorded for this campaign.`}
          />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/80">
                <th className="cp-eyebrow px-5 py-2.5 font-semibold text-slate-500">Version</th>
                <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">Budget</th>
                <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">Allocated</th>
                <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">Creators</th>
                <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">
                  Predicted views
                </th>
                <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">Status</th>
                <th className="cp-eyebrow px-5 py-2.5 font-semibold text-slate-500">
                  What changed
                </th>
              </tr>
            </thead>
            <tbody>
              {summaries.map((item) => {
                const isCurrent = item.revision_id === revision.revision_id
                return (
                  <tr
                    key={item.revision_id}
                    className={`border-b border-slate-100 align-top transition-colors last:border-b-0 ${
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
                      {formatInr(item.allocated_inr)}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-700">
                      {item.selected_creator_ids.length}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-700">
                      {formatViews(item.predicted_total_views)}
                    </td>
                    <td className="px-4 py-3">
                      <StatusTag tone={item.approved ? 'success' : 'neutral'}>
                        {item.approved ? 'approved' : 'draft'}
                      </StatusTag>
                    </td>
                    <td className="max-w-xs px-5 py-3 text-xs leading-5 text-slate-600">
                      {item.change_summary}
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
