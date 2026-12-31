import type { CampaignOut } from '../types'
import { AssistantReply } from '../components/AssistantReply'
import { CampaignStatusBar } from '../components/CampaignStatusBar'
import { CreatorsTab } from '../components/CreatorsTab'
import { PageHeader } from '../components/PageHeader'

export function CreatorsPage({
  campaign,
  onExclude,
  onInclude,
  onOverrideConflict,
  onApprove,
  busy,
  error,
}: {
  campaign: CampaignOut
  onExclude: (id: string) => void
  onInclude: (id: string) => void
  onOverrideConflict: (id: string) => void
  onApprove: () => void
  busy: boolean
  error: string | null
}) {
  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Creators"
        description="Review recommended creators, resolve review flags and search other creators."
      />
      <CampaignStatusBar
        campaign={campaign}
        onApprove={onApprove}
        loading={busy}
        error={error}
      />
      <AssistantReply
        response={campaign.assistant_response}
        followUp={campaign.follow_up_question}
      />
      <CreatorsTab
        campaign={campaign}
        onExclude={onExclude}
        onInclude={onInclude}
        onOverrideConflict={onOverrideConflict}
        busy={busy}
      />
    </div>
  )
}
