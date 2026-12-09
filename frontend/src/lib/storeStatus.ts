/**
 * When a store counts as "ok" or "with a problem" in the admin dashboard's
 * stores summary (Phase 6, slice 6f-3). Days are "YYYY-MM-DD" strings, so
 * they compare as text.
 */

import type { SourceWebsite, StoreRunState } from '@/types/sourceWebsite'

export type StoreStatus = 'ok' | 'problem' | 'off'

/** The day before a "YYYY-MM-DD" day. */
function dayBefore(day: string): string {
  const [year, month, date] = day.split('-').map(Number)
  const previous = new Date(year, month - 1, date - 1)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${previous.getFullYear()}-${pad(previous.getMonth() + 1)}-${pad(previous.getDate())}`
}

/**
 * A store switched off is not counted. One switched on is ok when it was
 * collected today or yesterday (today's run may not have come yet), is not
 * paused and its last run had no error; anything else, including a state that
 * could not be read, is a problem.
 */
export function storeStatus(
  store: SourceWebsite,
  state: StoreRunState | null,
  today: string,
): StoreStatus {
  if (!store.isActive) return 'off'
  if (state === null) return 'problem'
  const paused = state.pausedUntil !== null && today < state.pausedUntil
  const recent = state.lastRun !== null && state.lastRun >= dayBefore(today)
  return recent && !paused && state.lastError === null ? 'ok' : 'problem'
}
