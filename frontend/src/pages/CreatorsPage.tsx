import type { CampaignOut } from '../types'
import type { RouteId } from '../lib/router'
import { ChangePlanLink } from '../components/ChangePlanLink'
import { CreatorsTab } from '../components/CreatorsTab'
import { PageHeader } from '../components/PageHeader'
import { RevisionStatusLine } from '../components/RevisionStatusLine'
import { Alert } from '../components/ui'

export function CreatorsPage({
  campaign,
  onExclude,
  onInclude,
  onOverrideConflict,
  busy,
  pendingAction,
  error,
  notice,
  onDismissNotice,
  onNavigate,
}: {
  campaign: CampaignOut
  onExclude: (id: string) => void
  onInclude: (id: string) => void
  onOverrideConflict: (id: string) => void
  busy: boolean
  pendingAction: string | null
  error: string | null
  notice: string | null
  onDismissNotice: () => void
  onNavigate: (route: RouteId) => void
}) {
  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Creators"
        description="Review recommended creators, resolve review flags and search other creators."
        actions={<ChangePlanLink onNavigate={onNavigate} />}
      />
      {notice && (
        <Alert tone="success" title="Plan updated" className="mb-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>{notice}</span>
            <button
              type="button"
              onClick={onDismissNotice}
              className="text-xs font-medium text-emerald-800 underline hover:text-emerald-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50"
            >
              Dismiss
            </button>
          </div>
        </Alert>
      )}
      {error && (
        <Alert tone="danger" title="Could not update the plan" className="mb-4">
          {error}
        </Alert>
      )}
      <RevisionStatusLine campaign={campaign} onOpenOverview={() => onNavigate('overview')} />
      <CreatorsTab
        campaign={campaign}
        onExclude={onExclude}
        onInclude={onInclude}
        onOverrideConflict={onOverrideConflict}
        busy={busy}
        pendingAction={pendingAction}
      />
    </div>
  )
}
