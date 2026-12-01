# Garimpei — collectors and scrapers

Celery workers that look up offers in stores and post them to the
[backend](../backend/README.md). They only talk to it over HTTP and never touch
the database. Part of [Garimpei](../README.md), a price comparator for Brazil;
books are the first category.

## Two ways of collecting

| | ISBN collectors (`src/collectors`) | Keyword scrapers (`src/scrapers`) |
|---|---|---|
| Role | Feeds the comparator | Older flow, from before the comparator |
| Asks a store for | one book, by ISBN | a search term (a saved search in the admin) |
| How | plain HTTP, no browser | Playwright (headless Chromium) |
| Stores | Estante Virtual, Livraria da Vila, Martins Fontes | OLX, Enjoei, Mercado Livre, Estante Virtual |
| Sends to | `POST /offers` | products and price-history endpoints |

New work goes into the collectors. OLX and Mercado Livre have been paused since
Nov 2026: local tests found nothing.

## The daily collection

Celery beat calls `collect_daily_offers` every hour, but each store is collected
**once a day**, so a computer that was off catches up when it is turned on.

- The backend's collection queue lists books the store never priced first, then
  the stalest ones. A run cut short leaves the freshest books for last.
- Stores run one after the other: only one request is ever in flight.
- A block ends the store's day. Two days in a row pause it for a week and log an
  `ERROR`, so a person checks the store.
- A run that only failed (store or backend down) is retried on the next tick, up
  to 3 times a day.
- Per-store state lives in Redis; a lock stops two runs from overlapping.

For each book the collectors keep only price, link, condition, availability,
store and seller city. Title, authors and cover come from book metadata, not
from stores. Estante Virtual gives the cheapest new and the cheapest used offer;
the two bookstores come from VTEX's public catalog API (new only), with one
adapter that searches by EAN.

## Posture with stores

These are the rules of the ISBN collectors. The HTTP client
(`polite_http.py`) and the store adapters enforce them:

- Respect `robots.txt`.
- One fixed browser User-Agent, one session, a random 5 to 15 s pause between
  requests.
- 403, 429, an empty page or an unexpected answer (such as a captcha page) means
  blocked: stop. **Nothing tries to get past a block.**
- No proxies, and **never free ones**: unknown servers can read and change the
  traffic. The code in `src/config/` only takes a proxy of our own, for the
  paused Mercado Livre scraper; the collectors never import it.
- **Amazon is never scraped**; it enters the comparator only through its
  affiliate program.

The reasons are in the
[Phase 2 decisions](../docs/plan/phase-2-offer-collection.md#decisions-nov-2026).

## Layout

```
src/
  collectors/
    offers.py          CollectedOffer (plain dataclass)
    use_cases.py       CollectOffers (one store), CollectDaily (all, once a day)
    ports.py           OfferSource, OfferSink, PageFetcher, CollectionQueue, StoreRunLog
    stores/            one adapter per store platform
    polite_http.py     the HTTP client with the rules above
    api_sink.py        backend API adapter (offers out, collection queue in)
    redis_run_log.py   per-store state
    wiring.py          composition root; the list of stores
    run.py             command line for a manual run
  celery/              tasks, beat schedule, search-run bookkeeping
  scrapers/            keyword scrapers: interface, factory, Playwright base
  api/                 backend client used by the keyword scrapers
  config/              proxy settings for the keyword scrapers
  tests/
```

The use cases import no HTTP or Redis library: they depend on the ports, and
`wiring.py` plugs in the adapters.

## Run

The usual way is the whole stack from the repository root:

```bash
docker compose up -d --build scraper celery-beat   # worker and scheduler
docker compose up -d flower                        # task monitor on :5555
docker compose logs -f scraper                     # watch a collection
```

The worker is capped at 2 CPUs and 2 GB, because it runs on a personal computer.
Every task has a time limit, so a hung browser or API cannot hold a worker
forever.

A manual run, without waiting for the schedule:

```bash
docker compose exec scraper python -m src.collectors.run 9788535914849
docker compose exec scraper python -m src.collectors.run --store martins-fontes 9788535914849
```

| Variable | What it is | In `docker compose` |
|---|---|---|
| `API_URL` | backend address | `http://web:8000` |
| `CELERY_BROKER_URL` | Redis, for the broker, results and state | `redis://redis:6379/0` |
| `CELERY_WORKER_USERNAME`, `CELERY_WORKER_PASSWORD` | the staff account the workers log in with | dev account |
| `PROXY_*` | own proxy, Mercado Livre scraper only | off |

## Add a store

For the comparator: write an `OfferSource` in `src/collectors/stores/` (a new
bookstore on VTEX needs no new code), register it in `STORES` in `wiring.py` and
create the store in the backend under the same slug. Talk about it first: no new
store is scraped without a decision, and the posture above applies.

## Verify

From `scrapers/`:

```bash
poetry install                     # once
poetry run pytest src/tests        # ~380 tests
poetry run ruff check src
```

Without Poetry installed, `uvx poetry@2` works in its place.
