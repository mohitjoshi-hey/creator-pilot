import { lazy, Suspense, useEffect, useState, useSyncExternalStore } from 'react'
import {
  approveCampaign,
  createCampaign,
  fetchAgentEffects,
  fetchCampaign,
  fetchHealth,
  overrideConflictCap,
  refineCampaign,
} from './api'
import { AppShell } from './components/AppShell'
import { CampaignRequired } from './components/CampaignRequired'
import { Alert, LoadingState } from './components/ui'
import type { CampaignOut, HealthOut } from './types'
import { useAppRouter, type RouteId } from './lib/router'
import { EXPIRED_CAMPAIGN_MESSAGE, isNotFoundError } from './lib/savedCampaign'
import {
  isServerSlow,
  subscribeToSlowRequests,
  WAKE_MESSAGE,
} from './lib/requestStatus'
import { CreatorsPage } from './pages/CreatorsPage'
import { HistoryPage } from './pages/HistoryPage'
import { MethodologyPage } from './pages/MethodologyPage'
import { OverviewPage } from './pages/OverviewPage'
import { PlannerPage } from './pages/PlannerPage'

const InsightsPage = lazy(() =>
  import('./pages/InsightsPage').then((module) => ({ default: module.InsightsPage })),
)

const HEALTH_RETRY_MS = 5_000

const STORAGE_KEY = 'creator-pilot.campaign-id'

function readStoredCampaignId(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY)
  } catch {
    return null
  }
}

function storeCampaignId(campaignId: string | null) {
  try {
    if (campaignId) {
      window.localStorage.setItem(STORAGE_KEY, campaignId)
    } else {
      window.localStorage.removeItem(STORAGE_KEY)
    }
  } catch {
    // Storage can be unavailable in privacy-restricted browsers.
  }
}

function extractErrorMessage(err: unknown): string {
  if (typeof err === 'object' && err !== null && 'response' in err) {
    const detail = (err as { response?: { data?: { detail?: unknown } } }).response?.data?.detail
    if (typeof detail === 'string') return detail
  }
  return 'Request failed. Check that the backend is running and try again.'
}

function summarizeCreatorChange(campaign: CampaignOut): string {
  const response = campaign.assistant_response
  const revision = `Plan updated to revision v${campaign.current_revision.version}.`
  if (response && response.changed.length > 0) {
    return `${response.changed.join(' ')} ${revision}`
  }
  if (response?.message) {
    const firstSentence = response.message.split('. ')[0]?.trim()
    if (firstSentence) {
      return `${firstSentence.replace(/\.$/, '')}. ${revision}`
    }
  }
  return revision
}

export default function App() {
  const [sentence, setSentence] = useState('')
  const [refinement, setRefinement] = useState('')
  const [campaign, setCampaign] = useState<CampaignOut | null>(null)
  const [creatorsNotice, setCreatorsNotice] = useState<string | null>(null)
  const { route, navigate } = useAppRouter(Boolean(campaign))
  const [health, setHealth] = useState<HealthOut | null>(null)
  const [restoring, setRestoring] = useState(() => readStoredCampaignId() !== null)
  const [loading, setLoading] = useState(false)
  const [pendingAction, setPendingAction] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [expiredNotice, setExpiredNotice] = useState<string | null>(null)
  const serverSlow = useSyncExternalStore(subscribeToSlowRequests, isServerSlow)

  useEffect(() => {
    let cancelled = false
    let timer: number | undefined

    function pollHealth() {
      fetchHealth()
        .then((value) => {
          if (!cancelled) setHealth(value)
        })
        .catch(() => {
          if (!cancelled) {
            timer = window.setTimeout(pollHealth, HEALTH_RETRY_MS)
          }
        })
    }

    pollHealth()

    return () => {
      cancelled = true
      if (timer !== undefined) window.clearTimeout(timer)
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    const storedId = readStoredCampaignId()
    if (!storedId) {
      return () => {
        cancelled = true
      }
    }

    fetchCampaign(storedId)
      .then((value) => {
        if (!cancelled) {
          setCampaign(value)
          setSentence(value.parsed.original_sentence || '')
          setExpiredNotice(null)
        }
      })
      .catch((err: unknown) => {
        if (cancelled) return
        if (isNotFoundError(err)) {
          storeCampaignId(null)
          setExpiredNotice(EXPIRED_CAMPAIGN_MESSAGE)
        } else {
          setError(
            'Could not load your saved plan right now. Your saved plan is kept; check your connection and try again.',
          )
        }
      })
      .finally(() => {
        if (!cancelled) setRestoring(false)
      })

    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    if (!campaign) return
    if (campaign.current_revision.agent_effects.length > 0) return
    let cancelled = false
    const campaignId = campaign.campaign_id
    fetchAgentEffects(campaignId)
      .then((result) => {
        if (cancelled) return
        setCampaign((current) => {
          if (
            !current ||
            current.campaign_id !== campaignId ||
            current.current_revision.revision_id !== result.revision_id
          ) {
            return current
          }
          return {
            ...current,
            current_revision: {
              ...current.current_revision,
              agent_effects: result.agent_effects,
            },
          }
        })
      })
      .catch(() => undefined)
    return () => {
      cancelled = true
    }
  }, [campaign])

  async function run<T>(
    action: () => Promise<T>,
    onSuccess: (value: T) => void,
    actionKey: string | null = null,
  ) {
    setLoading(true)
    setPendingAction(actionKey)
    setError(null)
    try {
      const result = await action()
      onSuccess(result)
    } catch (err: unknown) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
      setPendingAction(null)
    }
  }

  function handleNavigate(nextRoute: RouteId) {
    setError(null)
    setCreatorsNotice(null)
    navigate(nextRoute)
  }

  function handleGenerate() {
    run(
      () => createCampaign(sentence),
      (result) => {
        setCampaign(result)
        storeCampaignId(result.campaign_id)
        setSentence(result.parsed.original_sentence || sentence)
        setRefinement('')
        setCreatorsNotice(null)
        setExpiredNotice(null)
        navigate('planner')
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
      },
      text,
    )
  }

  function handleCreatorChange(text: string) {
    if (!campaign || !text.trim()) return
    setCreatorsNotice(null)
    run(
      () => refineCampaign(campaign.campaign_id, text),
      (result) => {
        setCampaign(result)
        setCreatorsNotice(summarizeCreatorChange(result))
      },
      text,
    )
  }

  async function handleApprove() {
    if (!campaign) return
    setLoading(true)
    setError(null)
    setCreatorsNotice(null)
    try {
      const result = await approveCampaign(campaign.campaign_id)
      setCampaign((current) => {
        if (!current) return current
        return {
          ...current,
          status: 'approved',
          approval_message: result.message,
          revisions: current.revisions.map((revision) =>
            revision.revision_id === result.approved_revision_id
              ? { ...revision, approved: true }
              : revision,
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
    setCreatorsNotice(null)
    run(
      () => overrideConflictCap(campaign.campaign_id, creatorId, true),
      (result) => {
        setCampaign(result)
        setCreatorsNotice(summarizeCreatorChange(result))
      },
      `Override ${creatorId}.`,
    )
  }

  let content
  if (restoring) {
    content = <LoadingState label="Loading your campaign…" />
  } else if (route === 'methodology') {
    content = <MethodologyPage campaign={campaign} health={health} onNavigate={handleNavigate} />
  } else if (route === 'planner') {
    content = (
      <PlannerPage
        key={campaign?.campaign_id ?? 'new-campaign'}
        campaign={campaign}
        health={health}
        sentence={sentence}
        onSentenceChange={setSentence}
        onGenerate={handleGenerate}
        refinement={refinement}
        onRefinementChange={setRefinement}
        onRefine={handleRefine}
        loading={loading}
        error={error}
        onClearError={() => setError(null)}
        onNavigate={handleNavigate}
      />
    )
  } else if (route === 'overview') {
    content = (
      <OverviewPage
        campaign={campaign}
        loading={loading}
        error={error}
        onApprove={handleApprove}
        onNavigate={handleNavigate}
      />
    )
  } else if (!campaign) {
    content = <CampaignRequired route={route} onOpenPlanner={() => handleNavigate('planner')} />
  } else if (route === 'creators') {
    content = (
      <CreatorsPage
        campaign={campaign}
        onExclude={(id) => handleCreatorChange(`Exclude ${id}.`)}
        onInclude={(id) => handleCreatorChange(`Include ${id}.`)}
        onOverrideConflict={handleOverrideConflict}
        busy={loading}
        pendingAction={pendingAction}
        error={error}
        notice={creatorsNotice}
        onDismissNotice={() => setCreatorsNotice(null)}
        onNavigate={handleNavigate}
      />
    )
  } else if (route === 'insights') {
    content = (
      <Suspense fallback={<LoadingState label="Loading campaign insights…" />}>
        <InsightsPage campaign={campaign} onNavigate={handleNavigate} />
      </Suspense>
    )
  } else {
    content = (
      <HistoryPage
        campaign={campaign}
        onNavigate={handleNavigate}
      />
    )
  }

  return (
    <AppShell health={health} activeRoute={route} onNavigate={handleNavigate}>
      {serverSlow && (
        <Alert tone="info" className="mb-5">
          {WAKE_MESSAGE}
        </Alert>
      )}
      {expiredNotice && (
        <Alert tone="warning" title="Saved plan expired" className="mb-5">
          {expiredNotice}
        </Alert>
      )}
      {content}
    </AppShell>
  )
}
