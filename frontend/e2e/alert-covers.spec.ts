/**
 * Covers on the alert pages (6e-5c): "Criar alerta" and "Meus alertas" show
 * the same cover as the search and the book page, and a book without a cover
 * gets the same first-letter placeholder instead of nothing.
 *
 * Runs against the Next.js site (E2E_SITE_URL, default :3000).
 * Uses two books from the dev catalog: one with a cover, one without.
 */

import { type Page, request } from '@playwright/test'
import { API_BASE, CUSTOMER, SITE_BASE, api, expect, test } from './fixtures'

type BookItem = { id: string; attributes: { title: string; cover_url: string | null } }
type Book = { isbn: string; title: string; coverUrl: string | null }

async function catalogBooks(): Promise<Book[]> {
  const ctx = await request.newContext()
  const resp = await ctx.get(`${API_BASE}/books/index?limit=50`)
  const books = ((await resp.json()).data ?? []) as BookItem[]
  await ctx.dispose()
  return books.map((b) => ({ isbn: b.id, title: b.attributes.title, coverUrl: b.attributes.cover_url }))
}

async function signIn(page: Page) {
  await page.goto(`${SITE_BASE}/entrar?next=%2Falertas`)
  await page.getByLabel('E-mail ou usuário').fill(CUSTOMER.username)
  await page.getByLabel('Senha').fill(CUSTOMER.password)
  await page.getByRole('button', { name: 'Entrar' }).click()
  await expect(page).toHaveURL(/\/alertas$/)
}

async function createAlert(page: Page, book: Book) {
  await page.goto(`${SITE_BASE}/alertas/novo?isbn=${book.isbn}&condicao=novo&preco=10`)
  await page.getByRole('button', { name: 'Criar alerta' }).click()
  await expect(page).toHaveURL(/\/alertas\?criado=1$/)
}

test.describe('Covers on the alert pages', () => {
  let withCover: Book
  let withoutCover: Book

  test.beforeAll(async () => {
    const books = await catalogBooks()
    const found = books.find((b) => b.coverUrl)
    const missing = books.find((b) => !b.coverUrl)
    if (!found || !missing) {
      throw new Error('The dev catalog needs a book with a cover and a book without one')
    }
    withCover = found
    withoutCover = missing
  })

  test.beforeEach(async () => {
    await api.reset()
  })

  test.afterAll(async () => {
    await api.reset()
  })

  test('"Criar alerta" shows the book cover', async ({ page }) => {
    await signIn(page)
    await page.goto(`${SITE_BASE}/alertas/novo?isbn=${withCover.isbn}`)

    const product = page.locator('.alert-product')
    await expect(product.locator('img.cover')).toHaveAttribute('src', withCover.coverUrl!)
  })

  test('"Criar alerta" shows the first letter when the book has no cover', async ({ page }) => {
    await signIn(page)
    await page.goto(`${SITE_BASE}/alertas/novo?isbn=${withoutCover.isbn}`)

    const placeholder = page.locator('.alert-product .cover-placeholder')
    await expect(placeholder).toHaveText(withoutCover.title.charAt(0).toUpperCase())
  })

  test('"Meus alertas" shows each book cover, or its first letter', async ({ page }) => {
    await signIn(page)
    await createAlert(page, withCover)
    await createAlert(page, withoutCover)

    const covered = page.locator('.alert-card', { hasText: withCover.title })
    await expect(covered.locator('img.cover')).toHaveAttribute('src', withCover.coverUrl!)

    const uncovered = page.locator('.alert-card', { hasText: withoutCover.title })
    await expect(uncovered.locator('.cover-placeholder')).toHaveText(
      withoutCover.title.charAt(0).toUpperCase(),
    )
  })
})
