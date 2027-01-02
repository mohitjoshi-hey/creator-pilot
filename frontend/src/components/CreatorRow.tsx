import { useState } from 'react'
import { ChevronDown, ChevronUp, RefreshCw, ShieldAlert } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { AgentEffectOut, CreatorPlanItem } from '../types'
import {
  agentAffectsPhrase,
  creatorFlag,
  plainLanguage,
  selectionStatusLabel,
} from '../lib/copy'
import { Button, StatusTag, type Tone } from './ui'
import { CreatorDetails } from './CreatorDetails'

function statusTone(status: CreatorPlanItem['selection_status']): Tone {
  if (status === 'selected') return 'success'
  if (status === 'blocked_by_conflict_cap') return 'warning'
  return 'neutral'
}

function historyLabel(item: CreatorPlanItem): string {
  if (item.history.sufficient_history) return `${item.history.history_count} earlier posts`
  if (item.history.history_count > 0) return `${item.history.history_count} earlier (limited)`
  return 'No usable history'
}

function effectsForCreator(effects: AgentEffectOut[], creatorId: string): AgentEffectOut[] {
  return effects.filter(
    (effect) =>
      effect.allocation_changes.some((change) => change.creator_id === creatorId) ||
      effect.creators_added_without_agent.includes(creatorId) ||
      effect.creators_dropped_without_agent.includes(creatorId),
  )
}

export interface CreatorRowProps {
  item: CreatorPlanItem
  busy: boolean
  pendingAction: string | null
  agentEffects: AgentEffectOut[]
  disagreementRule: string
  supportedSpendRuleMet: boolean
  supportedSpendTargetPct: number
  onExclude: (id: string) => void
  onInclude: (id: string) => void
  onOverrideConflict: (id: string) => void
  detailIdPrefix?: string
}

function SupportedSpendBadge({
  item,
  supportedSpendRuleMet,
  supportedSpendTargetPct,
}: {
  item: CreatorPlanItem
  supportedSpendRuleMet: boolean
  supportedSpendTargetPct: number
}) {
  if (!item.selected || item.supported_by_metadata !== false) return null
  return (
    <span title={plainLanguage(item.status_reason)}>
      <StatusTag tone="warning">
        {supportedSpendRuleMet
          ? `Category/tags weak · allowed within ${supportedSpendTargetPct}% spend rule`
          : `Category/tags weak · fallback below ${supportedSpendTargetPct}% target`}
      </StatusTag>
    </span>
  )
}

function RowActionButton({
  item,
  busy,
  pendingAction,
  holdPending,
  onExclude,
  onInclude,
  onRequestOverride,
}: {
  item: CreatorPlanItem
  busy: boolean
  pendingAction: string | null
  holdPending: boolean
  onExclude: (id: string) => void
  onInclude: (id: string) => void
  onRequestOverride: () => void
}) {
  const excludePending = busy && pendingAction === `Exclude ${item.creator_id}.`
  const includePending = busy && pendingAction === `Include ${item.creator_id}.`
  if (holdPending) {
    return (
      <Button size="sm" variant="secondary" disabled={busy} onClick={onRequestOverride}>
        <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
        Override after review
      </Button>
    )
  }
  if (item.selected) {
    return (
      <Button
        size="sm"
        variant="danger"
        disabled={busy}
        aria-busy={excludePending}
        onClick={() => onExclude(item.creator_id)}
      >
        {excludePending && <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
        {excludePending ? 'Updating…' : 'Exclude'}
      </Button>
    )
  }
  return (
    <Button
      size="sm"
      variant="secondary"
      disabled={busy}
      aria-busy={includePending}
      onClick={() => onInclude(item.creator_id)}
    >
      {includePending && <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
      {includePending ? 'Updating…' : 'Include'}
    </Button>
  )
}

function DetailTags({
  item,
  affectedEffects,
}: {
  item: CreatorPlanItem
  affectedEffects: AgentEffectOut[]
}) {
  const holdPending = item.conflict.active && !item.conflict.override_applied
  return (
    <div className="flex flex-wrap gap-1.5">
      <StatusTag
        tone={item.trend.direction === 'rising' && item.trend.matched ? 'accent' : 'neutral'}
      >
        {item.trend.matched
          ? `${item.trend.topic_label} signal ${item.trend.growth_pct_14d >= 0 ? '+' : ''}${item.trend.growth_pct_14d}%`
          : 'No topic signal match'}
      </StatusTag>
      {item.auditor.review_required && !holdPending && (
        <StatusTag tone="warning">Needs human review</StatusTag>
      )}
      {item.conflict.verify_before_paying && (
        <StatusTag tone="warning">
          <ShieldAlert className="mr-1 h-3 w-3" aria-hidden="true" />
          Verify before paying
        </StatusTag>
      )}
      {item.rising_creator.flagged && (
        <StatusTag tone="accent">
          {item.rising_creator.label} · {item.rising_creator.supporting_posts} posts
          {item.rising_creator.ratio_views_to_followers !== null
            ? ` · ${item.rising_creator.ratio_views_to_followers.toFixed(2)}x followers`
            : ''}
        </StatusTag>
      )}
      {affectedEffects.map((effect) => (
        <StatusTag key={effect.agent} tone="accent">
          {agentAffectsPhrase(effect.agent)}
        </StatusTag>
      ))}
      {item.conflict.active && <StatusTag tone="warning">Agents disagree · payment hold</StatusTag>}
    </div>
  )
}

function ExpandedContent({
  item,
  busy,
  pendingAction,
  affectedEffects,
  disagreementRule,
  holdPending,
  confirmingOverride,
  onConfirmingOverride,
  onOverrideConflict,
  supportedSpendRuleMet,
  supportedSpendTargetPct,
}: CreatorRowProps & {
  affectedEffects: AgentEffectOut[]
  holdPending: boolean
  confirmingOverride: boolean
  onConfirmingOverride: (value: boolean) => void
}) {
  const overridePending = busy && pendingAction === `Override ${item.creator_id}.`
  const needsReview = item.auditor.review_required
  return (
    <>
      <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-600">
        <span>
          Simulated allocation{' '}
          <strong className="tabular-nums text-slate-900">{formatInr(item.allocation_inr)}</strong>
        </span>
        <span>
          Simulated price{' '}
          <strong className="tabular-nums text-slate-900">
            {formatInr(item.simulated_price_inr)}
          </strong>
        </span>
        <span>
          Value per ₹ <strong className="tabular-nums text-slate-900">{item.value_per_rupee.toFixed(2)}</strong>
        </span>
      </div>

      <div className="mt-3">
        <DetailTags item={item} affectedEffects={affectedEffects} />
        <div className="mt-2 flex flex-wrap gap-1.5">
          <SupportedSpendBadge
            item={item}
            supportedSpendRuleMet={supportedSpendRuleMet}
            supportedSpendTargetPct={supportedSpendTargetPct}
          />
        </div>
      </div>

      {holdPending && confirmingOverride && (
        <div className="mt-4 border-l-2 border-amber-400 pl-3 text-xs leading-5 text-amber-950">
          <p>
            Confirm that a human reviewed the conflicting evidence below. Overriding creates a new
            revision, lifts the payment hold so the creator is eligible, and keeps the original
            evidence and Verify before paying note on record.
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="primary"
              disabled={busy}
              aria-busy={overridePending}
              onClick={() => onOverrideConflict(item.creator_id)}
            >
              {overridePending && (
                <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              )}
              {overridePending ? 'Updating…' : 'Confirm override after review'}
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={busy}
              onClick={() => onConfirmingOverride(false)}
            >
              Cancel
            </Button>
          </div>
        </div>
      )}

      {item.conflict.active && (
        <div className="mt-4 border-l-2 border-amber-400 pl-3 text-sm text-amber-950">
          <div className="flex items-start gap-2">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <div className="min-w-0">
              <div className="font-semibold">Payment hold: Verify before paying</div>
              <p className="mt-1 leading-5">
                {plainLanguage(item.conflict.message ?? '')}
              </p>
              {item.conflict.evidence.length > 0 && (
                <ul className="mt-1.5 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-900">
                  {item.conflict.evidence.map((evidence) => (
                    <li key={evidence}>{plainLanguage(evidence)}</li>
                  ))}
                </ul>
              )}
              <div className="mt-1.5 text-xs leading-5 text-amber-900">
                {item.conflict.spend_cap_inr !== null &&
                  (item.conflict.spend_cap_enforced
                    ? `Enforced hold: SIMULATED ${formatInr(item.conflict.effective_spend_cap_inr ?? item.conflict.spend_cap_inr)} until a human confirms review. `
                    : `Original hold cap: SIMULATED ${formatInr(item.conflict.spend_cap_inr)} (lifted after human review). `)}
                {item.conflict.override_applied && item.conflict.override_note
                  ? plainLanguage(item.conflict.override_note)
                  : ''}
              </div>
            </div>
          </div>
        </div>
      )}

      <CreatorDetails
        item={item}
        affectedEffects={affectedEffects}
        disagreementRule={disagreementRule}
        needsReview={needsReview}
      />
    </>
  )
}

export function CreatorRow(props: CreatorRowProps) {
  const { item, busy, pendingAction, agentEffects, detailIdPrefix = 'creator' } = props
  const [expanded, setExpanded] = useState(false)
  const [confirmingOverride, setConfirmingOverride] = useState(false)
  const holdPending = item.conflict.active && !item.conflict.override_applied
  const affectedEffects = effectsForCreator(agentEffects, item.creator_id)
  const flag = creatorFlag(item)
  const detailId = `${detailIdPrefix}-details-${item.creator_id}`

  function requestOverride() {
    setExpanded(true)
    setConfirmingOverride(true)
  }

  return (
    <>
      <tr className="border-b border-slate-100 last:border-b-0 hover:bg-slate-50/60">
        <td className="px-4 py-3 align-top">
          <button
            type="button"
            onClick={() => setExpanded((value) => !value)}
            aria-expanded={expanded}
            aria-controls={detailId}
            className="inline-flex items-center gap-1 text-left text-sm font-semibold text-slate-950 hover:text-teal-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50"
          >
            {item.creator_id}
            {expanded ? (
              <ChevronUp className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
            )}
          </button>
          <div className="mt-1">
            <StatusTag tone={statusTone(item.selection_status)}>
              {selectionStatusLabel(item.selection_status)}
            </StatusTag>
          </div>
        </td>
        <td className="px-4 py-3 align-top">
          <div className="text-sm text-slate-700">{item.primary_topic}</div>
          <div className="text-xs text-slate-500">{item.category_name}</div>
        </td>
        <td className="px-4 py-3 text-sm tabular-nums text-slate-700">
          {formatViews(item.subscribers)}
        </td>
        <td className="px-4 py-3 text-sm tabular-nums text-slate-700">
          {Math.round(item.auditor.brand_relevance * 100)}%
        </td>
        <td className="px-4 py-3 align-top">
          <div className="text-sm font-medium tabular-nums text-slate-950">
            {formatInr(item.allocation_inr)}
          </div>
          {formatInr(item.simulated_price_inr) !== formatInr(item.allocation_inr) && (
            <div className="text-xs tabular-nums text-slate-500">
              list {formatInr(item.simulated_price_inr)}
            </div>
          )}
        </td>
        <td className="px-4 py-3 align-top">
          <div className="text-sm font-medium tabular-nums text-slate-950">
            {formatViews(item.predicted_views)}
          </div>
          <div className="text-xs tabular-nums text-slate-500">
            {formatViews(item.lower_views)} – {formatViews(item.upper_views)}
          </div>
        </td>
        <td className="px-4 py-3 align-top">
          <StatusTag tone={item.history.sufficient_history ? 'neutral' : 'warning'}>
            {historyLabel(item)}
          </StatusTag>
        </td>
        <td className="max-w-[190px] px-4 py-3 align-top">
          {flag ? (
            <StatusTag tone={flag.tone} className="whitespace-normal text-left">
              {flag.text}
            </StatusTag>
          ) : (
            <span className="text-xs text-slate-400">None</span>
          )}
        </td>
        <td className="px-4 py-3 align-top">
          <div className="flex flex-wrap justify-end gap-1.5">
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setExpanded((value) => !value)}
              aria-expanded={expanded}
              aria-controls={detailId}
            >
              Details
            </Button>
            <RowActionButton
              item={item}
              busy={busy}
              pendingAction={pendingAction}
              holdPending={holdPending}
              onExclude={props.onExclude}
              onInclude={props.onInclude}
              onRequestOverride={requestOverride}
            />
          </div>
        </td>
      </tr>
      {expanded && (
        <tr className="border-b border-slate-200 last:border-b-0 bg-slate-50/50">
          <td colSpan={9} className="px-4 py-5 sm:px-5">
            <div id={detailId}>
              <ExpandedContent
                {...props}
                affectedEffects={affectedEffects}
                holdPending={holdPending}
                confirmingOverride={confirmingOverride}
                onConfirmingOverride={setConfirmingOverride}
              />
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

export function CreatorMobileRow(props: CreatorRowProps) {
  const { item, busy, pendingAction, agentEffects } = props
  const [expanded, setExpanded] = useState(false)
  const [confirmingOverride, setConfirmingOverride] = useState(false)
  const holdPending = item.conflict.active && !item.conflict.override_applied
  const affectedEffects = effectsForCreator(agentEffects, item.creator_id)
  const flag = creatorFlag(item)
  const detailId = `creator-mobile-details-${item.creator_id}`

  function requestOverride() {
    setExpanded(true)
    setConfirmingOverride(true)
  }

  return (
    <li className="border-b border-slate-200 last:border-b-0">
      <div className="px-4 py-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <button
              type="button"
              onClick={() => setExpanded((value) => !value)}
              aria-expanded={expanded}
              aria-controls={detailId}
              className="inline-flex items-center gap-1 text-left text-sm font-semibold text-slate-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50"
            >
              {item.creator_id}
              {expanded ? (
                <ChevronUp className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
              )}
            </button>
            <div className="mt-1 text-xs text-slate-500">
              {item.primary_topic} · {formatViews(item.subscribers)} followers · fit{' '}
              {Math.round(item.auditor.brand_relevance * 100)}%
            </div>
          </div>
          <StatusTag tone={statusTone(item.selection_status)}>
            {selectionStatusLabel(item.selection_status)}
          </StatusTag>
        </div>

        <div className="mt-2 flex flex-wrap items-baseline gap-x-3 gap-y-1 text-xs tabular-nums text-slate-600">
          <span className="font-medium text-slate-950">{formatInr(item.allocation_inr)}</span>
          <span>{formatViews(item.predicted_views)} expected views</span>
          <span>
            ({formatViews(item.lower_views)} – {formatViews(item.upper_views)})
          </span>
          <span>· {historyLabel(item)}</span>
        </div>

        {flag && (
          <div className="mt-2">
            <StatusTag tone={flag.tone} className="whitespace-normal text-left">
              {flag.text}
            </StatusTag>
          </div>
        )}

        <div className="mt-3 flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setExpanded((value) => !value)}
            aria-expanded={expanded}
            aria-controls={detailId}
          >
            Details
          </Button>
          <RowActionButton
            item={item}
            busy={busy}
            pendingAction={pendingAction}
            holdPending={holdPending}
            onExclude={props.onExclude}
            onInclude={props.onInclude}
            onRequestOverride={requestOverride}
          />
        </div>
      </div>
      {expanded && (
        <div id={detailId} className="border-t border-slate-200 bg-slate-50/60 px-4 py-4">
          <ExpandedContent
            {...props}
            affectedEffects={affectedEffects}
            holdPending={holdPending}
            confirmingOverride={confirmingOverride}
            onConfirmingOverride={setConfirmingOverride}
          />
        </div>
      )}
    </li>
  )
}
