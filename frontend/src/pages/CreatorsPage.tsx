import type { CampaignOut } from '../types'
import type { RouteId } from '../lib/router'
import { CreatorsTab } from '../components/CreatorsTab'
import { PageHeader } from '../components/PageHeader'
import { RevisionStatusLine } from '../components/RevisionStatusLine'

export function CreatorsPage({
  campaign,
  onExclude,
  onInclude,
  onOverrideConflict,
  busy,
  pendingAction,
  onNavigate,
}: {
  campaign: CampaignOut
  onExclude: (id: string) => void
  onInclude: (id: string) => void
  onOverrideConflict: (id: string) => void
  busy: boolean
  pendingAction: string | null
  onNavigate: (route: RouteId) => void
}) {
  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Creators"
        description="Review recommended creators, resolve review flags and search other creators."
      />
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
