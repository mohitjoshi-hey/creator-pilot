import axios from 'axios'
import type { CampaignOut, CreatorSearchResponse, HealthOut } from './types'

const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const client = axios.create({ baseURL, timeout: 30000 })

export async function fetchHealth(): Promise<HealthOut> {
  const response = await client.get<HealthOut>('/health')
  return response.data
}

export async function createCampaign(sentence: string): Promise<CampaignOut> {
  const response = await client.post<CampaignOut>('/api/campaigns', { sentence })
  return response.data
}

export async function fetchCampaign(campaignId: string): Promise<CampaignOut> {
  const response = await client.get<CampaignOut>(`/api/campaigns/${campaignId}`)
  return response.data
}

export async function refineCampaign(
  campaignId: string,
  sentence: string,
): Promise<CampaignOut> {
  const response = await client.post<CampaignOut>(
    `/api/campaigns/${campaignId}/refine`,
    { sentence },
  )
  return response.data
}

export async function searchCampaignCreators(
  campaignId: string,
  query: string,
): Promise<CreatorSearchResponse> {
  const response = await client.get<CreatorSearchResponse>(
    `/api/campaigns/${campaignId}/creators`,
    { params: { q: query } },
  )
  return response.data
}

export async function overrideConflictCap(
  campaignId: string,
  creatorId: string,
  confirm: boolean,
): Promise<CampaignOut> {
  const response = await client.post<CampaignOut>(
    `/api/campaigns/${campaignId}/conflicts/${creatorId}/override`,
    { confirm },
  )
  return response.data
}

export async function approveCampaign(campaignId: string): Promise<{
  campaign_id: string
  approved_revision_id: string
  message: string
}> {
  const response = await client.post(`/api/campaigns/${campaignId}/approve`)
  return response.data
}

export function formatInr(value: number): string {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(value)
}

export function formatViews(value: number): string {
  return new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(value)
}
