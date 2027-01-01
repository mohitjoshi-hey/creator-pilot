import { useEffect, useState } from 'react'

export type RouteId =
  | 'overview'
  | 'planner'
  | 'creators'
  | 'insights'
  | 'history'
  | 'methodology'

export interface AppRoute {
  id: RouteId
  path: string
  label: string
  shortLabel: string
  description: string
  campaignRequired: boolean
}

export const ROUTES: readonly AppRoute[] = [
  {
    id: 'overview',
    path: '/overview',
    label: 'Overview',
    shortLabel: 'Overview',
    description: 'A snapshot of your current campaign plan and what needs attention.',
    campaignRequired: false,
  },
  {
    id: 'planner',
    path: '/campaign-planner',
    label: 'Campaign Planner',
    shortLabel: 'Planner',
    description: 'Create, review and refine a budgeted creator campaign.',
    campaignRequired: false,
  },
  {
    id: 'creators',
    path: '/creators',
    label: 'Creators',
    shortLabel: 'Creators',
    description: 'Review recommended creators, resolve review flags and search the wider pool.',
    campaignRequired: true,
  },
  {
    id: 'insights',
    path: '/campaign-insights',
    label: 'Campaign Insights',
    shortLabel: 'Insights',
    description: 'Expected performance, emerging topic interest and review signals behind the plan.',
    campaignRequired: true,
  },
  {
    id: 'history',
    path: '/campaign-history',
    label: 'Campaign History',
    shortLabel: 'History',
    description: 'Compare revisions, see what changed and review the approval trail.',
    campaignRequired: true,
  },
  {
    id: 'methodology',
    path: '/methodology',
    label: 'Methodology',
    shortLabel: 'Methodology',
    description: 'How estimates, topic signals, review flags and allocations are produced.',
    campaignRequired: false,
  },
] as const

const PATH_ALIASES: Record<string, RouteId> = {
  '/': 'overview',
  '/overview': 'overview',
  '/campaign-planner': 'planner',
  '/planner': 'planner',
  '/creators': 'creators',
  '/campaign-insights': 'insights',
  '/insights': 'insights',
  '/campaign-history': 'history',
  '/history': 'history',
  '/methodology': 'methodology',
}

const ROUTE_PATHS: Record<RouteId, string> = {
  overview: '/overview',
  planner: '/campaign-planner',
  creators: '/creators',
  insights: '/campaign-insights',
  history: '/campaign-history',
  methodology: '/methodology',
}

function normalizePath(pathname: string): string {
  const withLeadingSlash = pathname.startsWith('/') ? pathname : `/${pathname}`
  if (withLeadingSlash.length > 1 && withLeadingSlash.endsWith('/')) {
    return withLeadingSlash.slice(0, -1)
  }
  return withLeadingSlash
}

export function routeFromPath(pathname: string): RouteId {
  return PATH_ALIASES[normalizePath(pathname)] ?? 'overview'
}

export function landingRoute(pathname: string, hasCampaign: boolean): RouteId {
  if (!hasCampaign && normalizePath(pathname) === '/') {
    return 'planner'
  }
  return routeFromPath(pathname)
}

export function pathForRoute(route: RouteId): string {
  return ROUTE_PATHS[route]
}

export function routeMeta(route: RouteId): AppRoute {
  return ROUTES.find((item) => item.id === route) ?? ROUTES[0]
}

export function isCampaignRoute(route: RouteId): boolean {
  return routeMeta(route).campaignRequired
}

export function useAppRouter(hasCampaign = true): {
  route: RouteId
  navigate: (route: RouteId, options?: { replace?: boolean }) => void
} {
  const [pathname, setPathname] = useState(() => window.location.pathname)

  useEffect(() => {
    function handlePopState() {
      setPathname(window.location.pathname)
    }
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  function navigate(nextRoute: RouteId, options?: { replace?: boolean }) {
    const path = pathForRoute(nextRoute)
    if (window.location.pathname !== path) {
      if (options?.replace) {
        window.history.replaceState({}, '', path)
      } else {
        window.history.pushState({}, '', path)
      }
    }
    setPathname(path)
    window.scrollTo(0, 0)
  }

  return { route: landingRoute(pathname, hasCampaign), navigate }
}
