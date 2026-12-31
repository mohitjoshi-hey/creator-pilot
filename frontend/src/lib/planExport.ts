import type { CampaignOut } from '../types'

function csvCell(value: string | number): string {
  const text = String(value)
  if (/[",\n]/.test(text)) {
    return `"${text.replaceAll('"', '""')}"`
  }
  return text
}

function csvRow(values: Array<string | number>): string {
  return values.map(csvCell).join(',')
}

export function buildApprovedPlanCsv(campaign: CampaignOut): string {
  const revision = campaign.current_revision
  const dummy =
    campaign.predictor_mode === 'dummy' ||
    revision.prediction_label.toUpperCase().includes('DUMMY')
  const viewLabel = dummy
    ? 'DUMMY (APPROXIMATE DAY-7 PROXY placeholder)'
    : 'Estimated views (APPROXIMATE DAY-7 PROXY)'
  const lines = [
    csvRow(['Creator Pilot approved campaign plan']),
    csvRow(['Plan status', revision.approved ? 'APPROVED' : 'DRAFT']),
    csvRow(['Revision', `v${revision.version}`]),
    csvRow(['Campaign ID', campaign.campaign_id]),
    csvRow(['Data as of', campaign.as_of_date]),
    csvRow(['Budget (INR)', Math.round(revision.budget_inr)]),
    csvRow(['Planned spend (SIMULATED INR)', Math.round(revision.allocated_inr)]),
    csvRow(['Pricing', 'SIMULATED estimates, not market quotations']),
    csvRow(['View estimate disclosure', viewLabel]),
    csvRow(['Predicted total views', Math.round(revision.predicted_total_views)]),
    csvRow(['Lower total views (plain sum of 80% bounds)', Math.round(revision.lower_total_views)]),
    csvRow(['Upper total views (plain sum of 80% bounds)', Math.round(revision.upper_total_views)]),
    '',
    csvRow([
      'Creator ID',
      'Category',
      'Primary topic',
      'Allocation (SIMULATED INR)',
      'Simulated price (SIMULATED INR)',
      viewLabel,
      'Lower 80% bound',
      'Upper 80% bound',
      'Selection status',
    ]),
  ]
  const selected = revision.items
    .filter((item) => item.selected)
    .slice()
    .sort((a, b) => b.allocation_inr - a.allocation_inr)
  for (const item of selected) {
    lines.push(
      csvRow([
        item.creator_id,
        item.category_name,
        item.primary_topic,
        Math.round(item.allocation_inr),
        Math.round(item.simulated_price_inr),
        Math.round(item.predicted_views),
        Math.round(item.lower_views),
        Math.round(item.upper_views),
        item.selection_status,
      ]),
    )
  }
  return `${lines.join('\n')}\n`
}

export function downloadApprovedPlanCsv(campaign: CampaignOut): void {
  const csv = buildApprovedPlanCsv(campaign)
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `creator-pilot-approved-plan-v${campaign.current_revision.version}.csv`
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
