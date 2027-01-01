import { ArrowRight } from 'lucide-react'
import type { CampaignOut } from '../types'
import type { RouteId } from '../lib/router'
import { CampaignStatusBar } from '../components/CampaignStatusBar'
import { PageHeader } from '../components/PageHeader'
import { OverviewContent } from '../components/OverviewTab'
import { RecommendationSummary } from '../components/RecommendationSummary'
import { Button, Panel } from '../components/ui'

export function OverviewPage({
  campaign,
  loading,
  error,
  onApprove,
  onNavigate,
}: {
  campaign: CampaignOut | null
  loading: boolean
  error: string | null
  onApprove: () => void
  onNavigate: (route: RouteId) => void
}) {
  if (!campaign) {
    return (
      <div className="cp-fade-in">
        <PageHeader
          title="Overview"
          description="A snapshot of your current campaign plan and what needs attention."
        />
        <Panel className="p-6">
          <h2 className="text-base font-semibold text-slate-950">No campaign yet</h2>
          <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-500">
            Start with a campaign brief in Campaign Planner. Creator Pilot will interpret the
            requirements, recommend creators, allocate your budget and show expected performance.
          </p>
          <div className="mt-5 grid gap-4 border-t border-slate-100 pt-5 sm:grid-cols-3">
            {[
              {
                title: 'Describe the campaign',
                body: 'Product, budget, priorities and any creators to include or exclude.',
              },
              {
                title: 'Review the plan',
                body: 'See suitable creators, budget allocation and approximate view estimates.',
              },
              {
                title: 'Refine and approve',
                body: 'Adjust budget or constraints, compare revisions and approve the final plan.',
              },
            ].map((item, index) => (
              <div key={item.title}>
                <div className="text-xs font-medium text-slate-400">Step {index + 1}</div>
                <div className="mt-1 text-sm font-semibold text-slate-900">{item.title}</div>
                <p className="mt-1 text-xs leading-5 text-slate-500">{item.body}</p>
              </div>
            ))}
          </div>
          <div className="mt-6">
            <Button variant="primary" onClick={() => onNavigate('planner')}>
              Open Campaign Planner
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>
        </Panel>
      </div>
    )
  }

  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Overview"
        description="A snapshot of your current campaign plan and what needs attention."
        actions={
          <Button size="sm" variant="secondary" onClick={() => onNavigate('planner')}>
            Open Campaign Planner
          </Button>
        }
      />
      <RecommendationSummary
        campaign={campaign}
        onOpenCreators={() => onNavigate('creators')}
        onOpenHistory={() => onNavigate('history')}
      />
      <CampaignStatusBar
        campaign={campaign}
        onApprove={onApprove}
        loading={loading}
        error={error}
      />
      <OverviewContent
        campaign={campaign}
        onOpenCreators={() => onNavigate('creators')}
        onOpenInsights={() => onNavigate('insights')}
        onOpenHistory={() => onNavigate('history')}
      />
    </div>
  )
}
