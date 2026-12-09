/**
 * Tests for pages/CatalogPage.tsx: the admin's Catalog screen (6f-1b). It
 * lists the books in the catalog a page at a time (cover yes/no, title and
 * author, ISBN, offers, lowest new and used, last check); a row opens the
 * book's offers. No search yet.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import i18n from '@/i18n'
import { CatalogPage } from '@/pages/CatalogPage'
import { getBook, getCatalogBooks } from '@/services/bookService'
import type { BookWithOffers, CatalogBook } from '@/types/book'

vi.mock('@/services/bookService', () => ({
  getCatalogBooks: vi.fn(),
  getBook: vi.fn(),
}))

const DOM_CASMURRO: CatalogBook = {
  isbn13: '9788535902778',
  title: 'Dom Casmurro',
  authors: ['Machado de Assis'],
  coverUrl: 'https://covers.example.com/dom-casmurro.jpg',
  lowestNew: 30,
  lowestUsed: 18.5,
  offerCount: 2,
  lastCheckedAt: '2026-12-08T15:00:00Z',
}

/** Added to the catalog, but no store has been asked yet. */
const NEVER_CHECKED: CatalogBook = {
  isbn13: '9788595081185',
  title: 'O Hobbit',
  authors: ['J. R. R. Tolkien'],
  coverUrl: null,
  lowestNew: null,
  lowestUsed: null,
  offerCount: 0,
  lastCheckedAt: null,
}

const DOM_CASMURRO_OFFERS: BookWithOffers = {
  ...DOM_CASMURRO,
  offers: [
    {
      store: 'Estante Virtual',
      url: 'https://store.example.com/dom-casmurro-used',
      condition: 'used',
      price: 18.5,
      isAvailable: true,
      lastCheckedAt: '2026-12-08T15:00:00Z',
    },
    {
      store: 'Martins Fontes',
      url: 'https://store.example.com/dom-casmurro-new',
      condition: 'new',
      price: 30,
      isAvailable: false,
      lastCheckedAt: '2026-12-07T15:00:00Z',
    },
  ],
}

function renderPage() {
  return render(
    <MemoryRouter>
      <CatalogPage />
    </MemoryRouter>,
  )
}

async function rowOf(title: string): Promise<HTMLElement> {
  return (await screen.findByText(title)).closest('[role="row"]') as HTMLElement
}

beforeEach(() => {
  vi.mocked(getCatalogBooks).mockResolvedValue({
    items: [DOM_CASMURRO, NEVER_CHECKED],
    total: 2,
  })
  vi.mocked(getBook).mockResolvedValue(DOM_CASMURRO_OFFERS)
})

afterEach(async () => {
  vi.clearAllMocks()
  await i18n.changeLanguage('en')
})

describe('CatalogPage — the screen is called Catalog', () => {
  it('titles the screen "Catalog" in English', async () => {
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Catalog' })).toBeInTheDocument()
  })

  it('titles the screen "Catálogo" in Portuguese', async () => {
    await i18n.changeLanguage('pt-BR')
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Catálogo' })).toBeInTheDocument()
  })
})

describe('CatalogPage — one row per book', () => {
  it('shows the title, author and ISBN', async () => {
    renderPage()
    const row = await rowOf('Dom Casmurro')

    expect(within(row).getByText(/Machado de Assis/)).toBeInTheDocument()
    expect(within(row).getByText('9788535902778')).toBeInTheDocument()
  })

  it('says whether the book has a cover', async () => {
    renderPage()

    expect(within(await rowOf('Dom Casmurro')).getByText('Yes')).toBeInTheDocument()
    expect(within(await rowOf('O Hobbit')).getByText('No')).toBeInTheDocument()
  })

  it('shows the number of offers and the lowest new and used prices', async () => {
    renderPage()
    const row = await rowOf('Dom Casmurro')

    expect(within(row).getByText('2')).toBeInTheDocument()
    expect(within(row).getByText('R$30.00')).toBeInTheDocument()
    expect(within(row).getByText('R$18.50')).toBeInTheDocument()
  })

  it('shows the day of the last check', async () => {
    renderPage()
    const row = await rowOf('Dom Casmurro')

    expect(within(row).getByText(/12\/08\/2026/)).toBeInTheDocument()
  })

  it('shows "—" for a price no store has and for a book never checked', async () => {
    renderPage()
    const row = await rowOf('O Hobbit')

    // Lowest new, lowest used and last check.
    expect(within(row).getAllByText('—')).toHaveLength(3)
  })

  it('offers no search yet', async () => {
    renderPage()
    await screen.findByText('Dom Casmurro')

    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument()
  })

  it('says so when the catalog cannot be loaded', async () => {
    vi.mocked(getCatalogBooks).mockRejectedValue(new Error('Network Error'))
    renderPage()

    expect(await screen.findByRole('alert')).toBeInTheDocument()
  })
})

describe('CatalogPage — paged', () => {
  it('asks for the next page when the admin moves on', async () => {
    vi.mocked(getCatalogBooks).mockResolvedValue({
      items: [DOM_CASMURRO, NEVER_CHECKED],
      total: 100,
    })
    renderPage()
    await screen.findByText('Dom Casmurro')
    const firstPage = vi.mocked(getCatalogBooks).mock.calls[0][0]
    expect(firstPage.offset).toBe(0)

    await userEvent.click(screen.getByRole('button', { name: /next page/i }))

    await waitFor(() =>
      expect(getCatalogBooks).toHaveBeenLastCalledWith({
        limit: firstPage.limit,
        offset: firstPage.limit,
      }),
    )
  })
})

describe("CatalogPage — a row opens the book's offers", () => {
  async function openOffers(): Promise<HTMLElement> {
    renderPage()
    await userEvent.click(await screen.findByText('Dom Casmurro'))
    return screen.findByRole('dialog')
  }

  it('asks for the book of the row', async () => {
    await openOffers()

    expect(getBook).toHaveBeenCalledWith('9788535902778')
  })

  it("lists each offer's store, condition, price and stock", async () => {
    const dialog = await openOffers()

    const used = (await within(dialog).findByText('Estante Virtual')).closest('tr') as HTMLElement
    expect(within(used).getByText('Used')).toBeInTheDocument()
    expect(within(used).getByText('R$18.50')).toBeInTheDocument()
    expect(within(used).getByText('In stock')).toBeInTheDocument()

    const newOffer = within(dialog).getByText('Martins Fontes').closest('tr') as HTMLElement
    expect(within(newOffer).getByText('New')).toBeInTheDocument()
    expect(within(newOffer).getByText('R$30.00')).toBeInTheDocument()
    expect(within(newOffer).getByText('Out of stock')).toBeInTheDocument()
  })

  it('shows when each offer was checked', async () => {
    const dialog = await openOffers()

    const newOffer = (await within(dialog).findByText('Martins Fontes')).closest('tr') as HTMLElement
    expect(within(newOffer).getByText(/12\/07\/2026/)).toBeInTheDocument()
  })

  it("links each offer to the store's page", async () => {
    const dialog = await openOffers()

    const used = (await within(dialog).findByText('Estante Virtual')).closest('tr') as HTMLElement
    expect(within(used).getByRole('link')).toHaveAttribute(
      'href',
      'https://store.example.com/dom-casmurro-used',
    )
  })

  it('says so when the offers cannot be loaded', async () => {
    vi.mocked(getBook).mockRejectedValue(new Error('Network Error'))
    const dialog = await openOffers()

    expect(await within(dialog).findByRole('alert')).toBeInTheDocument()
  })
})
