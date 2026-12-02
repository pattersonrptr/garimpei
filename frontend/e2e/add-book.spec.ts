/**
 * A book outside the catalog (Phase 6, slice 6e-4): searching its ISBN on
 * the public site offers "Buscar preços deste livro". A visitor signs in
 * first and comes back to the search.
 *
 * Uses an ISBN that is valid but that no book source knows, so the run is
 * repeatable: the backend refuses it and never asks the stores.
 * Runs against the Next.js site (E2E_SITE_URL, default :3000).
 */

import { CUSTOMER, SITE_BASE, expect, test } from './fixtures'

const UNKNOWN_ISBN = '9788500000007'

test.describe('Search by an ISBN outside the catalog', () => {
  test('offers to search its prices; a visitor signs in and comes back', async ({ page }) => {
    await page.goto(`${SITE_BASE}/busca?q=${UNKNOWN_ISBN}`)

    await expect(page.getByText('Este livro ainda não está no Garimpei.')).toBeVisible()
    await page.getByRole('button', { name: 'Buscar preços deste livro' }).click()

    await expect(page).toHaveURL(/\/entrar\?next=%2Fbusca%3Fq%3D9788500000007/)
    await page.getByLabel('E-mail ou usuário').fill(CUSTOMER.username)
    await page.getByLabel('Senha').fill(CUSTOMER.password)
    await page.getByRole('button', { name: 'Entrar' }).click()
    await expect(page).toHaveURL(/\/busca\?q=9788500000007/)

    // Signed in: the backend finds no book with this ISBN, and says so
    await page.getByRole('button', { name: 'Buscar preços deste livro' }).click()
    await expect(page.locator('.form-error')).toHaveText(
      'Não encontramos nenhum livro com esse ISBN. Confira os números.',
    )
  })

  test('a title with no results does not offer it', async ({ page }) => {
    await page.goto(`${SITE_BASE}/busca?q=${encodeURIComponent('livro que não existe xyz')}`)

    await expect(page.getByText(/Nenhum livro encontrado/)).toBeVisible()
    await expect(page.getByRole('button', { name: 'Buscar preços deste livro' })).toHaveCount(0)
  })
})
