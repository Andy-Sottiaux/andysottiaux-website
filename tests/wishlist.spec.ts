import AxeBuilder from '@axe-core/playwright'
import { expect, test, type BrowserContext } from '@playwright/test'
import { WISHLIST } from '../content/wishlist'

const SHOW = 'Show what’s been bought'
const SKIP = 'Skip intro'

// The hockey intro plays once per visit. Tests about the list start as a return visit.
async function skipIntro(context: BrowserContext) {
  await context.addInitScript(() => window.sessionStorage.setItem('wishlist:intro', 'seen'))
}

test.beforeEach(async ({ context }) => {
  await skipIntro(context)
})

test('lists every gift with its size and store link, with nothing marked as bought', async ({ page }, testInfo) => {
  await page.goto('/wishlist')

  await expect(page.getByRole('heading', { level: 1, name: WISHLIST.title })).toBeVisible()
  for (const item of WISHLIST.items) {
    const card = page.getByRole('listitem').filter({ hasText: item.detail })
    await expect(card.getByRole('heading', { name: item.name })).toBeVisible()
    if (item.size) await expect(card.getByText(item.size, { exact: true })).toBeVisible()
    await expect(card.getByRole('link', { name: `View at ${item.store}` })).toHaveAttribute('href', item.href)
  }
  await expect(page.getByText('Bought', { exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: /^I bought this/ })).toHaveCount(0)

  const screenshotPath = testInfo.outputPath('wishlist.png')
  await page.screenshot({ path: screenshotPath, fullPage: true, animations: 'disabled' })
  await testInfo.attach('wishlist', { path: screenshotPath, contentType: 'image/png' })
})

test('stays out of search engines and the sitemap', async ({ page, request }) => {
  await page.goto('/wishlist')
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute('content', /noindex/)

  const sitemap = await request.get('/sitemap.xml')
  expect(await sitemap.text()).not.toContain('/wishlist')
})

test('a shopper marks a gift as bought, other shoppers see it, and Andy does not', async ({
  browser,
  request,
}, testInfo) => {
  test.skip(testInfo.project.name !== 'chromium-desktop', 'One project owns the shared marks.')

  const item = WISHLIST.items[WISHLIST.items.length - 1]
  const token = `test-shopper-${Date.now()}`
  const shopperContext = await browser.newContext()
  const otherContext = await browser.newContext()
  const andyContext = await browser.newContext()

  try {
    for (const context of [shopperContext, otherContext, andyContext]) await skipIntro(context)
    await shopperContext.addInitScript((value) => window.localStorage.setItem('wishlist:token', value), token)
    const shopper = await shopperContext.newPage()
    await shopper.goto('/wishlist')
    await shopper.getByRole('button', { name: SHOW }).click()
    await expect(shopper.getByText(/\d+ of \d+ bought so far/)).toBeVisible()

    const shopperCard = shopper.getByRole('listitem').filter({ hasText: item.detail })
    await shopperCard.getByRole('button', { name: /^I bought this/ }).click()
    await shopperCard.getByRole('button', { name: 'Yes, I bought it' }).click()
    await expect(shopperCard.getByText('You marked this as bought.')).toBeVisible()

    const other = await otherContext.newPage()
    await other.goto('/wishlist')
    await other.getByRole('button', { name: SHOW }).click()
    const otherCard = other.getByRole('listitem').filter({ hasText: item.detail })
    await expect(otherCard.getByText('Someone already bought this.')).toBeVisible()
    await expect(otherCard.getByRole('button', { name: /^I bought this/ })).toHaveCount(0)

    const screenshotPath = testInfo.outputPath('wishlist-shopper.png')
    await other.screenshot({ path: screenshotPath, fullPage: true, animations: 'disabled' })
    await testInfo.attach('wishlist shopper view', { path: screenshotPath, contentType: 'image/png' })

    // Andy opens his own list and never asks what is bought.
    const andy = await andyContext.newPage()
    const marksRequests: string[] = []
    andy.on('request', (req) => {
      if (req.url().includes('/api/wishlist')) marksRequests.push(req.url())
    })
    await andy.goto('/wishlist')
    await expect(andy.getByRole('heading', { level: 1, name: WISHLIST.title })).toBeVisible()
    await expect(andy.getByText('Someone already bought this.')).toHaveCount(0)
    await expect(andy.getByText('Bought', { exact: true })).toHaveCount(0)
    expect(marksRequests).toEqual([])

    await shopperCard.getByRole('button', { name: /^Undo/ }).click()
    await expect(shopperCard.getByRole('button', { name: /^I bought this/ })).toBeVisible()

    await other.reload()
    await expect(other.getByText(/\d+ of \d+ bought so far/)).toBeVisible()
    await expect(otherCard.getByRole('button', { name: /^I bought this/ })).toBeVisible()
  } finally {
    await request.post('/api/wishlist', { data: { itemId: item.id, action: 'release', token } })
    await shopperContext.close()
    await otherContext.close()
    await andyContext.close()
  }
})

test('the marks API rejects items that are not on the list', async ({ request }) => {
  const response = await request.post('/api/wishlist', {
    data: { itemId: 'not-on-the-list', action: 'claim', token: 'test-shopper-0000000000' },
  })
  expect(response.status()).toBe(400)
})

test('@a11y wishlist has no automated accessibility violations in either view', async ({ page }) => {
  await page.goto('/wishlist')
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([])

  await page.getByRole('button', { name: SHOW }).click()
  await expect(page.getByText(/\d+ of \d+ bought so far/)).toBeVisible()
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([])
})

test.describe('the hockey intro', () => {
  test('plays before the list, Skip hands over, and a reload in the same visit goes straight to the list', async ({
    browser,
  }) => {
    const context = await browser.newContext()
    try {
      const page = await context.newPage()
      await page.goto('/wishlist')
      await expect(page.locator('html')).toHaveAttribute('data-wl-intro', 'play')
      const film = page.locator('video')
      await expect(film).toHaveAttribute('src', /\/wishlist\/intro\/bear-hockey-(portrait|landscape)\.(mp4|webm)$/)
      await expect(film).toHaveAttribute('data-ready', 'true')

      await page.getByRole('button', { name: SKIP }).click()
      await expect(page.locator('html')).toHaveAttribute('data-wl-intro', 'done')
      await expect(page.locator('video')).toHaveCount(0)
      await expect(page.getByRole('heading', { level: 1, name: WISHLIST.title })).toBeVisible()

      await page.reload()
      await expect(page.locator('html')).toHaveAttribute('data-wl-intro', 'skip')
      await expect(page.locator('video')).toHaveCount(0)
    } finally {
      await context.close()
    }
  })

  test('hands over to the list on its own when the film ends', async ({ browser }) => {
    test.slow()
    const context = await browser.newContext()
    try {
      const page = await context.newPage()
      await page.goto('/wishlist')
      await expect(page.locator('video')).toHaveAttribute('data-ready', 'true')
      await expect(page.locator('html')).toHaveAttribute('data-wl-intro', 'done', { timeout: 20_000 })
      await expect(page.locator('video')).toHaveCount(0)
    } finally {
      await context.close()
    }
  })

  test('never plays for visitors who ask for reduced motion', async ({ browser }) => {
    const context = await browser.newContext({ reducedMotion: 'reduce' })
    try {
      const page = await context.newPage()
      await page.goto('/wishlist')
      await expect(page.locator('html')).toHaveAttribute('data-wl-intro', 'skip')
      await expect(page.getByRole('button', { name: SKIP })).toBeHidden()
      await expect(page.getByRole('heading', { level: 1, name: WISHLIST.title })).toBeVisible()
    } finally {
      await context.close()
    }
  })

  test('the footer button plays it again', async ({ page }) => {
    await page.goto('/wishlist')
    await expect(page.locator('video')).toHaveCount(0)
    await page.getByRole('button', { name: 'Watch the hockey intro again' }).click()
    await expect(page.locator('video')).toHaveAttribute('data-ready', 'true')
    await page.getByRole('button', { name: SKIP }).click()
    await expect(page.locator('video')).toHaveCount(0)
    await expect(page.locator('html')).toHaveAttribute('data-wl-intro', 'done')
  })
})
