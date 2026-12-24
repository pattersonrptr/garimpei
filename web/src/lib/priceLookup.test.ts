import { describe, expect, it } from "vitest";

import { lookupNotice } from "@/lib/priceLookup";
import type { Offer } from "@/lib/types";

const NOW = new Date("2026-12-02T15:00:00Z");

function secondsAgo(seconds: number): string {
  return new Date(NOW.getTime() - seconds * 1000).toISOString();
}

const offer: Offer = {
  store: "estante_virtual",
  url: "https://ev/1",
  condition: "used",
  price: 14,
  isAvailable: true,
  lastCheckedAt: null,
  isCurrent: true,
};

describe("lookupNotice (a book a user just added, 6e-3)", () => {
  it("says the stores are being searched and refreshes, right after the book is added", () => {
    expect(lookupNotice({ offers: [], addedAt: secondsAgo(30) }, NOW)).toEqual({
      message: "Buscando preços nas lojas…",
      refresh: true,
    });
  });

  it("keeps searching for a minute and a half", () => {
    expect(lookupNotice({ offers: [], addedAt: secondsAgo(89) }, NOW)?.refresh).toBe(true);
  });

  it("then says to come back later and stops refreshing", () => {
    expect(lookupNotice({ offers: [], addedAt: secondsAgo(91) }, NOW)).toEqual({
      message: "Ainda buscando. Volte em alguns minutos.",
      refresh: false,
    });
  });

  it("still says so two hours later, while the lookup may wait behind the daily collection", () => {
    expect(lookupNotice({ offers: [], addedAt: secondsAgo(2 * 3600) }, NOW)?.message).toBe(
      "Ainda buscando. Volte em alguns minutos.",
    );
  });

  it("says nothing three hours later: no store had the book", () => {
    expect(lookupNotice({ offers: [], addedAt: secondsAgo(3 * 3600 + 1) }, NOW)).toBeNull();
  });

  it("says nothing once a store has an offer, even moments after the book was added", () => {
    expect(lookupNotice({ offers: [offer], addedAt: secondsAgo(30) }, NOW)).toBeNull();
  });

  it("says nothing once the collectors say the lookup ended: no store has the book (6h-3)", () => {
    expect(
      lookupNotice({ offers: [], addedAt: secondsAgo(30), lookedUpAt: secondsAgo(5) }, NOW),
    ).toBeNull();
  });

  it("keeps searching while the lookup has not ended", () => {
    expect(lookupNotice({ offers: [], addedAt: secondsAgo(30), lookedUpAt: null }, NOW)).toEqual({
      message: "Buscando preços nas lojas…",
      refresh: true,
    });
  });

  it("says nothing for a book with no date", () => {
    expect(lookupNotice({ offers: [], addedAt: null }, NOW)).toBeNull();
  });

  it("reads the backend's naive UTC timestamps as UTC", () => {
    // 14:59:30 UTC is 30 s before NOW; read as local time it would be hours off.
    expect(
      lookupNotice({ offers: [], addedAt: "2026-12-02T14:59:30" }, NOW)?.refresh,
    ).toBe(true);
  });
});
