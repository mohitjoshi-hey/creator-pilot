import {
  ChartNoAxesCombined,
  Minus,
  TrendingDown,
  TrendingUp,
} from 'lucide-react'
import { formatViews } from '../api'
import type { CampaignOut } from '../types'
import { TOPIC_DISCLOSURE, plainLanguage, timingStatusLabel } from '../lib/copy'
import { asStringList } from '../lib/objectValues'
import { EmptyState, Panel, SectionHeading, StatusTag, TabPanel } from './ui'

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

export function TopicsPanel({ campaign }: { campaign: CampaignOut }) {
  const revision = campaign.current_revision
  const trend = campaign.agents.trend_scout
  const backtest = trend.backtest_summary

  return (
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
  )
}
