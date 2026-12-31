import type { CampaignOut } from '../types'
import { formatInr } from '../api'
import { plainLanguage } from '../lib/copy'
import { StatusTag } from './ui'

function Field({
  label,
  children,
  className = '',
}: {
  label: string
  children: React.ReactNode
  className?: string
}) {
  return (
    <div className={className}>
      <dt className="text-xs font-medium text-slate-500">{label}</dt>
      <dd className="mt-1 text-sm leading-5 text-slate-800">{children}</dd>
    </div>
  )
}

export function BriefSummary({ campaign }: { campaign: CampaignOut }) {
  const revision = campaign.current_revision
  const brief = campaign.parsed.brief
  const constraints = revision.constraints
  const goLiveStated = Boolean(brief.go_live_date)

  return (
    <div>
      <dl className="grid gap-x-6 gap-y-5 sm:grid-cols-2 lg:grid-cols-3">
        <Field label="Product or service">{brief.product || 'Not stated'}</Field>
        <Field label="Audience">{brief.audience || 'Not stated'}</Field>
        <Field label="Primary goal">{brief.goal_metric}</Field>
        <Field label="Budget">
          <span className="tabular-nums">
            {formatInr(brief.budget_inr ?? revision.budget_inr)}
          </span>
        </Field>
        <Field label="Go-live date">
          <span className="tabular-nums">{brief.go_live_date ?? revision.go_live.date}</span>{' '}
          <span className="text-xs text-slate-500">
            ({goLiveStated ? 'stated by manager' : 'assumed, 7 days after data date'})
          </span>
        </Field>
        <Field label="Platform">
          {constraints.platform}
          <span className="text-slate-400"> · </span>
          {campaign.as_of_date} data
        </Field>

        <Field label="Focus topics" className="sm:col-span-2 lg:col-span-3">
          <div className="flex flex-wrap gap-1.5">
            {brief.topics.length > 0 ? (
              brief.topics.map((topic) => (
                <StatusTag key={topic} tone="accent">
                  {topic}
                </StatusTag>
              ))
            ) : (
              <span className="text-slate-500">No specific topics mapped</span>
            )}
          </div>
        </Field>

        <Field label="Campaign relevance filter" className="sm:col-span-2 lg:col-span-3">
          {constraints.campaign_topics.length > 0 ? (
            <div className="flex flex-wrap gap-1.5">
              {constraints.campaign_topics.map((topic) => (
                <StatusTag key={topic} tone="accent">
                  {topic}
                </StatusTag>
              ))}
            </div>
          ) : (
            <span className="text-slate-600">
              {plainLanguage(
                revision.relevance_filter_note ||
                  'No topic matched, so no relevance filter was applied. All creators were considered for relevance.',
              )}
            </span>
          )}
        </Field>

        <Field label="Priorities">
          {constraints.priorities.length > 0 ? (
            <div className="flex flex-wrap gap-1.5">
              {constraints.priorities.map((priority) => (
                <StatusTag key={priority} tone="neutral">
                  {priority}
                </StatusTag>
              ))}
            </div>
          ) : (
            <span className="text-slate-500">None specified</span>
          )}
        </Field>

        <Field label="Creator categories">
          {brief.creator_categories.length > 0 ? brief.creator_categories.join(', ') : 'No preference'}
        </Field>

        <Field label="Things to avoid">
          {brief.things_to_avoid.length > 0 ? brief.things_to_avoid.join(', ') : 'None specified'}
        </Field>

        <Field label="Creators to include">
          {constraints.included_creators.length > 0
            ? constraints.included_creators.join(', ')
            : 'None'}
        </Field>

        <Field label="Creators to exclude">
          {constraints.excluded_creators.length > 0
            ? constraints.excluded_creators.join(', ')
            : 'None'}
        </Field>
      </dl>

      {brief.assumptions.length > 0 && (
        <div className="mt-5 border-t border-slate-100 pt-4">
          <div className="text-xs font-medium text-slate-500">Assumptions made</div>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-sm leading-5 text-slate-600">
            {brief.assumptions.map((assumption) => (
              <li key={assumption}>{plainLanguage(assumption)}</li>
            ))}
          </ul>
        </div>
      )}

      {campaign.parsed.warnings.length > 0 && (
        <div className="mt-4 border-t border-slate-100 pt-4">
          <div className="text-xs font-medium text-amber-700">Brief notes</div>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-sm leading-5 text-amber-800">
            {campaign.parsed.warnings.map((warning) => (
              <li key={warning}>{plainLanguage(warning)}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
