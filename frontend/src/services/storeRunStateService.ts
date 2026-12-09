/**
 * Store run state service: each store's collection state (Phase 6, slices
 * 6f-2a and 6f-2c), for the admin's Stores screen.
 */

import { apiClient } from '@/api/client'
import { ENDPOINTS } from '@/api/endpoints'
import { unwrapSingle } from '@/api/jsonapi'
import { logger } from '@/lib/logger'
import type { StoreRunState } from '@/types/sourceWebsite'

interface RawStoreRunState {
  last_run: string | null
  last_blocked: string | null
  paused_until: string | null
  failed_on: string | null
  failed_attempts: number
  last_offer_count: number | null
  last_error: string | null
}

export async function getStoreRunState(name: string): Promise<StoreRunState> {
  logger.debug('Fetching store run state', { name })
  const response = await apiClient.get(ENDPOINTS.sourceWebsites.runState(name))
  const raw = unwrapSingle<RawStoreRunState>(response.data)
  return {
    lastRun: raw.last_run,
    lastBlocked: raw.last_blocked,
    pausedUntil: raw.paused_until,
    failedOn: raw.failed_on,
    failedAttempts: raw.failed_attempts,
    lastOfferCount: raw.last_offer_count,
    lastError: raw.last_error,
  }
}
