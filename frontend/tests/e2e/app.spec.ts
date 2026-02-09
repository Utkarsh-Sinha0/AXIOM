import { test, expect } from '@playwright/test'

test('analysis panel and map render', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('Corridor Intelligence')).toBeVisible()
  await expect(page.getByTestId('map-container')).toBeVisible()
})
