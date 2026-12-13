/**
 * Search by title, pick an edition (Phase 6, slice 6e-5b): the search always
 * offers "Todos os livros e edições de …" (6h); it lists works, a work lists its
 * editions, Brazilian first; picking one goes through "Buscar preços"
 * (6e-4), which asks a visitor to sign in and brings them back.
 *
 * Reads Open Library live through the backend (no store is asked: the
 * signed-in user never presses "Buscar preços" here).
 * Runs against the Next.js site (E2E_SITE_URL, default :3000).
 */

import { CUSTOMER, SITE_BASE, expect, test } from './fixtures'

const DOM_CASMURRO_WORK = 'OL1003040W'

test.describe('Search by title: pick an edition', () => {
  test('the search offers other editions, even when it finds books', async ({ page }) => {
    await page.goto(`${SITE_BASE}/busca?q=${encodeURIComponent('dom casmurro')}`)

    const link = page.getByRole('link', { name: 'Todos os livros e edições de “dom casmurro”' })
    await expect(link).toBeVisible()
    await link.click()

    await expect(page).toHaveURL(/\/edicoes\?q=dom\+casmurro/)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Escolha o livro')
    await expect(page.getByText(/Machado de Assis · \d+ edições/).first()).toBeVisible()
  })

  test('a work lists its editions, Brazilian first', async ({ page }) => {
    await page.goto(`${SITE_BASE}/edicoes?q=${encodeURIComponent('dom casmurro')}`)
    await page.locator(`a[href="/edicoes/${DOM_CASMURRO_WORK}"]`).first().click()

    await expect(page).toHaveURL(new RegExp(`/edicoes/${DOM_CASMURRO_WORK}$`))
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Escolha a edição')
    const first = page.locator('.edition').first()
    await expect(first.getByText('Edição brasileira')).toBeVisible()
    await expect(first.getByText(/ISBN 97(885|865)\d{8}/)).toBeVisible()
  })

  test('a visitor who picks an edition signs in and comes back to the editions', async ({
    page,
  }) => {
    await page.goto(`${SITE_BASE}/edicoes/${DOM_CASMURRO_WORK}`)

    await page.getByRole('button', { name: 'Buscar preços' }).first().click()

    await expect(page).toHaveURL(
      new RegExp(`/entrar\\?next=%2Fedicoes%2F${DOM_CASMURRO_WORK}$`),
    )
    await page.getByLabel('E-mail ou usuário').fill(CUSTOMER.username)
    await page.getByLabel('Senha').fill(CUSTOMER.password)
    await page.getByRole('button', { name: 'Entrar' }).click()
    await expect(page).toHaveURL(new RegExp(`/edicoes/${DOM_CASMURRO_WORK}$`))
  })

  test('a title the catalog does not have makes other editions the way forward', async ({
    page,
  }) => {
    await page.goto(`${SITE_BASE}/busca?q=${encodeURIComponent('livro que não existe xyz')}`)

    await expect(page.getByText(/Nenhum livro encontrado/)).toBeVisible()
    await expect(
      page.getByRole('link', { name: 'Todos os livros e edições de “livro que não existe xyz”' }),
    ).toBeVisible()
  })

  test('when the search finds books, the call to every edition comes before them', async ({
    page,
  }) => {
    await page.goto(`${SITE_BASE}/busca?q=${encodeURIComponent('dom casmurro')}`)

    const call = await page
      .getByRole('link', { name: 'Todos os livros e edições de “dom casmurro”' })
      .boundingBox()
    const firstBook = await page.locator('.results li').first().boundingBox()
    expect(call!.y).toBeLessThan(firstBook!.y)
  })

  test('an unknown work says so', async ({ page }) => {
    const response = await page.goto(`${SITE_BASE}/edicoes/OL0W`)

    expect(response?.status()).toBe(404)
  })
})
