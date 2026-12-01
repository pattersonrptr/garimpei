# Garimpei — admin back office

The administrators' app: Vite, React, TypeScript and MUI over the
[backend](../backend/README.md) API. Part of [Garimpei](../README.md), a price
comparator for Brazil; books are the first category.

Users never need it. Searching, product pages, alerts and the account live on the
[public site](../web/README.md). Here, someone who signs in without
administrator rights is sent to the site, and the old user addresses
(`/register`, `/alertas/novo`) forward there.

## Pages

| Page | What an administrator does there |
|---|---|
| Admin dashboard | totals (users, products, alerts) and the latest scraper runs |
| Products | fix or remove what a collector got wrong: filter, edit, delete (one or many); open a listing to see its price history |
| Users | read-only for staff; superusers create, edit and delete |
| Search configs | the saved searches the keyword scrapers run |
| Source websites | the stores, and whether each one is active |

The interface comes in Brazilian Portuguese (default) and English. A new
language needs no code changes: see [`src/i18n/`](src/i18n/README.md).

## Layout

```
src/
  pages/          one file per route
  router/         routes and the administrator guard
  context/        sign-in state, read from the JWT
  services/       one per API resource: JSON:API in, app types out
  api/            Axios client (token refresh), endpoints, JSON:API helpers
  hooks/          paginated lists, product details
  components/     layout and shared dialogs
  lib/            formatters, errors, links to the public site
  i18n/           translations
  types/          shared TypeScript types
  tests/unit/     Vitest + Testing Library
e2e/              Playwright suite for the whole stack
```

Data goes from pages to services (some through a hook), and from services to the
API client.

## Run

With the whole stack, from the repository root:

```bash
docker compose up -d --build frontend    # admin on http://localhost (port 80)
```

It also restarts the API, so wait for `:8000` before using it.

For hot reload, with the API already running, from `frontend/`:

```bash
npm ci
npm run dev                              # http://localhost:5173
```

Both addresses default to the local stack. Vite reads them at **build time**:

| Variable | Default | What it is |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:8000` | backend API |
| `VITE_SITE_URL` | `http://localhost:3000` | public site, where non-administrators go |

## Verify

From `frontend/`:

```bash
npm run lint
npm test             # ~80 unit tests
npx tsc -b           # type check
```

## End to end

The Playwright suite in `e2e/` covers the whole product, the public site
included, against the local `docker compose` stack. E-mails land in Mailpit
(`http://localhost:8026`).

```bash
npx playwright install chromium          # once
npx playwright test --project=chromium
```

It signs in with the `E2E_ADMIN_*` (a superuser) and `E2E_USER_*` (a regular
user) accounts, read from the environment or the root `.env`.
`E2E_CHANNEL=chrome` or `msedge` uses an installed browser. The READMEs' media
comes from the same setup: `MEDIA=1 npx playwright test --project=media`.
