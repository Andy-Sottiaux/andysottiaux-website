import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { WISHLIST } from '../content/wishlist'
import { mockPortfolioNetwork } from './support/mockPortfolioNetwork'

// Every other test starts with the note already seen (playwright.config.ts).
test.use({ storageState: { cookies: [], origins: [] } })

const NOTE = 'My Christmas list is up'

test('a first visit to the homepage shows the Christmas list note once', async ({ page }) => {
  test.skip(Date.now() > Date.parse(WISHLIST.popupUntil), 'The note is over for this year.')
  await mockPortfolioNetwork(page)
  await page.goto('/')

  const note = page.getByRole('dialog', { name: NOTE })
  await expect(note).toBeVisible()
  await expect(note.getByRole('link', { name: 'See the list' })).toHaveAttribute('href', '/wishlist')
  expect((await new AxeBuilder({ page }).include('[role="dialog"]').analyze()).violations).toEqual([])

  await note.getByRole('button', { name: 'Not now' }).click()
  await expect(note).toBeHidden()

  await page.reload()
  await page.waitForTimeout(2_000)
  await expect(page.getByRole('dialog', { name: NOTE })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Christmas list' })).toHaveAttribute('href', '/wishlist')
})

test('the note closes with Escape', async ({ page }) => {
  test.skip(Date.now() > Date.parse(WISHLIST.popupUntil), 'The note is over for this year.')
  await mockPortfolioNetwork(page)
  await page.goto('/')
  const note = page.getByRole('dialog', { name: NOTE })
  await expect(note).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(note).toBeHidden()
})
