import "server-only";

import type {
  BookDetail,
  BookSummary,
  DailyLow,
  Edition,
  Lookup,
  Offer,
  SearchResult,
  Verdict,
  Work,
} from "@/lib/types";

/** The backend, as the Next.js server reaches it (never the browser). */
export const API_URL = process.env.API_URL ?? "http://localhost:8000";

/** Prices change once a day; a few minutes of cache costs nothing. */
const REVALIDATE_SECONDS = 300;

export const PAGE_SIZE = 20;

type Json = Record<string, unknown>;

async function get(path: string, fresh = false): Promise<Json | null> {
  const response = await fetch(`${API_URL}${path}`, {
    ...(fresh ? { cache: "no-store" } : { next: { revalidate: REVALIDATE_SECONDS } }),
    headers: { Accept: "application/vnd.api+json" },
  });
  if (response.status === 404) return null;
  if (!response.ok) {
    throw new Error(`GET ${path} answered ${response.status}`);
  }
  return (await response.json()) as Json;
}

function toSummary(attributes: Json): BookSummary {
  return {
    isbn13: attributes.isbn13 as string,
    title: attributes.title as string,
    authors: (attributes.authors as string[]) ?? [],
    coverUrl: (attributes.cover_url as string | null) ?? null,
    lowestNew: (attributes.lowest_new as number | null) ?? null,
    lowestUsed: (attributes.lowest_used as number | null) ?? null,
    offerCount: (attributes.offer_count as number) ?? 0,
  };
}

function toOffer(raw: Json): Offer {
  return {
    store: raw.store as string,
    url: raw.url as string,
    condition: raw.condition as Offer["condition"],
    price: (raw.price as number | null) ?? null,
    isAvailable: Boolean(raw.is_available),
    lastCheckedAt: (raw.last_checked_at as string | null) ?? null,
    isCurrent: Boolean(raw.is_current),
  };
}

const num = (value: unknown): number | null => (value as number | null) ?? null;

function toVerdict(raw: Json): Verdict {
  return {
    condition: raw.condition as Verdict["condition"],
    status: raw.status as Verdict["status"],
    current: num(raw.current),
    days: (raw.days as number) ?? 0,
    low: num(raw.low),
    high: num(raw.high),
    p25: num(raw.p25),
    p75: num(raw.p75),
  };
}

export async function searchBooks(query: string, page = 1): Promise<SearchResult> {
  const params = new URLSearchParams({
    q: query,
    limit: String(PAGE_SIZE),
    offset: String((Math.max(1, page) - 1) * PAGE_SIZE),
  });
  const body = await get(`/books/?${params}`);
  const data = (body?.data as Json[]) ?? [];
  return {
    books: data.map((item) => toSummary(item.attributes as Json)),
    total: ((body?.meta as Json)?.total as number) ?? 0,
  };
}

/** ``fresh`` skips the cache: a book whose prices are being searched. */
export async function getBook(isbn: string, fresh = false): Promise<BookDetail | null> {
  const body = await get(`/books/${encodeURIComponent(isbn)}`, fresh);
  if (!body) return null;
  const attributes = (body.data as Json).attributes as Json;
  return {
    ...toSummary(attributes),
    subtitle: (attributes.subtitle as string | null) ?? null,
    publisher: (attributes.publisher as string | null) ?? null,
    year: (attributes.year as number | null) ?? null,
    pageCount: (attributes.page_count as number | null) ?? null,
    synopsis: (attributes.synopsis as string | null) ?? null,
    offers: ((attributes.offers as Json[]) ?? []).map(toOffer),
    verdicts: ((attributes.verdicts as Json[]) ?? []).map(toVerdict),
    addedAt: (attributes.added_at as string | null) ?? null,
    lookedUpAt: (attributes.looked_up_at as string | null) ?? null,
    lastCheckedAt: (attributes.last_checked_at as string | null) ?? null,
  };
}

/**
 * A book's daily lows for the chart. The book's last check is part of the
 * URL, so the cached history is replaced as soon as new prices arrive: the
 * chart is never older than the offers on the same page.
 */
export async function getDailyLows(
  book: Pick<BookDetail, "isbn13" | "lastCheckedAt">,
): Promise<DailyLow[]> {
  const checked = book.lastCheckedAt
    ? `&checked=${encodeURIComponent(book.lastCheckedAt)}`
    : "";
  const body = await get(
    `/books/${encodeURIComponent(book.isbn13)}/price-history?days=90${checked}`,
  );
  return ((body?.data as Json[]) ?? []).map((raw) => ({
    day: raw.day as string,
    condition: raw.condition as DailyLow["condition"],
    price: raw.price as number,
  }));
}

/** Every book in the catalog (the sitemap), fetched a page at a time. */
export async function listBooks(): Promise<BookSummary[]> {
  const books: BookSummary[] = [];
  for (let offset = 0; ; offset += 50) {
    const body = await get(`/books/index?limit=50&offset=${offset}`);
    const data = (body?.data as Json[]) ?? [];
    books.push(...data.map((item) => toSummary(item.attributes as Json)));
    const total = ((body?.meta as Json)?.total as number) ?? 0;
    if (data.length === 0 || books.length >= total) return books;
  }
}

/** A read that may find nothing (404) or a source that is down (503). */
async function lookup(path: string): Promise<Lookup<Json[]>> {
  const response = await fetch(`${API_URL}${path}`, {
    next: { revalidate: REVALIDATE_SECONDS },
    headers: { Accept: "application/vnd.api+json" },
  });
  if (response.status === 404) return { status: "not_found" };
  if (response.status === 503) return { status: "unavailable" };
  if (!response.ok) throw new Error(`GET ${path} answered ${response.status}`);
  const body = (await response.json()) as Json;
  return { status: "ok", value: (body.data as Json[]) ?? [] };
}

/** Works (a book in all its editions) for a title, from Open Library (6e-5). */
export async function searchWorks(query: string): Promise<Lookup<Work[]>> {
  const found = await lookup(`/books/works?${new URLSearchParams({ q: query })}`);
  if (found.status !== "ok") return found;
  return {
    status: "ok",
    value: found.value.map((item) => {
      const a = item.attributes as Json;
      return {
        workId: item.id as string,
        title: a.title as string,
        authors: (a.authors as string[]) ?? [],
        coverUrl: (a.cover_url as string | null) ?? null,
        editionCount: (a.edition_count as number) ?? 0,
      };
    }),
  };
}

/** A work's editions, Brazilian first (the backend's order). */
export async function getEditions(workId: string): Promise<Lookup<Edition[]>> {
  const found = await lookup(`/books/works/${encodeURIComponent(workId)}/editions`);
  if (found.status !== "ok") return found;
  return {
    status: "ok",
    value: found.value.map((item) => {
      const a = item.attributes as Json;
      return {
        isbn13: a.isbn13 as string,
        title: a.title as string,
        subtitle: (a.subtitle as string | null) ?? null,
        publisher: (a.publisher as string | null) ?? null,
        year: num(a.year),
        coverUrl: (a.cover_url as string | null) ?? null,
        inCatalog: Boolean(a.in_catalog),
      };
    }),
  };
}
