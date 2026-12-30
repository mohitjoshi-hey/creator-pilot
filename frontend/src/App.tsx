import { useEffect, useState } from 'react'
import {
  approveCampaign,
  createCampaign,
  fetchHealth,
  overrideConflictCap,
  refineCampaign,
} from './api'
import { AppShell, type WorkspaceTab } from './components/AppShell'
import { AssistantReply } from './components/AssistantReply'
import { CampaignHeader } from './components/CampaignHeader'
import { CampaignStatusBar } from './components/CampaignStatusBar'
import { CreatorsTab } from './components/CreatorsTab'
import { HistoryTab } from './components/HistoryTab'
import { IntelligenceTab } from './components/IntelligenceTab'
import { OverviewTab } from './components/OverviewTab'
import { PlannerWorkspace } from './components/PlannerWorkspace'
import type { CampaignOut, HealthOut } from './types'

const DEMO_SENTENCE =
  'Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, prioritising education and technology.'

function extractErrorMessage(err: unknown): string {
  if (typeof err === 'object' && err !== null && 'response' in err) {
    const detail = (err as { response?: { data?: { detail?: unknown } } }).response?.data?.detail
    if (typeof detail === 'string') return detail
  }
  return 'Request failed. Check that the backend is running and try again.'
}

export default function App() {
  const [sentence, setSentence] = useState(DEMO_SENTENCE)
  const [refinement, setRefinement] = useState('')
  const [campaign, setCampaign] = useState<CampaignOut | null>(null)
  const [health, setHealth] = useState<HealthOut | null>(null)
  const [activeTab, setActiveTab] = useState<WorkspaceTab>('planner')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null))
  }, [])

  async function run<T>(action: () => Promise<T>, onSuccess: (value: T) => void) {
    setLoading(true)
    setError(null)
    try {
      const result = await action()
      onSuccess(result)
    } catch (err: unknown) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  function handleGenerate() {
    run(
      () => createCampaign(sentence),
      (result) => {
        setCampaign(result)
        setRefinement('')
        setActiveTab('overview')
      },
    )
  }

  function handleRefine(text: string) {
    if (!campaign || !text.trim()) return
    run(
      () => refineCampaign(campaign.campaign_id, text),
      (result) => {
        setCampaign(result)
        setRefinement('')
        setActiveTab(result.assistant_response?.route === 'change_plan' ? 'history' : 'overview')
      },
    )
  }

  async function handleApprove() {
    if (!campaign) return
    setLoading(true)
    setError(null)
    try {
      const result = await approveCampaign(campaign.campaign_id)
      setCampaign((current) => {
        if (!current) return current
        return {
          ...current,
          status: 'approved',
          approval_message: result.message,
          revisions: current.revisions.map((rev) =>
            rev.revision_id === result.approved_revision_id
              ? { ...rev, approved: true }
              : rev,
          ),
          current_revision: { ...current.current_revision, approved: true },
        }
      })
    } catch (err: unknown) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  function handleOverrideConflict(creatorId: string) {
    if (!campaign) return
    run(
      () => overrideConflictCap(campaign.campaign_id, creatorId, true),
      (result) => {
        setCampaign(result)
        setActiveTab('creators')
      },
    )
  }

  function handleSelectTab(tab: WorkspaceTab) {
    setError(null)
    setActiveTab(tab)
  }

  const hasCampaign = campaign !== null
  const effectiveTab: WorkspaceTab = hasCampaign ? activeTab : 'planner'

  return (
    <AppShell
      health={health}
      activeTab={effectiveTab}
      onSelectTab={handleSelectTab}
      hasCampaign={hasCampaign}
    >
      {!campaign || effectiveTab === 'planner' ? (
        <PlannerWorkspace
          sentence={sentence}
          onSentenceChange={setSentence}
          onSubmit={handleGenerate}
          loading={loading}
          error={error}
          hasCampaign={hasCampaign}
          health={health}
        />
      ) : (
        <>
          {effectiveTab === 'overview' ? (
            <>
              <CampaignHeader
                campaign={campaign}
                refinement={refinement}
                onRefinementChange={setRefinement}
                onRefine={handleRefine}
                onApprove={handleApprove}
                loading={loading}
                error={error}
              />
              <AssistantReply
                response={campaign.assistant_response}
                followUp={campaign.follow_up_question}
              />
              <OverviewTab
                key={campaign.current_revision.revision_id}
                campaign={campaign}
                onOpenCreators={() => handleSelectTab('creators')}
                onRefine={handleRefine}
                refining={loading}
              />
            </>
          ) : (
            <>
              <CampaignStatusBar
                campaign={campaign}
                onApprove={handleApprove}
                loading={loading}
                error={error}
              />
              <AssistantReply
                response={campaign.assistant_response}
                followUp={campaign.follow_up_question}
              />
              {effectiveTab === 'creators' && (
                <CreatorsTab
                  campaign={campaign}
                  busy={loading}
                  onExclude={(id) => handleRefine(`Exclude ${id}.`)}
                  onInclude={(id) => handleRefine(`Include ${id}.`)}
                  onOverrideConflict={handleOverrideConflict}
                />
              )}
              {effectiveTab === 'intelligence' && <IntelligenceTab campaign={campaign} />}
              {effectiveTab === 'history' && <HistoryTab campaign={campaign} />}
            </>
          )}
        </>
      )}
    </AppShell>
  )
}
