import type { ButtonHTMLAttributes, ReactNode } from 'react'

export type Tone = 'neutral' | 'accent' | 'success' | 'warning' | 'danger'

const toneClasses: Record<Tone, string> = {
  neutral: 'border-slate-200 bg-slate-50 text-slate-600',
  accent: 'border-indigo-200 bg-indigo-50 text-indigo-700',
  success: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  warning: 'border-amber-200 bg-amber-50 text-amber-800',
  danger: 'border-rose-200 bg-rose-50 text-rose-700',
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
      className={`inline-flex items-center rounded-md border px-1.5 py-0.5 text-[10px] font-semibold leading-4 tracking-[0.02em] ${toneClasses[tone]} ${className}`}
    >
      {children}
    </span>
  )
}

const darkToneClasses: Record<Tone, string> = {
  neutral: 'border-white/15 bg-white/[0.06] text-slate-200',
  accent: 'border-indigo-300/20 bg-indigo-400/10 text-indigo-200',
  success: 'border-emerald-300/20 bg-emerald-400/10 text-emerald-200',
  warning: 'border-amber-300/20 bg-amber-400/10 text-amber-200',
  danger: 'border-rose-300/20 bg-rose-400/10 text-rose-200',
}

export function DarkTag({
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
      className={`inline-flex items-center rounded-md border px-1.5 py-0.5 text-[10px] font-semibold leading-4 tracking-[0.02em] ${darkToneClasses[tone]} ${className}`}
    >
      {children}
    </span>
  )
}

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'success' | 'onDark'

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    'border-indigo-500 bg-indigo-600 text-white shadow-[0_10px_24px_-14px_rgba(79,70,229,0.95)] hover:border-indigo-400 hover:bg-indigo-500 disabled:border-indigo-300 disabled:bg-indigo-300 disabled:shadow-none',
  secondary:
    'border-slate-300 bg-white text-slate-700 shadow-sm hover:border-slate-400 hover:bg-slate-50 hover:text-slate-950 disabled:border-slate-200 disabled:bg-slate-50 disabled:text-slate-400 disabled:shadow-none',
  ghost:
    'border-transparent bg-transparent text-slate-600 hover:bg-slate-100 hover:text-slate-950 disabled:text-slate-300',
  danger:
    'border-rose-200 bg-white text-rose-700 shadow-sm hover:border-rose-300 hover:bg-rose-50 disabled:border-rose-100 disabled:text-rose-300 disabled:shadow-none',
  success:
    'border-emerald-600 bg-emerald-600 text-white shadow-[0_10px_24px_-14px_rgba(5,150,105,0.85)] hover:border-emerald-500 hover:bg-emerald-500 disabled:border-emerald-200 disabled:bg-emerald-50 disabled:text-emerald-700 disabled:shadow-none',
  onDark:
    'border-white/15 bg-white/[0.06] text-slate-100 hover:border-white/25 hover:bg-white/[0.11] hover:text-white disabled:border-white/5 disabled:bg-white/[0.03] disabled:text-white/25',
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
    md: 'min-h-10 px-4 py-2 text-sm',
    lg: 'min-h-12 px-5 py-3 text-sm',
  }[size]
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center gap-2 rounded-lg border font-medium tracking-[-0.01em] transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/60 focus-visible:ring-offset-2 active:translate-y-px disabled:cursor-not-allowed disabled:active:translate-y-0 ${sizeClasses} ${variantClasses[variant]} ${className}`}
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
    <Tag
      className={`rounded-xl border border-slate-200/80 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.03),0_20px_40px_-32px_rgba(15,23,42,0.3)] ${className}`}
    >
      {children}
    </Tag>
  )
}

export function SectionHeading({
  title,
  description,
  eyebrow,
  icon,
  iconWrapClassName = 'border-slate-200 bg-slate-50 text-slate-500',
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
      <div className="flex min-w-0 items-start gap-3">
        {icon && (
          <span
            className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border ${iconWrapClassName}`}
          >
            {icon}
          </span>
        )}
        <div className="min-w-0">
          {eyebrow && <div className="cp-eyebrow text-slate-500">{eyebrow}</div>}
          <h2
            className={`${eyebrow ? 'mt-1' : ''} text-[15px] font-semibold tracking-[-0.015em] text-slate-950`}
          >
            {title}
          </h2>
          {description && (
            <p className="mt-1 max-w-2xl text-sm leading-5 text-slate-500">{description}</p>
          )}
        </div>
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
    warning: 'border-amber-200/80 bg-amber-50/80 text-amber-950',
    danger: 'border-rose-200 bg-rose-50 text-rose-800',
    success: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    info: 'border-indigo-200 bg-indigo-50/70 text-indigo-900',
  }[tone]
  return (
    <div
      role={tone === 'danger' ? 'alert' : 'status'}
      className={`rounded-lg border px-3.5 py-3 text-sm ${styles} ${className}`}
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
    <div className="flex flex-col items-start gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50/60 px-5 py-7">
      <div className="text-sm font-medium text-slate-800">{title}</div>
      {description && <p className="max-w-xl text-sm leading-5 text-slate-500">{description}</p>}
      {action}
    </div>
  )
}

export const inputClass =
  'w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-[inset_0_1px_2px_rgba(15,23,42,0.03)] placeholder:text-slate-400 transition-colors focus:border-indigo-500 focus:outline-none focus:ring-4 focus:ring-indigo-500/10 disabled:bg-slate-50 disabled:text-slate-400'
