import { ArrowUpRight, ShieldAlert } from 'lucide-react'
import type { CampaignOut } from '../types'
import { REVIEW_DISCLOSURE, plainLanguage } from '../lib/copy'
import {
  REVIEW_SCOPE_NOTE,
  reviewCounts,
  reviewSummarySentence,
} from '../lib/reviewFlags'
import { Alert, Button } from './ui'

export function OverviewContent({
  campaign,
  onOpenCreators,
}: {
  campaign: CampaignOut
  onOpenCreators: () => void
}) {
  const revision = campaign.current_revision
  const items = revision.items
  const review = reviewCounts(items)
  const dummy = campaign.predictor_mode === 'dummy'
  const hasWarnings =
    revision.shortage_warnings.length > 0 ||
    revision.go_live.warnings.length > 0 ||
    review.total > 0 ||
    dummy

  if (!hasWarnings) return null

  return (
    <section aria-label="What needs attention" className="cp-fade-in mb-6 space-y-3">
      {revision.shortage_warnings.length > 0 && (
        <Alert tone="warning" title="Data or constraint notice">
          <ul className="list-disc space-y-1 pl-4 text-sm leading-5">
            {revision.shortage_warnings.map((warning) => (
              <li key={warning}>{plainLanguage(warning)}</li>
            ))}
          </ul>
        </Alert>
      )}

      {revision.go_live.warnings.length > 0 && (
        <Alert tone="warning" title="Go-live timing notice">
          <ul className="list-disc space-y-1 pl-4 text-sm leading-5">
            {revision.go_live.warnings.map((warning) => (
              <li key={warning}>{plainLanguage(warning)}</li>
            ))}
          </ul>
        </Alert>
      )}

      {review.total > 0 && (
        <Alert tone="warning" title="Review flags">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-start gap-2">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <div className="space-y-0.5">
                <p className="font-medium">{reviewSummarySentence(review)}</p>
                <p className="text-xs text-amber-900">{REVIEW_SCOPE_NOTE}</p>
                <p className="text-xs text-amber-900">{REVIEW_DISCLOSURE}</p>
              </div>
            </div>
            <Button size="sm" variant="secondary" onClick={onOpenCreators}>
              Review creators
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </Alert>
      )}

      {dummy && (
        <Alert tone="warning" title="Demo values in use">
          The trained model is unavailable. View figures are DUMMY placeholders, not model
          predictions.
        </Alert>
      )}
    </section>
  )
}
