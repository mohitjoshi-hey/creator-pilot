import { ArrowUpRight, ShieldAlert } from 'lucide-react'
import type { CampaignOut } from '../types'
import { plainLanguage } from '../lib/copy'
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
  const conflictCount = items.filter((item) => item.conflict.active).length
  const reviewCount = items.filter(
    (item) => item.auditor.review_required && !item.conflict.active,
  ).length
  const dummy = campaign.predictor_mode === 'dummy'
  const hasWarnings =
    revision.shortage_warnings.length > 0 ||
    revision.go_live.warnings.length > 0 ||
    conflictCount > 0 ||
    reviewCount > 0 ||
    dummy

  if (!hasWarnings) return null

  return (
    <div className="cp-fade-in mb-5 space-y-3">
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

      {(conflictCount > 0 || reviewCount > 0) && (
        <Alert tone="warning">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-start gap-2">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                {conflictCount > 0 && (
                  <>
                    <strong>{conflictCount}</strong> creator{conflictCount === 1 ? '' : 's'} on a
                    payment hold pending human review — verify before paying.{' '}
                  </>
                )}
                {reviewCount > 0 && (
                  <>
                    <strong>{reviewCount}</strong> additional creator
                    {reviewCount === 1 ? '' : 's'} flagged for review.{' '}
                  </>
                )}
                Review flags are prompts for human review, not fraud accusations.
              </span>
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
          The trained model is unavailable in this environment, so view figures are clearly marked
          DUMMY placeholder values, not model predictions.
        </Alert>
      )}
    </div>
  )
}
