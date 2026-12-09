/**
 * Tests for services/bookService.ts: the admin's Catalog screen (6f-1b) reads
 * the book index (GET /books/index) and one book with its offers
 * (GET /books/{isbn}).
 */

import { beforeEach, describe, expect, it, vi } from 'vitest'
import { getBook, getCatalogBooks } from '@/services/bookService'

const { mockGet } = vi.hoisted(() => ({ mockGet: vi.fn() }))

vi.mock('@/api/client', () => ({
  apiClient: { get: mockGet, post: vi.fn(), put: vi.fn(), delete: vi.fn() },
}))

vi.mock('@/lib/logger', () => ({
  logger: { debug: vi.fn(), info: vi.fn(), warn: vi.fn(), error: vi.fn() },
}))

const ISBN = '9788535902778'

const SUMMARY = {
  isbn13: ISBN,
  title: 'Dom Casmurro',
  authors: ['Machado de Assis'],
  cover_url: 'https://covers.example.com/dom-casmurro.jpg',
  lowest_new: 30,
  lowest_used: null,
  offer_count: 2,
  // The backend sends naive UTC timestamps.
  last_checked_at: '2026-12-08T15:00:00',
}

beforeEach(() => {
  vi.resetAllMocks()
})

describe('getCatalogBooks', () => {
  it('asks the book index for one page', async () => {
    mockGet.mockResolvedValue({ data: { data: [], meta: { total: 0 } } })

    await getCatalogBooks({ limit: 10, offset: 20 })

    const [url, config] = mockGet.mock.calls[0]
    expect(url).toMatch(/\/books\/index$/)
    expect(config).toEqual({ params: { limit: 10, offset: 20 } })
  })

  it('reads each book of the page and the total', async () => {
    mockGet.mockResolvedValue({
      data: { data: [{ type: 'books', id: ISBN, attributes: SUMMARY }], meta: { total: 51 } },
    })

    const result = await getCatalogBooks({ limit: 10, offset: 0 })

    expect(result.total).toBe(51)
    expect(result.items[0]).toMatchObject({
      isbn13: ISBN,
      title: 'Dom Casmurro',
      authors: ['Machado de Assis'],
      coverUrl: 'https://covers.example.com/dom-casmurro.jpg',
      lowestNew: 30,
      lowestUsed: null,
      offerCount: 2,
    })
  })

  it('reads the last check as UTC', async () => {
    mockGet.mockResolvedValue({
      data: { data: [{ type: 'books', id: ISBN, attributes: SUMMARY }], meta: { total: 1 } },
    })

    const result = await getCatalogBooks({ limit: 10, offset: 0 })

    const lastChecked = result.items[0].lastCheckedAt
    expect(lastChecked).not.toBeNull()
    expect(new Date(lastChecked as string).toISOString()).toBe('2026-12-08T15:00:00.000Z')
  })

  it('keeps a book never checked as never checked', async () => {
    mockGet.mockResolvedValue({
      data: {
        data: [{ type: 'books', id: ISBN, attributes: { ...SUMMARY, last_checked_at: null } }],
        meta: { total: 1 },
      },
    })

    const result = await getCatalogBooks({ limit: 10, offset: 0 })

    expect(result.items[0].lastCheckedAt).toBeNull()
  })
})

describe('getBook', () => {
  it("reads a book's offers", async () => {
    mockGet.mockResolvedValue({
      data: {
        data: {
          type: 'books',
          id: ISBN,
          attributes: {
            ...SUMMARY,
            offers: [
              {
                store: 'Estante Virtual',
                url: 'https://store.example.com/dom-casmurro',
                condition: 'used',
                price: 18.5,
                is_available: true,
                last_checked_at: '2026-12-08T15:00:00',
              },
            ],
            verdicts: [],
          },
        },
      },
    })

    const book = await getBook(ISBN)

    expect(mockGet.mock.calls[0][0]).toMatch(new RegExp(`/books/${ISBN}$`))
    expect(book.title).toBe('Dom Casmurro')
    expect(book.offers).toHaveLength(1)
    expect(book.offers[0]).toMatchObject({
      store: 'Estante Virtual',
      url: 'https://store.example.com/dom-casmurro',
      condition: 'used',
      price: 18.5,
      isAvailable: true,
    })
    expect(new Date(book.offers[0].lastCheckedAt as string).toISOString()).toBe(
      '2026-12-08T15:00:00.000Z',
    )
  })
})
