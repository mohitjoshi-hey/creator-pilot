import type { RouteId } from '../lib/router'

export function ChangePlanLink({
  onNavigate,
  className = '',
}: {
  onNavigate: (route: RouteId) => void
  className?: string
}) {
  return (
    <a
      href="/campaign-planner"
      onClick={(event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) {
          return
        }
        event.preventDefault()
        onNavigate('planner')
      }}
      className={`text-xs font-medium text-indigo-600 hover:text-indigo-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50 ${className}`}
    >
      Change plan
    </a>
  )
}
