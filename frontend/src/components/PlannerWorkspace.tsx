import {
  ArrowRight,
  ArrowUpRight,
  CornerDownLeft,
  GitCompareArrows,
  Layers3,
  ListChecks,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react'
import type { HealthOut } from '../types'
import { AgentMark } from './AgentIdentity'
import { Alert, Button } from './ui'

const EXAMPLE_PROMPTS = [
  {
    title: 'AI productivity app',
    budget: '₹10 lakh',
    focus: 'Education · Technology',
    sentence:
      'Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, prioritising education and technology.',
  },
  {
    title: 'Personal finance app',
    budget: '₹6 lakh',
    focus: 'Finance · Education',
    sentence:
      'Plan a YouTube campaign for a personal finance app with a budget of ₹6 lakh, prioritising finance and education.',
  },
  {
    title: 'Fitness app',
    budget: '₹8 lakh',
    focus: 'Fitness · Health',
    sentence:
      'Plan a YouTube campaign for a fitness app with a budget of ₹8 lakh, prioritising fitness and health.',
  },
]

const WORKFLOW_STAGES = [
  {
    number: '01',
    title: 'Structured constraints',
    description:
      'Budget, priorities, platform and creator rules are validated before any optimisation runs.',
    icon: ListChecks,
    iconClass: 'border-indigo-200/80 bg-indigo-50 text-indigo-600',
  },
  {
    number: '02',
    title: 'Prediction & allocation',
    description:
      'The trained model estimates day-7 view intervals while PuLP selects creators within budget and conflict caps.',
    icon: Layers3,
    iconClass: 'border-teal-200/80 bg-teal-50 text-teal-700',
  },
  {
    number: '03',
    title: 'Review & refine',
    description:
      'Inspect trade-offs, refine the plan in plain language, compare revisions and approve the final allocation.',
    icon: GitCompareArrows,
    iconClass: 'border-amber-200/80 bg-amber-50 text-amber-700',
  },
]

export function PlannerWorkspace({
  sentence,
  onSentenceChange,
  onSubmit,
  loading,
  error,
  hasCampaign,
  health,
}: {
  sentence: string
  onSentenceChange: (value: string) => void
  onSubmit: () => void
  loading: boolean
  error: string | null
  hasCampaign: boolean
  health: HealthOut | null
}) {
  const canSubmit = !loading && sentence.trim().length >= 3

  return (
    <div className="cp-fade-in space-y-8">
      <section className="relative">
        <div className="cp-ink-panel relative overflow-hidden rounded-2xl border border-white/10 pb-28 text-white shadow-[0_36px_80px_-48px_rgba(8,12,23,0.95)] sm:pb-32">
          <div
            className="pointer-events-none absolute inset-0 opacity-60"
            style={{
              backgroundImage:
                'linear-gradient(to right, rgba(255,255,255,0.05) 1px, transparent 1px), linear-gradient(to bottom, rgba(255,255,255,0.05) 1px, transparent 1px)',
              backgroundSize: '44px 44px',
              maskImage: 'linear-gradient(to bottom, black, transparent 88%)',
              WebkitMaskImage: 'linear-gradient(to bottom, black, transparent 88%)',
            }}
            aria-hidden="true"
          />
          <div className="relative grid gap-8 px-5 py-7 sm:px-8 sm:py-9 lg:grid-cols-[minmax(0,1.35fr)_minmax(320px,0.65fr)] lg:items-center lg:px-10 lg:py-11">
            <div>
              <div className="cp-eyebrow flex items-center gap-2 text-indigo-200/80">
                <span className="h-1.5 w-1.5 rounded-full bg-indigo-400" aria-hidden="true" />
                Creator intelligence workspace
              </div>
              <h1 className="mt-4 max-w-2xl text-3xl font-semibold leading-[1.08] tracking-[-0.04em] text-white sm:text-[42px]">
                {hasCampaign
                  ? 'Start a new campaign plan.'
                  : 'Turn a campaign brief into a defensible creator plan.'}
              </h1>
              <p className="mt-4 max-w-xl text-sm leading-6 text-slate-300/85">
                Describe the product, budget, platform and priorities in one sentence. Creator
                Pilot models creator performance, adds trend and audit evidence, then optimises an
                explainable allocation within budget.
              </p>
            </div>

            <div className="rounded-xl border border-white/10 bg-white/[0.045] p-4 shadow-[inset_0_1px_0_rgba(255,255,255,0.04)] sm:p-5">
              <div className="flex items-center justify-between gap-2">
                <span className="cp-eyebrow text-white/55">Live system context</span>
                <span className="inline-flex items-center gap-1.5 text-[10px] text-emerald-300">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" aria-hidden="true" />
                  {health?.status === 'healthy' ? 'Ready' : 'Checking'}
                </span>
              </div>
              <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-4">
                <div>
                  <dt className="cp-eyebrow text-white/50">As of</dt>
                  <dd className="mt-1 text-xs font-medium text-white/85">
                    {health?.as_of_date ?? '2024-12-10'}
                  </dd>
                </div>
                <div>
                  <dt className="cp-eyebrow text-white/50">Pricing</dt>
                  <dd className="mt-1 text-xs font-medium text-white/85">
                    {health?.pricing_label ?? 'SIMULATED'}
                  </dd>
                </div>
                <div>
                  <dt className="cp-eyebrow text-white/50">Model</dt>
                  <dd className="mt-1 text-[11px] font-medium leading-4 text-white/85">
                    {health?.prediction_label ?? 'Checking model status'}
                  </dd>
                </div>
                <div>
                  <dt className="cp-eyebrow text-white/50">Trend signal</dt>
                  <dd className="mt-1 text-xs font-medium text-white/85">Wikipedia proxy</dd>
                </div>
              </dl>
              <div className="mt-4 flex items-start gap-2 border-t border-white/10 pt-3 text-[11px] leading-4 text-white/50">
                <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" aria-hidden="true" />
                Numerical outcomes come from Python and the trained model. The optional LLM only
                interprets language and never invents metrics.
              </div>
            </div>
          </div>
        </div>

        <div className="relative z-10 mx-3 -mt-20 sm:mx-6 lg:mx-10">
          <form
            onSubmit={(event) => {
              event.preventDefault()
              if (canSubmit) onSubmit()
            }}
            className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-[0_36px_70px_-36px_rgba(8,12,23,0.55)] sm:p-6"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <span className="flex h-7 w-7 items-center justify-center rounded-lg border border-indigo-100 bg-indigo-50 text-indigo-600">
                  <ListChecks className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
                <label htmlFor="campaign-sentence" className="text-sm font-semibold text-slate-900">
                  Campaign brief
                </label>
                <span className="cp-eyebrow hidden text-slate-500 sm:inline">Natural language</span>
              </div>
              <span className="text-[11px] text-slate-500">YouTube · India · INR</span>
            </div>
            <p className="mt-1.5 text-xs leading-5 text-slate-500">
              Include a budget (e.g. ₹10 lakh), focus areas, and any creator IDs to include or
              exclude (e.g. CP-010).
            </p>

            <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50/60 transition-colors focus-within:border-indigo-400 focus-within:bg-white focus-within:ring-4 focus-within:ring-indigo-500/10">
              <textarea
                id="campaign-sentence"
                value={sentence}
                onChange={(event) => onSentenceChange(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey) {
                    event.preventDefault()
                    if (canSubmit) onSubmit()
                  }
                }}
                rows={4}
                maxLength={2000}
                disabled={loading}
                placeholder="e.g. Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, prioritising education and technology."
                className="min-h-[124px] w-full resize-y bg-transparent px-4 py-3.5 text-[15px] leading-6 text-slate-900 placeholder:text-slate-400 focus:outline-none disabled:text-slate-500"
              />
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200/70 px-4 py-2.5 text-[11px] text-slate-500">
                <span className="inline-flex items-center gap-1.5">
                  <CornerDownLeft className="h-3 w-3" aria-hidden="true" />
                  Enter to generate
                  <span className="text-slate-300" aria-hidden="true">
                    ·
                  </span>
                  Shift+Enter for a new line
                </span>
                <span className="cp-tabular">{sentence.trim().length} / 2000</span>
              </div>
            </div>

            <div className="mt-4">
              <div className="flex items-center justify-between gap-2">
                <span className="cp-eyebrow text-slate-500">Example briefs</span>
                <span className="text-[11px] text-slate-500">Select to load</span>
              </div>
              <div className="mt-2.5 grid gap-2 sm:grid-cols-3">
                {EXAMPLE_PROMPTS.map((example, index) => {
                  const active = sentence === example.sentence
                  return (
                    <button
                      key={example.title}
                      type="button"
                      disabled={loading}
                      aria-pressed={active}
                      onClick={() => onSentenceChange(example.sentence)}
                      className={`group rounded-xl border p-3 text-left transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/60 focus-visible:ring-offset-2 disabled:opacity-50 ${
                        active
                          ? 'border-indigo-300 bg-indigo-50/70 ring-2 ring-indigo-500/10'
                          : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span
                          className={`cp-eyebrow ${active ? 'text-indigo-600' : 'text-slate-500'}`}
                        >
                          0{index + 1}
                        </span>
                        <ArrowUpRight
                          className={`h-3.5 w-3.5 transition-colors ${
                            active
                              ? 'text-indigo-500'
                              : 'text-slate-300 group-hover:text-indigo-500'
                          }`}
                          aria-hidden="true"
                        />
                      </div>
                      <div className="mt-2 text-xs font-semibold text-slate-800">
                        {example.title}
                      </div>
                      <div className="mt-1 text-[11px] text-slate-500">
                        {example.budget} · {example.focus}
                      </div>
                    </button>
                  )
                })}
              </div>
            </div>

            <div className="mt-5 flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-center sm:justify-between">
              <p className="max-w-lg text-xs leading-5 text-slate-500">
                {hasCampaign
                  ? 'Generating a new plan replaces the campaign shown in the other sections. Your current campaign remains available in this tab until then.'
                  : 'Platform is YouTube in this prototype. Validation runs before predictions and optimisation.'}
              </p>
              <Button
                type="submit"
                variant="primary"
                size="lg"
                disabled={!canSubmit}
                className="w-full shrink-0 sm:w-auto"
              >
                {loading ? (
                  <>
                    <RefreshCw className="h-4 w-4 animate-spin" aria-hidden="true" />
                    Generating plan
                  </>
                ) : (
                  <>
                    Generate plan
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </>
                )}
              </Button>
            </div>

            {error && (
              <Alert tone="danger" title="Could not generate the plan" className="mt-4">
                {error}
              </Alert>
            )}
          </form>
        </div>
      </section>

      <section>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <div className="cp-eyebrow text-slate-500">How the plan is built</div>
            <h2 className="mt-1 text-base font-semibold tracking-[-0.02em] text-slate-950">
              Three stages, one auditable workflow
            </h2>
          </div>
          <span className="hidden text-xs text-slate-500 sm:block">
            No generated numbers · Python + trained model
          </span>
        </div>

        <div className="mt-4 grid gap-px overflow-hidden rounded-xl border border-slate-200/80 bg-slate-200/70 md:grid-cols-3">
          {WORKFLOW_STAGES.map((stage) => {
            const Icon = stage.icon
            return (
              <div
                key={stage.number}
                className="group bg-white p-5 transition-colors duration-150 hover:bg-slate-50/70"
              >
                <div className="flex items-center justify-between gap-3">
                  <span className="cp-eyebrow text-slate-500">Stage {stage.number}</span>
                  <span
                    className={`flex h-8 w-8 items-center justify-center rounded-lg border ${stage.iconClass}`}
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </span>
                </div>
                <h3 className="mt-4 text-sm font-semibold text-slate-900">{stage.title}</h3>
                <p className="mt-1.5 text-xs leading-5 text-slate-500">{stage.description}</p>
                {stage.number === '02' && (
                  <div className="mt-3.5 flex flex-wrap items-center gap-1.5">
                    <AgentMark agent="intel" size="sm" />
                    <AgentMark agent="trend" size="sm" />
                    <AgentMark agent="auditor" size="sm" />
                    <span className="ml-1 text-[10px] text-slate-500">
                      Intel · Trends · Audit
                    </span>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </section>
    </div>
  )
}
