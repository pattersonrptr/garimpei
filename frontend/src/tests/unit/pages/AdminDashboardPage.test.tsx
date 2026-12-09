/**
 * Tests for pages/AdminDashboardPage.tsx (Phase 6, slice 6f-3): one line
 * summing up the stores ("3 ok, 1 with a problem") that links to the Stores
 * screen, in place of the keyword-run numbers and the Flower button.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import i18n from '@/i18n'
import { AdminDashboardPage } from '@/pages/AdminDashboardPage'
import { getAdminSummary, type AdminSummary } from '@/services/adminService'
import { getAllSourceWebsites } from '@/services/sourceWebsiteService'
import { getStoreRunState } from '@/services/storeRunStateService'
import type { SourceWebsite, StoreRunState } from '@/types/sourceWebsite'

vi.mock('@/services/adminService', () => ({ getAdminSummary: vi.fn() }))
vi.mock('@/services/sourceWebsiteService', () => ({ getAllSourceWebsites: vi.fn() }))
vi.mock('@/services/storeRunStateService', () => ({ getStoreRunState: vi.fn() }))

const SUMMARY: AdminSummary = {
  totalUsers: 5,
  activeUsers: 4,
  totalProducts: 120,
  totalAlerts: 9,
  activeAlerts: 7,
  totalSourceWebsites: 6,
  activeSourceWebsites: 5,
  recentExecutions: [],
  scraperStats: { recentTotal: 20, successCount: 17, failedCount: 3 },
}

const BLANK: StoreRunState = {
  lastRun: null,
  lastBlocked: null,
  pausedUntil: null,
  failedOn: null,
  failedAttempts: 0,
  lastOfferCount: null,
  lastError: null,
}

function store(name: string, isActive = true): SourceWebsite {
  return { id: name, name, baseUrl: `https://${name}.example.com`, isActive }
}

/** "Today" in these tests: Dec 10, 2026. */
const TODAY = new Date(2026, 11, 10, 12, 0)

const COLLECTED: StoreRunState = { ...BLANK, lastRun: '2026-12-10', lastOfferCount: 40 }
const PAUSED: StoreRunState = { ...BLANK, lastRun: '2026-12-09', pausedUntil: '2026-12-16' }

function withStores(states: Record<string, StoreRunState>, off: string[] = []) {
  const stores = [
    ...Object.keys(states).map((name) => store(name)),
    ...off.map((name) => store(name, false)),
  ]
  vi.mocked(getAllSourceWebsites).mockResolvedValue(stores)
  vi.mocked(getStoreRunState).mockImplementation(async (name) => states[name] ?? BLANK)
}

function renderPage() {
  return render(
    <MemoryRouter>
      <AdminDashboardPage />
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(TODAY)
  vi.mocked(getAdminSummary).mockResolvedValue(SUMMARY)
  withStores({
    livraria_da_vila: COLLECTED,
    martins_fontes: COLLECTED,
    sebo: COLLECTED,
    estante_virtual: PAUSED,
  })
})

afterEach(async () => {
  vi.useRealTimers()
  vi.clearAllMocks()
  await i18n.changeLanguage('en')
})

describe('AdminDashboardPage — stores summary', () => {
  it('sums up the stores in one line that links to the Stores screen', async () => {
    renderPage()

    const link = await screen.findByRole('link', { name: /3 ok, 1 with a problem/ })
    expect(link).toHaveAttribute('href', '/admin/source-websites')
  })

  it('says only how many are ok when none has a problem', async () => {
    withStores({ livraria_da_vila: COLLECTED, martins_fontes: COLLECTED })
    renderPage()

    const link = await screen.findByRole('link', { name: /2 ok/ })
    expect(link).not.toHaveTextContent(/problem/)
  })

  it('does not count the stores switched off', async () => {
    withStores({ martins_fontes: COLLECTED, estante_virtual: PAUSED }, ['olx', 'mercado_livre'])
    renderPage()

    expect(
      await screen.findByRole('link', { name: /1 ok, 1 with a problem/ }),
    ).toBeInTheDocument()
  })

  it('sums up the stores in Portuguese', async () => {
    await i18n.changeLanguage('pt-BR')
    renderPage()

    expect(
      await screen.findByRole('link', { name: /3 ok, 1 com problema/ }),
    ).toBeInTheDocument()
  })

  it('says so when the stores cannot be loaded, and keeps the rest of the page', async () => {
    vi.mocked(getAllSourceWebsites).mockRejectedValue(new Error('Network Error'))
    renderPage()

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByText('120')).toBeInTheDocument()
  })
})

describe('AdminDashboardPage — the keyword-run numbers and Flower are gone', () => {
  it('shows no scraper success and failure counts', async () => {
    renderPage()
    await screen.findByRole('link', { name: /3 ok/ })

    expect(screen.queryByText('Scraper status')).not.toBeInTheDocument()
    expect(screen.queryByText('17')).not.toBeInTheDocument()
  })

  it('offers no Flower button', async () => {
    renderPage()
    await screen.findByRole('link', { name: /3 ok/ })

    expect(screen.queryByRole('link', { name: /Flower/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Flower/ })).not.toBeInTheDocument()
  })
})
