/**
 * Tests for services/storeRunStateService.ts: the admin's Stores screen
 * (6f-2c) reads each store's collection state from
 * GET /source-websites/name/{name}/run-state (6f-2a).
 */

import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getStoreRunState } from '@/services/storeRunStateService'

const { mockGet } = vi.hoisted(() => ({ mockGet: vi.fn() }))

vi.mock('@/api/client', () => ({
  apiClient: { get: mockGet, post: vi.fn(), put: vi.fn(), delete: vi.fn() },
}))

vi.mock('@/lib/logger', () => ({
  logger: { debug: vi.fn(), info: vi.fn(), warn: vi.fn(), error: vi.fn() },
}))

beforeEach(() => {
  vi.resetAllMocks()
})

describe('getStoreRunState', () => {
  it("asks for the store's run state by its name", async () => {
    mockGet.mockResolvedValue({
      data: { data: { type: 'store_run_states', id: 'estante_virtual', attributes: {} } },
    })

    await getStoreRunState('estante_virtual')

    expect(mockGet.mock.calls[0][0]).toMatch(
      /\/source-websites\/name\/estante_virtual\/run-state$/,
    )
  })

  it('reads the last run, offers, error and pause', async () => {
    mockGet.mockResolvedValue({
      data: {
        data: {
          type: 'store_run_states',
          id: 'estante_virtual',
          attributes: {
            last_run: '2026-12-09',
            last_blocked: '2026-12-09',
            paused_until: '2026-12-16',
            failed_on: null,
            failed_attempts: 0,
            last_offer_count: 12,
            last_error: 'HTTP 403 on the search page',
          },
        },
      },
    })

    const state = await getStoreRunState('estante_virtual')

    expect(state).toEqual({
      lastRun: '2026-12-09',
      lastBlocked: '2026-12-09',
      pausedUntil: '2026-12-16',
      failedOn: null,
      failedAttempts: 0,
      lastOfferCount: 12,
      lastError: 'HTTP 403 on the search page',
    })
  })
})
