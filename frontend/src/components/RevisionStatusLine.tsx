import type { CampaignOut } from '../types'
import { StatusTag } from './ui'

export function RevisionStatusLine({
  campaign,
  onOpenOverview,
}: {
  campaign: CampaignOut
  onOpenOverview: () => void
}) {
  const revision = campaign.current_revision
  const approved = campaign.status === 'approved'

  return (
    <div className="mb-4 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs leading-5 text-slate-600">
      <span className="font-medium text-slate-800">Revision v{revision.version}</span>
      <StatusTag tone={approved ? 'success' : 'neutral'}>
        {approved ? 'Approved' : 'Draft'}
      </StatusTag>
      <span className="font-medium text-slate-700">SIMULATED prices</span>
      <span aria-hidden="true">·</span>
      <span className="font-medium text-slate-700">APPROXIMATE DAY-7 PROXY</span>
      <span aria-hidden="true">·</span>
      <a
        href="/overview"
        onClick={(event) => {
          event.preventDefault()
          onOpenOverview()
        }}
        className="font-medium text-indigo-600 hover:text-indigo-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50"
      >
        {approved ? 'View approved plan in Overview' : 'Review or approve in Overview'}
      </a>
    </div>
  )
}
