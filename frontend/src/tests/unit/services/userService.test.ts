/**
 * Tests for services/userService.ts: the admin's user list carries each
 * user's plan and number of alerts (#313).
 */

import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getUsers } from '@/services/userService'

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

describe('getUsers', () => {
  it("reads each user's plan and number of alerts", async () => {
    mockGet.mockResolvedValue({
      data: {
        data: [
          {
            id: '7',
            type: 'users',
            attributes: {
              username: 'ana',
              email: 'ana@example.com',
              is_active: true,
              is_staff: false,
              is_superuser: false,
              plan: 'Pro',
              alert_count: 4,
            },
          },
        ],
        meta: { total: 1 },
      },
    })

    const result = await getUsers({ limit: 10, offset: 0 })

    expect(result.items[0]).toMatchObject({ id: '7', plan: 'Pro', alertCount: 4 })
  })
})
