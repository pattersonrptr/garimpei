/**
 * Tests for lib/storeStatus.ts: when a store counts as "ok" or "with a
 * problem" in the admin dashboard's summary (Phase 6, slice 6f-3). Only
 * stores switched on count; a store is fine when it was collected today or
 * yesterday, is not paused and its last run had no error.
 */

import { describe, expect, it } from 'vitest'
import { storeStatus } from '@/lib/storeStatus'
import type { SourceWebsite, StoreRunState } from '@/types/sourceWebsite'

const TODAY = '2026-12-10'

const ON: SourceWebsite = {
  id: '1',
  name: 'martins_fontes',
  baseUrl: 'https://martins.example.com',
  isActive: true,
}
const OFF: SourceWebsite = { ...ON, isActive: false }

const BLANK: StoreRunState = {
  lastRun: null,
  lastBlocked: null,
  pausedUntil: null,
  failedOn: null,
  failedAttempts: 0,
  lastOfferCount: null,
  lastError: null,
}

function ran(lastRun: string, more: Partial<StoreRunState> = {}): StoreRunState {
  return { ...BLANK, lastRun, lastOfferCount: 40, ...more }
}

describe('storeStatus', () => {
  it('a store collected today without an error is ok', () => {
    expect(storeStatus(ON, ran('2026-12-10'), TODAY)).toBe('ok')
  })

  it('a store collected yesterday is ok (today’s run may not have come yet)', () => {
    expect(storeStatus(ON, ran('2026-12-09'), TODAY)).toBe('ok')
  })

  it('a store last collected two days ago has a problem', () => {
    expect(storeStatus(ON, ran('2026-12-08'), TODAY)).toBe('problem')
  })

  it('a store never collected has a problem', () => {
    expect(storeStatus(ON, BLANK, TODAY)).toBe('problem')
  })

  it('a paused store has a problem', () => {
    expect(storeStatus(ON, ran('2026-12-09', { pausedUntil: '2026-12-16' }), TODAY)).toBe(
      'problem',
    )
  })

  it('a pause that ends today is over', () => {
    expect(storeStatus(ON, ran('2026-12-09', { pausedUntil: '2026-12-10' }), TODAY)).toBe(
      'ok',
    )
  })

  it('a store whose last run ended in an error has a problem', () => {
    expect(storeStatus(ON, ran('2026-12-10', { lastError: 'HTTP 403' }), TODAY)).toBe(
      'problem',
    )
  })

  it('a store whose state cannot be read has a problem', () => {
    expect(storeStatus(ON, null, TODAY)).toBe('problem')
  })

  it('a store switched off is not counted, whatever its state', () => {
    expect(storeStatus(OFF, BLANK, TODAY)).toBe('off')
    expect(storeStatus(OFF, null, TODAY)).toBe('off')
  })
})
