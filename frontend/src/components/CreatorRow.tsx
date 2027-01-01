import { useState } from 'react'
import { ChevronDown, ChevronUp, RefreshCw, ShieldAlert } from 'lucide-react'
import { formatInr, formatViews } from '../api'
import type { AgentEffectOut, CreatorPlanItem } from '../types'
import { agentAffectsPhrase, plainLanguage, selectionStatusLabel } from '../lib/copy'
import { Button, StatusTag, type Tone } from './ui'
import { CreatorDetails } from './CreatorDetails'

function statusTone(status: CreatorPlanItem['selection_status']): Tone {
  if (status === 'selected') return 'success'
  if (status === 'excluded') return 'danger'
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

export function CreatorRow({
  item,
  busy,
  pendingAction,
  agentEffects,
  disagreementRule,
  supportedSpendRuleMet,
  supportedSpendTargetPct,
  onExclude,
  onInclude,
  onOverrideConflict,
}: {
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
}) {
  const [expanded, setExpanded] = useState(false)
  const [confirmingOverride, setConfirmingOverride] = useState(false)
  const holdPending = item.conflict.active && !item.conflict.override_applied
  const needsReview = item.auditor.review_required
  const affectedEffects = effectsForCreator(agentEffects, item.creator_id)
  const excludePending = busy && pendingAction === `Exclude ${item.creator_id}.`
  const includePending = busy && pendingAction === `Include ${item.creator_id}.`
  const overridePending = busy && pendingAction === `Override ${item.creator_id}.`

  return (
    <div
      className={`border-b border-slate-200 last:border-b-0 ${
        item.selected ? 'bg-white' : 'bg-slate-50/40'
      }`}
    >
      <div className="px-4 py-4 sm:px-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold text-slate-950">{item.creator_id}</span>
              <StatusTag tone={statusTone(item.selection_status)}>
                {selectionStatusLabel(item.selection_status)}
              </StatusTag>
              {item.rising_creator.flagged && (
                <span title={item.rising_creator.note}>
                  <StatusTag tone="accent">Emerging creator to review</StatusTag>
                </span>
              )}
              {item.selected && item.supported_by_metadata === false && (
                <span title={plainLanguage(item.status_reason)}>
                  <StatusTag tone="warning">
                    {supportedSpendRuleMet
                      ? `Category/tags weak · allowed within ${supportedSpendTargetPct}% spend rule`
                      : `Category/tags weak · fallback below ${supportedSpendTargetPct}% target`}
                  </StatusTag>
                </span>
              )}
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
              <StatusTag tone="accent">{item.primary_topic}</StatusTag>
              <span>{item.category_name}</span>
              <span aria-hidden="true">·</span>
              <span>{formatViews(item.subscribers)} subscribers</span>
              <span aria-hidden="true">·</span>
              <span>topic confidence {Math.round((item.topic_confidence ?? 0) * 100)}%</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => setExpanded((value) => !value)}
              aria-expanded={expanded}
              aria-controls={`creator-details-${item.creator_id}`}
            >
              {expanded ? (
                <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              Details
            </Button>
            {holdPending ? (
              <Button
                size="sm"
                variant="secondary"
                disabled={busy}
                onClick={() => setConfirmingOverride(true)}
              >
                <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
                Override hold after review
              </Button>
            ) : item.selected ? (
              <Button
                size="sm"
                variant="danger"
                disabled={busy}
                aria-busy={excludePending}
                onClick={() => onExclude(item.creator_id)}
              >
                {excludePending && (
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                )}
                {excludePending ? 'Updating plan...' : 'Exclude'}
              </Button>
            ) : (
              <Button
                size="sm"
                variant="secondary"
                disabled={busy}
                aria-busy={includePending}
                onClick={() => onInclude(item.creator_id)}
              >
                {includePending && (
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                )}
                {includePending ? 'Updating plan...' : 'Include'}
              </Button>
            )}
          </div>
        </div>

        {holdPending && confirmingOverride && (
          <div className="mt-4 rounded-md border border-amber-300 bg-amber-50 p-3 text-xs leading-5 text-amber-950">
            <p>
              Confirm that a human reviewed the conflicting evidence below. Overriding creates a
              new revision, lifts the payment hold so the creator is eligible, and keeps the
              original evidence and Verify before paying note on record.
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
                {overridePending ? 'Updating plan...' : 'Confirm override after review'}
              </Button>
              <Button
                size="sm"
                variant="secondary"
                disabled={busy}
                onClick={() => setConfirmingOverride(false)}
              >
                Cancel
              </Button>
            </div>
          </div>
        )}

        <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 text-sm sm:grid-cols-4">
          <div>
            <dt className="text-xs text-slate-500">Brand fit</dt>
            <dd className="mt-0.5 font-semibold tabular-nums text-slate-900">
              {Math.round(item.auditor.brand_relevance * 100)}%
            </dd>
            <div className="text-xs text-slate-500">
              {Math.round((item.auditor.data_completeness ?? 0) * 100)}% data completeness
            </div>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Simulated allocation</dt>
            <dd className="mt-0.5 font-semibold tabular-nums text-slate-900">
              {formatInr(item.allocation_inr)}
            </dd>
            <div className="text-xs tabular-nums text-slate-500">
              Simulated price {formatInr(item.simulated_price_inr)} · value/₹{' '}
              {item.value_per_rupee.toFixed(2)}
            </div>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Estimated views</dt>
            <dd className="mt-0.5 font-semibold tabular-nums text-slate-900">
              {formatViews(item.predicted_views)}
            </dd>
            <div className="text-xs tabular-nums text-slate-500">
              80% {formatViews(item.lower_views)} – {formatViews(item.upper_views)}
            </div>
          </div>
          <div>
            <dt className="text-xs text-slate-500">History</dt>
            <dd className="mt-0.5">
              <StatusTag tone={item.history.sufficient_history ? 'neutral' : 'warning'}>
                {historyLabel(item)}
              </StatusTag>
            </dd>
          </div>
        </dl>

        <div className="mt-3 flex flex-wrap gap-1.5">
          <StatusTag
            tone={item.trend.direction === 'rising' && item.trend.matched ? 'accent' : 'neutral'}
          >
            {item.trend.matched
              ? `${item.trend.topic_label} signal ${item.trend.growth_pct_14d >= 0 ? '+' : ''}${item.trend.growth_pct_14d}%`
              : 'No topic signal match'}
          </StatusTag>
          {needsReview && !item.conflict.active && (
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
      </div>

      {item.conflict.active && (
        <div className="mx-4 mb-4 rounded-md border border-amber-200 bg-amber-50 px-3.5 py-3 text-sm text-amber-950 sm:mx-5">
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <div className="min-w-0">
              <div className="font-semibold">Payment hold: Verify before paying</div>
              <p className="mt-1 leading-5">{plainLanguage(item.conflict.message ?? '')}</p>
              {item.conflict.evidence.length > 0 && (
                <ul className="mt-2 list-disc space-y-0.5 pl-4 text-xs leading-5 text-amber-900">
                  {item.conflict.evidence.map((evidence) => (
                    <li key={evidence}>{plainLanguage(evidence)}</li>
                  ))}
                </ul>
              )}
              <div className="mt-1.5 text-xs leading-5 text-amber-800">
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

      {expanded && (
        <CreatorDetails
          item={item}
          affectedEffects={affectedEffects}
          disagreementRule={disagreementRule}
          needsReview={needsReview}
        />
      )}
    </div>
  )
}
