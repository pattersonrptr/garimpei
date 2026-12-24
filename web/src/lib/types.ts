/** Shapes the public book API (/books) returns, as the pages use them. */

export type Condition = "new" | "used" | "refurbished" | "undetermined";

export interface BookSummary {
  isbn13: string;
  title: string;
  authors: string[];
  coverUrl: string | null;
  lowestNew: number | null;
  lowestUsed: number | null;
  offerCount: number;
}

export interface Offer {
  store: string;
  url: string;
  condition: Condition;
  price: number | null;
  isAvailable: boolean;
  lastCheckedAt: string | null;
  isCurrent: boolean; // false: too old to be today's price (rule: catalog/entities.py)
}

/** The backend's price verdict for one condition (rule: catalog/verdict.py). */
export type VerdictStatus = "good" | "normal" | "high" | "learning" | "no_offer";

export interface Verdict {
  condition: Condition;
  status: VerdictStatus;
  current: number | null;
  days: number; // days of history behind the verdict, outliers removed
  low: number | null;
  high: number | null;
  p25: number | null;
  p75: number | null;
}

export interface BookDetail extends BookSummary {
  subtitle: string | null;
  publisher: string | null;
  year: number | null;
  pageCount: number | null;
  synopsis: string | null;
  offers: Offer[];
  verdicts: Verdict[];
  addedAt?: string | null; // when the book joined the catalog (naive UTC)
  lookedUpAt?: string | null; // when the collectors last finished asking the stores (naive UTC)
  lastCheckedAt?: string | null; // the latest check among its offers: new prices change it
}

export interface DailyLow {
  day: string; // YYYY-MM-DD, Brazil's day
  condition: Condition;
  price: number;
}

export interface SearchResult {
  books: BookSummary[];
  total: number;
}

/** A book in all its editions, as a title search finds it (6e-5). */
export interface Work {
  workId: string;
  title: string;
  authors: string[];
  coverUrl: string | null;
  editionCount: number;
}

/** One edition of a work; ``inCatalog``: its book page already exists. */
export interface Edition {
  isbn13: string;
  title: string;
  subtitle: string | null;
  publisher: string | null;
  year: number | null;
  coverUrl: string | null;
  inCatalog: boolean;
}

/** Open Library may be down: pages say so instead of failing. */
export type Lookup<T> =
  | { status: "ok"; value: T }
  | { status: "not_found" }
  | { status: "unavailable" };
