import { ArrowRight, CornerDownLeft, RefreshCw } from 'lucide-react'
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
    <Panel className="p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="text-xs font-medium text-slate-500">Campaign goal</div>
          <label
            htmlFor="campaign-sentence"
            className="mt-1 block text-lg font-semibold tracking-[-0.01em] text-slate-950"
          >
            {hasCampaign ? 'Start a new campaign brief' : 'What do you want to plan?'}
          </label>
          <p className="mt-1 text-sm leading-5 text-slate-500">
            One sentence with product, budget and priorities works best.
          </p>
        </div>
        <span className="text-xs text-slate-500">YouTube · India · INR</span>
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
        rows={5}
        maxLength={2000}
        disabled={loading}
        placeholder="e.g. Plan a YouTube campaign for an AI productivity app with a budget of ₹10 lakh, prioritising education and technology."
        className={`mt-4 min-h-[150px] resize-y text-base leading-7 ${inputClass}`}
      />
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
        <span className="inline-flex items-center gap-1.5">
          <CornerDownLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Enter to generate · Shift+Enter for a new line
        </span>
        <span className="cp-tabular">{sentence.trim().length} / 2000</span>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <span className="text-xs font-medium text-slate-500">Try a brief:</span>
        {EXAMPLE_PROMPTS.map((example) => {
          const active = sentence === example.sentence
          return (
            <button
              key={example.title}
              type="button"
              disabled={loading}
              aria-pressed={active}
              title={`${example.budget} · ${example.focus}`}
              onClick={() => onSentenceChange(example.sentence)}
              className={`rounded-md border px-2.5 py-1.5 text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-teal-700/50 disabled:opacity-50 ${
                active
                  ? 'border-teal-300 bg-teal-50 text-slate-950'
                  : 'border-slate-200 bg-slate-50 text-slate-600 hover:border-slate-300 hover:bg-white hover:text-slate-950'
              }`}
            >
              {example.title} · {example.budget}
            </button>
          )
        })}
      </div>

      <div className="mt-5 flex flex-col gap-3 border-t border-slate-200 pt-4 sm:flex-row sm:items-center sm:justify-between">
        <p className="max-w-lg text-xs leading-5 text-slate-500">
          {hasCampaign
            ? 'The new plan replaces the current one once generated. Prices are simulated estimates.'
            : 'We check the brief before estimating performance. Prices are simulated estimates.'}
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
