import type { CampaignOut } from '../types'
import { PlanLabels, StatusTag } from './ui'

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
    <div className="mb-5 flex flex-wrap items-center gap-x-2.5 gap-y-2 text-xs leading-5 text-slate-600">
      <span className="font-medium text-slate-800">Revision v{revision.version}</span>
      <StatusTag tone={approved ? 'success' : 'neutral'}>
        {approved ? 'Approved' : 'Draft'}
      </StatusTag>
      <PlanLabels
        predictorMode={campaign.predictor_mode}
        predictionLabel={revision.prediction_label}
      />
      <a
        href="/overview"
        onClick={(event) => {
          event.preventDefault()
          onOpenOverview()
        }}
        className="font-medium text-teal-700 hover:text-teal-800 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50"
      >
        {approved ? 'View approved plan in Overview' : 'Review or approve in Overview'}
      </a>
    </div>
  )
}
