import type { CampaignOut } from '../types'
import type { RouteId } from '../lib/router'
import { ChangePlanLink } from '../components/ChangePlanLink'
import { InsightsContent } from '../components/IntelligenceTab'
import { PageHeader } from '../components/PageHeader'
import { RevisionStatusLine } from '../components/RevisionStatusLine'
import { Button } from '../components/ui'

export function InsightsPage({
  campaign,
  onNavigate,
}: {
  campaign: CampaignOut
  onNavigate: (route: RouteId) => void
}) {
  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Campaign Insights"
        description="Expected performance, emerging topic interest and review signals behind the plan."
        actions={
          <>
            <ChangePlanLink onNavigate={onNavigate} />
            <Button size="sm" variant="secondary" onClick={() => onNavigate('creators')}>
              Open creators
            </Button>
          </>
        }
      />
      <RevisionStatusLine campaign={campaign} onOpenOverview={() => onNavigate('overview')} />
      <InsightsContent campaign={campaign} onOpenCreators={() => onNavigate('creators')} />
    </div>
  )
}
