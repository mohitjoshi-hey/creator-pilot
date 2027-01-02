import {
  useRef,
  type ButtonHTMLAttributes,
  type KeyboardEvent,
  type ReactNode,
} from 'react'
import { estimateTitle } from '../lib/copy'

export type Tone = 'neutral' | 'accent' | 'success' | 'warning' | 'danger'

const toneClasses: Record<Tone, string> = {
  neutral: 'border-slate-200 bg-slate-50 text-slate-600',
  accent: 'border-teal-200 bg-teal-50 text-teal-800',
  success: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  warning: 'border-amber-200 bg-amber-50 text-amber-800',
  danger: 'border-rose-200 bg-rose-50 text-rose-700',
}

export function PlanLabels({
  predictorMode,
  predictionLabel,
  className = '',
}: {
  predictorMode: string
  predictionLabel: string
  className?: string
}) {
  return (
    <div className={`flex flex-wrap items-center gap-1.5 ${className}`}>
      <StatusTag tone={predictorMode === 'dummy' ? 'warning' : 'neutral'}>
        {estimateTitle(predictorMode, predictionLabel)}
      </StatusTag>
      <StatusTag tone="accent">APPROXIMATE DAY-7 PROXY</StatusTag>
      <StatusTag tone="warning">SIMULATED prices</StatusTag>
    </div>
  )
}

export function StatusTag({
  children,
  tone = 'neutral',
  className = '',
}: {
  children: ReactNode
  tone?: Tone
  className?: string
}) {
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium leading-4 ${toneClasses[tone]} ${className}`}
    >
      {children}
    </span>
  )
}

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'success'

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    'border-teal-700 bg-teal-700 text-white hover:border-teal-800 hover:bg-teal-800 disabled:border-teal-200 disabled:bg-teal-200',
  secondary:
    'border-slate-300 bg-white text-slate-700 hover:border-slate-400 hover:bg-slate-50 hover:text-slate-950 disabled:border-slate-200 disabled:bg-slate-50 disabled:text-slate-400',
  ghost:
    'border-transparent bg-transparent text-slate-600 hover:bg-slate-100 hover:text-slate-950 disabled:text-slate-300',
  danger:
    'border-rose-200 bg-white text-rose-700 hover:border-rose-300 hover:bg-rose-50 disabled:border-rose-100 disabled:text-rose-300',
  success:
    'border-emerald-600 bg-emerald-600 text-white hover:border-emerald-700 hover:bg-emerald-700 disabled:border-emerald-200 disabled:bg-emerald-50 disabled:text-emerald-700',
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant
  size?: 'sm' | 'md' | 'lg'
}

export function Button({
  variant = 'secondary',
  size = 'md',
  className = '',
  type = 'button',
  ...props
}: ButtonProps) {
  const sizeClasses = {
    sm: 'min-h-8 px-3 py-1.5 text-xs',
    md: 'min-h-9 px-3.5 py-2 text-sm',
    lg: 'min-h-11 px-4 py-2.5 text-sm',
  }[size]
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-2 rounded-md border font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50 focus-visible:ring-offset-2 disabled:cursor-not-allowed ${sizeClasses} ${variantClasses[variant]} ${className}`}
      {...props}
    />
  )
}

export function Panel({
  children,
  className = '',
  as: Tag = 'section',
}: {
  children: ReactNode
  className?: string
  as?: 'section' | 'div' | 'article'
}) {
  return (
    <Tag className={`rounded-lg border border-slate-200 bg-white ${className}`}>{children}</Tag>
  )
}

export function SectionHeading({
  title,
  description,
  eyebrow,
  icon,
  actions,
  className = '',
}: {
  title: string
  description?: string
  eyebrow?: string
  icon?: ReactNode
  iconWrapClassName?: string
  actions?: ReactNode
  className?: string
}) {
  return (
    <div className={`flex flex-wrap items-start justify-between gap-3 ${className}`}>
      <div className="min-w-0">
        {eyebrow && <div className="text-xs font-medium text-slate-500">{eyebrow}</div>}
        <div className="flex items-center gap-2">
          {icon && <span className="text-slate-500">{icon}</span>}
          <h2 className="text-base font-semibold tracking-[-0.01em] text-slate-950">{title}</h2>
        </div>
        {description && (
          <p className="mt-1 max-w-2xl text-sm leading-5 text-slate-500">{description}</p>
        )}
      </div>
      {actions}
    </div>
  )
}

export function Alert({
  tone = 'neutral',
  title,
  children,
  className = '',
}: {
  tone?: 'neutral' | 'warning' | 'danger' | 'success' | 'info'
  title?: string
  children?: ReactNode
  className?: string
}) {
  const styles = {
    neutral: 'border-slate-200 bg-slate-50 text-slate-700',
    warning: 'border-amber-200 bg-amber-50 text-amber-950',
    danger: 'border-rose-200 bg-rose-50 text-rose-800',
    success: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    info: 'border-teal-200 bg-teal-50 text-teal-800',
  }[tone]
  return (
    <div
      role={tone === 'danger' ? 'alert' : 'status'}
      className={`rounded-md border px-3.5 py-3 text-sm ${styles} ${className}`}
    >
      {title && <div className="font-semibold">{title}</div>}
      {children && <div className={title ? 'mt-1' : ''}>{children}</div>}
    </div>
  )
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string
  description?: string
  action?: ReactNode
}) {
  return (
    <div className="flex flex-col items-start gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50/60 px-5 py-7">
      <div className="text-sm font-medium text-slate-900">{title}</div>
      {description && <p className="max-w-xl text-sm leading-5 text-slate-500">{description}</p>}
      {action}
    </div>
  )
}

export interface TabOption<T extends string> {
  id: T
  label: string
  count?: number
}

export function TabList<T extends string>({
  label,
  items,
  activeId,
  onChange,
  idPrefix,
}: {
  label: string
  items: Array<TabOption<T>>
  activeId: T
  onChange: (id: T) => void
  idPrefix: string
}) {
  const buttonsRef = useRef<Array<HTMLButtonElement | null>>([])

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let nextIndex: number | null = null
    if (event.key === 'ArrowRight') nextIndex = (index + 1) % items.length
    if (event.key === 'ArrowLeft') nextIndex = (index - 1 + items.length) % items.length
    if (event.key === 'Home') nextIndex = 0
    if (event.key === 'End') nextIndex = items.length - 1
    if (nextIndex === null) return
    event.preventDefault()
    onChange(items[nextIndex].id)
    buttonsRef.current[nextIndex]?.focus()
  }

  return (
    <div
      role="tablist"
      aria-label={label}
      className="flex flex-wrap gap-1 rounded-lg border border-slate-200 bg-slate-100 p-1"
    >
      {items.map((item, index) => {
        const active = activeId === item.id
        return (
          <button
            key={item.id}
            ref={(element) => {
              buttonsRef.current[index] = element
            }}
            id={`${idPrefix}-tab-${item.id}`}
            type="button"
            role="tab"
            aria-selected={active}
            aria-controls={`${idPrefix}-panel-${item.id}`}
            tabIndex={active ? 0 : -1}
            onClick={() => onChange(item.id)}
            onKeyDown={(event) => handleKeyDown(event, index)}
            className={`inline-flex min-h-9 items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50 ${
              active
                ? 'bg-white text-slate-950 shadow-sm'
                : 'text-slate-600 hover:bg-white/70 hover:text-slate-950'
            }`}
          >
            {item.label}
            {typeof item.count === 'number' && (
              <span
                className={`text-xs tabular-nums ${active ? 'text-teal-700' : 'text-slate-400'}`}
              >
                {item.count}
              </span>
            )}
          </button>
        )
      })}
    </div>
  )
}

export function TabPanel({
  id,
  labelledBy,
  children,
}: {
  id: string
  labelledBy: string
  children: ReactNode
}) {
  return (
    <div
      id={id}
      role="tabpanel"
      aria-labelledby={labelledBy}
      tabIndex={0}
      className="rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50"
    >
      {children}
    </div>
  )
}

export function LoadingState({ label = 'Loading…' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm text-slate-600">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-200 border-t-teal-700" aria-hidden="true" />
      {label}
    </div>
  )
}

export const inputClass =
  'w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 transition-colors focus:border-teal-700 focus:outline-none focus:ring-2 focus:ring-teal-700/15 disabled:bg-slate-50 disabled:text-slate-400'
