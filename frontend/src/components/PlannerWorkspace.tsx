import { ArrowRight, Check, CornerDownLeft, RefreshCw } from 'lucide-react'
import { Alert, Button, Panel, inputClass } from './ui'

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
    title: 'Sunscreen launch',
    budget: '₹10 lakh',
    focus: 'College students · Beauty',
    sentence: 'We are launching a sunscreen for college students and we have ₹10 lakh.',
  },
]

export function BriefForm({
  sentence,
  onSentenceChange,
  onSubmit,
  loading,
  error,
  hasCampaign,
}: {
  sentence: string
  onSentenceChange: (value: string) => void
  onSubmit: () => void
  loading: boolean
  error: string | null
  hasCampaign: boolean
}) {
  const canSubmit = !loading && sentence.trim().length >= 3

  return (
    <Panel className="p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <label htmlFor="campaign-sentence" className="text-base font-semibold text-slate-950">
            {hasCampaign ? 'Start a new campaign brief' : 'Describe your campaign'}
          </label>
          <p className="mt-1 text-sm leading-5 text-slate-500">
            Include the product, budget, focus areas and any creator IDs to include or exclude.
          </p>
        </div>
        <span className="text-xs text-slate-500">YouTube · India · INR</span>
      </div>

      <div className="mt-4">
        <div className="mb-3">
          <div className="text-xs font-medium text-slate-500">Example briefs</div>
          <div className="mt-2 grid gap-2 sm:grid-cols-3">
            {EXAMPLE_PROMPTS.map((example) => {
              const active = sentence === example.sentence
              return (
                <button
                  key={example.title}
                  type="button"
                  disabled={loading}
                  aria-pressed={active}
                  onClick={() => onSentenceChange(example.sentence)}
                  className={`rounded-md border p-3 text-left text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50 disabled:opacity-50 ${
                    active
                      ? 'border-indigo-300 bg-indigo-50 text-slate-950'
                      : 'border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 font-medium text-slate-900">
                    <span>{example.title}</span>
                    {active && <Check className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />}
                  </div>
                  <div className="mt-1 text-slate-500">
                    {example.budget} · {example.focus}
                  </div>
                </button>
              )
            })}
          </div>
        </div>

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
          className={`min-h-[120px] resize-y leading-6 ${inputClass}`}
        />
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
          <span className="inline-flex items-center gap-1.5">
            <CornerDownLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Enter to generate · Shift+Enter for a new line
          </span>
          <span className="cp-tabular">{sentence.trim().length} / 2000</span>
        </div>
      </div>

      <div className="mt-5 flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-center sm:justify-between">
        <p className="max-w-lg text-xs leading-5 text-slate-500">
          {hasCampaign
            ? 'Generating a new plan replaces the campaign shown across the workspace. Your current plan stays available until the new one is ready.'
            : 'We validate the brief before estimating performance and building the plan. Creator prices are simulated estimates.'}
        </p>
        <Button
          type="submit"
          variant="primary"
          size="lg"
          disabled={!canSubmit}
          onClick={onSubmit}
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
    </Panel>
  )
}
