# Backend layout: one module per domain

Decision record, Nov 2026 (price comparator plan, Phase 1a).

## Decision

The backend is organized by **domain module**, not by technical layer. Inside a
module, the layers still exist and the dependency rule still holds (arrows point
inward), but the folder name says what the code is about.

```text
backend/src/app/
  catalog/                 products and price history
    entities.py            plain dataclasses, no framework imports
    ports.py               repository interfaces, owned by the use cases
    use_cases.py
    persistence/           SQLAlchemy models and repositories
    http/                  controllers, presenters, request/response schemas
  alerts/                  price alerts, notification log, alert evaluation
  accounts/ billing/ ...   the other domain modules, same shape
  web/                     app-wide middleware, JSON:API error handlers, routes
  infrastructure/          shared technical kernel: database session, text
                           matching, e-mail sender
```

The old layer folders (`entities/`, `use_cases/`, `interfaces/`) are gone (Nov
2026); `infrastructure/` stays as the shared technical kernel, decided by the
author.

## Rules

- `entities.py`, `ports.py` and `use_cases.py` import no
  FastAPI, SQLAlchemy or Pydantic. Pydantic stays in `http/` and in settings.
- A port is shaped by what the use case needs, not by what the database offers.
- Each move is a small PR with no behavior change, protected by the existing
  tests. Run the whole suite before and after.
- Tests stay where they are for now; they only get their imports updated.

## Status

Done (Nov 2026). Every module was moved, one small PR at a time with the
tests green: `catalog`, `alerts`, `accounts`, `billing`, `stores`, `searches`,
`admin`, then the e-mail sender and the HTTP shell (`web/`). The history is in
[`docs/plan/refactor-remaining-modules.md`](../plan/refactor-remaining-modules.md).
