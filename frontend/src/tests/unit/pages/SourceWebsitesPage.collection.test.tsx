/**
 * Tests for pages/SourceWebsitesPage.tsx: the admin's Stores screen ("Lojas",
 * formerly "Sites") shows each store's collection (Phase 6, slice 6f-2c): the
 * last run, the offers it sent, its error, and the automatic one-week pause.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import { SnackbarProvider } from 'notistack'
import i18n from '@/i18n'
import { SourceWebsitesPage } from '@/pages/SourceWebsitesPage'
import { getSourceWebsites } from '@/services/sourceWebsiteService'
import { getStoreRunState } from '@/services/storeRunStateService'
import type { SourceWebsite, StoreRunState } from '@/types/sourceWebsite'

vi.mock('@/services/sourceWebsiteService', () => ({
  getSourceWebsites: vi.fn(),
  deleteSourceWebsite: vi.fn(),
  createSourceWebsite: vi.fn(),
  updateSourceWebsite: vi.fn(),
}))

vi.mock('@/services/storeRunStateService', () => ({
  getStoreRunState: vi.fn(),
}))

function site(id: string, name: string): SourceWebsite {
  return { id, name, baseUrl: `https://${name}.example.com`, isActive: true }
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

/** "Today" in these tests: Dec 10, 2026. */
const TODAY = new Date(2026, 11, 10, 12, 0)

const STATES: Record<string, StoreRunState> = {
  martins_fontes: { ...BLANK, lastRun: '2026-12-09', lastOfferCount: 48 },
  estante_virtual: {
    ...BLANK,
    lastRun: '2026-12-09',
    lastBlocked: '2026-12-09',
    pausedUntil: '2026-12-16',
    lastOfferCount: 3,
    lastError: 'HTTP 403 on the search page',
  },
  // Its pause ends today: it runs again today, so it is not paused.
  livraria_da_vila: { ...BLANK, lastRun: '2026-12-02', pausedUntil: '2026-12-10' },
  sebo_novo: BLANK,
}

const SITES = Object.keys(STATES).map((name, i) => site(String(i + 1), name))

function renderPage() {
  return render(
    <SnackbarProvider>
      <SourceWebsitesPage />
    </SnackbarProvider>,
  )
}

async function rowOf(name: string): Promise<HTMLElement> {
  return (await screen.findByText(name)).closest('[role="row"]') as HTMLElement
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(TODAY)
  vi.mocked(getSourceWebsites).mockResolvedValue({ items: SITES, total: SITES.length })
  vi.mocked(getStoreRunState).mockImplementation(async (name) => STATES[name])
})

afterEach(async () => {
  vi.useRealTimers()
  vi.clearAllMocks()
  await i18n.changeLanguage('en')
})

describe('SourceWebsitesPage — the screen is called Stores', () => {
  it('titles the screen "Stores" in English', async () => {
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Stores' })).toBeInTheDocument()
  })

  it('titles the screen "Lojas" in Portuguese', async () => {
    await i18n.changeLanguage('pt-BR')
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Lojas' })).toBeInTheDocument()
  })
})

describe("SourceWebsitesPage — each store's collection", () => {
  it("asks for each store's run state by its name", async () => {
    renderPage()
    await screen.findByText('martins_fontes')

    const asked = vi.mocked(getStoreRunState).mock.calls.map(([name]) => name)
    expect(asked.sort()).toEqual(Object.keys(STATES).sort())
  })

  it('shows the day of the last run and the offers it sent', async () => {
    renderPage()
    const row = await rowOf('martins_fontes')

    expect(await within(row).findByText('12/09/2026')).toBeInTheDocument()
    expect(within(row).getByText('48')).toBeInTheDocument()
  })

  it('shows the last error', async () => {
    renderPage()
    const row = await rowOf('estante_virtual')

    expect(await within(row).findByText('HTTP 403 on the search page')).toBeInTheDocument()
  })

  it('shows until when a store is paused', async () => {
    renderPage()
    const row = await rowOf('estante_virtual')

    expect(await within(row).findByText('Paused until 12/16/2026')).toBeInTheDocument()
  })

  it('does not show a pause that ends today', async () => {
    renderPage()
    const row = await rowOf('livraria_da_vila')
    await within(row).findByText('12/02/2026')

    expect(within(row).queryByText(/Paused/)).not.toBeInTheDocument()
  })

  it('shows "—" for a store that never ran', async () => {
    renderPage()
    const row = await rowOf('sebo_novo')

    // Last run, offers, error, pause.
    expect(await within(row).findAllByText('—')).toHaveLength(4)
  })

  it("still lists a store whose run state cannot be loaded", async () => {
    vi.mocked(getStoreRunState).mockImplementation(async (name) => {
      if (name === 'estante_virtual') throw new Error('Network Error')
      return STATES[name]
    })
    renderPage()

    const row = await rowOf('estante_virtual')
    expect(await within(row).findAllByText('—')).toHaveLength(4)
    expect(await within(await rowOf('martins_fontes')).findByText('48')).toBeInTheDocument()
  })

  it('names the collection columns in Portuguese', async () => {
    await i18n.changeLanguage('pt-BR')
    renderPage()
    await screen.findByText('martins_fontes')

    for (const name of ['Última coleta', 'Ofertas', 'Último erro', 'Pausa']) {
      expect(screen.getByRole('columnheader', { name })).toBeInTheDocument()
    }
  })
})
