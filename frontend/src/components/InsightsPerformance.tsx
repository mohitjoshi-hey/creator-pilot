import { ChartNoAxesCombined, Target } from 'lucide-react'
import { formatInr } from '../api'
import type { CampaignOut } from '../types'
import {
  ESTIMATE_DISCLOSURE,
  agentInputLabel,
  estimateMethodNote,
  estimateTitle,
  plainLanguage,
} from '../lib/copy'
import { asNumber, asString, asStringList } from '../lib/objectValues'
import { EstimatedViewsChart } from './PlanPerformance'
import { Panel, SectionHeading, StatusTag, TabPanel } from './ui'

export function PerformancePanel({ campaign }: { campaign: CampaignOut }) {
  const revision = campaign.current_revision
  const intel = campaign.agents.influencer_intel
  const featureNotes = asStringList(intel.feature_notes)
  const caveats = revision.items[0]?.prediction.caveats ?? []
  const selectedItems = revision.items.filter((item) => item.selected)
  const selectedSufficient = selectedItems.filter((item) => item.history.sufficient_history).length
  const selectedInsufficient = selectedItems.length - selectedSufficient
  const dummy = campaign.predictor_mode === 'dummy'

  return (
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
  )
}
