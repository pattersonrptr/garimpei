/** Book domain types for the admin's Catalog screen (6f-1b). */

export type OfferCondition = 'new' | 'used'

/** A book in the catalog, as the book index lists it. */
export interface CatalogBook {
  isbn13: string
  title: string
  authors: string[]
  coverUrl: string | null
  lowestNew: number | null
  lowestUsed: number | null
  offerCount: number
  /** When a store was last asked about the book (UTC ISO), null if never. */
  lastCheckedAt: string | null
}

/** One store's offer for a book. */
export interface BookOffer {
  store: string
  url: string
  condition: OfferCondition
  price: number
  isAvailable: boolean
  lastCheckedAt: string | null
}

/** A book with every store's offer. */
export interface BookWithOffers extends CatalogBook {
  offers: BookOffer[]
}
