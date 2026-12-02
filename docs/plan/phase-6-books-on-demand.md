# Phase 6: books only, a catalog that grows on demand

Planned Dec 1, 2026, in a product review the author ran by hand: the public
site, then the admin screen by screen. Each decision below is the author's;
the slices are proposed and get detailed (tests first) when they start.

## What the review found

- **Two generations live side by side.** The old model watches a *keyword*
  (saved searches, `search_configs`, run by Celery every few hours, keyword
  alerts). The new model watches a *book* (catalog, daily collection by ISBN,
  alerts on the book). The public site uses only the new one; the admin shows
  almost only the old one.
- **The catalog never grew.** It holds the 50 seed best-sellers (Phase 2,
  decision 4). A book can only be added through the seed CSV and a command;
  searching for any other book returns nothing.
- **921 of 1057 listings are unlinked**: keyword-search noise ("python
  fluente" brought Monty Python and ESP32 booklets), none with an ISBN in the
  link. The site search cannot reach them.
- **Only 8 of 50 books have a cover** (BrasilAPI rarely returns one). Open
  Library Covers has 12 of the 42 missing (measured Dec 1).
- **The verdict reads as a contradiction** next to an alert: "Bom preço"
  (cheap for this book's 90-day history) shown beside "faltam R$ 15" (above
  the user's target).
- **The stores' "active" switch controls nothing in the daily collection.**
  `scrapers/src/collectors/wiring.py` hard-codes the stores, so Livraria da
  Vila and Martins Fontes are inactive in the admin and still collected every
  day. The switch only affects keyword alerts.
- **The dashboard's scraper numbers are the last 20 keyword runs**; the daily
  collection does not appear anywhere. Its "Open Flower" button points to a
  container that is not running.

## Decisions (Dec 1, 2026)

1. **Books only, definitively.** Garimpei is a book price comparator (new and
   used), not a general one. ISBN solves product identity, the hard and
   endless problem for other categories; used books against new is a niche
   the big comparators serve badly. This reverses the Nov 2026 "books are
   only the first category" rule. The generic catalog model (`category`,
   `attributes`, `product_identifiers`) **stays** as it is: no rewrite, no
   rename, just no more work on other categories. Interface text may say
   "livro".
2. **The catalog grows on demand.** A user searches any book (title or ISBN).
   If it is not in the catalog, Garimpei identifies it (BrasilAPI by ISBN,
   Open Library by title), asks the stores right away, shows what it found,
   and the book enters the daily collection. Crawling whole store catalogs is
   out (millions of titles, blocks, a home PC). Acceptance case: *Ghost in
   the Wires* (Kevin Mitnick), which is not in the catalog today and may only
   exist as an imported edition.
3. **No expiry yet.** Books stay in the daily collection forever while there
   are few users; a rule like "leaves after 30 days without searches or
   alerts" comes only when the queue is big (YAGNI).
4. **The 50 seed best-sellers stay**: a month of history, and the site has
   content. Seeding from a store's best-seller list is an optional idea for
   later, if a store exposes one without heavy scraping (to check).
5. **Retire the keyword model entirely**, after on-demand search exists: the
   Search configs screen and API, keyword alerts (the ones about a book become
   alerts on that book), the dynamic beat schedule, and the keyword scrapers
   (OLX, Mercado Livre, Enjoei). A store comes back only as a collector by
   ISBN.
6. **Delete the 921 unlinked listings** (and Enjoei's 37) inside that
   retirement, without trying to link them: they are mostly noise and have no
   ISBN. The books the author wants come back through on-demand search, with
   clean history. Deleting earlier is pointless: the keyword schedule would
   recreate them.
7. **Covers: a chain of sources.** BrasilAPI, then Open Library Covers, then
   the store's image (link only, not the file; VTEX and Estante Virtual
   already return it with the price), then a generated card with the title
   and author in the Garimpei look. This changes Phase 2 decision 5 (cover
   only from book metadata).
8. **Verdict wording says what it compares against**, on the whole site (book
   page and alert badges):

   | Before | After |
   |---|---|
   | Bom preço | Abaixo do usual |
   | Preço normal | Dentro do usual |
   | Caro agora: vale esperar | Acima do usual: vale esperar |
   | Ainda aprendendo o preço deste livro | (unchanged) |

9. **Admin, screen by screen:**
   - **Catalog** (new, the main screen): the books with cover yes/no, number
     of offers, lowest price and last collection; a book opens its offers.
     Adding a book is mostly covered by on-demand search.
   - **Listings** (today's "Produtos", renamed): look up and delete only; no
     price editing, no "🎯 Oportunidade" (a user feature left from before the
     site existed).
   - **Stores**: the switch means "collect from this store", and the daily
     collection obeys it (Livraria da Vila and Martins Fontes become active).
     The screen shows each store's collection: last run, offers, error, and
     the automatic one-week pause that today lives only in Redis.
   - **Dashboard**: a one-line summary of the stores ("5 ok, 1 with a
     problem") linking to Stores, instead of the keyword-run numbers; the
     Flower button goes; the old runs table goes with the keyword model.
   - **Users**: keep; add the plan and the number of alerts; replace "create
     user" with "promote to admin" on an existing account.
   - **Search configs**: removed with the keyword model.
10. Done in the review: the four leftover `e2e_user_<timestamp>` accounts were
    deleted from the local database. `e2e_user`, `e2e_admin` (Playwright) and
    `celery_user` (the scrapers' service account) stay.

## Slices (proposed order)

| # | Slice | Notes |
|---|---|---|
| 6a | **Docs: books only** (this file, `AGENTS.md`, plan, READMEs) | So no agent steers back to "general comparator" |
| 6b | **Verdict wording** (web), done #301 | Tests first on `lib/verdict.ts` and `lib/myAlerts.ts` |
| 6b+ | **Verdict margin** (backend, bug found in 6b's screenshots), done (this PR) | Cents on a steady price read "acima do usual: vale esperar". Good or high now also needs the price at least max(5% of the median, R$ 2) away from the median (author, Dec 1) |
| 6c | **Store switch drives the daily collection**, done (this PR) | `CollectDaily` asks a `StoreDirectory` port (`GET /source-websites/name/<name>`) before each store; a store switched off is `inactive` and keeps its run state. Seeds and dev DB turn LdV and Martins Fontes active. Until 6g they are also offered for keyword searches, which have no scraper for them |
| 6d-1 | **Open Library covers**, done (this PR) | `BookMetadataWithCover` asks Open Library (`?default=false`, redirects followed) when BrasilAPI has no cover; `python -m src.scripts.fill_covers` filled the dev catalog from 8 to 48 of 50 (the Dec 1 measurement of 12 did not follow redirects) |
| 6d-2 | **Store image as the third source** | Collectors send the store's image link; ingest fills a book that still has no cover |
| 6d-3 | **Generated cover card** (web) | Title and author in the Garimpei look instead of the first letter |
| 6e | **On-demand catalog** (main item, several slices) | Planned in detail when it starts. Open questions: wait on the page or "come back in a minute"; which editions a title search adds; protection against abuse of a search that triggers store requests |
| 6f | **Admin for the new model** | Catalog, Listings, Stores status, Dashboard summary, Users columns and "promote to admin" |
| 6g | **Retire the keyword model** | After 6e. Convert book keyword alerts, then remove screen, API, schedule, scrapers and the unlinked listings, one small PR each |
| — | Small: e2e tests clean up the alerts they create | `e2e_user` has 169 alerts piled up from test runs |

The AWS track starts after this phase, so it only has to deploy one way of
collecting.
