/**
 * What the book page says while the stores are asked for a book a user just
 * added (Phase 6, slice 6e-3, decision 11 in docs/plan/phase-6-books-on-demand.md).
 *
 * The site only knows when the book joined the catalog: the lookup takes
 * about a minute, but can wait behind the daily collection for up to two
 * hours, so "still searching" lasts three hours before the page gives up.
 * Once the collectors say the lookup ended (6h-3), the page stops waiting.
 */
import type { Offer } from "@/lib/types";

const SEARCHING_SECONDS = 90;
const STILL_SEARCHING_SECONDS = 3 * 60 * 60;

export interface LookupNotice {
  message: string;
  refresh: boolean; // reload the page every few seconds
}

/** The backend sends naive UTC timestamps; read them as UTC. */
function parseUtc(iso: string): Date {
  return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`);
}

export function lookupNotice(
  book: { offers: Offer[]; addedAt?: string | null; lookedUpAt?: string | null },
  now: Date = new Date(),
): LookupNotice | null {
  if (book.offers.length > 0 || book.lookedUpAt || !book.addedAt) return null;
  const seconds = (now.getTime() - parseUtc(book.addedAt).getTime()) / 1000;
  if (seconds < SEARCHING_SECONDS) {
    return { message: "Buscando preços nas lojas…", refresh: true };
  }
  if (seconds <= STILL_SEARCHING_SECONDS) {
    return { message: "Ainda buscando. Volte em alguns minutos.", refresh: false };
  }
  return null;
}
