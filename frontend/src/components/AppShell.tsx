import type { ReactNode } from 'react'
import {
  Activity,
  History,
  LayoutDashboard,
  PenLine,
  Users,
} from 'lucide-react'
import type { HealthOut } from '../types'

export type WorkspaceTab = 'planner' | 'overview' | 'creators' | 'intelligence' | 'history'

const NAV_ITEMS: Array<{
  id: WorkspaceTab
  label: string
  shortLabel: string
  icon: typeof LayoutDashboard
  campaignOnly: boolean
}> = [
  { id: 'overview', label: 'Overview', shortLabel: 'Overview', icon: LayoutDashboard, campaignOnly: true },
  { id: 'planner', label: 'Campaign Planner', shortLabel: 'Planner', icon: PenLine, campaignOnly: false },
  { id: 'creators', label: 'Creators', shortLabel: 'Creators', icon: Users, campaignOnly: true },
  { id: 'intelligence', label: 'Intelligence', shortLabel: 'Intel', icon: Activity, campaignOnly: true },
  { id: 'history', label: 'Revision History', shortLabel: 'History', icon: History, campaignOnly: true },
]

function BrandMark({ size = 'md' }: { size?: 'sm' | 'md' }) {
  const boxClass = size === 'sm' ? 'h-8 w-8' : 'h-9 w-9'
  return (
    <span
      className={`relative flex shrink-0 items-center justify-center overflow-hidden rounded-[10px] bg-indigo-500 shadow-[0_10px_24px_-10px_rgba(99,102,241,0.9)] ring-1 ring-white/20 ${boxClass}`}
    >
      <svg viewBox="0 0 36 36" className="h-full w-full" aria-hidden="true">
        <path
          d="M8 25.5C12.5 25.5 14 11.5 21.5 11.5C25.2 11.5 27.5 14 27.5 17.5"
          fill="none"
          stroke="white"
          strokeWidth="2.1"
          strokeLinecap="round"
        />
        <path
          d="M12 29C16 29 18.5 22.5 21.5 17.5"
          fill="none"
          stroke="white"
          strokeOpacity="0.42"
          strokeWidth="2.1"
          strokeLinecap="round"
        />
        <circle cx="27.5" cy="17.5" r="2.2" fill="#c7d2fe" />
      </svg>
    </span>
  )
}

function ServiceStatus({ health }: { health: HealthOut | null }) {
  const healthy = health?.status === 'healthy'
  return (
    <div>
      <div className="flex items-center justify-between gap-2">
        <span className="cp-eyebrow text-white/50">System context</span>
        <span className="inline-flex items-center gap-1.5 text-[10px] text-white/60">
          <span
            className={`h-1.5 w-1.5 rounded-full ${healthy ? 'bg-emerald-400' : 'bg-amber-400'}`}
            aria-hidden="true"
          />
          {healthy ? 'Live' : 'Checking'}
        </span>
      </div>
      <dl className="mt-3 space-y-2.5 text-[11px] leading-4">
        <div className="flex items-baseline justify-between gap-3">
          <dt className="text-white/50">As of</dt>
          <dd className="text-right font-medium text-white/75">
            {health?.as_of_date ?? '2024-12-10'}
          </dd>
        </div>
        <div className="flex items-baseline justify-between gap-3">
          <dt className="shrink-0 text-white/50">Predictions</dt>
          <dd className="text-right font-medium text-white/75">
            {health?.prediction_label ?? 'Loading'}
          </dd>
        </div>
        <div className="flex items-baseline justify-between gap-3">
          <dt className="text-white/50">Pricing</dt>
          <dd className="text-right font-medium text-white/75">
            {health?.pricing_label ?? 'SIMULATED'}
          </dd>
        </div>
        <div className="flex items-baseline justify-between gap-3">
          <dt className="text-white/50">Trends</dt>
          <dd className="text-right font-medium text-white/75">Wikipedia proxy</dd>
        </div>
      </dl>
    </div>
  )
}

export function AppShell({
  health,
  activeTab,
  onSelectTab,
  hasCampaign,
  children,
}: {
  health: HealthOut | null
  activeTab: WorkspaceTab
  onSelectTab: (tab: WorkspaceTab) => void
  hasCampaign: boolean
  children: ReactNode
}) {
  const visibleItems = NAV_ITEMS.filter((item) => !item.campaignOnly || hasCampaign)

  return (
    <div className="min-h-screen text-slate-950">
      <div className="mx-auto flex min-h-screen max-w-[1800px]">
        <aside className="sticky top-0 hidden h-screen w-[236px] shrink-0 flex-col overflow-hidden border-r border-white/10 bg-[#080c17] text-white lg:flex">
          <div
            className="pointer-events-none absolute inset-0"
            style={{
              backgroundImage:
                'radial-gradient(420px 260px at 70% -5%, rgba(99,102,241,0.26), transparent 70%)',
            }}
            aria-hidden="true"
          />
          <div className="relative flex items-center gap-3 px-5 py-5">
            <BrandMark />
            <div className="min-w-0">
              <div className="truncate text-[15px] font-semibold tracking-[-0.02em] text-white">
                Creator Pilot
              </div>
              <div className="cp-eyebrow mt-0.5 text-[9px] text-white/50">Intelligence workspace</div>
            </div>
          </div>

          <div className="relative mx-5 h-px bg-white/10" />

          <nav aria-label="Workspace sections" className="relative flex-1 px-3 py-4">
            <div className="cp-eyebrow px-3 pb-2 text-white/45">Workspace</div>
            <ul className="space-y-1">
              {visibleItems.map((item) => {
                const Icon = item.icon
                const active = activeTab === item.id
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => onSelectTab(item.id)}
                      aria-current={active ? 'page' : undefined}
                      className={`group relative flex min-h-10 w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400/70 ${
                        active
                          ? 'bg-white/[0.08] font-medium text-white shadow-[inset_0_1px_0_rgba(255,255,255,0.06)]'
                          : 'text-slate-400 hover:bg-white/[0.04] hover:text-white'
                      }`}
                    >
                      {active && (
                        <span
                          className="absolute left-0 top-2.5 bottom-2.5 w-0.5 rounded-full bg-indigo-400"
                          aria-hidden="true"
                        />
                      )}
                      <span
                        className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-md border transition-colors ${
                          active
                            ? 'border-indigo-300/20 bg-indigo-400/15 text-indigo-200'
                            : 'border-white/[0.06] bg-white/[0.03] text-slate-500 group-hover:text-slate-300'
                        }`}
                      >
                        <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                      </span>
                      <span className="truncate">{item.label}</span>
                    </button>
                  </li>
                )
              })}
            </ul>
          </nav>

          <div className="relative border-t border-white/10 bg-black/20 px-5 py-4">
            <ServiceStatus health={health} />
          </div>
        </aside>

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="sticky top-0 z-30 border-b border-white/10 bg-[#080c17]/95 text-white backdrop-blur lg:hidden">
            <div className="flex items-center justify-between gap-3 px-4 py-3">
              <div className="flex min-w-0 items-center gap-2.5">
                <BrandMark size="sm" />
                <div className="min-w-0">
                  <div className="truncate text-sm font-semibold tracking-[-0.02em]">
                    Creator Pilot
                  </div>
                  <div className="text-[10px] text-white/55">
                    As of {health?.as_of_date ?? '2024-12-10'} · {health?.pricing_label ?? 'SIMULATED'}
                  </div>
                </div>
              </div>
              <div className="max-w-[46%] text-right text-[9px] leading-3.5 text-white/60">
                <div>{health?.prediction_label ?? 'Status loading'}</div>
              </div>
            </div>
            <nav
              aria-label="Workspace sections"
              className="grid auto-cols-fr grid-flow-col border-t border-white/10 px-2 py-1.5"
            >
              {visibleItems.map((item) => {
                const Icon = item.icon
                const active = activeTab === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => onSelectTab(item.id)}
                    aria-current={active ? 'page' : undefined}
                    aria-label={item.label}
                    className={`relative flex min-h-9 items-center justify-center gap-1.5 rounded-md px-1.5 text-[11px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400/70 ${
                      active
                        ? 'bg-white/[0.07] text-white'
                        : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-100'
                    }`}
                  >
                    <Icon
                      className={`hidden h-3.5 w-3.5 sm:block ${active ? 'text-indigo-300' : 'text-slate-500'}`}
                      aria-hidden="true"
                    />
                    <span>{item.shortLabel}</span>
                    {active && (
                      <span
                        className="absolute bottom-0 left-3 right-3 h-0.5 rounded-full bg-indigo-400"
                        aria-hidden="true"
                      />
                    )}
                  </button>
                )
              })}
            </nav>
          </header>

          <main className="mx-auto w-full max-w-[1380px] flex-1 px-4 py-5 sm:px-6 lg:px-8 lg:py-7">
            {children}
          </main>
        </div>
      </div>
    </div>
  )
}
