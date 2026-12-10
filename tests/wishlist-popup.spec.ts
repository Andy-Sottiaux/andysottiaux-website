import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import { WISHLIST, WISHLIST_DOCK_HIDDEN_KEY, WISHLIST_POPUP_SEEN_KEY } from '../content/wishlist'
import { mockPortfolioNetwork } from './support/mockPortfolioNetwork'

// Every other test starts with the invitation seen and its corner note closed (playwright.config.ts).
test.use({ storageState: { cookies: [], origins: [] } })

const INVITE = 'Something’s waiting under the tree'
const DOCK = 'Christmas list'

test.beforeEach(() => {
  test.skip(Date.now() > Date.parse(WISHLIST.popupUntil), 'The invitation is over for this year.')
})

test('a first visit is invited to the list; Maybe later tucks it into the corner for later visits', async ({
  page,
}) => {
  await mockPortfolioNetwork(page)
  await page.goto('/')

  const invite = page.getByRole('dialog', { name: INVITE })
  await expect(invite).toBeVisible()
  const unwrap = invite.getByRole('link', { name: 'Unwrap it' })
  await expect(unwrap).toHaveAttribute('href', '/wishlist')
  await expect(unwrap).toBeFocused()
  // Let the drop-in settle before the accessibility scan reads colors.
  await page.waitForTimeout(1_400)
  expect((await new AxeBuilder({ page }).include('[role="dialog"]').analyze()).violations).toEqual([])

  await invite.getByRole('button', { name: 'Maybe later' }).click()
  await expect(invite).toBeHidden()
  const dock = page.getByRole('complementary', { name: DOCK })
  await expect(dock).toBeVisible()
  await expect(dock.getByRole('link', { name: 'Unwrap it' })).toHaveAttribute('href', '/wishlist')

  // A later visit: no invitation, just the corner note, until it's closed.
  await page.reload()
  await expect(page.getByRole('complementary', { name: DOCK })).toBeVisible()
  await expect(page.getByRole('dialog', { name: INVITE })).toHaveCount(0)
  await page.getByRole('complementary', { name: DOCK }).getByRole('button', { name: 'Close' }).click()
  await expect(page.getByRole('complementary', { name: DOCK })).toBeHidden()

  await page.reload()
  await page.waitForTimeout(2_000)
  await expect(page.getByRole('dialog', { name: INVITE })).toHaveCount(0)
  await expect(page.getByRole('complementary', { name: DOCK })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Christmas list' })).toHaveAttribute('href', '/wishlist')
})

test('the invitation closes with Escape and keeps keyboard focus inside while open', async ({ page }) => {
  await mockPortfolioNetwork(page)
  await page.goto('/')
  const invite = page.getByRole('dialog', { name: INVITE })
  await expect(invite).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(invite.getByRole('button', { name: 'Maybe later' })).toBeFocused()
  await page.keyboard.press('Tab')
  await expect(invite.getByRole('link', { name: 'Unwrap it' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(invite).toBeHidden()
  await expect(page.getByRole('complementary', { name: DOCK })).toBeVisible()
})

test('Unwrap it opens the list, where the hockey intro plays', async ({ page }) => {
  await mockPortfolioNetwork(page)
  await page.goto('/')
  const invite = page.getByRole('dialog', { name: INVITE })
  await expect(invite).toBeVisible()
  await invite.getByRole('link', { name: 'Unwrap it' }).click()
  await page.waitForURL('**/wishlist')
  await expect(page.locator('html')).toHaveAttribute('data-wl-intro', 'play')
  await page.getByRole('button', { name: 'Skip intro' }).click()
  await expect(page.getByRole('heading', { level: 1, name: WISHLIST.title })).toBeVisible()
})

test('with reduced motion, Unwrap it goes straight to the list', async ({ browser }) => {
  const context = await browser.newContext({ reducedMotion: 'reduce' })
  try {
    const page = await context.newPage()
    await mockPortfolioNetwork(page)
    await page.goto('/')
    const invite = page.getByRole('dialog', { name: INVITE })
    await expect(invite).toBeVisible()
    await invite.getByRole('link', { name: 'Unwrap it' }).click()
    await page.waitForURL('**/wishlist')
    await expect(page.getByRole('heading', { level: 1, name: WISHLIST.title })).toBeVisible()
  } finally {
    await context.close()
  }
})

test('a browser that saw the old corner note still gets the invitation once', async ({ page }) => {
  await mockPortfolioNetwork(page)
  await page.addInitScript(() => window.localStorage.setItem('wishlist:christmas-2026:popup-seen', '1'))
  await page.goto('/')
  await expect(page.getByRole('dialog', { name: INVITE })).toBeVisible()
})

test('the invitation shows a looping sneak peek of the film', async ({ page }) => {
  await mockPortfolioNetwork(page)
  await page.goto('/')
  const invite = page.getByRole('dialog', { name: INVITE })
  await expect(invite).toBeVisible()
  const film = invite.locator('video')
  await expect(film).toHaveAttribute('src', /\/wishlist\/intro\/bear-hockey-(portrait|landscape)\.(mp4|webm)$/)
  await expect.poll(() => film.evaluate((v: HTMLVideoElement) => v.currentTime), { timeout: 10_000 }).toBeGreaterThan(0.5)
  // It loops the opening and never reaches the slapshot.
  await page.waitForTimeout(4_000)
  expect(await film.evaluate((v: HTMLVideoElement) => v.currentTime)).toBeLessThan(3.5)
})

test('the homepage button plays the intro too', async ({ page }) => {
  await mockPortfolioNetwork(page)
  await page.addInitScript(
    ([seen, hidden]) => {
      window.localStorage.setItem(seen, '1')
      window.localStorage.setItem(hidden, '1')
    },
    [WISHLIST_POPUP_SEEN_KEY, WISHLIST_DOCK_HIDDEN_KEY],
  )
  await page.goto('/')
  await page.getByRole('link', { name: 'Christmas list' }).click()
  await page.waitForURL('**/wishlist')
  await expect(page.locator('html')).toHaveAttribute('data-wl-intro', 'play')
  await expect(page.locator('video')).toHaveAttribute('data-ready', 'true')
})
