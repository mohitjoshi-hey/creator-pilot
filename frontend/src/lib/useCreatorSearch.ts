import { useEffect, useState } from 'react'
import { searchCampaignCreators } from '../api'
import type { CreatorSearchResponse } from '../types'

export function useCreatorSearch(campaignId: string, query: string, active: boolean) {
  const [searchState, setSearchState] = useState<{
    query: string
    result: CreatorSearchResponse | null
    loading: boolean
    error: string | null
  }>({ query: '', result: null, loading: false, error: null })

  useEffect(() => {
    if (!active) return
    let cancelled = false
    const timer = window.setTimeout(() => {
      if (!cancelled) {
        setSearchState({
          query,
          result: null,
          loading: true,
          error: null,
        })
      }
      searchCampaignCreators(campaignId, query)
        .then((result) => {
          if (!cancelled) {
            setSearchState({
              query,
              result,
              loading: false,
              error: null,
            })
          }
        })
        .catch(() => {
          if (!cancelled) {
            setSearchState({
              query,
              result: null,
              loading: false,
              error: 'Could not search creators. Check the connection and try again.',
            })
          }
        })
    }, 250)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [campaignId, active, query])

  const ready = active && searchState.query === query
  return {
    result: ready ? searchState.result : null,
    loading: active && (!ready || searchState.loading),
    error: ready ? searchState.error : null,
  }
}
