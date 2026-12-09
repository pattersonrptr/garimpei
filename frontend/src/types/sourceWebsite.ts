/** Source website domain types */

export interface SourceWebsite {
  id: string
  name: string
  baseUrl: string
  isActive: boolean
  createdAt?: string
  updatedAt?: string
}

export interface SourceWebsiteCreatePayload {
  name: string
  baseUrl: string
  isActive?: boolean
}

export type SourceWebsiteUpdatePayload = Partial<SourceWebsiteCreatePayload>

/** A store's collection state (6f-2a): days as "YYYY-MM-DD". */
export interface StoreRunState {
  lastRun: string | null
  lastBlocked: string | null
  pausedUntil: string | null
  failedOn: string | null
  failedAttempts: number
  lastOfferCount: number | null
  lastError: string | null
}
