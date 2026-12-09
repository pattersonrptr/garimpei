/**
 * Book service: the catalog's books for the admin's Catalog screen (6f-1b).
 * Reads the public book index and one book with its offers.
 */

import { apiClient } from '@/api/client'
import { ENDPOINTS } from '@/api/endpoints'
import { unwrapCollection, unwrapSingle } from '@/api/jsonapi'
import { logger } from '@/lib/logger'
import type { PaginatedResult, PaginationParams } from '@/types/api'
import type { BookOffer, BookWithOffers, CatalogBook, OfferCondition } from '@/types/book'

/** Raw book attributes from the API (snake_case). */
interface RawBookAttributes {
  isbn13: string
  title: string
  authors: string[]
  cover_url: string | null
  lowest_new: number | null
  lowest_used: number | null
  offer_count: number
  last_checked_at: string | null
}

interface RawOffer {
  store: string
  url: string
  condition: string
  price: number
  is_available: boolean
  last_checked_at: string | null
}

interface RawBookDetailAttributes extends RawBookAttributes {
  offers: RawOffer[]
}

/** The backend sends naive UTC timestamps: mark them as UTC. */
function asUtc(timestamp: string | null): string | null {
  if (!timestamp) return null
  return /(Z|[+-]\d{2}:\d{2})$/.test(timestamp) ? timestamp : `${timestamp}Z`
}

function toCatalogBook(raw: RawBookAttributes): CatalogBook {
  return {
    isbn13: raw.isbn13,
    title: raw.title,
    authors: raw.authors,
    coverUrl: raw.cover_url,
    lowestNew: raw.lowest_new,
    lowestUsed: raw.lowest_used,
    offerCount: raw.offer_count,
    lastCheckedAt: asUtc(raw.last_checked_at),
  }
}

function toOffer(raw: RawOffer): BookOffer {
  return {
    store: raw.store,
    url: raw.url,
    condition: raw.condition as OfferCondition,
    price: raw.price,
    isAvailable: raw.is_available,
    lastCheckedAt: asUtc(raw.last_checked_at),
  }
}

export async function getCatalogBooks(
  params: Pick<PaginationParams, 'limit' | 'offset'>,
): Promise<PaginatedResult<CatalogBook>> {
  logger.debug('Fetching catalog books', { params })
  const response = await apiClient.get(ENDPOINTS.books.index, {
    params: { limit: params.limit, offset: params.offset },
  })
  const result = unwrapCollection<RawBookAttributes>(response.data)
  return { items: result.items.map(toCatalogBook), total: result.total }
}

export async function getBook(isbn: string): Promise<BookWithOffers> {
  logger.debug('Fetching book', { isbn })
  const response = await apiClient.get(ENDPOINTS.books.byIsbn(isbn))
  const raw = unwrapSingle<RawBookDetailAttributes>(response.data)
  return { ...toCatalogBook(raw), offers: raw.offers.map(toOffer) }
}
