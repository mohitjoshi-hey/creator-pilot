import type { LucideIcon } from 'lucide-react'
import { Radar, ShieldCheck, Telescope } from 'lucide-react'

export type AgentKey = 'intel' | 'trend' | 'auditor'

export interface AgentMeta {
  label: string
  shortLabel: string
  icon: LucideIcon
  accentText: string
  accentBg: string
  accentBorder: string
  accentBar: string
  darkText: string
  darkBg: string
  darkBorder: string
}

export const AGENTS: Record<AgentKey, AgentMeta> = {
  intel: {
    label: 'Influencer Intel',
    shortLabel: 'Intel',
    icon: Radar,
    accentText: 'text-indigo-600',
    accentBg: 'bg-indigo-50',
    accentBorder: 'border-indigo-200',
    accentBar: 'bg-indigo-500',
    darkText: 'text-indigo-200',
    darkBg: 'bg-indigo-400/10',
    darkBorder: 'border-indigo-300/20',
  },
  trend: {
    label: 'Trend Scout',
    shortLabel: 'Trends',
    icon: Telescope,
    accentText: 'text-teal-700',
    accentBg: 'bg-teal-50',
    accentBorder: 'border-teal-200',
    accentBar: 'bg-teal-500',
    darkText: 'text-teal-200',
    darkBg: 'bg-teal-400/10',
    darkBorder: 'border-teal-300/20',
  },
  auditor: {
    label: 'Campaign Auditor',
    shortLabel: 'Audit',
    icon: ShieldCheck,
    accentText: 'text-amber-700',
    accentBg: 'bg-amber-50',
    accentBorder: 'border-amber-200',
    accentBar: 'bg-amber-400',
    darkText: 'text-amber-200',
    darkBg: 'bg-amber-400/10',
    darkBorder: 'border-amber-300/20',
  },
}
