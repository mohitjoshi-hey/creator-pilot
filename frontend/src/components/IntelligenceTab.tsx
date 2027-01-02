import { useState } from 'react'
import { ShieldAlert } from 'lucide-react'
import { formatInr } from '../api'
import type { CampaignOut } from '../types'
import { REVIEW_DISCLOSURE, plainLanguage } from '../lib/copy'
import { asString } from '../lib/objectValues'
import { Alert, Button, EmptyState, Panel, SectionHeading, StatusTag, TabList, TabPanel } from './ui'
import { PerformancePanel } from './InsightsPerformance'
import { TopicsPanel } from './InsightsTopics'

type InsightsTabId = 'performance' | 'topic_trends' | 'review_flags'

export function InsightsContent({
  campaign,
  onOpenCreators,
}: {
  campaign: CampaignOut
  onOpenCreators: () => void
}) {
  const revision = campaign.current_revision
  const auditor = campaign.agents.campaign_auditor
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

      {tab === 'performance' && <PerformancePanel campaign={campaign} />}

      {tab === 'topic_trends' && <TopicsPanel campaign={campaign} />}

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
