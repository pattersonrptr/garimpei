/**
 * Tests for pages/ProductsPage.tsx: the admin's listings screen ("Anúncios",
 * #312). Listings come from the collectors, so the admin looks them up and
 * deletes them; editing and the keyword-alert "Opportunity" badge are gone.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { SnackbarProvider } from 'notistack'
import { MemoryRouter } from 'react-router-dom'
import i18n from '@/i18n'
import { ProductsPage } from '@/pages/ProductsPage'
import { getPriceAlertsByUser } from '@/services/priceAlertService'
import { deleteProduct, getProducts } from '@/services/productService'
import type { PriceAlert } from '@/types/priceAlert'
import type { Product } from '@/types/product'

vi.mock('@/services/productService', () => ({
  getProducts: vi.fn(),
  deleteProduct: vi.fn(),
  updateProduct: vi.fn(),
}))

vi.mock('@/services/priceAlertService', () => ({
  getPriceAlertsByUser: vi.fn(),
}))

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({ userId: '7', isStaff: true, isSuperuser: false }),
}))

function listing(id: string, title: string, currentPrice: number): Product {
  return {
    id,
    url: `https://store.example.com/${id}`,
    title,
    condition: 'new',
    isAvailable: true,
    sourceWebsiteId: 1,
    currentPrice,
  }
}

const LISTINGS = [listing('1', 'Dom Casmurro', 30), listing('2', 'O Hobbit', 40)]

/** One of the admin's alerts that matches "Dom Casmurro" under its max price. */
const MATCHING_ALERT: PriceAlert = {
  id: '99',
  searchTerm: 'dom casmurro',
  maxPrice: 50,
  isActive: true,
  frequencyMinutes: 60,
  userId: 7,
  sourceWebsiteIds: [1],
}

function renderPage() {
  return render(
    <MemoryRouter>
      <SnackbarProvider>
        <ProductsPage />
      </SnackbarProvider>
    </MemoryRouter>,
  )
}

async function rowOf(title: string): Promise<HTMLElement> {
  return (await screen.findByText(title)).closest('[role="row"]') as HTMLElement
}

beforeEach(() => {
  vi.mocked(getProducts).mockResolvedValue({ items: LISTINGS, total: LISTINGS.length })
  vi.mocked(getPriceAlertsByUser).mockResolvedValue([MATCHING_ALERT])
  vi.mocked(deleteProduct).mockResolvedValue(undefined)
})

afterEach(async () => {
  vi.clearAllMocks()
  await i18n.changeLanguage('en')
})

describe('ProductsPage — the screen is called Listings', () => {
  it('titles the screen "Listings" in English', async () => {
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Listings' })).toBeInTheDocument()
  })

  it('titles the screen "Anúncios" in Portuguese', async () => {
    await i18n.changeLanguage('pt-BR')
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Anúncios' })).toBeInTheDocument()
  })
})

describe('ProductsPage — look up and delete only', () => {
  it('offers delete on a listing and no edit action', async () => {
    renderPage()
    const row = await rowOf('Dom Casmurro')

    expect(within(row).getByRole('button', { name: 'Delete' })).toBeInTheDocument()
    expect(within(row).queryByRole('button', { name: 'Edit' })).not.toBeInTheDocument()
  })

  it('deletes one listing after the admin confirms', async () => {
    renderPage()
    const row = await rowOf('Dom Casmurro')

    await userEvent.click(within(row).getByRole('button', { name: 'Delete' }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Delete' }))

    await waitFor(() => expect(deleteProduct).toHaveBeenCalledWith('1'))
    expect(deleteProduct).toHaveBeenCalledTimes(1)
  })

  it('deletes the selected listings in bulk after the admin confirms', async () => {
    renderPage()
    await screen.findByText('Dom Casmurro')

    await userEvent.click(screen.getByRole('checkbox', { name: /select all rows/i }))
    await userEvent.click(screen.getByRole('button', { name: /delete selected/i }))
    const dialog = await screen.findByRole('dialog')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Delete' }))

    await waitFor(() => expect(deleteProduct).toHaveBeenCalledTimes(2))
    const deletedIds = vi.mocked(deleteProduct).mock.calls.map(([id]) => id)
    expect(deletedIds.sort()).toEqual(['1', '2'])
  })
})

describe('ProductsPage — no keyword-alert opportunities', () => {
  it('shows no "Opportunity" badge on a listing one of the admin\'s alerts matches', async () => {
    renderPage()
    await screen.findByText('Dom Casmurro')
    // Give a pending alerts request the chance to resolve and re-render.
    await new Promise((resolve) => setTimeout(resolve, 0))

    expect(screen.queryByText(/Opportunity/)).not.toBeInTheDocument()
  })

  it('does not offer the "Opportunities only" filter', async () => {
    renderPage()
    await screen.findByText('Dom Casmurro')

    expect(screen.queryByRole('checkbox', { name: 'Opportunities only' })).not.toBeInTheDocument()
  })

  it("does not fetch the admin's price alerts", async () => {
    renderPage()
    await screen.findByText('Dom Casmurro')

    expect(getPriceAlertsByUser).not.toHaveBeenCalled()
  })
})
