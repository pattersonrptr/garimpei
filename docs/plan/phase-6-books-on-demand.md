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
| 6b+ | **Verdict margin** (backend, bug found in 6b's screenshots), done #302 | Cents on a steady price read "acima do usual: vale esperar". Good or high now also needs the price at least max(5% of the median, R$ 2) away from the median (author, Dec 1) |
| 6c | **Store switch drives the daily collection**, done #303 | `CollectDaily` asks a `StoreDirectory` port (`GET /source-websites/name/<name>`) before each store; a store switched off is `inactive` and keeps its run state. Seeds and dev DB turn LdV and Martins Fontes active. Until 6g they are also offered for keyword searches, which have no scraper for them |
| 6d-1 | **Open Library covers**, done #304 | `BookMetadataWithCover` asks Open Library (`?default=false`, redirects followed) when BrasilAPI has no cover; `python -m src.scripts.fill_covers` filled the dev catalog from 8 to 48 of 50 (the Dec 1 measurement of 12 did not follow redirects) |
| 6d-2 | **Store image as the third source**, deferred | After 6d-1 only 2 of 50 books lack a cover. Measure the books that arrive through 6e first; collectors would send the store's image link and ingest would fill a book that still has no cover |
| 6d-3 | **Generated cover card**, dropped | Covers are 64 px wide in cards: a title and author would not be legible. The first-letter placeholder stays; the alert pages (`/alertas`, `/alertas/novo`) show nothing without a cover and should use the same `Cover` component (folded into 6e-5) |
| 6e-1 | **Add a book by ISBN** (backend), done #306 | `POST /books` (signed in): `AddBookUseCase` creates the book (metadata + cover chain), records a `book_additions` row and sends the Celery task `look_up_book_prices` (6e-2 implements it). 10 per user and 100 overall per São Paulo day (429 `DAILY_ADD_LIMIT` / `DAILY_ADD_CAP`); a book already in the catalog returns 200 and queues nothing; a queue that is down still adds the book. `book_additions` has no foreign keys on purpose (a counting log) |
| 6e-1b | **Open Library as the second metadata source** (backend), done #307: `FallbackBookMetadata(BrasilAPI, OpenLibraryBooks)`; *Ghost in the Wires* added live with title, subtitle, author, publisher, year and cover | Found live: BrasilAPI answers 400 for imported books (*Ghost in the Wires*, 978-0-316-03770-9) while Open Library knows them. The metadata chain tries Open Library when BrasilAPI does not know an ISBN; needed for the acceptance case |
| 6e-2 | **Price lookup for one book** (scrapers), done #308 | `LookUpBook` asks every active store for the ISBN, one after the other, with the same posture rules (switched off, paused, blocked today: not asked; a block is recorded as in the daily collection); it does not count as the store's daily collection. The task `look_up_book_prices` holds the daily collection's Redis lock and retries every minute for up to two hours while the collection runs. Live: *1984* got 4 offers from the 3 stores in about a minute; *Ghost in the Wires* (US edition) has none in these stores, which 6e-5's edition picker addresses |
| 6e-3 | **"Buscando preços" on the book page** (web), done #309 | The book page gets `added_at`; a book without offers added under 90 s ago shows "Buscando preços nas lojas…" in place of the offers and reloads every 10 s (uncached); up to 3 h, "Ainda buscando. Volte em alguns minutos."; then the usual empty columns. Known limit: the site does not know when a lookup ends, so a book no store sells (*Ghost in the Wires*) says "Ainda buscando" for 3 h; a "lookup finished" signal from the scrapers would fix it (later, if it bothers) |
| 6e-4 | **Search by ISBN outside the catalog** (web), done #311 | The search finds no book for a valid ISBN-10 or ISBN-13: "Buscar preços deste livro" (login, then back to the search) instead of "nenhum resultado"; it adds the book (6e-1) and opens its page, which shows "Buscando preços" (6e-3). An ISBN no source knows and the daily limits each get their own message. Live: *Dom Casmurro* got 2 offers in 24 s |
| 6e-5a | **Works and editions** (backend), done #322 | `GET /books/works?q=` (Open Library Search API, up to 10 works: title, authors, cover, edition count) and `GET /books/works/{id}/editions` (`/works/<id>/editions.json`, up to 500): each ISBN once (ISBN-10s converted, editions without a valid ISBN left out), Brazilian (978-85, 978-65) first, newest first, `in_catalog` marked. Public, no login; 503 `METADATA_UNAVAILABLE` when Open Library is down; ids outside `OL<digits>W` get 404 without reaching Open Library. Live: *Dom Casmurro* lists 70 editions in about 1 s |
| 6e-5b | **Search by title: pick an edition** (web), done #323: pages `/edicoes?q=` (works) and `/edicoes/<work>` (editions, "Edição brasileira" badge, "Ver preços" when in the catalog, else "Buscar preços" coming back to the editions after sign-in) | The search always offers "Procurar outras edições" below the results (the main call to action when the catalog finds nothing); a works page, then a work's editions page; an edition in the catalog links to its page, the others go through 6e-4's "Buscar preços". Acceptance: *Ghost in the Wires* |
| 6e-5c | **Covers on the alert pages** (web), done #324 | `/alertas` and `/alertas/novo` use the `Cover` component (56 px wide there): the cover, or the title's first letter when the book has none (before: nothing) |
| 6f | **Admin for the new model** | Catalog, Listings (done, issue #312: "Anúncios", lookup and delete only), Stores status, Dashboard summary, Users columns and "promote to admin". **Users done (#313):** `GET /users/` returns each user's `plan` (active subscription's plan, else Free) and `alert_count` (not deleted: active + paused), read through accounts' `UserActivityReader` port, adapter in admin, registered in `composition.py`; a row button "Promover a admin" sends `PUT /users/{id}` with only `is_superuser` (a flags-only update no longer gets 422 `EMPTY_UPDATE`); only superusers promote (403 otherwise) |
| 6f-1a | **Last check on the book index** (backend), done #325 | `/books/index` (and the search) give each book's `last_checked_at`: the latest check among its offers (each offer's latest price point), `null` when no store has it |
| 6f-1b | **Admin Catalog screen** (admin), done #326 | `/admin/catalog`, offers in a dialog. First menu item (the Dashboard stays the home page): cover yes/no, title and author, ISBN, offers, lowest new and used, last check ("—" when never); paged; no search yet; a row opens the book's offers (store, condition, price, in stock, checked at, link) |
| 6f-2a | **Collection state in the backend** (backend), done #327 | Postgres keeps each store's run state (decision 16), read and written through the API: table `store_run_states` (one row per store, deleted with it), `GET`/`PUT /source-websites/name/{name}/run-state` (staff). Also the last run's offer count and error (decision 19) |
| 6f-2b | **Scrapers keep the state through the backend** (scrapers), done #328 | `StoreRunLog` adapter over the API in place of Redis; it also sends each run's offer count and error (the backend keeps them since 6f-2a). A state the backend cannot give leaves the store for the next hour; one it cannot save is logged. One-time copy of the Redis state (`python -m src.collectors.copy_run_states` in the `scraper` container, author's call): done on the ideapad and the corsair Dec 9, then the module was deleted |
| 6f-2c | **Admin Stores screen** (admin), done #329 | The Sites screen becomes "Lojas" (title and menu, author Dec 9) and gains last run, offers, last error and pause ("Pausada até …" while today is before the pause's end), one run-state request per store; a store whose state cannot load shows "—" |
| 6f-3 | **Dashboard summary** (admin), done #331 | One line ("3 ok, 1 com problema") linking to Stores; the Flower button and the keyword-run numbers go. Rule (decision 20): only stores switched on count; ok = collected today or yesterday, no pause in effect, no last error; anything else (never collected, stale, paused, error, state unreadable) is a problem |
| 6g-1 | **Convert the keyword alerts**, done Dec 9 (no code, decision 21) | The author recreated his 3 keyword alerts as book alerts on the corsair site: *Arquitetura Limpa* (used, R$ 60), *Python Fluente* 1st ed. Novatec (used, R$ 500), *Criando Microsserviços* 2nd ed. Novatec (used, R$ 50). The 3 old ones are paused; `admin`'s duplicate stays for 6g-6 |
| 6g-2 | **The API refuses an alert without a book** (backend), done #337 | `POST /price-alerts/` without `isbn` is 422 `MISSING_FIELD`; `PUT` with `search_term` is 422 `INVALID_FIELD` (the title comes from the book) and on an alert without a book 422 `KEYWORD_ALERT` (it can still be deleted). The keyword path and the saved-search port leave `CreatePriceAlertUseCase` / `UpdatePriceAlertUseCase`; `DeletePriceAlertUseCase` keeps it until 6g-5. Tests of the keyword features left (Run Now, saved searches, products by alert) set their alerts up in the database (`add_keyword_alert` fixture); the rules that hold for every alert moved to book alerts. For 6g-5: `frequency_minutes` can still be edited on a book alert, which makes no sense (books are collected once a day) |
| 6g-3 | **Scrapers: no keyword runs** (scrapers), done #338 | The dynamic beat scheduler, the keyword tasks (`run_scraper_search`, `run_search`, `scrape_batch`, updates, `send_price_alert_notifications`, `cleanup_orphaned_products`), `src/scrapers` (OLX, Mercado Livre, Enjoei, Estante Virtual keyword search), `src/api` and `src/config` (proxy) went. Beat has a static schedule: `collect_daily_offers` hourly at :05, nothing else. Playwright, cloudscraper, beautifulsoup4, python-dotenv and pytest-asyncio left the dependencies, Chromium left the image, the proxy settings left compose. Until 6g-4/6g-5, Run Now still queues `run_scraper_search`, which no worker runs any more (Celery logs an unregistered task and drops it) |
| 6g-4 | **Admin: no keyword screens** (frontend), done #339 | The Search configs screen (page, service, types, endpoints, menu item, routes, texts) and the dashboard's recent executions table went; the admin no longer reads the summary's keyword fields (6g-5 drops them). E2E: the Search configs specs, story A ("a search used by an alert") and the keyword `createAlert` helper went (story A broke with 6g-2). Left for 6g-5: the Listings detail page's "which of my alerts found it" (`lib/alertMatch.ts`) matches keyword alerts by title and will show nothing once they are gone |
| 6g-5a | **Alerts: no keyword path** (backend), done #340 | `GET /price-alerts/{id}/products` and `/opportunities`, `POST /price-alerts/{id}/notify` and catalog's `POST /products/{id}/evaluate-alerts` went, with `SendPriceAlertNotificationUseCase`, `EvaluateProductAlertsUseCase`, `PriceAlertChecks.check_product`, `SearchProductsByTermUseCase`, the `KeywordSearches` port and the search cleanup on delete. `NotifyAlertOpportunitiesUseCase` keeps only the book path (a keyword alert left until 6g-6 sends nothing). `ListingScope` went in 6g-5b |
| 6g-5b | **Backend: no `searches` module** (backend, admin), done #341 | The `searches` module (search configs, search execution logs, Run Now) went; its ORM models stay until 6g-7 (`PriceAlert.search_config` is a relationship). The admin summary lost its recent runs and scraper stats. Catalog's `ListingScope` went (author, Dec 13): `GET /products` lists the whole catalog for every signed-in user, without `opportunities_only`; with it went `POST /admin/cleanup-products` (it deleted stale listings that no active keyword alert found, so without keyword alerts it would delete book offers too) and the admin product page's "Your alerts" section (`lib/alertMatch.ts`) |
| 6g-6 | **Data** (Alembic data migration), done #342 | Delete the unlinked listings and their price history (924 on the corsair: Estante Virtual 887, Enjoei 37), the keyword alerts and their notification logs, the search configs and their runs; switch Enjoei off |
| 6g-7 | **Schema** (Alembic), done #343 | Dropped `search_configs`, `search_execution_logs`, `search_config_source_website` and `price_alerts.search_config_id`, with the `searches` ORM models and the dev fixtures. `price_alerts.search_term` stays: it holds the alert's title (the book's), shown on the site and in e-mails |
| 6g-8 | **Every alert is on a book** (backend, Alembic), done #344 | `price_alerts.canonical_product_id` is NOT NULL and the entity requires it; the "alert without a book" branches went (`is_book_alert`, the update's 422 `KEYWORD_ALERT`, the filter in "my alerts", the guards in the opportunity checks). Tests build their alerts on a book (`src/tests/books.py`) |
| 6h-1 | **Works search: by author, then by title** (backend), done #346 | Open Library is asked by `author=` and by `title=` instead of `q=`; the author's works come first, a work found both ways shows once, at most the limit. "Kevin Mitnick" now lists his own books before *Takedown* |
| 6h-2 | **A clear call to every book and edition** (web), done #347 | The search's "Procurar outras edições" became "Todos os livros e edições de “…”": above the results when the catalog finds books, after the "nothing found" message (as the main button) when it finds none; the text wraps on a phone |
| 6h-3a | **The backend knows when a lookup ended** (backend, Alembic), done #348 | `canonical_products.looked_up_at` (Alembic `4532c7cf68fc`, nullable); `POST /books/{isbn}/lookup-finished` (staff: the collectors) records it, 404 for an unknown book; `GET /books/{isbn}` sends `looked_up_at`. Next: the collectors call it (6h-3b), the site reads it (6h-3c). Decided Dec 13: the collectors say when the lookup ended (option A), not a site-only guess |
| 6h-3b | **The collectors say when a lookup ended** (scrapers), done #349 | `LookUpBook` tells the backend once every store was asked or skipped (`FinishedLookups` port, `ApiFinishedLookups` → `POST /books/{isbn}/lookup-finished`); failing to tell it is logged and the stores' outcomes are kept (the page falls back to its timer). Next: the site reads it (6h-3c) |
| 6h-3c | **The book page stops searching once the lookup ended** (web), done #350 | `lookupNotice` returns nothing when the book has `lookedUpAt`: a book no store has shows "Nenhum usado/novo à venda agora" and the "Me avise" buttons right away; books never looked up since 6h-3b keep the 3 h timer. 6h DONE |
| 6h | **Search follow-ups** (web/backend), proposed Dec 9, approved Dec 13 (a done in 6h-1, b in 6h-2, c in 6h-3a/b/c) | Found while converting the alerts: (a) the works search mixes books *by* an author with books *about* them (*Takedown* for "Kevin Mitnick"): search Open Library by author and by title separately; (b) "Procurar outras edições" is easy to miss when the catalog finds a book by the author: a clear "all books and editions of …" call; (c) a lookup that found nothing says "Ainda buscando" for 3 h and hides the "Me avise" buttons: the site should know the lookup ended (6e-3's known limit) |
| 6i-1 | **Thin BrasilAPI records get their empty fields from Open Library** (backend, bug found Dec 22 in a live lookup) | *Dom Casmurro* (L&PM, 9788525406798) came from BrasilAPI's CBL record with title and publisher only. `FallbackBookMetadata` now fills empty `authors`, `publisher`, `year`, `page_count` and `cover_url` from Open Library; BrasilAPI's values and its Portuguese synopsis stay; Open Library down or unaware leaves the book as it is; a page count of 0 is unknown. Decided Dec 22: a third source (Google Books, needs a Google Cloud key; the keyless quota is shared and was exhausted) only if books stay thin after this. Books already in the catalog are not refilled |
| 6i-2 | **The price chart follows the book's last check** (web, bug found Dec 22 in a live lookup) | A book added a moment ago showed its offers above "Ainda não temos preços registrados": the page read the book fresh during the lookup but the price history through the 5-minute cache, which kept the empty history of the moment the book was added. `getBook` now reads `last_checked_at` and `getDailyLows(book)` puts it in the history URL (`&checked=`), so new prices mean a new cache entry; the unused `days` parameter left. Decided Dec 22 (option A, over fetching the history fresh for a while after a lookup) |
| 6i-3 | **A link to the book on Estante Virtual** (web), done | Since about Dec 4 the store's bot protection answers 403 to every automated client, so its prices stopped arriving; its site opens in a normal browser. Decided Dec 22: the collector is not disguised (Phase 2, decision 9); the book page always shows "Ver na Estante Virtual", a search by ISBN next to the Amazon one, with no affiliate tag (no public program found). At the public launch, contact the store (Magalu group) about an affiliate link and authorized access to prices |
| 6i-4 | **A refused robots.txt is reported as a block** (scrapers), done | When a store answered 401 or 403 to `robots.txt` itself, the log and the store's run state said "robots.txt disallows …", as if its rules forbade the page. They now say "HTTP 403 on …/robots.txt". The page is still not requested and the store still stops for the day |
| 6i-5 | **Old prices leave the verdict** (backend), done | With Estante Virtual blocked, a 20-day-old price still made the verdict and "Usado a partir de". Decided Dec 23: an offer no store confirmed for more than 7 days (`CURRENT_PRICE_MAX_AGE`) stays listed with its date, but does not count as the lowest price, in the verdict, in the search or as today's price in "Meus alertas". |
| 6i-6 | **Alert e-mails ignore old prices** (backend), done | The e-mail check, both when an alert is created or changed and when a new offer comes in, picked the cheapest offer even when its price was old, so a blocked store's last price could be sent instead of a recent one. `CatalogListings` now leaves out prices older than 7 days, with the same rule as the book page (`is_current_price`) |
| 6i-7 | **Search engines see only current prices** (backend, web), done | The book page's structured data (`web/src/lib/seo.ts`) still offered old prices as "from R$ X". Each offer of `GET /books/{isbn}` now says `is_current` (the rule stays in the backend) and the site leaves the others out |
| — | Small: e2e tests clean up the alerts they create | `e2e_user` has 169 alerts piled up from test runs |

The AWS track starts after this phase, so it only has to deploy one way of
collecting.

## 6e decisions (Dec 1, 2026)

11. **The page opens at once and fetches prices meanwhile.** Title, author
    and cover come from the metadata sources in about a second; the prices
    show "Buscando preços nas lojas…" and the page refreshes itself when they
    arrive (3 stores at the collectors' polite pace: 10 to 30 s expected).
    Past about a minute it says "Ainda buscando. Volte em alguns minutos".
12. **A title search shows editions; the user picks one.** An ISBN search goes
    straight to that edition. A title search lists the editions found, Brazilian
    ISBNs (978-85, 978-65) first; only the picked edition enters the catalog
    and the daily collection. Never add every edition of a title.
13. **Adding a book is protected; searching is not.** Searching the catalog
    stays free and anonymous. Adding a book (the action that makes requests
    to the stores) needs a signed-in user, a per-user daily limit (10 to
    start), a global daily cap (100 to start) and goes through the same
    one-at-a-time polite queue as the collectors. Numbers are first guesses.

## 6e-5 decisions (Dec 8, 2026)

14. **Work first, then edition.** Open Library groups editions by work and its
    search returns one edition per work (*Dom Casmurro*: 114 editions, 11
    Brazilian, one shown). So a title search lists works; picking a work lists
    its editions (one Open Library request per screen).
15. **"Procurar outras edições" is always offered** below a text search, not
    only when the catalog finds nothing: the catalog may hold the wrong edition
    (*Ghost in the Wires*: the US edition, which no store here sells).

## 6f decisions (Dec 9, 2026)

16. **The backend owns the stores' collection state.** Today it lives only in
    the scrapers' Redis, which the admin cannot see. It moves to Postgres; the
    scrapers read and write it through the API (their `StoreRunLog` port gets
    an HTTP adapter). One source of truth; the scrapers already depend on the
    backend to post offers. Rejected: Redis plus a report to the backend (two
    copies that can drift) and the backend reading Redis (it would know the
    scrapers' internals).
17. **Catalog screen: first menu item, not the home page.** The Dashboard
    stays at `/admin` and becomes useful with 6f-3's stores summary.
18. **Traça is dropped as a used-book source.** On Dec 9 a single request
    to a product's `.json`, and one to the `agents.md` its `robots.txt`
    points to, both got 403 with a Cloudflare challenge ("Verifying your
    connection", JavaScript and cookies): plain HTTP gets no data, so whether
    the ISBN is there stays unknown. Getting past bot protection is out
    (Phase 2, rule 9). Next used source to spike: a Mercado Livre app (the
    author creates it in the developers portal).
    *Checked again Dec 23, 2026, reading only the public documents, no store
    API called: it stays dropped unless the store gives permission.* Its
    `agents.md` was readable that day and offers a product catalog for agents
    (UCP over MCP, on Shopify), but:
    - Shopify's [catalog guidelines](https://shopify.dev/docs/agents/catalog)
      allow caching a price for 10 minutes at most and forbid "a standing
      product database" without Shopify's or the merchant's consent. The price
      history behind the verdict is exactly that.
    - Lookup by ISBN is not documented, only by product id or address; search
      is free text.
    - `agents.md` asks server-to-server clients to sign their requests (Web Bot
      Auth), which needs a public address for the keys. Garimpei has none until
      the public launch.

    The way in is to ask the store: may Garimpei read its used books' prices
    once a day, keep their history and link to the product page? The same
    question goes to Estante Virtual (6i-3).
19. **6f-2a keeps the last run's offer count and error too**, not only the
    five fields the scrapers' Redis holds today (author, Dec 9): one
    migration and one API shape; 6f-2b only starts sending them. The state
    lives in its own table, not in `source_websites`: it changes on every
    run, the store's settings almost never.
20. **"Com problema" on the dashboard** (author left the rule to the agent,
    Dec 9): only stores switched on count. A store is ok when it was collected
    today or yesterday (today's run may not have come yet), is not paused and
    its last run had no error; anything else is a problem, including a store
    never collected (a keyword-only store left on, until 6g) and a state that
    cannot be read. The rule lives in the admin (`lib/storeStatus.ts`).
21. **Keyword alerts are converted by hand** (Dec 9): a keyword names no
    edition and none of those books was in the catalog, so the author
    recreated his three on the site (search by ISBN, add, alert) and the old
    ones were paused; 6g-6 deletes them. Order of 6g: stop who calls (API
    rule, scrapers, admin) before what is called (backend), then data, then
    schema.

## On the radar (before opening the site to the public, i.e. the AWS track)

Not "when abuse shows up": these go in before the site is reachable from
outside (author, Dec 1, 2026). Bots may read Garimpei, but not abusively.

- **CAPTCHA on sign-up** (e.g. Cloudflare Turnstile; check price and terms
  first), so a bot cannot create accounts in bulk to get around the per-user
  limit. Not on every "add a book": that would bother real users.
- **Scraping of Garimpei's own data:** `robots.txt` with what may be read
  (the site has `robots.ts`), a per-IP rate limit on the site and the API,
  and on AWS a WAF rate-based rule in front of them.
