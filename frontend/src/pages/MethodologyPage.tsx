import { AlertTriangle, BookOpen, ShieldCheck } from 'lucide-react'
import { formatNumber } from '../api'
import type { CampaignOut, HealthOut } from '../types'
import type { RouteId } from '../lib/router'
import {
  ESTIMATE_DISCLOSURE,
  PRICING_DISCLOSURE,
  REVIEW_DISCLOSURE,
  TOPIC_DISCLOSURE,
  estimateTitle,
} from '../lib/copy'
import { ChangePlanLink } from '../components/ChangePlanLink'
import { MethodologySections } from '../components/MethodologySections'
import { PageHeader } from '../components/PageHeader'
import { Panel, StatusTag } from '../components/ui'

export function MethodologyPage({
  campaign,
  health,
  onNavigate,
}: {
  campaign: CampaignOut | null
  health: HealthOut | null
  onNavigate: (route: RouteId) => void
}) {
  const asOfDate = campaign?.as_of_date ?? health?.as_of_date ?? '2024-12-10'
  const revision = campaign?.current_revision ?? null
  const caveats = revision?.items[0]?.prediction.caveats ?? []

  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Methodology"
        description="How Creator Pilot interprets a brief, estimates performance, reads topic signals and allocates budget."
        actions={campaign ? <ChangePlanLink onNavigate={onNavigate} /> : undefined}
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_280px] lg:items-start">
        <div className="space-y-6">
          <Panel className="p-5">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
              <div>
                <h2 className="text-sm font-semibold text-slate-950">Important disclosures</h2>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  <StatusTag tone="accent">APPROXIMATE DAY-7 PROXY</StatusTag>
                  <StatusTag tone="warning">SIMULATED prices</StatusTag>
                </div>
                <ul className="mt-2 list-disc space-y-1.5 pl-4 text-sm leading-6 text-slate-700">
                  <li>{ESTIMATE_DISCLOSURE}</li>
                  <li>{PRICING_DISCLOSURE}</li>
                  <li>{TOPIC_DISCLOSURE}</li>
                  <li>{REVIEW_DISCLOSURE}</li>
                </ul>
              </div>
            </div>
          </Panel>

          <MethodologySections asOfDate={asOfDate} caveats={caveats} />
        </div>

        <aside className="space-y-4 lg:sticky lg:top-6">
          <Panel className="p-4">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
              <BookOpen className="h-4 w-4" aria-hidden="true" />
              Method summary
            </div>
            <dl className="mt-3 space-y-3 text-sm">
              <div>
                <dt className="text-xs text-slate-500">Data as of</dt>
                <dd className="mt-0.5 font-medium tabular-nums text-slate-900">{asOfDate}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Performance estimate</dt>
                <dd className="mt-0.5 font-medium text-slate-900">
                  {campaign
                    ? estimateTitle(campaign.predictor_mode, campaign.prediction_label)
                    : 'Estimated creator views'}
                </dd>
                <dd className="mt-0.5 text-xs leading-5 text-slate-500">
                  APPROXIMATE DAY-7 PROXY, not verified day-7 views
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Pricing</dt>
                <dd className="mt-0.5 font-medium text-slate-900">SIMULATED planning estimates</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Topic signal</dt>
                <dd className="mt-0.5 font-medium text-slate-900">
                  Indicative public attention proxy
                </dd>
              </div>
              {revision && (
                <div>
                  <dt className="text-xs text-slate-500">Current shortlist</dt>
                  <dd className="mt-0.5 text-xs leading-5 text-slate-600">
                    {formatNumber(revision.pool_size, 0)} creators considered ·{' '}
                    {formatNumber(revision.relevant_candidates, 0)} relevant ·{' '}
                    {formatNumber(revision.eligible_candidates, 0)} eligible
                  </dd>
                </div>
              )}
            </dl>
          </Panel>

          <Panel className="p-4">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              Privacy
            </div>
            <p className="mt-2 text-xs leading-5 text-slate-600">
              All creator references are pseudonymous. No creator contact is made, and no
              unnecessary personal information is shown.
            </p>
          </Panel>
        </aside>
      </div>
    </div>
  )
}
