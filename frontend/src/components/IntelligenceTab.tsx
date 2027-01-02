import { useState } from 'react'
import { ShieldAlert } from 'lucide-react'
import { formatInr } from '../api'
import type { CampaignOut } from '../types'
import { REVIEW_DISCLOSURE, flagSummary, plainLanguage } from '../lib/copy'
import { asString } from '../lib/objectValues'
import {
  REVIEW_SCOPE_NOTE,
  isPaymentHold,
  reviewCounts,
  reviewSummarySentence,
} from '../lib/reviewFlags'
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
  const review = reviewCounts(revision.items)
  const heldItems = review.items.filter(isPaymentHold)
  const flaggedCreators = review.items.map((item) => ({
    creator_id: item.creator_id,
    flags: item.auditor.flags,
    conflict_active: item.conflict.active,
    conflict_override_applied: item.conflict.override_applied,
  }))
  const [tab, setTab] = useState<InsightsTabId>('performance')

  const tabs: Array<{ id: InsightsTabId; label: string; count?: number }> = [
    { id: 'performance', label: 'Performance' },
    { id: 'topic_trends', label: 'Topic trends' },
    {
      id: 'review_flags',
      label: 'Review flags',
      count: review.total,
    },
  ]

  return (
    <div className="cp-fade-in space-y-5">
      {review.total > 0 && (
        <Alert tone="warning" title="Review flags">
          <div className="space-y-1 text-sm leading-5">
            <p className="font-medium">{reviewSummarySentence(review)}</p>
            <p className="text-xs text-amber-900">{REVIEW_SCOPE_NOTE}</p>
            <p className="text-xs text-amber-900">{REVIEW_DISCLOSURE}</p>
            <details className="text-xs leading-5 text-amber-900">
              <summary className="cursor-pointer font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50">
                Show creator IDs
              </summary>
              <ul className="mt-1 space-y-0.5">
                {heldItems.length > 0 && (
                  <li>Payment holds: {heldItems.map((item) => item.creator_id).join(', ')}</li>
                )}
                {flaggedCreators.length > 0 && (
                  <li>
                    Review flags: {flaggedCreators.map((item) => item.creator_id).join(', ')}
                  </li>
                )}
              </ul>
            </details>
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
          <Panel className="p-5 sm:p-6">
            <SectionHeading
              icon={<ShieldAlert className="h-4 w-4" aria-hidden="true" />}
              title="Review signals"
              description="Unusual patterns are prompts for human review, never fraud accusations."
              actions={
                <div className="flex flex-wrap items-center gap-2">
                  <StatusTag tone={review.total > 0 ? 'warning' : 'neutral'}>
                    {review.total} flagged
                  </StatusTag>
                  <Button size="sm" variant="secondary" onClick={onOpenCreators}>
                    Open creators
                  </Button>
                </div>
              }
            />

            <details className="mt-3 text-xs leading-5 text-slate-500">
              <summary className="cursor-pointer font-medium text-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50">
                How review flags work
              </summary>
              <p className="mt-2">
                {plainLanguage(asString(auditor.assessment_note))} {REVIEW_DISCLOSURE}
              </p>
            </details>

            {review.total === 0 ? (
              <div className="mt-4">
                <EmptyState
                  title="No review flags in this plan"
                  description="No creator currently requires human review under the quality checks."
                />
              </div>
            ) : (
              <ul className="mt-4 divide-y divide-slate-200 border-t border-slate-200">
                {flaggedCreators.map((item) => (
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
                    <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-800">
                      {item.flags.map((flag) => (
                        <li key={flag}>{flagSummary(flag)}</li>
                      ))}
                    </ul>
                  </li>
                ))}
              </ul>
            )}

            {auditor.conflict_resolutions.length > 0 && (
              <div className="mt-6 border-t border-slate-200 pt-5">
                <h3 className="text-sm font-semibold text-slate-950">Payment holds</h3>
                <ul className="mt-2 divide-y divide-slate-100">
                  {auditor.conflict_resolutions.map((conflict) => (
                    <li key={String(conflict.creator_id)} className="py-3 text-sm leading-5">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-medium text-slate-950">
                          {String(conflict.creator_id)}
                        </span>
                        <StatusTag tone={conflict.override_applied ? 'accent' : 'warning'}>
                          {conflict.override_applied
                            ? 'Override applied · eligible'
                            : 'Held pending review'}
                        </StatusTag>
                        <span className="text-xs tabular-nums text-amber-900">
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
