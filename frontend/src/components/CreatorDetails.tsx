import { formatInr } from '../api'
import type { AgentEffectOut, CreatorPlanItem } from '../types'
import { agentInputLabel, featureLabel, plainLanguage } from '../lib/copy'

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
  return (
        <div
          id={`creator-details-${item.creator_id}`}
          className="mx-4 mb-4 grid gap-4 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm sm:mx-5 md:grid-cols-2"
        >
          <div className="rounded-md border border-slate-200 bg-white p-4">
            <div className="text-xs font-medium text-slate-500">Selection rationale</div>
            <p className="mt-2 leading-5 text-slate-700">{plainLanguage(item.status_reason)}</p>

            <div className="mt-4 border-t border-slate-100 pt-3.5">
              <div className="text-xs font-medium text-slate-500">Historical comparison</div>
              <p className="mt-1.5 leading-5 text-slate-700">
                {plainLanguage(item.history.comparison)}
              </p>
            </div>
            <div className="mt-3.5">
              <div className="text-xs font-medium text-slate-500">What influenced the estimate</div>
              <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-slate-600">
                {item.prediction.feature_explanations.map((feature) => (
                  <li key={feature.feature}>
                    {featureLabel(feature.feature)}: {String(feature.value)}
                    {feature.contribution !== null
                      ? ` (contribution ${feature.contribution})`
                      : ''}
                  </li>
                ))}
              </ul>
            </div>
            {item.prediction.caveats.length > 0 && (
              <ul className="mt-2.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-800">
                {item.prediction.caveats.map((caveat) => (
                  <li key={caveat}>{plainLanguage(caveat)}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-md border border-slate-200 bg-white p-4">
            <div className="text-xs font-medium text-slate-500">Quality review</div>
            <p className="mt-2 leading-5 text-slate-700">
              {plainLanguage(item.auditor.assessment)}
            </p>
            <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-slate-600">
              {item.auditor.brand_relevance_reasons.map((reason) => (
                <li key={reason}>{plainLanguage(reason)}</li>
              ))}
              {item.auditor.data_completeness_note && (
                <li>
                  Data completeness {Math.round((item.auditor.data_completeness ?? 0) * 100)}%:{' '}
                  {plainLanguage(item.auditor.data_completeness_note)}
                </li>
              )}
              {item.auditor.flags.map((flag) => (
                <li key={flag} className="text-amber-800">
                  {plainLanguage(flag)}
                </li>
              ))}
            </ul>

            <div className="mt-4 border-t border-slate-100 pt-3.5">
              <div className="text-xs font-medium text-slate-500">Topic context</div>
              <p className="mt-1.5 leading-5 text-slate-700">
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
                  (bounded ±10% planning assumption, not a views estimate; displayed views
                  are unchanged).
                </p>
              )}
              {item.trend.go_live_warning && (
                <p className="mt-1.5 rounded border border-amber-200 bg-amber-50 px-2.5 py-2 text-xs leading-5 text-amber-900">
                  {plainLanguage(item.trend.go_live_warning)}
                </p>
              )}
            </div>

            <div className="mt-4 border-t border-slate-100 pt-3.5">
              <div className="text-xs font-medium text-slate-500">Emerging creator review</div>
              <p className="mt-1.5 leading-5 text-slate-700">
                {plainLanguage(item.rising_creator.note)}
              </p>
            </div>
          </div>

          {(affectedEffects.length > 0 || item.conflict.active || needsReview) && (
            <div className="rounded-md border border-slate-200 bg-white p-4 md:col-span-2">
              <div className="text-xs font-medium text-slate-500">
                Agent effects and disagreements
              </div>
              {affectedEffects.length > 0 ? (
                <ul className="mt-2 space-y-2.5 text-sm leading-5 text-slate-700">
                  {affectedEffects.map((effect) => {
                    const change = effect.allocation_changes.find(
                      (entry) => entry.creator_id === item.creator_id,
                    )
                    return (
                      <li key={effect.agent} className="border-b border-slate-100 pb-2.5 last:border-b-0 last:pb-0">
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
                            Allocation with this input {formatInr(change.with_agent_inr)} → without
                            it {formatInr(change.without_agent_inr)} (SIMULATED)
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
                <div className="mt-3 border-t border-amber-200 pt-3 text-xs leading-5 text-amber-950">
                  <div className="font-medium">Why the agents disagree on this pick</div>
                  <p className="mt-1">
                    {plainLanguage(disagreementRule || item.conflict.rule || '')}
                  </p>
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

          <div className="rounded-md border border-slate-200 bg-white p-4 md:col-span-2">
            <div className="text-xs font-medium text-slate-500">Recommendation summary</div>
            <dl className="mt-3 grid gap-3 text-sm md:grid-cols-2">
              <div>
                <dt className="text-xs text-slate-500">Why this creator</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {plainLanguage(item.recommendation.why)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Estimated 80% range</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {plainLanguage(item.recommendation.predicted_range_text)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Earlier posts available</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {plainLanguage(item.recommendation.earlier_posts_note)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Main risk</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {plainLanguage(item.recommendation.main_risk)}
                </dd>
              </div>
              <div className="md:col-span-2">
                <dt className="text-xs text-slate-500">What would prove it wrong</dt>
                <dd className="mt-1 leading-5 text-slate-700">
                  {plainLanguage(item.recommendation.what_would_prove_it_wrong)}
                </dd>
              </div>
            </dl>
          </div>
        </div>
  )
}
