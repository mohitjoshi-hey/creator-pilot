import { useMemo, useState } from 'react'
import { Search } from 'lucide-react'
import type { CampaignOut, CreatorPlanItem } from '../types'
import { REVIEW_DISCLOSURE } from '../lib/copy'
import { useCreatorSearch } from '../lib/useCreatorSearch'
import { Alert, Button, EmptyState, Panel, TabList, TabPanel, inputClass } from './ui'
import { CreatorRow } from './CreatorRow'
import { WhyNotPanel } from './WhyNotPanel'

type CreatorsTabId = 'picked' | 'needs_review' | 'excluded' | 'why_not' | 'search'

export function CreatorsTab({
  campaign,
  onExclude,
  onInclude,
  onOverrideConflict,
  busy,
  pendingAction,
}: {
  campaign: CampaignOut
  onExclude: (id: string) => void
  onInclude: (id: string) => void
  onOverrideConflict: (id: string) => void
  busy: boolean
  pendingAction: string | null
}) {
  const revision = campaign.current_revision
  const [tab, setTab] = useState<CreatorsTabId>('picked')
  const [searchQuery, setSearchQuery] = useState('')
  const selectedItems = useMemo(
    () => revision.items.filter((item) => item.selected),
    [revision.items],
  )
  const excludedItems = useMemo(
    () => revision.items.filter((item) => item.selection_status === 'excluded'),
    [revision.items],
  )
  const pendingHoldItems = useMemo(
    () =>
      revision.items.filter(
        (item) => item.conflict.active && !item.conflict.override_applied,
      ),
    [revision.items],
  )
  const reviewOnlyItems = useMemo(
    () =>
      revision.items.filter(
        (item) =>
          item.auditor.review_required &&
          !(item.conflict.active && !item.conflict.override_applied),
      ),
    [revision.items],
  )
  const needsReviewCount = pendingHoldItems.length + reviewOnlyItems.length

  const trimmedQuery = searchQuery.trim()
  const searchActive = tab === 'search' && trimmedQuery.length >= 2
  const {
    result: searchResult,
    loading: searchLoading,
    error: searchError,
  } = useCreatorSearch(campaign.campaign_id, trimmedQuery, searchActive)
  const tabs: Array<{ id: CreatorsTabId; label: string; count?: number }> = [
    { id: 'picked', label: 'Picked', count: selectedItems.length },
    { id: 'needs_review', label: 'Needs review', count: needsReviewCount },
    { id: 'excluded', label: 'Excluded', count: excludedItems.length },
    {
      id: 'why_not',
      label: 'Why not others',
      count: revision.explanations.why_not.length,
    },
    { id: 'search', label: 'Search' },
  ]

  function renderCreatorRow(item: CreatorPlanItem) {
    return (
      <CreatorRow
        key={item.creator_id}
        item={item}
        busy={busy}
        pendingAction={pendingAction}
        agentEffects={revision.agent_effects}
        disagreementRule={revision.disagreement_rule}
        supportedSpendRuleMet={revision.supported_spend_rule_met}
        supportedSpendTargetPct={Math.round(revision.supported_spend_target * 100)}
        onExclude={onExclude}
        onInclude={onInclude}
        onOverrideConflict={onOverrideConflict}
      />
    )
  }

  return (
    <div className="cp-fade-in space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-950">Creator review</h2>
          <p className="mt-1 max-w-3xl text-sm leading-5 text-slate-500">
            {REVIEW_DISCLOSURE}
          </p>
        </div>
      </div>

      {needsReviewCount > 0 && (
        <Alert tone="warning" title="Payment holds and review flags">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1 text-sm leading-5">
              {pendingHoldItems.length > 0 && (
                <p>
                  <strong>{pendingHoldItems.length}</strong> creator
                  {pendingHoldItems.length === 1 ? '' : 's'} on a payment hold — verify before
                  paying and override only after human review.
                </p>
              )}
              {reviewOnlyItems.length > 0 && (
                <p>
                  <strong>{reviewOnlyItems.length}</strong> creator
                  {reviewOnlyItems.length === 1 ? '' : 's'} flagged for human review.
                </p>
              )}
              <p>{REVIEW_DISCLOSURE}</p>
            </div>
            <Button size="sm" variant="secondary" onClick={() => setTab('needs_review')}>
              Open Needs review
            </Button>
          </div>
        </Alert>
      )}

      <TabList
        label="Creator views"
        items={tabs}
        activeId={tab}
        onChange={setTab}
        idPrefix="creators"
      />

      {tab === 'picked' && (
        <TabPanel id="creators-panel-picked" labelledBy="creators-tab-picked">
          <Panel className="overflow-hidden">
            {selectedItems.length === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No picked creators"
                  description="This revision has no selected creators. Refine the brief or constraints to build a plan."
                />
              </div>
            ) : (
              <>
                <div className="border-b border-slate-200 px-4 py-3 text-xs font-medium text-slate-500 sm:px-5">
                  Picked creators ({selectedItems.length})
                </div>
                {selectedItems.map(renderCreatorRow)}
              </>
            )}
          </Panel>
        </TabPanel>
      )}

      {tab === 'needs_review' && (
        <TabPanel id="creators-panel-needs_review" labelledBy="creators-tab-needs_review">
          <Panel className="overflow-hidden">
            {needsReviewCount === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No creators need review"
                  description="No creator currently has a payment hold or human-review flag in this revision."
                />
              </div>
            ) : (
              <>
                {pendingHoldItems.length > 0 && (
                  <div>
                    <div className="border-b border-slate-200 bg-amber-50/50 px-4 py-3 text-xs font-medium text-amber-900 sm:px-5">
                      Payment holds ({pendingHoldItems.length})
                    </div>
                    {pendingHoldItems.map(renderCreatorRow)}
                  </div>
                )}
                {reviewOnlyItems.length > 0 && (
                  <div
                    className={
                      pendingHoldItems.length > 0 ? 'border-t border-slate-200' : undefined
                    }
                  >
                    <div className="border-b border-slate-200 px-4 py-3 text-xs font-medium text-slate-500 sm:px-5">
                      Review flags ({reviewOnlyItems.length})
                    </div>
                    {reviewOnlyItems.map(renderCreatorRow)}
                  </div>
                )}
              </>
            )}
          </Panel>
        </TabPanel>
      )}

      {tab === 'excluded' && (
        <TabPanel id="creators-panel-excluded" labelledBy="creators-tab-excluded">
          <Panel className="overflow-hidden">
            {excludedItems.length === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No excluded creators"
                  description="Creators excluded by a manager instruction appear here with an Include action so the exclusion can always be undone."
                />
              </div>
            ) : (
              <>
                <div className="border-b border-slate-200 px-4 py-3 text-xs font-medium text-slate-500 sm:px-5">
                  Excluded creators ({excludedItems.length})
                </div>
                {excludedItems.map(renderCreatorRow)}
              </>
            )}
          </Panel>
        </TabPanel>
      )}

      {tab === 'why_not' && (
        <TabPanel id="creators-panel-why_not" labelledBy="creators-tab-why_not">
          <WhyNotPanel
            whyNot={revision.explanations.why_not}
            poolSize={revision.pool_size}
            selectedCount={selectedItems.length}
          />
        </TabPanel>
      )}

      {tab === 'search' && (
        <TabPanel id="creators-panel-search" labelledBy="creators-tab-search">
          <div className="space-y-5">
            <Panel className="p-4">
              <label htmlFor="creator-search" className="text-xs font-medium text-slate-500">
                Search creators not currently recommended
              </label>
              <div className="relative mt-2">
                <Search
                  className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  id="creator-search"
                  type="search"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  placeholder="Type at least 2 characters, e.g. skincare, CP-125, gaming, finance"
                  className={`pl-9 ${inputClass}`}
                />
              </div>
              <p className="mt-2 text-xs text-slate-500" role="status">
                {searchQuery.trim().length < 2
                  ? 'Search is on demand: the full creator pool is not listed by default.'
                  : searchLoading
                    ? 'Searching the remaining creator pool…'
                    : searchError
                      ? searchError
                      : searchResult
                        ? `${searchResult.total_matches} other creator${searchResult.total_matches === 1 ? '' : 's'} matched; showing ${searchResult.returned} of up to 30 results.`
                        : 'Type at least 2 characters to search.'}
              </p>
            </Panel>

            <Panel className="overflow-hidden">
              {searchResult?.items.length ? (
                searchResult.items.map(renderCreatorRow)
              ) : (
                <div className="p-4">
                  <EmptyState
                    title={
                      searchQuery.trim().length < 2
                        ? 'Search other creators on demand'
                        : searchLoading
                          ? 'Searching other creators…'
                          : searchError
                            ? 'Search unavailable'
                            : 'No other creators match this search'
                    }
                    description={
                      searchQuery.trim().length < 2
                        ? 'Enter a creator ID, topic, category or tag to inspect other creators.'
                        : searchError
                          ? searchError
                          : 'Try another ID, topic or category, or refine the campaign constraints.'
                    }
                  />
                </div>
              )}
            </Panel>
          </div>
        </TabPanel>
      )}
    </div>
  )
}
