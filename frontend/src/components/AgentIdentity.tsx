import { AGENTS, type AgentKey } from './agentMeta'

export function AgentMark({
  agent,
  size = 'md',
  theme = 'light',
  className = '',
}: {
  agent: AgentKey
  size?: 'sm' | 'md' | 'lg'
  theme?: 'light' | 'dark'
  className?: string
}) {
  const meta = AGENTS[agent]
  const Icon = meta.icon
  const sizeClasses = {
    sm: 'h-6 w-6',
    md: 'h-8 w-8',
    lg: 'h-10 w-10',
  }[size]
  const iconClasses = {
    sm: 'h-3.5 w-3.5',
    md: 'h-4 w-4',
    lg: 'h-5 w-5',
  }[size]
  return (
    <span
      className={`inline-flex shrink-0 items-center justify-center rounded-lg border ${sizeClasses} ${
        theme === 'dark'
          ? `${meta.darkBg} ${meta.darkBorder} ${meta.darkText}`
          : `${meta.accentBg} ${meta.accentBorder} ${meta.accentText}`
      } ${className}`}
    >
      <Icon className={iconClasses} aria-hidden="true" />
    </span>
  )
}
