import type { CampaignOut } from '../types'
import { CampaignStatusBar } from '../components/CampaignStatusBar'
import { HistoryTab } from '../components/HistoryTab'
import { PageHeader } from '../components/PageHeader'

export function HistoryPage({
  campaign,
  onApprove,
  loading,
  error,
}: {
  campaign: CampaignOut
  onApprove: () => void
  loading: boolean
  error: string | null
}) {
  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Campaign History"
        description="Compare revisions, see what changed and review the approval trail."
      />
      <CampaignStatusBar
        campaign={campaign}
        onApprove={onApprove}
        loading={loading}
        error={error}
      />
      <HistoryTab campaign={campaign} />
    </div>
  )
}
