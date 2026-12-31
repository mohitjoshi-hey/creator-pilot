import type { CampaignOut } from '../types'
import type { RouteId } from '../lib/router'
import { CampaignStatusBar } from '../components/CampaignStatusBar'
import { InsightsContent } from '../components/IntelligenceTab'
import { PageHeader } from '../components/PageHeader'
import { Button } from '../components/ui'

export function InsightsPage({
  campaign,
  onApprove,
  loading,
  error,
  onNavigate,
}: {
  campaign: CampaignOut
  onApprove: () => void
  loading: boolean
  error: string | null
  onNavigate: (route: RouteId) => void
}) {
  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Campaign Insights"
        description="Expected performance, emerging topic interest and review signals behind the plan."
        actions={
          <Button size="sm" variant="secondary" onClick={() => onNavigate('creators')}>
            Open creators
          </Button>
        }
      />
      <CampaignStatusBar
        campaign={campaign}
        onApprove={onApprove}
        loading={loading}
        error={error}
      />
      <InsightsContent campaign={campaign} onOpenCreators={() => onNavigate('creators')} />
    </div>
  )
}
