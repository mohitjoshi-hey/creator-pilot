import { formatInr, formatNumber } from '../api'
import type { AgentEffectOut, CreatorPlanItem } from '../types'
import {
  agentInputLabel,
  featureLabel,
  flagSummary,
  plainLanguage,
} from '../lib/copy'

export function CreatorDetails({
  item,
  affectedEffects,
  disagreementRule,
  needsReview,
}: {
  item: CreatorPlanItem
  affectedEffects: AgentEffectOut[]
  disagreementRule: string
  needsReview: boolean
}) {
  const metrics = item.auditor.metrics ?? {}
  const hasTechnicalMetrics =
    metrics.median_growth_ratio_d0_to_d6 !== undefined ||
    metrics.max_day_over_day_jump !== undefined ||
    metrics.median_day_completeness_0_to_6 !== undefined
  const completeness = Math.round((item.auditor.data_completeness ?? 0) * 100)

  return (
    <div className="mt-5 grid gap-x-8 gap-y-6 lg:grid-cols-2">
      <section className="min-w-0">
        <h3 className="text-xs font-medium text-slate-500">Why this creator</h3>
        <p className="mt-2 text-sm leading-5 text-slate-700">
          {plainLanguage(item.status_reason)}
        </p>

        <div className="mt-4 border-t border-slate-200 pt-3.5">
          <h3 className="text-xs font-medium text-slate-500">Historical comparison</h3>
          <p className="mt-1.5 text-sm leading-5 text-slate-700">
            {plainLanguage(item.history.comparison)}
          </p>
        </div>

        <div className="mt-4 border-t border-slate-200 pt-3.5">
          <h3 className="text-xs font-medium text-slate-500">What influenced the estimate</h3>
          <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-slate-600">
            {item.prediction.feature_explanations.map((feature) => (
              <li key={feature.feature}>
                {featureLabel(feature.feature)}: {String(feature.value)}
                {feature.contribution !== null ? ` (contribution ${feature.contribution})` : ''}
              </li>
            ))}
          </ul>
          {item.prediction.caveats.length > 0 && (
            <ul className="mt-2 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-800">
              {item.prediction.caveats.map((caveat) => (
                <li key={caveat}>{plainLanguage(caveat)}</li>
              ))}
            </ul>
          )}
        </div>

        <div className="mt-4 border-t border-slate-200 pt-3.5">
          <h3 className="text-xs font-medium text-slate-500">Recommendation summary</h3>
          <dl className="mt-2 space-y-2 text-sm">
            <div>
              <dt className="text-xs text-slate-500">Why this creator</dt>
              <dd className="mt-0.5 leading-5 text-slate-700">
                {plainLanguage(item.recommendation.why)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Estimated 80% range</dt>
              <dd className="mt-0.5 leading-5 text-slate-700">
                {plainLanguage(item.recommendation.predicted_range_text)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Earlier posts available</dt>
              <dd className="mt-0.5 leading-5 text-slate-700">
                {plainLanguage(item.recommendation.earlier_posts_note)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Main risk</dt>
              <dd className="mt-0.5 leading-5 text-slate-700">
                {plainLanguage(item.recommendation.main_risk)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">What would prove it wrong</dt>
              <dd className="mt-0.5 leading-5 text-slate-700">
                {plainLanguage(item.recommendation.what_would_prove_it_wrong)}
              </dd>
            </div>
          </dl>
        </div>
      </section>

      <section className="min-w-0">
        <h3 className="text-xs font-medium text-slate-500">Quality review</h3>
        <p className="mt-2 text-sm leading-5 text-slate-700">
          {plainLanguage(item.auditor.assessment)}
        </p>
        <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-slate-600">
          {item.auditor.brand_relevance_reasons.map((reason) => (
            <li key={reason}>{plainLanguage(reason)}</li>
          ))}
          <li>Data completeness {completeness}%.</li>
          {item.auditor.flags.map((flag) => (
            <li key={flag} className="text-amber-800">
              {flagSummary(flag)}
            </li>
          ))}
        </ul>
        {item.auditor.data_completeness_note && (
          <p className="mt-1.5 text-xs leading-5 text-slate-500">
            {plainLanguage(item.auditor.data_completeness_note)}
          </p>
        )}
        {hasTechnicalMetrics && (
          <details className="mt-2 text-xs leading-5 text-slate-600">
            <summary className="cursor-pointer font-medium text-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50">
              Technical review detail
            </summary>
            <dl className="mt-2 space-y-1">
              {metrics.median_growth_ratio_d0_to_d6 !== undefined && (
                <div className="flex flex-wrap justify-between gap-2">
                  <dt>Day-6 vs day-0 view ratio</dt>
                  <dd className="tabular-nums text-slate-800">
                    {formatNumber(metrics.median_growth_ratio_d0_to_d6, 1)}x
                  </dd>
                </div>
              )}
              {metrics.max_day_over_day_jump !== undefined && (
                <div className="flex flex-wrap justify-between gap-2">
                  <dt>Largest day-over-day jump</dt>
                  <dd className="tabular-nums text-slate-800">
                    {formatNumber(metrics.max_day_over_day_jump, 1)}x
                  </dd>
                </div>
              )}
              {typeof metrics.median_day_completeness_0_to_6 === 'number' && (
                <div className="flex flex-wrap justify-between gap-2">
                  <dt>Days 0–6 with an observation</dt>
                  <dd className="tabular-nums text-slate-800">
                    {Math.round(metrics.median_day_completeness_0_to_6 * 100)}%
                  </dd>
                </div>
              )}
              {metrics.test_window_videos !== undefined && (
                <div className="flex flex-wrap justify-between gap-2">
                  <dt>Test-window videos</dt>
                  <dd className="tabular-nums text-slate-800">
                    {formatNumber(metrics.test_window_videos, 0)}
                  </dd>
                </div>
              )}
            </dl>
          </details>
        )}

        <div className="mt-4 border-t border-slate-200 pt-3.5">
          <h3 className="text-xs font-medium text-slate-500">Topic context</h3>
          <p className="mt-1.5 text-sm leading-5 text-slate-700">
            {item.trend.direction === 'not_enough_data'
              ? `${item.trend.topic_label}: not enough data for a topic signal`
              : item.trend.matched
                ? `${item.trend.topic_label}: ${item.trend.direction} (${item.trend.growth_pct_14d >= 0 ? '+' : ''}${item.trend.growth_pct_14d}% 14-day signal)`
                : 'No direct topic match; topic context only.'}
          </p>
          <p className="mt-1 text-xs leading-5 text-slate-500">
            {plainLanguage(item.trend.note)} {plainLanguage(item.trend.forecast_note)}
          </p>
          {item.trend.matched && (
            <p className="mt-1.5 text-xs leading-5 text-slate-600">
              Planning priority adjustment{' '}
              <span className="font-semibold tabular-nums text-slate-900">
                {item.trend_priority_multiplier.toFixed(2)}
              </span>{' '}
              (bounded ±10% planning assumption, not a views estimate; displayed views are
              unchanged).
            </p>
          )}
          {item.trend.go_live_warning && (
            <p className="mt-1.5 border-l-2 border-amber-400 pl-3 text-xs leading-5 text-amber-900">
              {plainLanguage(item.trend.go_live_warning)}
            </p>
          )}
        </div>

        <div className="mt-4 border-t border-slate-200 pt-3.5">
          <h3 className="text-xs font-medium text-slate-500">Emerging creator review</h3>
          <p className="mt-1.5 text-sm leading-5 text-slate-700">
            {plainLanguage(item.rising_creator.note)}
          </p>
        </div>

        {(affectedEffects.length > 0 || item.conflict.active || needsReview) && (
          <div className="mt-4 border-t border-slate-200 pt-3.5">
            <h3 className="text-xs font-medium text-slate-500">Agent effects and disagreements</h3>
            {affectedEffects.length > 0 ? (
              <ul className="mt-2 space-y-3 text-sm leading-5 text-slate-700">
                {affectedEffects.map((effect) => {
                  const change = effect.allocation_changes.find(
                    (entry) => entry.creator_id === item.creator_id,
                  )
                  return (
                    <li
                      key={effect.agent}
                      className="border-b border-slate-200 pb-3 last:border-b-0 last:pb-0"
                    >
                      <div className="font-medium text-slate-900">
                        {agentInputLabel(effect.agent)}
                      </div>
                      <p className="mt-0.5 text-xs leading-5 text-slate-600">
                        {plainLanguage(effect.summary)}
                      </p>
                      <p className="mt-0.5 text-xs leading-5 text-slate-500">
                        Without this input: {plainLanguage(effect.without_agent_assumption)}
                      </p>
                      {change && (
                        <p className="mt-0.5 text-xs tabular-nums text-slate-700">
                          Allocation with this input {formatInr(change.with_agent_inr)} → without it{' '}
                          {formatInr(change.without_agent_inr)} (SIMULATED)
                        </p>
                      )}
                      {effect.creators_added_without_agent.includes(item.creator_id) && (
                        <p className="mt-0.5 text-xs text-slate-600">
                          Would be added to the plan without this input.
                        </p>
                      )}
                      {effect.creators_dropped_without_agent.includes(item.creator_id) && (
                        <p className="mt-0.5 text-xs text-slate-600">
                          Would drop out of the plan without this input.
                        </p>
                      )}
                    </li>
                  )
                })}
              </ul>
            ) : (
              <p className="mt-2 text-xs leading-5 text-slate-600">
                No other agent comparison changes this pick.
              </p>
            )}
            {item.conflict.active && (
              <div className="mt-3 text-xs leading-5 text-amber-900">
                <div className="font-medium">Why the agents disagree on this pick</div>
                <p className="mt-1">{plainLanguage(disagreementRule || item.conflict.rule || '')}</p>
                {item.conflict.evidence.length > 0 && (
                  <ul className="mt-1.5 list-disc space-y-0.5 pl-4">
                    {item.conflict.evidence.map((evidence) => (
                      <li key={evidence}>{plainLanguage(evidence)}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            {needsReview && !item.conflict.active && (
              <p className="mt-2 text-xs leading-5 text-slate-600">
                Quality review flag only: a prompt for human review, not an accusation.
              </p>
            )}
          </div>
        )}
      </section>
    </div>
  )
}
