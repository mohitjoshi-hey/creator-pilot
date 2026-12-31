import { Download } from 'lucide-react'
import type { CampaignOut } from '../types'
import { downloadApprovedPlanCsv } from '../lib/planExport'
import { Button } from './ui'

export function DownloadPlanButton({
  campaign,
  size = 'sm',
  className = '',
}: {
  campaign: CampaignOut
  size?: 'sm' | 'md'
  className?: string
}) {
  if (campaign.status !== 'approved') return null
  return (
    <Button
      size={size}
      variant="secondary"
      onClick={() => downloadApprovedPlanCsv(campaign)}
      className={className}
    >
      <Download className="h-3.5 w-3.5" aria-hidden="true" />
      Download approved plan (CSV)
    </Button>
  )
}
