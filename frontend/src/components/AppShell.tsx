import { useEffect, useRef, useState, type ReactNode } from 'react'
import {
  BookOpen,
  ChartNoAxesCombined,
  History,
  LayoutDashboard,
  Menu,
  PenLine,
  Users,
  X,
} from 'lucide-react'
import type { HealthOut } from '../types'
import { conversationDockPadding } from '../lib/layout'
import { ROUTES, pathForRoute, type RouteId } from '../lib/router'

const NAV_ICONS: Record<RouteId, typeof LayoutDashboard> = {
  overview: LayoutDashboard,
  planner: PenLine,
  creators: Users,
  insights: ChartNoAxesCombined,
  history: History,
  methodology: BookOpen,
}

const WORKSPACE_ROUTES = ROUTES.filter((item) => item.id !== 'methodology')
const REFERENCE_ROUTES = ROUTES.filter((item) => item.id === 'methodology')

function BrandMark() {
  return (
    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-slate-900 text-xs font-semibold tracking-tight text-white">
      CP
    </span>
  )
}

function NavLink({
  route,
  active,
  onNavigate,
}: {
  route: (typeof ROUTES)[number]
  active: boolean
  onNavigate: (route: RouteId) => void
}) {
  const Icon = NAV_ICONS[route.id]
  return (
    <a
      href={pathForRoute(route.id)}
      aria-current={active ? 'page' : undefined}
      onClick={(event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) {
          return
        }
        event.preventDefault()
        onNavigate(route.id)
      }}
      className={`flex min-h-9 items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50 ${
        active
          ? 'bg-slate-100 font-medium text-slate-950'
          : 'text-slate-600 hover:bg-slate-50 hover:text-slate-950'
      }`}
    >
      <Icon
        className={`h-4 w-4 shrink-0 ${active ? 'text-indigo-600' : 'text-slate-400'}`}
        aria-hidden="true"
      />
      <span className="truncate">{route.label}</span>
    </a>
  )
}

function NavList({
  activeRoute,
  onNavigate,
}: {
  activeRoute: RouteId
  onNavigate: (route: RouteId) => void
}) {
  return (
    <nav aria-label="Main navigation" className="space-y-6">
      <div>
        <div className="px-3 pb-2 text-[11px] font-medium text-slate-400">Workspace</div>
        <ul className="space-y-0.5">
          {WORKSPACE_ROUTES.map((item) => (
            <li key={item.id}>
              <NavLink route={item} active={activeRoute === item.id} onNavigate={onNavigate} />
            </li>
          ))}
        </ul>
      </div>
      <div>
        <div className="px-3 pb-2 text-[11px] font-medium text-slate-400">Reference</div>
        <ul className="space-y-0.5">
          {REFERENCE_ROUTES.map((item) => (
            <li key={item.id}>
              <NavLink route={item} active={activeRoute === item.id} onNavigate={onNavigate} />
            </li>
          ))}
        </ul>
      </div>
    </nav>
  )
}

function ServiceStatus({ health }: { health: HealthOut | null }) {
  const healthy = health?.status === 'healthy'
  return (
    <div className="border-t border-slate-200 px-4 py-4 text-xs">
      <div className="flex items-center justify-between gap-2">
        <span className="font-medium text-slate-600">Data status</span>
        <span className="inline-flex items-center gap-1.5 text-slate-500">
          <span
            className={`h-1.5 w-1.5 rounded-full ${healthy ? 'bg-emerald-500' : 'bg-amber-400'}`}
            aria-hidden="true"
          />
          {healthy ? 'Connected' : 'Checking'}
        </span>
      </div>
      <dl className="mt-3 space-y-1.5 text-slate-500">
        <div className="flex items-center justify-between gap-2">
          <dt>Data as of</dt>
          <dd className="font-medium text-slate-700">{health?.as_of_date ?? '2024-12-10'}</dd>
        </div>
        <div className="flex items-center justify-between gap-2">
          <dt>Pricing</dt>
          <dd className="font-medium text-slate-700">Simulated estimates</dd>
        </div>
      </dl>
    </div>
  )
}

export function AppShell({
  health,
  activeRoute,
  onNavigate,
  children,
  conversation,
}: {
  health: HealthOut | null
  activeRoute: RouteId
  onNavigate: (route: RouteId) => void
  children: ReactNode
  conversation?: ReactNode
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [dockHeight, setDockHeight] = useState(0)
  const dockRef = useRef<HTMLDivElement | null>(null)
  const hasConversation = Boolean(conversation)

  useEffect(() => {
    const element = dockRef.current
    if (!hasConversation || !element) {
      setDockHeight(0)
      return
    }
    const update = () => setDockHeight(element.getBoundingClientRect().height)
    update()
    const observer =
      typeof ResizeObserver !== 'undefined' ? new ResizeObserver(update) : null
    observer?.observe(element)
    window.addEventListener('resize', update)
    return () => {
      observer?.disconnect()
      window.removeEventListener('resize', update)
    }
  }, [hasConversation])

  function handleMobileNavigate(route: RouteId) {
    setMobileMenuOpen(false)
    onNavigate(route)
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-950 lg:grid lg:grid-cols-[240px_minmax(0,1fr)]">
      <aside className="sticky top-0 hidden h-screen flex-col border-r border-slate-200 bg-white lg:flex">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <BrandMark />
          <div className="min-w-0">
            <div className="truncate text-sm font-semibold tracking-[-0.01em] text-slate-950">
              Creator Pilot
            </div>
            <div className="text-xs text-slate-500">Campaign planning</div>
          </div>
        </div>
        <div className="flex-1 overflow-y-auto px-2 py-2">
          <NavList activeRoute={activeRoute} onNavigate={onNavigate} />
        </div>
        <ServiceStatus health={health} />
      </aside>

      <div className="flex min-w-0 flex-col">
        <header className="sticky top-0 z-30 border-b border-slate-200 bg-white lg:hidden">
          <div className="flex items-center justify-between gap-3 px-4 py-3">
            <a
              href={pathForRoute('overview')}
              onClick={(event) => {
                event.preventDefault()
                handleMobileNavigate('overview')
              }}
              className="flex min-w-0 items-center gap-2.5"
            >
              <BrandMark />
              <span className="truncate text-sm font-semibold tracking-[-0.01em] text-slate-950">
                Creator Pilot
              </span>
            </a>
            <button
              type="button"
              onClick={() => setMobileMenuOpen((open) => !open)}
              aria-expanded={mobileMenuOpen}
              aria-controls="mobile-navigation"
              aria-label={mobileMenuOpen ? 'Close navigation' : 'Open navigation'}
              className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-slate-300 text-slate-600 hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50"
            >
              {mobileMenuOpen ? (
                <X className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Menu className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>
          {mobileMenuOpen && (
            <div
              id="mobile-navigation"
              className="max-h-[calc(100vh-57px)] overflow-y-auto border-t border-slate-200 px-3 py-4"
            >
              <NavList activeRoute={activeRoute} onNavigate={handleMobileNavigate} />
              <div className="mt-4 text-xs text-slate-500">
                Data as of {health?.as_of_date ?? '2024-12-10'} · Simulated estimates
              </div>
            </div>
          )}
        </header>

        <main
          className="mx-auto w-full max-w-[1240px] flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8"
          style={
            hasConversation
              ? { paddingBottom: conversationDockPadding(dockHeight) }
              : undefined
          }
        >
          {children}
        </main>
        {conversation && (
          <div
            ref={dockRef}
            className="fixed inset-x-0 bottom-0 z-40 lg:left-[240px]"
          >
            {conversation}
          </div>
        )}
      </div>
    </div>
  )
}
