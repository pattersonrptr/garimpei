/**
 * The admin's Stores screen (6f-2c): each store's collection (last run,
 * offers, error, pause) next to its switch. Reads the local dev stores.
 */

import { test, expect } from './fixtures'

test.describe('Stores collection', () => {
  test("shows each store's collection", async ({ authenticatedPage: page }) => {
    await page.goto('/admin/source-websites')

    for (const column of ['Last run', 'Offers', 'Last error', 'Pause']) {
      await expect(page.getByRole('columnheader', { name: column })).toBeVisible()
    }
    await expect(page.locator('.MuiDataGrid-row').first()).toBeVisible()
    await page.screenshot({ path: 'test-results/stores-desktop.png', fullPage: true })
  })

  test('the Stores screen fits a phone screen', async ({ authenticatedPage: page }) => {
    await page.setViewportSize({ width: 390, height: 844 })
    await page.goto('/admin/source-websites')

    await expect(page.locator('.MuiDataGrid-row').first()).toBeVisible()
    await page.screenshot({ path: 'test-results/stores-mobile.png', fullPage: true })
  })
})
