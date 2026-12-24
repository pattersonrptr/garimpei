# Garimpei architecture

One page on how the code is organized and which rules keep it that way. The
containers (site, admin, API, collectors, database) are in the
[root README](../../README.md#architecture); this page goes one level down.
The decisions behind it are in [section 4 of the plan](../plan/README.md#4-architecture-rules).

## The rules

1. **Dependencies point inward.** Entities and use cases know nothing about
   FastAPI, SQLAlchemy, Celery, Next.js or any store.
2. **Organized by domain.** The backend has one folder per module (`catalog`,
   `alerts`, …), not one per technical layer:
   [screaming layout](screaming-layout.md).
3. **Pure entities.** Plain dataclasses. Pydantic lives only at the edges (HTTP
   schemas, settings).
4. **A port belongs to its client.** A module that needs something from another
   one defines the interface itself, shaped by what it needs. An adapter
   implements it over the other module.
5. **Simple data across boundaries.** Collectors send plain offers to the API and
   never write to the database. JSON:API is the HTTP contract; use cases take
   plain values.
6. **One composition root per entry point.** Concrete adapters are wired in one
   place: each module's `wiring.py`, `app/composition.py` for the API as a whole,
   and `collectors/wiring.py` for the collectors.

## Inside a backend module

```
src/app/alerts/
  entities.py      dataclasses: PriceAlert, NotificationLog, …
  use_cases.py     the application rules, written against ports
  ports.py         every interface the use cases need, other modules included
  http/            FastAPI controllers, Pydantic schemas, JSON:API presenters
  persistence/     SQLAlchemy models and repositories, adapters over other modules
  wiring.py        builds the use cases with their adapters
```

Some modules add a file for a rule of their own: `catalog/verdict.py` (good price
or wait), `catalog/matching.py` (offer to product), `billing/limits.py` (plan
limits). `src/app/web/` holds the app-wide HTTP shell (middleware, error
handlers, routes), and `src/app/infrastructure/` the shared technical pieces
(database session, text matching, e-mail sender).

## How the modules depend on each other

Each arrow goes from the module that **owns the port** to the module its adapter
reads. The core files (`entities.py`, `use_cases.py`, `ports.py`) import no other
module: only adapters and `wiring.py` do.

```mermaid
flowchart LR
    admin["<b>admin</b><br/>platform summary"]
    alerts["<b>alerts</b><br/>alerts, notifications"]
    catalog["<b>catalog</b><br/>books, offers, history, verdict"]
    billing["<b>billing</b><br/>plans, subscriptions"]
    stores["<b>stores</b><br/>source websites"]
    accounts["<b>accounts</b><br/>users, sign-in"]

    alerts -->|"Listings, BookFinder,<br/>ProductSnapshotReader"| catalog
    alerts -->|"AlertLimitsReader"| billing
    alerts -->|"AlertOwnerReader"| accounts
    alerts -->|"StoreReader"| stores
    catalog -->|"PriceAlertChecks<br/>(wired in composition.py)"| alerts
    catalog -->|"StoreDirectory"| stores
    admin -->|"PlatformStats"| alerts
    accounts -->|"UserActivityReader<br/>(wired in composition.py)"| billing
    accounts -->|"UserActivityReader<br/>(wired in composition.py)"| alerts

    classDef module fill:#1F6FBF,stroke:#17578F,color:#fff
    classDef leaf fill:#17578F,stroke:#0B3D73,color:#fff
    class admin,alerts,catalog,accounts module
    class billing,stores leaf
```

`admin`'s `PlatformStats` adapter reads several modules (accounts, alerts,
catalog, stores); one arrow stands for all of them. `admin` also holds the
adapter for `accounts`' `UserActivityReader`, which reads each user's plan from
billing and alert count from alerts; `composition.py` plugs it into accounts at
start-up. Every module's HTTP layer also uses `accounts` for authentication (the
current user, staff or superuser), as a FastAPI dependency.

**Catalog and alerts need each other.** Catalog checks a book's alerts when an
offer arrives, and alerts reads catalog's offers. Neither imports the other for
it: each owns its port, and `composition.py` plugs alerts' adapters into
catalog's ports at start-up.

## The collectors

The [collectors](../../scrapers/README.md) follow the same rules on their side
of the API:

```
CollectDaily, CollectOffers   use cases
  ├── OfferSource       one adapter per store platform (Estante Virtual, VTEX)
  │     └── PageFetcher       the polite HTTP client: robots.txt, pauses, stop on a block
  ├── CollectionQueue   which books to ask for, from the API
  ├── OfferSink         POST /offers on the API
  └── StoreRunLog       per-store state, in Redis
```

Adding a store is a new `OfferSource`; the use cases do not change. The API
matches each offer to its product by ISBN, adds a point to the price history
(at most one per day) and checks the alerts on that book.

## Other decisions

- [Screaming layout](screaming-layout.md): why one module per domain, and how the
  move happened.
- [Catalog model](catalog-model.md): a product independent of any store, its
  identifiers (ISBN today) and its offers.

## How the rules are checked

- **Reviews:** before a backend or collectors change is merged, the
  `architecture-reviewer` subagent (`.claude/agents/`) reviews the diff against
  these rules and its result goes in the PR.
- **Types:** mypy blocks CI on the paths that are already clean
  (`.github/workflows/ci.yml`) and only reports on the rest.
- **Tests:** use cases are tested with fakes for their ports; adapters and HTTP
  against a real database.
- **Boundaries:** `backend/src/tests/unit/test_architecture.py` fails when a
  module's core files import another module (or the shared infrastructure), or
  when entities and use cases import a framework. It reads the imports with
  `ast`, so it needs no extra tool.
