import { Minus, ShieldAlert, TrendingDown, TrendingUp } from 'lucide-react'
import { formatViews } from '../api'
import type { CampaignOut } from '../types'
import { AGENTS } from './agentMeta'
import { EmptyState, Panel, SectionHeading, StatusTag } from './ui'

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
    return <TrendingDown className="h-3.5 w-3.5 text-red-600" aria-hidden="true" />
  }
  return <Minus className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
}

export function IntelligenceTab({ campaign }: { campaign: CampaignOut }) {
  const revision = campaign.current_revision
  const intel = campaign.agents.influencer_intel
  const trend = campaign.agents.trend_scout
  const auditor = campaign.agents.campaign_auditor
  const featureNotes = asStringList(intel.feature_notes)
  const caveats = revision.items[0]?.prediction.caveats ?? []
  const selectedItems = revision.items.filter((item) => item.selected)
  const IntelIcon = AGENTS.intel.icon
  const TrendIcon = AGENTS.trend.icon
  const AuditorIcon = AGENTS.auditor.icon

  return (
    <div className="cp-fade-in space-y-6">
      <div>
        <div className="cp-eyebrow text-indigo-600">Evidence room</div>
        <h2 className="mt-1 text-xl font-semibold tracking-[-0.025em] text-slate-950">
          Intelligence
        </h2>
        <p className="mt-1.5 max-w-3xl text-sm leading-5 text-slate-500">
          Evidence from Influencer Intel, Trend Scout and Campaign Auditor. Numerical predictions
          and allocations come from Python and the trained model, not generated text.
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          <span className="inline-flex items-center gap-2 rounded-lg border border-indigo-200/80 bg-indigo-50/70 px-2.5 py-1.5 text-xs font-medium text-indigo-900">
            <IntelIcon className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
            Influencer Intel
          </span>
          <span className="inline-flex items-center gap-2 rounded-lg border border-teal-200/80 bg-teal-50/70 px-2.5 py-1.5 text-xs font-medium text-teal-900">
            <TrendIcon className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
            Trend Scout
          </span>
          <span className="inline-flex items-center gap-2 rounded-lg border border-amber-200/80 bg-amber-50/70 px-2.5 py-1.5 text-xs font-medium text-amber-900">
            <AuditorIcon className="h-3.5 w-3.5 text-amber-700" aria-hidden="true" />
            Campaign Auditor
          </span>
        </div>
      </div>

      <Panel className="overflow-hidden">
        <div className="h-1 w-full bg-indigo-500" aria-hidden="true" />
        <div className="p-5">
          <SectionHeading
            eyebrow="Core agent"
            icon={<IntelIcon className="h-4 w-4" />}
            iconWrapClassName="border-indigo-200 bg-indigo-50 text-indigo-600"
            title="Influencer Intel"
            description="Trained model outputs on an approximate day-7 proxy, with split-conformal intervals."
            actions={
              <StatusTag tone={asString(intel.predictor_mode) === 'dummy' ? 'danger' : 'accent'}>
                {asString(intel.prediction_label, revision.prediction_label)}
              </StatusTag>
            }
          />
          <dl className="mt-4 grid gap-4 rounded-xl border border-indigo-100/80 bg-indigo-50/30 p-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <dt className="cp-eyebrow text-slate-500">Target</dt>
              <dd className="mt-1.5 text-slate-800">
                {asString(intel.target_label, 'APPROXIMATE DAY-7 PROXY')}
              </dd>
            </div>
            <div>
              <dt className="cp-eyebrow text-slate-500">As of</dt>
              <dd className="mt-1.5 text-slate-800">
                {asString(intel.as_of_date, campaign.as_of_date)}
              </dd>
            </div>
            <div>
              <dt className="cp-eyebrow text-slate-500">Selected creators</dt>
              <dd className="mt-1.5 text-slate-800">{selectedItems.length}</dd>
            </div>
            <div>
              <dt className="cp-eyebrow text-slate-500">Sufficient history</dt>
              <dd className="mt-1.5 text-slate-800">
                {asNumber(intel.selected_with_sufficient_history)} with ≥3 earlier outcomes ·{' '}
                {asNumber(intel.selected_with_insufficient_history)} insufficient
              </dd>
            </div>
          </dl>

          <p className="mt-3 text-xs leading-5 text-slate-500">
            Rising-creator review signal: {asString(intel.rising_creator_rule)} Selected creators
            marked: {asNumber(intel.selected_rising_creators)}.
          </p>

          <div className="mt-4 grid gap-5 border-t border-slate-100 pt-4 md:grid-cols-2">
            <div>
              <h3 className="cp-eyebrow text-slate-500">Feature and method notes</h3>
              <ul className="mt-2 list-disc space-y-1 pl-4 text-sm leading-6 text-slate-600">
                {featureNotes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>
            <div>
              <h3 className="cp-eyebrow text-slate-500">Model limitations</h3>
              <ul className="mt-2 list-disc space-y-1 pl-4 text-sm leading-6 text-amber-800">
                {caveats.map((caveat) => (
                  <li key={caveat}>{caveat}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </Panel>

      <Panel className="overflow-hidden">
        <div className="h-1 w-full bg-teal-500" aria-hidden="true" />
        <div className="p-5">
          <SectionHeading
            eyebrow="Core agent"
            icon={<TrendIcon className="h-4 w-4" />}
            iconWrapClassName="border-teal-200 bg-teal-50 text-teal-700"
            title="Trend Scout"
            description={asString(trend.proxy_note)}
            actions={<StatusTag tone="neutral">{asString(trend.source)}</StatusTag>}
          />
          {asStringList(trend.warnings).length > 0 && (
            <ul className="mt-3 list-disc pl-4 text-sm text-amber-800">
              {asStringList(trend.warnings).map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          )}
          <p className="mt-3 text-xs leading-5 text-slate-500">
            Forecast window {trend.forecast_window_start} to {trend.forecast_window_end} (
            {trend.forecast_horizon_days}-day horizon). {asString(trend.weight_assumption)}
          </p>
          {trend.backtest_summary && (
            <div className="mt-4 rounded-xl border border-teal-100 bg-teal-50/40 p-4 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-semibold text-slate-950">
                  Rolling-origin 14-day backtest vs naive last-14-days baseline
                </h3>
                <StatusTag tone="neutral">
                  {trend.backtest_summary.window_count_total} windows ·{' '}
                  {trend.backtest_summary.topic_count} topics
                </StatusTag>
              </div>
              <dl className="mt-3 grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                <div>
                  <dt className="cp-eyebrow text-slate-500">Model MAE (log1p)</dt>
                  <dd className="mt-1 font-semibold tabular-nums text-slate-900">
                    {trend.backtest_summary.mean_model_mae_log1p.toFixed(4)}
                  </dd>
                </div>
                <div>
                  <dt className="cp-eyebrow text-slate-500">Naive MAE (log1p)</dt>
                  <dd className="mt-1 font-semibold tabular-nums text-slate-900">
                    {trend.backtest_summary.mean_naive_mae_log1p.toFixed(4)}
                  </dd>
                </div>
                <div>
                  <dt className="cp-eyebrow text-slate-500">Model RMSE (log1p)</dt>
                  <dd className="mt-1 font-semibold tabular-nums text-slate-900">
                    {trend.backtest_summary.mean_model_rmse_log1p.toFixed(4)}
                  </dd>
                </div>
                <div>
                  <dt className="cp-eyebrow text-slate-500">Naive RMSE (log1p)</dt>
                  <dd className="mt-1 font-semibold tabular-nums text-slate-900">
                    {trend.backtest_summary.mean_naive_rmse_log1p.toFixed(4)}
                  </dd>
                </div>
              </dl>
              <p className="mt-2 text-xs leading-5 text-slate-600">
                Model lower-error wins: {trend.backtest_summary.model_wins} · naive wins:{' '}
                {trend.backtest_summary.naive_wins}. Lower error is better.{' '}
                {trend.backtest_summary.note}
              </p>
            </div>
          )}
          {trend.topics.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                title="No trend topics available"
                description="The trend snapshot could not be loaded; signals are treated as neutral."
              />
            </div>
          ) : (
            <div className="mt-4 overflow-x-auto rounded-lg border border-slate-200/80">
              <table className="w-full min-w-[780px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/80">
                    <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">Topic</th>
                    <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">
                      14-day forecast
                    </th>
                    <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">
                      Last 14-day mean
                    </th>
                    <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">
                      Next 14-day forecast
                    </th>
                    <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">
                      Backtest MAE (log1p)
                    </th>
                    <th className="cp-eyebrow px-4 py-2.5 font-semibold text-slate-500">
                      Method note
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {trend.topics.map((topic) => (
                    <tr
                      key={topic.topic_key}
                      className="border-b border-slate-100 transition-colors last:border-b-0 hover:bg-slate-50/60"
                    >
                      <td className="px-4 py-3 align-top font-medium text-slate-950">
                        {topic.topic_label}
                      </td>
                      <td className="px-4 py-3 align-top">
                        <div className="flex items-center gap-1.5">
                          <DirectionIcon direction={topic.direction} />
                          <span className="font-medium text-slate-900">
                            {topic.direction === 'not_enough_data'
                              ? `not enough data${topic.median_daily_views != null ? ` (median ${formatViews(topic.median_daily_views)}/day)` : ''}`
                              : topic.topic_key === 'other'
                                ? 'no trend effect (weight 1.0)'
                                : `${topic.direction} ${topic.growth_pct_14d >= 0 ? '+' : ''}${topic.growth_pct_14d}%`}
                          </span>
                        </div>
                      </td>
                      <td className="px-4 py-3 align-top tabular-nums text-slate-700">
                        {formatViews(topic.last14_mean_views)}
                      </td>
                      <td className="px-4 py-3 align-top tabular-nums text-slate-700">
                        {topic.next14_mean_views_forecast !== null
                          ? formatViews(topic.next14_mean_views_forecast)
                          : 'Unavailable'}
                      </td>
                      <td className="px-4 py-3 align-top text-xs leading-5 tabular-nums text-slate-600">
                        {topic.backtest ? (
                          <>
                            <div>model {topic.backtest.model_mae_log1p.toFixed(4)}</div>
                            <div>naive {topic.backtest.naive_mae_log1p.toFixed(4)}</div>
                            <div className="text-slate-500">
                              {topic.backtest.model_mae_log1p <
                              topic.backtest.naive_mae_log1p
                                ? 'model lower'
                                : 'naive lower'}{' '}
                              · {topic.backtest.window_count} windows
                            </div>
                          </>
                        ) : (
                          'Unavailable'
                        )}
                      </td>
                      <td className="max-w-xs px-4 py-3 align-top text-xs leading-5 text-slate-500">
                        {topic.forecast_note}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="mt-3 text-xs leading-5 text-slate-500">
            As of {trend.as_of_date || campaign.as_of_date}. Wikipedia pageviews are an attention
            proxy only, not measured creator growth. Backtest windows end on or before the as-of
            date; model MAE and naive MAE are both shown per topic.
          </p>
        </div>
      </Panel>

      <Panel className="overflow-hidden">
        <div className="h-1 w-full bg-amber-400" aria-hidden="true" />
        <div className="p-5">
          <SectionHeading
            eyebrow="Core agent"
            icon={<AuditorIcon className="h-4 w-4" />}
            iconWrapClassName="border-amber-200 bg-amber-50 text-amber-700"
            title="Campaign Auditor"
            description={asString(auditor.assessment_note)}
            actions={
              <StatusTag tone={auditor.flagged_creators.length > 0 ? 'warning' : 'neutral'}>
                {auditor.flagged_creators.length} flagged for review
              </StatusTag>
            }
          />
          {asString(auditor.disagreement_rule) && (
            <p className="mt-3 rounded-lg border border-amber-200/80 bg-amber-50/50 px-3.5 py-2.5 text-xs leading-5 text-amber-950">
              <span className="font-semibold">Disagreement rule.</span>{' '}
              {asString(auditor.disagreement_rule)}
            </p>
          )}
          {auditor.flagged_creators.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                title="No unusual-pattern flags in the current catalog"
                description="No creator required human review under the current checks."
              />
            </div>
          ) : (
            <div className="mt-4 divide-y divide-slate-200/80 rounded-lg border border-slate-200/80 bg-amber-50/20 px-4">
              {auditor.flagged_creators.map((item) => (
                <div
                  key={item.creator_id}
                  className="flex flex-wrap items-start justify-between gap-3 py-3.5"
                >
                  <div className="min-w-0">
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
                          ? 'Rising topic + review flag · ₹0 hold'
                          : 'Human review'}
                      </StatusTag>
                    </div>
                    <ul className="mt-2 list-disc space-y-1 pl-4 text-xs leading-5 text-amber-800">
                      {item.flags.map((flag) => (
                        <li key={flag}>{flag}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              ))}
            </div>
          )}

          {auditor.conflict_resolutions.length > 0 && (
            <div className="mt-4 border-t border-slate-100 pt-4">
              <h3 className="cp-eyebrow text-slate-500">₹0 conflict holds</h3>
              <ul className="mt-2 space-y-2 text-sm text-slate-700">
                {auditor.conflict_resolutions.map((conflict) => (
                  <li
                    key={String(conflict.creator_id)}
                    className="rounded-lg border border-amber-200/70 bg-amber-50/40 px-3.5 py-2.5 leading-5"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-slate-950">
                        {String(conflict.creator_id)}
                      </span>
                      <StatusTag tone={conflict.override_applied ? 'accent' : 'warning'}>
                        {conflict.override_applied ? 'Override applied · eligible' : 'Held · ₹0 cap'}
                      </StatusTag>
                      <span className="text-xs text-amber-900">
                        {conflict.override_applied ? 'original hold cap ₹' : 'effective cap ₹'}
                        {Number(
                          (conflict.override_applied
                            ? conflict.spend_cap_inr
                            : (conflict.effective_spend_cap_inr ?? conflict.spend_cap_inr)) ?? 0,
                        ).toLocaleString('en-IN')}
                      </span>
                    </div>
                    <p className="mt-1 text-xs leading-5 text-amber-900">
                      {String(conflict.message ?? 'Verify before paying.')}
                    </p>
                    {conflict.evidence.length > 0 && (
                      <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-900">
                        {conflict.evidence.map((evidence) => (
                          <li key={evidence}>{evidence}</li>
                        ))}
                      </ul>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </Panel>
    </div>
  )
}
