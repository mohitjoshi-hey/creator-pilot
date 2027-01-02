import type { CreatorPlanItem } from '../types'

export const ESTIMATE_DISCLOSURE =
  'View estimates are approximate and use an approximate day-7 proxy, not verified day-7 views.'

export const PRICING_DISCLOSURE =
  'Creator prices are simulated estimates, not market quotations.'

export const TOPIC_DISCLOSURE =
  'Topic signals are indicative and based on public attention data, not measured creator growth.'

export const REVIEW_DISCLOSURE =
  'Review flags are prompts for human review, not fraud accusations.'

export function isDummyPrediction(predictorMode: string, predictionLabel: string): boolean {
  return predictorMode === 'dummy' || predictionLabel.toUpperCase().includes('DUMMY')
}

export function estimateTitle(predictorMode: string, predictionLabel: string): string {
  return isDummyPrediction(predictorMode, predictionLabel)
    ? 'Demo view estimates (DUMMY)'
    : 'Estimated creator views'
}

export function estimateShortLabel(predictorMode: string, predictionLabel: string): string {
  return isDummyPrediction(predictorMode, predictionLabel)
    ? 'Demo estimate (DUMMY)'
    : 'Estimated views'
}

export function estimateMethodNote(predictorMode: string, predictionLabel: string): string {
  return isDummyPrediction(predictorMode, predictionLabel)
    ? 'Placeholder values are shown because the trained model is unavailable.'
    : 'Approximate day-7 proxy, not verified day-7 views.'
}

export function firstSentence(text: string): string {
  const trimmed = text.trim()
  const match = trimmed.match(/^.*?[.!?](?=\s|$)/)
  return match ? match[0].trim() : trimmed
}

export function flagSummary(flag: string): string {
  const trimmed = plainLanguage(flag).trim()
  const jumped = trimmed.match(/Views jumped ([\d.,]+)x in a day/i)
  if (jumped) {
    return `Views jumped ${jumped[1]}x in a day`
  }
  const grew = trimmed.match(/Views grew ([\d.,]+)x over six days/i)
  if (grew) {
    return `Views grew ${grew[1]}x over six days`
  }
  const trajectory = trimmed.match(
    /Unusual view-count trajectory.*?max day-over-day jump ([\d.,]+)x/i,
  )
  if (trajectory) {
    return `Views jumped ${trajectory[1]}x in a day`
  }
  const incompletePlain = trimmed.match(/Daily view data is incomplete \(([^)]+)\)/i)
  if (incompletePlain) {
    return `Daily view data is incomplete (${incompletePlain[1]})`
  }
  const incompleteLegacy = trimmed.match(/Incomplete daily observation window \(([^)]+)\)/i)
  if (incompleteLegacy) {
    return `Daily view data is incomplete (${incompleteLegacy[1]} present)`
  }
  return firstSentence(trimmed).replace(/\.$/, '')
}

export function sentences(text: string): string[] {
  return text
    .trim()
    .split(/(?<=[.!?])\s+/)
    .map((part) => part.trim())
    .filter(Boolean)
}

export function creatorFlag(
  item: Pick<CreatorPlanItem, 'conflict' | 'auditor' | 'rising_creator'>,
): { text: string; tone: 'warning' | 'accent' } | null {
  if (item.conflict.active && !item.conflict.override_applied) {
    return { text: 'Verify before paying · payment hold', tone: 'warning' }
  }
  if (item.auditor.flags.length > 0) {
    const summary = flagSummary(item.auditor.flags[0])
    return {
      text:
        item.auditor.flags.length > 1
          ? `${summary} (+${item.auditor.flags.length - 1} more)`
          : summary,
      tone: 'warning',
    }
  }
  if (item.rising_creator.flagged) {
    return { text: 'Emerging creator · review', tone: 'accent' }
  }
  if (item.conflict.active) {
    return { text: 'Review override recorded', tone: 'accent' }
  }
  return null
}

export function plainLanguage(text: string): string {
  return text
    .replaceAll('MODEL (APPROXIMATE DAY-7 PROXY)', 'estimated views (approximate day-7 proxy)')
    .replaceAll('APPROXIMATE DAY-7 PROXY', 'approximate day-7 proxy')
    .replaceAll('SIMULATED', 'simulated')
    .replace(/\bsplit-conformal\b/gi, 'calibrated')
    .replace(/\bconformal\b/gi, 'calibrated')
    .replace(/\blog1p\b/gi, 'log-scaled')
    .replace(/\bMAE\b/g, 'average error')
    .replace(/\bRMSE\b/g, 'typical error')
    .replace(/\bPuLP\b/g, 'budget optimiser')
}

export function timingStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    rising_into_go_live: 'Rising into go-live',
    declining_before_go_live: 'Declining before go-live',
    fading_before_go_live: 'Fading before go-live',
    stable_into_go_live: 'Stable into go-live',
    beyond_horizon: 'Beyond forecast window',
    before_as_of: 'Before as-of date',
    insufficient_forecast_data: 'Limited forecast data',
    not_enough_data: 'Not enough data',
    not_applicable: 'Not applicable',
  }
  return labels[status] ?? status.replaceAll('_', ' ')
}

export function featureLabel(feature: string): string {
  const labels: Record<string, string> = {
    log_subscribers: 'Audience size (log-scaled)',
    log_duration: 'Typical video length (log-scaled)',
    duration_missing: 'Video length missing',
    category_id: 'Creator category',
    title_chars: 'Title length in characters',
    title_words: 'Title length in words',
    'subscribers (SIMULATED profile input)': 'Subscriber count (simulated profile input)',
  }
  return labels[feature] ?? plainLanguage(feature).replaceAll('_', ' ')
}

export function agentInputLabel(agent: string): string {
  const labels: Record<string, string> = {
    trend_scout: 'Topic trends',
    influencer_intel: 'Performance estimates',
    campaign_auditor: 'Quality review',
  }
  return labels[agent] ?? agent.replaceAll('_', ' ')
}

export function agentAffectsPhrase(agent: string): string {
  const label = agentInputLabel(agent)
  const verb = agent === 'campaign_auditor' ? 'affects' : 'affect'
  return `${label} ${verb} this pick`
}

export function selectionStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    selected: 'Recommended',
    excluded: 'Excluded',
    blocked_by_conflict_cap: 'Payment hold pending review',
    filtered_out_by_relevance: 'Low campaign relevance',
    not_selected: 'Not selected',
  }
  return labels[status] ?? status.replaceAll('_', ' ')
}
