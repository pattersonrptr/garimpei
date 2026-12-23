import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));

import { getBook, getDailyLows } from "@/lib/api";

const ISBN = "9788525406798";

/** Each request's URL; every request answers with ``body``. */
function stubFetch(body: unknown) {
  const urls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      urls.push(url);
      return new Response(JSON.stringify(body), { status: 200 });
    }),
  );
  return urls;
}

function book(lastCheckedAt: string | null) {
  return {
    data: {
      type: "books",
      id: ISBN,
      attributes: {
        isbn13: ISBN,
        title: "Dom Casmurro",
        last_checked_at: lastCheckedAt,
      },
    },
  };
}

beforeEach(() => vi.unstubAllGlobals());
afterEach(() => vi.unstubAllGlobals());

describe("getBook", () => {
  it("gives the book's last check", async () => {
    stubFetch(book("2026-12-22T23:31:24.082993+00:00"));

    const found = await getBook(ISBN);

    expect(found?.lastCheckedAt).toBe("2026-12-22T23:31:24.082993+00:00");
  });
});

describe("getDailyLows — the chart is never older than the offers", () => {
  it("asks for a new history once the book has new prices", async () => {
    const urls = stubFetch({ data: [] });

    await getDailyLows({
      isbn13: ISBN,
      lastCheckedAt: "2026-12-22T23:31:01+00:00",
    });
    await getDailyLows({
      isbn13: ISBN,
      lastCheckedAt: "2026-12-22T23:31:24+00:00",
    });

    expect(urls[0]).not.toBe(urls[1]);
  });

  it("reuses the history while the book has no new prices", async () => {
    const urls = stubFetch({ data: [] });

    await getDailyLows({
      isbn13: ISBN,
      lastCheckedAt: "2026-12-22T23:31:24+00:00",
    });
    await getDailyLows({
      isbn13: ISBN,
      lastCheckedAt: "2026-12-22T23:31:24+00:00",
    });

    expect(urls[0]).toBe(urls[1]);
  });

  it("still reads the history of a book no store has checked", async () => {
    stubFetch({
      data: [{ day: "2026-12-22", condition: "new", price: 29.52 }],
    });

    const lows = await getDailyLows({ isbn13: ISBN, lastCheckedAt: null });

    expect(lows).toEqual([
      { day: "2026-12-22", condition: "new", price: 29.52 },
    ]);
  });
});
