import type { ReactNode } from 'react'
import { AlertTriangle, BookOpen, ShieldCheck } from 'lucide-react'
import type { CampaignOut, HealthOut } from '../types'
import type { RouteId } from '../lib/router'
import {
  ESTIMATE_DISCLOSURE,
  PRICING_DISCLOSURE,
  REVIEW_DISCLOSURE,
  TOPIC_DISCLOSURE,
  estimateTitle,
  plainLanguage,
} from '../lib/copy'
import { ChangePlanLink } from '../components/ChangePlanLink'
import { PageHeader } from '../components/PageHeader'
import { Panel, StatusTag } from '../components/ui'

function Section({
  title,
  children,
}: {
  title: string
  children: ReactNode
}) {
  return (
    <section className="border-t border-slate-200 pt-6">
      <h2 className="text-base font-semibold tracking-[-0.01em] text-slate-950">{title}</h2>
      <div className="mt-3 space-y-3 text-sm leading-6 text-slate-600">{children}</div>
    </section>
  )
}

function ShowDetails({ children }: { children: ReactNode }) {
  return (
    <details className="rounded-md border border-slate-200 bg-slate-50 px-4 py-3">
      <summary className="cursor-pointer text-xs font-medium text-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50">
        Show details
      </summary>
      <div className="mt-3 space-y-3 text-sm leading-6 text-slate-600">{children}</div>
    </details>
  )
}

function EvalRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-slate-100 py-2 last:border-b-0">
      <dt className="text-slate-600">{label}</dt>
      <dd className="font-medium tabular-nums text-slate-900">{value}</dd>
    </div>
  )
}

export function MethodologyPage({
  campaign,
  health,
  onNavigate,
}: {
  campaign: CampaignOut | null
  health: HealthOut | null
  onNavigate: (route: RouteId) => void
}) {
  const asOfDate = campaign?.as_of_date ?? health?.as_of_date ?? '2024-12-10'
  const revision = campaign?.current_revision ?? null
  const caveats = revision?.items[0]?.prediction.caveats ?? []

  return (
    <div className="cp-fade-in">
      <PageHeader
        title="Methodology"
        description="How Creator Pilot interprets a brief, estimates performance, reads topic signals and allocates budget."
        actions={campaign ? <ChangePlanLink onNavigate={onNavigate} /> : undefined}
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_280px] lg:items-start">
        <div className="space-y-6">
          <Panel className="p-5">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
              <div>
                <h2 className="text-sm font-semibold text-slate-950">Important disclosures</h2>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  <StatusTag tone="accent">APPROXIMATE DAY-7 PROXY</StatusTag>
                  <StatusTag tone="warning">SIMULATED prices</StatusTag>
                </div>
                <ul className="mt-2 list-disc space-y-1.5 pl-4 text-sm leading-6 text-slate-700">
                  <li>{ESTIMATE_DISCLOSURE}</li>
                  <li>{PRICING_DISCLOSURE}</li>
                  <li>{TOPIC_DISCLOSURE}</li>
                  <li>{REVIEW_DISCLOSURE}</li>
                </ul>
              </div>
            </div>
          </Panel>

          <Section title="How a campaign plan is created">
            <ol className="list-decimal space-y-3 pl-5">
              <li>
                <span className="font-medium text-slate-900">Interpret the brief.</span> The
                natural-language request is converted into structured constraints: product,
                audience, budget, priorities, topics, platform, things to avoid and creator
                include/exclude rules. An optional language model can only interpret language and
                explain results; a deterministic parser works without it, and the model never
                invents metrics or optimisation results.
              </li>
              <li>
                <span className="font-medium text-slate-900">Estimate creator performance.</span>{' '}
                A trained model estimates next-post views with an uncertainty range and compares
                the result with the creator's own history. Insufficient history is shown honestly.
              </li>
              <li>
                <span className="font-medium text-slate-900">Add topic and review context.</span>{' '}
                Public attention data provides an indicative topic signal. Quality checks flag
                unusual patterns for human review; a rising topic combined with a review flag
                places a payment hold until a human confirms review.
              </li>
              <li>
                <span className="font-medium text-slate-900">Optimise the allocation.</span> A
                budget-constrained optimiser selects creators and allocation amounts under the
                brief's constraints using the performance estimates, topic adjustments and
                simulated prices. A change in predictions or constraints can change the plan.
              </li>
            </ol>
          </Section>

          <Section title="Performance estimates and uncertainty">
            <p>
              <span className="font-medium text-slate-900">Target.</span> The dataset has no
              upload timestamp, so the target is views at calendar day 6 after the first observed
              reading — an APPROXIMATE DAY-7 PROXY with roughly ±1 day age uncertainty. It is
              never described as verified day-7 views and is not a guarantee of future campaign
              performance.
            </p>
            <p>
              <span className="font-medium text-slate-900">Model.</span> A gradient-boosted tree
              model is trained on chronological train/validation/test splits with gaps between
              periods and no future information in features.
            </p>
            <p>
              <span className="font-medium text-slate-900">Uncertainty range.</span> The 80%
              prediction interval uses a calibration step that measures historical error sizes. It
              describes uncertainty for a single creator estimate; the campaign total range shown
              in the app is a plain sum of per-creator bounds, not a joint 80% campaign interval.
            </p>
            <p>
              <span className="font-medium text-slate-900">Measured evaluation summary.</span>{' '}
              Temporal test n = 5,954: blended model average error 1.376 vs 1.571 for the
              recent-creator-average baseline overall, with 80% interval coverage 83.0%. For
              creators with 1–2 earlier outcomes the recent-average baseline is better (1.118 vs
              1.035).
            </p>
            <ShowDetails>
              <p>
                <span className="font-medium text-slate-900">Model detail.</span> Inputs are
                subscriber count, video duration, missing-duration flag, category, title length and
                title word count. Title text is not used, and target views or same-period sibling
                outcomes are excluded. Subscriber counts were captured in the same crawl as the
                first view reading, after upload — a documented temporal limitation.
              </p>
              <p>
                <span className="font-medium text-slate-900">History-aware blend.</span> When a
                creator has completed earlier outcomes, the model estimate is combined with the
                mean of up to five recent earlier outcomes using a 40% weight on the creator's
                recent average and 60% on the model estimate; with zero usable history the model
                estimate is used alone. Fewer than three completed earlier outcomes is treated as
                limited or insufficient history.
              </p>
              <p>
                <span className="font-medium text-slate-900">Interval detail.</span> Coverage
                varies by how much history is available.
              </p>
              <div className="rounded-md border border-slate-200 bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Measured evaluation summary
                  </h3>
                  <StatusTag tone="neutral">Temporal test · n = 5,954</StatusTag>
                </div>
                <dl className="mt-3 text-sm">
                  <EvalRow
                    label="Average error (log-scaled), blended model vs recent-creator-average baseline"
                    value="1.376 vs 1.571"
                  />
                  <EvalRow label="Typical error size (log-scaled), blended model" value="1.764" />
                  <EvalRow label="80% interval coverage overall" value="83.0%" />
                  <EvalRow
                    label="Coverage: no usable history · 1–2 earlier outcomes · ≥3 earlier outcomes"
                    value="78.4% · 91.0% · 88.0%"
                  />
                  <EvalRow
                    label="Average error with no usable history (n = 3,385)"
                    value="1.523"
                  />
                  <EvalRow
                    label="Average error with 1–2 earlier outcomes: blended vs recent-average"
                    value="1.118 vs 1.035 (baseline better)"
                  />
                  <EvalRow
                    label="Average error with ≥3 earlier outcomes: blended vs recent-average"
                    value="1.221 vs 1.258"
                  />
                </dl>
                <p className="mt-3 text-xs leading-5 text-slate-500">
                  Overall error is high because this is an approximate proxy task with wide
                  view-count dispersion. The blend was fixed before the final test run using a
                  small calibration set; it loses to the simple recent-average baseline for
                  creators with only 1–2 earlier outcomes, and calibration coverage is not equal
                  across history groups. A fixed-sample language-model guessing baseline (n = 60)
                  had average error 1.729 versus 1.341 for the blended model on the same sample.
                </p>
              </div>
            </ShowDetails>
            {caveats.length > 0 && (
              <ShowDetails>
                <div className="font-semibold text-amber-950">Limitations attached to this campaign</div>
                <ul className="mt-2 list-disc space-y-1 pl-4 text-xs leading-5 text-amber-950">
                  {caveats.map((caveat) => (
                    <li key={caveat}>{plainLanguage(caveat)}</li>
                  ))}
                </ul>
              </ShowDetails>
            )}
          </Section>

          <Section title="Evaluation results including negative findings">
            <div className="grid gap-3">
              <div className="rounded-md border border-slate-200 bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Single campaign test vs most-followed baseline
                  </h3>
                  <StatusTag tone="warning">Negative result</StatusTag>
                </div>
                <p className="mt-2 text-xs leading-5 text-slate-600">
                  On one full test snapshot (₹10,00,000 budget, same SIMULATED prices), the
                  model-optimised plan realised 11,717,944 approximate day-7 proxy views across
                  11 creators (₹9,92,000 SIMULATED spend), while the most-followed greedy baseline
                  realised 70,485,469 across 6 creators (₹9,99,000 SIMULATED spend). The model did
                  not win this single test; the most-followed plan captured one extreme
                  upper-tail video. Model picks had a higher realised median (170,726 vs 70,032).
                </p>
              </div>
              <div className="rounded-md border border-slate-200 bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-slate-900">
                    500 random candidate pools of 200 creators
                  </h3>
                  <StatusTag tone="accent">Model more often higher</StatusTag>
                </div>
                <p className="mt-2 text-xs leading-5 text-slate-600">
                  With the same ₹10,00,000 budget and SIMULATED prices, the blended model had the
                  highest realised total proxy views in 55.8% of pools (win rate 0.558), versus
                  23.6% (0.236) for most-followed and 20.6% (0.206) for recent-average. The
                  model&apos;s median realised total was 1,850,178 vs 1,625,308 for most-followed;
                  head-to-head the model beat most-followed 369 wins / 131 losses / 0 ties (win
                  rate 0.738). Both the single negative result and these pool results are shown.
                </p>
              </div>
              <div className="rounded-md border border-slate-200 bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-slate-900">History weight sensitivity</h3>
                  <StatusTag tone="warning">Depends on split</StatusTag>
                </div>
                <p className="mt-2 text-xs leading-5 text-slate-600">
                  An earlier calibration-only run with a different creator split chose a history
                  weight of w = 0.85 (212 history rows), while the final split chose w = 0.40. No
                  test data was used in either choice, but the selected weight changes a lot with
                  the data split and is fragile.
                </p>
              </div>
            </div>
          </Section>

          <Section title="Emerging topic interest">
            <p>
              Topic signals come from public attention data (Wikipedia Pageviews), not measured
              creator growth or platform reach. Daily pageviews are filtered to information
              available on or before the data date ({asOfDate}), modelled over a 14-day horizon
              and used only as a bounded planning adjustment (0.90–1.10). Topics with too little
              data, and the catch-all “other” topic, have no trend effect. Topic signals are
              indicative only and do not guarantee creator growth.
            </p>
            <p>
              Backtest check: the forecast model does not beat the simple last-14-days baseline on
              average error. It is not oversold as a predictive edge.
            </p>
            <ShowDetails>
              <p>
                Across 33 rolling-origin windows covering 11 topics, the model&apos;s mean average
                error was 0.1684 (log-scaled) vs 0.1648 for the simple baseline; typical error
                (RMSE) was 0.2106 vs 0.2070. Lower is better: the model had lower error in 18
                windows versus 15 for the naive baseline, but did not beat it on mean error.
                Backtest windows end on or before the as-of date ({asOfDate}).
              </p>
            </ShowDetails>
          </Section>

          <Section title="Review signals and payment holds">
            <p>
              Quality checks look for unusual performance patterns and assess brand relevance
              from public metadata. A flag is a prompt for human review, never an accusation of
              fraud. When a topic is rising while a creator also carries a review flag, the plan
              places a ₹0 spend hold on that creator and shows “Verify before paying.” The creator
              stays out of the allocation until a manager confirms a human review.
            </p>
            <ShowDetails>
              <p>
                The emerging-creator review signal highlights creators with recent views high
                relative to their followers over multiple supporting posts; it is a review prompt,
                not an endorsement or a fraud finding. An override creates a new revision, makes
                the creator eligible and keeps the original evidence and note on record. The plan
                never automatically accuses a creator of fraud.
              </p>
            </ShowDetails>
          </Section>

          <Section title="Budget allocation and pricing">
            <p>
              Creator selection and budget allocation are solved in Python with a budget optimiser
              that searches for the best combination under your constraints. Priority and topic
              signals adjust planning weights within bounded limits; they do not alter displayed
              view estimates.
            </p>
            <p>
              When no campaign topic matches the request, no relevance filter is applied and the
              interface says so. Refinements create a new immutable revision and re-optimise the
              plan. Approval is always an explicit action and never triggered by chat.
            </p>
            <ShowDetails>
              <p>
                Constraints include the campaign budget, minimum creator count, maximum share per
                creator, mandatory and excluded creators, things to avoid, relevance filtering and
                payment holds.
              </p>
            </ShowDetails>
            <div className="rounded-md border border-slate-200 bg-slate-50 p-4 text-sm">
              <span className="font-medium text-slate-900">SIMULATED pricing formula:</span> price
              per sponsored video post ={' '}
              <span className="font-medium text-slate-900">
                round to nearest ₹1,000 of min(₹1,75,000, ₹12,000 + 0.04 × subscribers)
              </span>
              . These are synthetic planning estimates, not market quotations or live platform
              rates.
            </div>
          </Section>

          <Section title="Data, privacy and as-of date">
            <p>
              The performance dataset is the fixed-age YouTube dataset, Zenodo record 14602718, with daily
              view-count observations but no upload-date column, so outcomes use the approximate
              day-7 proxy. Raw data and model artifacts remain out of version control. Trend data
              is filtered to information on or before{' '}
              <span className="font-medium text-slate-900">{asOfDate}</span>, and the same date
              applies across retrieval, features, predictions and explanations. All creator
              references are pseudonymous; creator names, channel names, video titles and raw IDs
              are excluded from the UI, API responses, logs and committed docs.
            </p>
            <ShowDetails>
              <p>
                The dataset has 62,389 rows. First readings span 2024-09-30 to 2024-12-04, and
                99.1% of approximate day-7 targets are within ±1 day of calendar delta 6 from the
                first reading. The planning catalog contains 2,622 pseudonymous profiles (`CP-001`
                to `CP-2622`). Wikipedia Pageviews data is attributed to the Wikimedia Pageviews
                API.
              </p>
            </ShowDetails>
          </Section>

          <Section title="What this product does not claim">
            <ul className="list-disc space-y-1.5 pl-5">
              <li>No guarantee of views, reach or campaign outcomes.</li>
              <li>No claim that approximate day-7 proxies are verified day-7 performance.</li>
              <li>No market pricing or live creator marketplace availability.</li>
              <li>No joint 80% interval for the whole campaign from summed bounds.</li>
              <li>No determination that a flagged creator has committed fraud.</li>
            </ul>
          </Section>
        </div>

        <aside className="space-y-4 lg:sticky lg:top-6">
          <Panel className="p-4">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
              <BookOpen className="h-4 w-4" aria-hidden="true" />
              Method summary
            </div>
            <dl className="mt-3 space-y-3 text-sm">
              <div>
                <dt className="text-xs text-slate-500">Data as of</dt>
                <dd className="mt-0.5 font-medium tabular-nums text-slate-900">{asOfDate}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Performance estimate</dt>
                <dd className="mt-0.5 font-medium text-slate-900">
                  {campaign
                    ? estimateTitle(campaign.predictor_mode, campaign.prediction_label)
                    : 'Estimated creator views'}
                </dd>
                <dd className="mt-0.5 text-xs leading-5 text-slate-500">
                  APPROXIMATE DAY-7 PROXY, not verified day-7 views
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Pricing</dt>
                <dd className="mt-0.5 font-medium text-slate-900">SIMULATED planning estimates</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Topic signal</dt>
                <dd className="mt-0.5 font-medium text-slate-900">
                  Indicative public attention proxy
                </dd>
              </div>
              {revision && (
                <div>
                  <dt className="text-xs text-slate-500">Current shortlist</dt>
                  <dd className="mt-0.5 text-xs leading-5 text-slate-600">
                    {revision.pool_size} creators considered · {revision.relevant_candidates}{' '}
                    relevant · {revision.eligible_candidates} eligible
                  </dd>
                </div>
              )}
            </dl>
          </Panel>

          <Panel className="p-4">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              Privacy
            </div>
            <p className="mt-2 text-xs leading-5 text-slate-600">
              All creator references are pseudonymous. No creator contact is made, and no
              unnecessary personal information is shown.
            </p>
          </Panel>
        </aside>
      </div>
    </div>
  )
}
