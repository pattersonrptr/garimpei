/**
 * The admin's Catalog screen (6f-1b): the books in the catalog, a page at a
 * time; a row opens the book's offers. Reads the local dev catalog, which
 * holds books with offers.
 */

import { test, expect } from './fixtures'

test.describe('Catalog page', () => {
  test('the menu opens the Catalog, and a book opens its offers', async ({
    authenticatedPage: page,
  }) => {
    await page.goto('/admin')
    const menu = page.locator('.MuiDrawer-root').first()
    await menu.locator('.MuiListItemButton-root').first().click()

    await expect(page).toHaveURL(/\/admin\/catalog$/)
    await expect(page.getByRole('heading', { name: 'Catalog' })).toBeVisible()
    for (const column of ['Cover', 'Title', 'ISBN', 'Offers', 'Lowest new', 'Lowest used', 'Last check']) {
      await expect(page.getByRole('columnheader', { name: column })).toBeVisible()
    }
    const firstBook = page.locator('.MuiDataGrid-row').first()
    await expect(firstBook).toBeVisible()
    await page.screenshot({ path: 'test-results/catalog-desktop.png', fullPage: true })

    await firstBook.click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()
    for (const column of ['Store', 'Condition', 'Price', 'Stock', 'Checked at']) {
      await expect(dialog.getByRole('columnheader', { name: column })).toBeVisible()
    }
    await page.screenshot({ path: 'test-results/catalog-offers-desktop.png' })
  })

  test('the Catalog fits a phone screen', async ({ authenticatedPage: page }) => {
    await page.setViewportSize({ width: 390, height: 844 })
    await page.goto('/admin/catalog')

    await expect(page.getByRole('heading', { name: 'Catalog' })).toBeVisible()
    await expect(page.locator('.MuiDataGrid-row').first()).toBeVisible()
    await page.screenshot({ path: 'test-results/catalog-mobile.png', fullPage: true })
  })
})
