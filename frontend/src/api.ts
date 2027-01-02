import axios from 'axios'
import type {
  AgentEffectsOut,
  CampaignOut,
  CreatorSearchResponse,
  HealthOut,
} from './types'
import { beginRequest, endRequest, REQUEST_TIMEOUT_MS } from './lib/requestStatus'

const baseURL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const client = axios.create({ baseURL, timeout: REQUEST_TIMEOUT_MS })
client.interceptors.request.use((config) => {
  beginRequest()
  return config
})
client.interceptors.response.use(
  (response) => {
    endRequest()
    return response
  },
  (error: unknown) => {
    endRequest()
    return Promise.reject(error)
  },
)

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

export async function fetchAgentEffects(campaignId: string): Promise<AgentEffectsOut> {
  const response = await client.get<AgentEffectsOut>(
    `/api/campaigns/${campaignId}/agent-effects`,
  )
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

export {
  formatInr,
  formatNumber,
  formatViews,
  formatViewsCompact,
} from './lib/format'
