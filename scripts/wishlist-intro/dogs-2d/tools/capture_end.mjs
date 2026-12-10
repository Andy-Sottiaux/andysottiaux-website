// Captures the top of the wish list page at the film's own pixel scale, for the film's last frame:
// header = paper, ribbon, bow, twine and the name tag at the start of its swing (rotate 5deg), list hidden;
// paperband = the same with only the paper and the ribbon, for filling the film's edges.
//   node tools/capture_end.mjs assets
import { mkdirSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { chromium } from '@playwright/test'

const OUT = resolve(process.argv[2] || 'assets')
mkdirSync(OUT, { recursive: true })
const URL = 'https://andysottiaux.com/wishlist?intro=0'
const KILL = '*,*::before,*::after{animation:none!important;transition:none!important}'
const HIDE_LIST = '[class*=wishlist_shopper],[class*=wishlist_grid],[class*=wishlist_footer]{visibility:hidden!important}'
const ROT5 = '[class*=heroHang]{transform:rotate(5deg)!important}'
const HIDE_HEADER = '[class*=wishlist_twine],[class*=wishlist_bow],[class*=heroHang]{visibility:hidden!important}'
// film px per CSS px: the film fills the reference viewport's height (object-fit: cover)
const LAYOUTS = [
  { name: 'portrait', width: 390, height: 844, dpr: 1920 / 844 },
  { name: 'landscape', width: 1440, height: 900, dpr: 1080 / 900 },
]
const browser = await chromium.launch()
for (const L of LAYOUTS) {
  for (const [kind, css] of [['header', KILL + HIDE_LIST + ROT5], ['paperband', KILL + HIDE_LIST + HIDE_HEADER]]) {
    const ctx = await browser.newContext({ viewport: { width: L.width, height: L.height }, deviceScaleFactor: L.dpr })
    const page = await ctx.newPage()
    await page.goto(URL, { waitUntil: 'networkidle' })
    await page.addStyleTag({ content: css })
    await page.evaluate(() => document.fonts.ready)
    await page.waitForTimeout(500)
    await page.screenshot({ path: join(OUT, `page_${kind}_${L.name}.png`) })
    await ctx.close()
  }
}
await browser.close()
console.log('wrote', OUT)
