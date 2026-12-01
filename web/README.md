# Garimpei — public site

The comparator people use: Next.js 16 (App Router, server-rendered) over the
[backend](../backend/README.md) API, never the database. Part of
[Garimpei](../README.md), a price comparator for Brazil; books are the first
category. Routes and interface text are in Portuguese.

## Pages

| Route | What it shows | Signed in |
|---|---|---|
| `/` | search box | no |
| `/busca` | search results by title, author or ISBN | no |
| `/livro/<isbn13>-<slug>` | "good price / wait" verdict, savings, used and new offers side by side, price history chart, "warn me" links | no |
| `/cadastro`, `/entrar` | sign up, sign in | no |
| `/alertas`, `/alertas/novo` | my alerts: create, change, delete | yes |
| `/conta` | account and password | yes |

There is also `sitemap.xml`, `robots.txt`, canonical addresses and schema.org
data on book pages. The "see on Amazon" link is a plain search link, with the
affiliate tag when one is set: Amazon is never scraped.

## How it works

- **Rendered on the server.** The browser never calls the backend; the Next.js
  server does. Public data is cached for 5 minutes, since prices change daily.
- **Forms are Server Actions** with `useActionState`, so they work before
  JavaScript loads. Destructive actions ask a second time in the page.
- **Session:** the backend's JWT lives in an httpOnly cookie that page
  JavaScript never sees. `src/proxy.ts` renews it on the account pages when it is
  close to expiring.
- **Only a 401 signs the user out** and brings them back after signing in. A 403
  with a valid token means "not allowed", such as a plan limit.
- `next=` accepts internal paths only, so sign-in cannot redirect elsewhere.
- Styles are one `globals.css` with design tokens
  ([visual direction](../docs/plan/visual-direction.md)); no CSS framework.

## Layout

```
src/
  app/            routes, error and not-found pages, sitemap, robots
    actions/      Server Actions: session, alerts, account
  components/     page pieces: offer columns, verdict, price chart, forms
  lib/            backend clients (api, alertsApi, accountApi), session,
                  and presentation rules as pure functions, with their tests
  proxy.ts        session renewal
```

Presentation rules go in `lib/` as pure functions, not in components. This is
what the unit tests cover. The price chart is an SVG drawn on the server.

## Run

With the whole stack, from the repository root:

```bash
docker compose up -d --build site        # http://localhost:3000
```

It also restarts the API, so wait for `:8000` before using it.

For hot reload, with the API already running, from `web/`:

```bash
npm ci
npm run dev                              # same port: stop the site container first
```

| Variable | Default | What it is |
|---|---|---|
| `API_URL` | `http://localhost:8000` | backend, as the Next.js server reaches it (`http://web:8000` in compose) |
| `SITE_URL` | `http://localhost:3000` | public address, for canonical links and the sitemap; `https` also makes the session cookie secure |
| `AMAZON_ASSOCIATE_TAG` | empty | optional affiliate tag |

## Verify

From `web/`:

```bash
npm run typecheck
npm test             # ~75 unit tests
npm run build
```

Whole journeys, from sign-up to the alert e-mail, are in the Playwright suite in
[`frontend/e2e/`](../frontend/README.md#end-to-end).

This Next.js version differs from older ones: see [`AGENTS.md`](AGENTS.md) before
changing code.
