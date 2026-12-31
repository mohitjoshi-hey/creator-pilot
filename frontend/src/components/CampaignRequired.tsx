import { ArrowRight } from 'lucide-react'
import type { RouteId } from '../lib/router'
import { routeMeta } from '../lib/router'
import { Button, Panel } from './ui'

export function CampaignRequired({
  route,
  onOpenPlanner,
}: {
  route: RouteId
  onOpenPlanner: () => void
}) {
  const meta = routeMeta(route)
  return (
    <div className="cp-fade-in">
      <header className="mb-6">
        <h1 className="text-2xl font-semibold tracking-[-0.025em] text-slate-950">
          {meta.label}
        </h1>
        <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-500">{meta.description}</p>
      </header>
      <Panel className="p-6">
        <h2 className="text-base font-semibold text-slate-950">Create a campaign first</h2>
        <p className="mt-1 max-w-xl text-sm leading-6 text-slate-500">
          This page shows details for the active campaign. Start in Campaign Planner and generate
          a plan to unlock creators, insights and revision history.
        </p>
        <div className="mt-5">
          <Button variant="primary" onClick={onOpenPlanner}>
            Open Campaign Planner
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </Panel>
    </div>
  )
}
