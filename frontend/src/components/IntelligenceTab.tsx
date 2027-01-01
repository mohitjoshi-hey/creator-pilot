import { useState } from 'react'
import { ChartNoAxesCombined, Minus, ShieldAlert, Target, TrendingDown, TrendingUp } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { CampaignOut } from '../types'
import {
  ESTIMATE_DISCLOSURE,
  REVIEW_DISCLOSURE,
  TOPIC_DISCLOSURE,
  agentInputLabel,
  estimateMethodNote,
  estimateTitle,
  plainLanguage,
  timingStatusLabel,
} from '../lib/copy'
import { EstimatedViewsChart } from './PlanPerformance'
import {
  Alert,
  Button,
  EmptyState,
  Panel,
  SectionHeading,
  StatusTag,
  TabList,
  TabPanel,
} from './ui'

type InsightsTabId = 'performance' | 'topic_trends' | 'review_flags'

function asString(value: unknown, fallback = ''): string {
  return typeof value === 'string' ? value : fallback
}

function asNumber(value: unknown): number {
  return typeof value === 'number' ? value : 0
}

function asStringList(value: unknown): string[] {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === 'string') : []
}

function DirectionIcon({ direction }: { direction: string }) {
  if (direction === 'rising') {
    return <TrendingUp className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
  }
  if (direction === 'declining') {
    return <TrendingDown className="h-3.5 w-3.5 text-rose-600" aria-hidden="true" />
  }
  return <Minus className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
}

function timingTone(status: string): 'accent' | 'warning' | 'neutral' {
  if (status === 'rising_into_go_live') return 'accent'
  if (
    status === 'stable_into_go_live' ||
    status === 'not_enough_data' ||
    status === 'not_applicable' ||
    status === 'beyond_horizon' ||
    status === 'before_as_of'
  ) {
    return 'neutral'
  }
  return 'warning'
}

export function InsightsContent({
  campaign,
  onOpenCreators,
}: {
  campaign: CampaignOut
  onOpenCreators: () => void
}) {
  const revision = campaign.current_revision
  const intel = campaign.agents.influencer_intel
  const trend = campaign.agents.trend_scout
  const auditor = campaign.agents.campaign_auditor
  const featureNotes = asStringList(intel.feature_notes)
  const caveats = revision.items[0]?.prediction.caveats ?? []
  const selectedItems = revision.items.filter((item) => item.selected)
  const selectedSufficient = selectedItems.filter((item) => item.history.sufficient_history).length
  const selectedInsufficient = selectedItems.length - selectedSufficient
  const dummy = campaign.predictor_mode === 'dummy'
  const backtest = trend.backtest_summary
  const heldItems = revision.items.filter((item) => item.conflict.active)
  const [tab, setTab] = useState<InsightsTabId>('performance')

  const tabs: Array<{ id: InsightsTabId; label: string; count?: number }> = [
    { id: 'performance', label: 'Performance' },
    { id: 'topic_trends', label: 'Topic trends' },
    {
      id: 'review_flags',
      label: 'Review flags',
      count: auditor.flagged_creators.length,
    },
  ]

  return (
    <div className="cp-fade-in space-y-5">
      {(heldItems.length > 0 || auditor.flagged_creators.length > 0) && (
        <Alert tone="warning" title="Payment holds and review flags">
          <div className="space-y-1 text-sm leading-5">
            {heldItems.length > 0 && (
              <p>
                <strong>{heldItems.length}</strong> creator
                {heldItems.length === 1 ? '' : 's'} on a payment hold — verify before paying:{' '}
                {heldItems.map((item) => item.creator_id).join(', ')}.
              </p>
            )}
            {auditor.flagged_creators.length > 0 && (
              <p>
                <strong>{auditor.flagged_creators.length}</strong> creator
                {auditor.flagged_creators.length === 1 ? '' : 's'} flagged for human review:{' '}
                {auditor.flagged_creators.map((item) => item.creator_id).join(', ')}.
              </p>
            )}
            <p>{REVIEW_DISCLOSURE}</p>
          </div>
        </Alert>
      )}

      <TabList
        label="Campaign insight views"
        items={tabs}
        activeId={tab}
        onChange={setTab}
        idPrefix="insights"
      />

      {tab === 'performance' && (
        <TabPanel id="insights-panel-performance" labelledBy="insights-tab-performance">
          <div className="space-y-5">
            <Panel className="p-5">
              <SectionHeading
                icon={<Target className="h-4 w-4" aria-hidden="true" />}
                title="Performance estimate"
                description={`${estimateMethodNote(campaign.predictor_mode, revision.prediction_label)} ${ESTIMATE_DISCLOSURE}`}
                actions={
                  <StatusTag tone={dummy ? 'danger' : 'accent'}>
                    {estimateTitle(campaign.predictor_mode, revision.prediction_label)}
                  </StatusTag>
                }
              />
              <dl className="mt-4 grid grid-cols-2 gap-4 border-t border-slate-100 pt-4 text-sm lg:grid-cols-4">
                <div>
                  <dt className="text-xs text-slate-500">Data as of</dt>
                  <dd className="mt-1 font-medium text-slate-900">{campaign.as_of_date}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Selected creators</dt>
                  <dd className="mt-1 font-medium text-slate-900">{selectedItems.length}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Sufficient history</dt>
                  <dd className="mt-1 font-medium text-slate-900">
                    {selectedSufficient} with ≥3 earlier outcomes
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Limited or no history</dt>
                  <dd className="mt-1 font-medium text-slate-900">
                    {selectedInsufficient} selected ·{' '}
                    {asNumber(intel.selected_rising_creators)} emerging creators flagged
                  </dd>
                </div>
              </dl>

              {(caveats.length > 0 || featureNotes.length > 0) && (
                <details className="mt-4 rounded-md border border-slate-200 bg-slate-50 px-4 py-3 text-sm">
                  <summary className="cursor-pointer text-xs font-medium text-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50">
                    Show details
                  </summary>
                  {caveats.length > 0 && (
                    <div className="mt-3">
                      <div className="text-xs font-medium text-amber-900">
                        Limitations to keep in mind
                      </div>
                      <ul className="mt-2 list-disc space-y-1 pl-4 text-xs leading-5 text-amber-950">
                        {caveats.map((caveat) => (
                          <li key={caveat}>{plainLanguage(caveat)}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {featureNotes.length > 0 && (
                    <div className="mt-3 border-t border-slate-200 pt-3">
                      <div className="text-xs font-medium text-slate-600">
                        How the estimate is calculated
                      </div>
                      <ul className="mt-2 list-disc space-y-1 pl-4 text-xs leading-5 text-slate-600">
                        {featureNotes.map((note) => (
                          <li key={note}>{plainLanguage(note)}</li>
                        ))}
                        <li>
                          Emerging-creator review signal: {asString(intel.rising_creator_rule)}{' '}
                          Selected creators marked: {asNumber(intel.selected_rising_creators)}.
                        </li>
                      </ul>
                    </div>
                  )}
                </details>
              )}
            </Panel>

            <Panel className="p-5">
              <SectionHeading
                icon={<ChartNoAxesCombined className="h-4 w-4" aria-hidden="true" />}
                title="Estimated views by creator"
                description="Point estimates with 80% prediction ranges for selected creators."
              />
              <div className="mt-4">
                <EstimatedViewsChart
                  items={revision.items}
                  predictorMode={campaign.predictor_mode}
                  predictionLabel={revision.prediction_label}
                />
              </div>
            </Panel>

            <Panel className="p-5">
              <SectionHeading
                title="What shaped this plan"
                description="Each comparison shows how the allocation would change without one input. Allocation figures are simulated estimates."
              />
              <div className="mt-4 grid gap-3 lg:grid-cols-3">
                {revision.agent_effects.map((effect) => {
                  const changesPlan =
                    effect.added_count > 0 || effect.dropped_count > 0 || effect.spend_shifted_inr > 0
                  return (
                    <div key={effect.agent} className="rounded-md border border-slate-200 p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-950">
                          {agentInputLabel(effect.agent)}
                        </span>
                        <StatusTag
                          tone={!effect.feasible ? 'warning' : changesPlan ? 'accent' : 'neutral'}
                        >
                          {!effect.feasible
                            ? 'Comparison unavailable'
                            : changesPlan
                              ? 'Shapes the plan'
                              : 'No change'}
                        </StatusTag>
                      </div>
                      <p className="mt-1.5 text-xs leading-5 text-slate-500">
                        {plainLanguage(effect.without_agent_assumption)}
                      </p>
                      <p className="mt-2 text-sm leading-5 text-slate-800">
                        {plainLanguage(effect.summary)}
                      </p>
                      {effect.allocation_changes.length > 0 && (
                        <div className="mt-3 border-t border-slate-100 pt-2">
                          <div className="text-xs font-medium text-slate-500">
                            With → without this input (simulated)
                          </div>
                          <ul className="mt-1 space-y-0.5 text-xs leading-5 text-slate-600">
                            {effect.allocation_changes.slice(0, 3).map((change) => (
                              <li
                                key={change.creator_id}
                                className="flex flex-wrap justify-between gap-2"
                              >
                                <span>{change.creator_id}</span>
                                <span className="tabular-nums">
                                  {formatInr(change.with_agent_inr)} →{' '}
                                  {formatInr(change.without_agent_inr)}
                                </span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            </Panel>

            <Panel className="p-5">
              <SectionHeading
                title="What could prove this wrong?"
                description="Evidence that would change the recommendation."
              />
              <details className="mt-3 rounded-md border border-slate-200 bg-slate-50 px-4 py-3">
                <summary className="cursor-pointer text-xs font-medium text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50">
                  Show details
                </summary>
                <ul className="mt-3 list-disc space-y-2 pl-4 text-sm leading-6 text-slate-700">
                  {revision.explanations.what_could_prove_this_wrong.map((item) => (
                    <li key={item}>{plainLanguage(item)}</li>
                  ))}
                </ul>
              </details>
            </Panel>
          </div>
        </TabPanel>
      )}

      {tab === 'topic_trends' && (
        <TabPanel id="insights-panel-topic_trends" labelledBy="insights-tab-topic_trends">
          <div className="space-y-5">
            <Panel className="p-5">
              <SectionHeading
                icon={<ChartNoAxesCombined className="h-4 w-4" aria-hidden="true" />}
                title="Emerging topic interest"
                description="Indicative topic interest based on public attention data (Wikipedia pageviews). This is a proxy, not measured creator growth."
                actions={<StatusTag tone="neutral">Indicative signal</StatusTag>}
              />
              <p className="mt-3 text-xs leading-5 text-slate-500">
                Forecast window {trend.forecast_window_start} to {trend.forecast_window_end} (
                {trend.forecast_horizon_days}-day horizon). {plainLanguage(TOPIC_DISCLOSURE)}{' '}
                {plainLanguage(trend.weight_assumption)}
              </p>
              {asStringList(trend.warnings).length > 0 && (
                <ul className="mt-3 list-disc space-y-1 pl-4 text-sm leading-5 text-amber-800">
                  {asStringList(trend.warnings).map((warning) => (
                    <li key={warning}>{plainLanguage(warning)}</li>
                  ))}
                </ul>
              )}

              {trend.topics.length === 0 ? (
                <div className="mt-4">
                  <EmptyState
                    title="No topic signals available"
                    description="The topic snapshot could not be loaded; signals are treated as neutral."
                  />
                </div>
              ) : (
                <div className="mt-4 overflow-x-auto rounded-md border border-slate-200">
                  <table className="w-full min-w-[720px] border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50">
                        <th className="px-4 py-2.5 text-xs font-medium text-slate-500">Topic</th>
                        <th className="px-4 py-2.5 text-xs font-medium text-slate-500">
                          14-day outlook
                        </th>
                        <th className="px-4 py-2.5 text-xs font-medium text-slate-500">
                          Recent attention
                        </th>
                        <th className="px-4 py-2.5 text-xs font-medium text-slate-500">
                          Next 14 days (forecast)
                        </th>
                        <th className="px-4 py-2.5 text-xs font-medium text-slate-500">Note</th>
                      </tr>
                    </thead>
                    <tbody>
                      {trend.topics.map((topic) => (
                        <tr
                          key={topic.topic_key}
                          className="border-b border-slate-100 last:border-b-0 hover:bg-slate-50/60"
                        >
                          <td className="px-4 py-3 font-medium text-slate-950">
                            {topic.topic_label}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex items-center gap-1.5">
                              <DirectionIcon direction={topic.direction} />
                              <span className="font-medium text-slate-900">
                                {topic.direction === 'not_enough_data'
                                  ? `Not enough data${topic.median_daily_views != null ? ` (median ${formatViews(topic.median_daily_views)}/day)` : ''}`
                                  : topic.topic_key === 'other'
                                    ? 'No trend effect'
                                    : `${topic.direction} ${topic.growth_pct_14d >= 0 ? '+' : ''}${topic.growth_pct_14d}%`}
                              </span>
                            </div>
                          </td>
                          <td className="px-4 py-3 tabular-nums text-slate-700">
                            {formatViews(topic.last14_mean_views)}
                          </td>
                          <td className="px-4 py-3 tabular-nums text-slate-700">
                            {topic.next14_mean_views_forecast !== null
                              ? formatViews(topic.next14_mean_views_forecast)
                              : 'Unavailable'}
                          </td>
                          <td className="max-w-xs px-4 py-3 text-xs leading-5 text-slate-500">
                            {plainLanguage(topic.forecast_note)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs leading-5 text-slate-500">
                <span>
                  Signals use information available on or before the data date (
                  {trend.as_of_date || campaign.as_of_date}).
                  {backtest &&
                    ` Backtested across ${backtest.window_count_total} windows over ${backtest.topic_count} topics; detailed metrics are on the Methodology page.`}
                </span>
              </div>
            </Panel>

            <Panel className="p-5">
              <SectionHeading
                title="Go-live timing"
                description={plainLanguage(revision.go_live.assumption_note)}
                actions={
                  <StatusTag tone={revision.go_live.source === 'assumed' ? 'warning' : 'accent'}>
                    {revision.go_live.source === 'assumed' ? 'Assumed date' : 'Manager-stated date'}
                  </StatusTag>
                }
              />
              <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-3">
                <div>
                  <dt className="text-xs text-slate-500">Go-live date</dt>
                  <dd className="mt-1 font-semibold tabular-nums text-slate-950">
                    {revision.go_live.date}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Forecast window</dt>
                  <dd className="mt-1 text-slate-800">
                    {revision.go_live.forecast_window_start} to {revision.go_live.forecast_window_end}{' '}
                    ({revision.go_live.forecast_horizon_days} days)
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-500">Date source</dt>
                  <dd className="mt-1 text-slate-800">
                    {revision.go_live.source === 'manager'
                      ? 'Stated in the brief or refinement'
                      : 'Assumed: 7 days after the data date'}
                  </dd>
                </div>
              </dl>
              <p className="mt-3 text-xs leading-5 text-slate-500">
                Topic interest only covers the forecast window after {campaign.as_of_date}.
              </p>
              {revision.go_live.timing_assessments.length > 0 && (
                <ul className="mt-4 space-y-3 border-t border-slate-100 pt-4">
                  {revision.go_live.timing_assessments.map((assessment) => (
                    <li key={assessment.topic_key} className="rounded-md border border-slate-200 p-3.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-950">
                          {assessment.topic_label}
                        </span>
                        <StatusTag tone={timingTone(assessment.timing_status)}>
                          {timingStatusLabel(assessment.timing_status)}
                        </StatusTag>
                      </div>
                      {assessment.warning ? (
                        <p className="mt-1.5 text-xs leading-5 text-amber-900">
                          {plainLanguage(assessment.warning)}
                        </p>
                      ) : assessment.timing_status === 'not_enough_data' ||
                        assessment.timing_status === 'not_applicable' ? (
                        <p className="mt-1.5 text-xs leading-5 text-slate-600">
                          No timing warning applies for this topic because there is not enough data
                          or no trend effect.
                        </p>
                      ) : (
                        <p className="mt-1.5 text-xs leading-5 text-slate-600">
                          No declining-path warning applies for this topic at this go-live date.
                          This is not a guarantee of creator growth.
                        </p>
                      )}
                      {assessment.evidence.length > 0 && (
                        <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-slate-600">
                          {assessment.evidence.map((line) => (
                            <li key={line}>{plainLanguage(line)}</li>
                          ))}
                        </ul>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </TabPanel>
      )}

      {tab === 'review_flags' && (
        <TabPanel id="insights-panel-review_flags" labelledBy="insights-tab-review_flags">
          <Panel className="p-5">
            <SectionHeading
              icon={<ShieldAlert className="h-4 w-4" aria-hidden="true" />}
              title="Review signals"
              description="Unusual performance patterns are prompts for human review, never fraud accusations. A rising topic combined with a review flag places a payment hold."
              actions={
                <div className="flex flex-wrap items-center gap-2">
                  <StatusTag tone={auditor.flagged_creators.length > 0 ? 'warning' : 'neutral'}>
                    {auditor.flagged_creators.length} flagged
                  </StatusTag>
                  <Button size="sm" variant="secondary" onClick={onOpenCreators}>
                    Open creators
                  </Button>
                </div>
              }
            />
            <p className="mt-3 text-xs leading-5 text-slate-500">
              {plainLanguage(asString(auditor.assessment_note))} {REVIEW_DISCLOSURE}
            </p>

            {auditor.flagged_creators.length === 0 ? (
              <div className="mt-4">
                <EmptyState
                  title="No review flags in this plan"
                  description="No creator currently requires human review under the quality checks."
                />
              </div>
            ) : (
              <ul className="mt-4 divide-y divide-slate-100 rounded-md border border-slate-200 px-4">
                {auditor.flagged_creators.map((item) => (
                  <li key={item.creator_id} className="py-3.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-950">
                        {item.creator_id}
                      </span>
                      {item.conflict_active && (
                        <StatusTag tone="warning">
                          <ShieldAlert className="mr-1 h-3 w-3" aria-hidden="true" />
                          Verify before paying
                        </StatusTag>
                      )}
                      <StatusTag tone="neutral">
                        {item.conflict_active
                          ? 'Rising topic + review flag · payment hold'
                          : 'Human review'}
                      </StatusTag>
                    </div>
                    <ul className="mt-2 list-disc space-y-1 pl-4 text-xs leading-5 text-amber-800">
                      {item.flags.map((flag) => (
                        <li key={flag}>{plainLanguage(flag)}</li>
                      ))}
                    </ul>
                  </li>
                ))}
              </ul>
            )}

            {auditor.conflict_resolutions.length > 0 && (
              <div className="mt-5 border-t border-slate-100 pt-4">
                <h3 className="text-xs font-medium text-slate-500">Payment holds</h3>
                <ul className="mt-2 space-y-2 text-sm text-slate-700">
                  {auditor.conflict_resolutions.map((conflict) => (
                    <li
                      key={String(conflict.creator_id)}
                      className="rounded-md border border-amber-200 bg-amber-50 px-3.5 py-3 leading-5"
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium text-slate-950">
                          {String(conflict.creator_id)}
                        </span>
                        <StatusTag tone={conflict.override_applied ? 'accent' : 'warning'}>
                          {conflict.override_applied
                            ? 'Override applied · eligible'
                            : 'Held pending review'}
                        </StatusTag>
                        <span className="text-xs text-amber-900">
                          {conflict.override_applied ? 'Original hold cap ' : 'Current hold '}
                          SIMULATED{' '}
                          {formatInr(
                            Number(
                              (conflict.override_applied
                                ? conflict.spend_cap_inr
                                : (conflict.effective_spend_cap_inr ?? conflict.spend_cap_inr)) ??
                                0,
                            ),
                          )}
                        </span>
                      </div>
                      <p className="mt-1 text-xs leading-5 text-amber-900">
                        {plainLanguage(String(conflict.message ?? 'Verify before paying.'))}
                      </p>
                      {conflict.evidence.length > 0 && (
                        <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-900">
                          {conflict.evidence.map((evidence) => (
                            <li key={evidence}>{plainLanguage(evidence)}</li>
                          ))}
                        </ul>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </Panel>
        </TabPanel>
      )}
    </div>
  )
}
