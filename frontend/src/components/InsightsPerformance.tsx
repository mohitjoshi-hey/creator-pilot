import { ChartNoAxesCombined, Target } from 'lucide-react'
import { formatInr, formatNumber } from '../api'
import type { AgentEffectOut, CampaignOut } from '../types'
import {
  ESTIMATE_DISCLOSURE,
  agentInputLabel,
  estimateMethodNote,
  plainLanguage,
} from '../lib/copy'
import { asNumber, asString, asStringList } from '../lib/objectValues'
import { EstimatedViewsChart } from './PlanPerformance'
import { Panel, SectionHeading, StatusTag, TabPanel } from './ui'

function creatorCountPhrase(count: number, verb: string): string {
  return `${verb} ${formatNumber(count, 0)} creator${count === 1 ? '' : 's'}`
}

function effectLine(effect: AgentEffectOut): string {
  if (!effect.feasible) return 'Comparison unavailable.'
  const parts: string[] = []
  if (effect.added_count > 0) parts.push(creatorCountPhrase(effect.added_count, 'adds'))
  if (effect.dropped_count > 0) parts.push(creatorCountPhrase(effect.dropped_count, 'drops'))
  if (effect.spend_shifted_inr > 0) {
    parts.push(`moves ${formatInr(effect.spend_shifted_inr)}`)
  }
  return parts.length > 0 ? `${parts.join(', ')}.` : 'No change to creators or spend.'
}

export function PerformancePanel({ campaign }: { campaign: CampaignOut }) {
  const revision = campaign.current_revision
  const intel = campaign.agents.influencer_intel
  const featureNotes = asStringList(intel.feature_notes)
  const caveats = revision.items[0]?.prediction.caveats ?? []
  const selectedItems = revision.items.filter((item) => item.selected)
  const selectedSufficient = selectedItems.filter((item) => item.history.sufficient_history).length
  const selectedInsufficient = selectedItems.length - selectedSufficient
  const checks = revision.explanations.what_could_prove_this_wrong

  return (
    <TabPanel id="insights-panel-performance" labelledBy="insights-tab-performance">
      <Panel className="space-y-6 p-5 sm:p-6">
        <section>
          <SectionHeading
            icon={<Target className="h-4 w-4" aria-hidden="true" />}
            title="Performance estimate"
            description="Expected day-7 view estimates for selected creators."
          />
          <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-4 border-y border-slate-200 py-4 text-sm lg:grid-cols-4">
            <div>
              <dt className="text-xs text-slate-500">Data as of</dt>
              <dd className="mt-1 font-medium tabular-nums text-slate-900">{campaign.as_of_date}</dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Selected creators</dt>
              <dd className="mt-1 font-medium tabular-nums text-slate-900">
                {formatNumber(selectedItems.length, 0)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Sufficient history</dt>
              <dd className="mt-1 font-medium text-slate-900">
                {formatNumber(selectedSufficient, 0)} with ≥3 earlier outcomes
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Limited or no history</dt>
              <dd className="mt-1 font-medium text-slate-900">
                {formatNumber(selectedInsufficient, 0)} selected ·{' '}
                {formatNumber(asNumber(intel.selected_rising_creators), 0)} emerging creators flagged
              </dd>
            </div>
          </dl>

          {(caveats.length > 0 || featureNotes.length > 0) && (
            <details className="mt-3 text-xs leading-5 text-slate-500">
              <summary className="cursor-pointer font-medium text-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50">
                Show method and limitations
              </summary>
              <p className="mt-2">
                {estimateMethodNote(campaign.predictor_mode, revision.prediction_label)}{' '}
                {ESTIMATE_DISCLOSURE}
              </p>
              {caveats.length > 0 && (
                <div className="mt-3">
                  <div className="font-medium text-amber-900">Limitations to keep in mind</div>
                  <ul className="mt-1 list-disc space-y-1 pl-4 text-amber-950">
                    {caveats.map((caveat) => (
                      <li key={caveat}>{plainLanguage(caveat)}</li>
                    ))}
                  </ul>
                </div>
              )}
              {featureNotes.length > 0 && (
                <div className="mt-3 border-t border-slate-200 pt-3">
                  <div className="font-medium text-slate-600">How the estimate is calculated</div>
                  <ul className="mt-1 list-disc space-y-1 pl-4">
                    {featureNotes.map((note) => (
                      <li key={note}>{plainLanguage(note)}</li>
                    ))}
                    <li>
                      Emerging-creator review signal: {asString(intel.rising_creator_rule)} Selected
                      creators marked: {asNumber(intel.selected_rising_creators)}.
                    </li>
                  </ul>
                </div>
              )}
            </details>
          )}
        </section>

        <section className="border-t border-slate-200 pt-5">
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
        </section>

        <section className="border-t border-slate-200 pt-5">
          <SectionHeading
            title="What shaped this plan"
            description="How each agent changed creators or spend. Allocation figures are simulated."
          />
          <ul className="mt-2 divide-y divide-slate-100">
            {revision.agent_effects.map((effect) => {
              const changesPlan =
                effect.feasible &&
                (effect.added_count > 0 || effect.dropped_count > 0 || effect.spend_shifted_inr > 0)
              return (
                <li key={effect.agent} className="py-3">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <div className="min-w-0">
                      <span className="text-sm font-medium text-slate-950">
                        {agentInputLabel(effect.agent)}
                      </span>
                      <span className="ml-2 text-sm text-slate-600">{effectLine(effect)}</span>
                    </div>
                    <StatusTag tone={!effect.feasible ? 'warning' : changesPlan ? 'accent' : 'neutral'}>
                      {!effect.feasible ? 'Comparison unavailable' : changesPlan ? 'Changes plan' : 'No change'}
                    </StatusTag>
                  </div>
                  <details className="mt-1 text-xs leading-5 text-slate-500">
                    <summary className="cursor-pointer font-medium text-slate-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50">
                      Show calculation
                    </summary>
                    <p className="mt-1.5">{plainLanguage(effect.without_agent_assumption)}</p>
                    <p className="mt-1">{plainLanguage(effect.summary)}</p>
                    {effect.allocation_changes.length > 0 && (
                      <ul className="mt-2 divide-y divide-slate-100 border-t border-slate-100">
                        {effect.allocation_changes.slice(0, 5).map((change) => (
                          <li
                            key={change.creator_id}
                            className="flex flex-wrap justify-between gap-2 py-1"
                          >
                            <span>{change.creator_id}</span>
                            <span className="tabular-nums">
                              {formatInr(change.with_agent_inr)} → {formatInr(change.without_agent_inr)}
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </details>
                </li>
              )
            })}
          </ul>
        </section>

        <section className="border-t border-slate-200 pt-5">
          <SectionHeading
            title="What could prove this wrong?"
            description="Evidence that would change the recommendation."
          />
          <details className="mt-2 text-xs leading-5 text-slate-500">
            <summary className="cursor-pointer font-medium text-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50">
              Show {checks.length} check{checks.length === 1 ? '' : 's'}
            </summary>
            <ul className="mt-3 list-disc space-y-2 pl-4 text-sm leading-6 text-slate-700">
              {checks.map((item) => (
                <li key={item}>{plainLanguage(item)}</li>
              ))}
            </ul>
          </details>
        </section>
      </Panel>
    </TabPanel>
  )
}
