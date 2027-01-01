import type { CampaignOut } from '../types'
import type { RouteId } from '../lib/router'
import { ChangePlanLink } from '../components/ChangePlanLink'
import { HistoryTab } from '../components/HistoryTab'
import { PageHeader } from '../components/PageHeader'
import { RevisionStatusLine } from '../components/RevisionStatusLine'

export function HistoryPage({
  campaign,
  onNavigate,
}: {
  campaign: CampaignOut
  onNavigate: (route: RouteId) => void
}) {
  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Campaign History"
        description="Compare revisions, see what changed and review the approval trail."
        actions={<ChangePlanLink onNavigate={onNavigate} />}
      />
      <RevisionStatusLine campaign={campaign} onOpenOverview={() => onNavigate('overview')} />
      <HistoryTab campaign={campaign} />
    </div>
  )
}
