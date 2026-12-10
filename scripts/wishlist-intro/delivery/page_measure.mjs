// Measures the wish list page's header (ribbon band, bow, twine, name tag, hole, title) at the film's two
// reference viewports, screenshots the top of the page, and renders the name tag alone as a texture with
// transparent clipped corners and hole. Headless Playwright only.
//
//   node page_measure.mjs <outdir>
import { mkdirSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { chromium } from '@playwright/test'

const OUT = resolve(process.argv[2] || 'page')
const URL = 'https://andysottiaux.com/wishlist?intro=0'
const KILL = '*,*::before,*::after{animation:none!important;transition:none!important}'
const LAYOUTS = [
  { name: 'portrait', width: 390, height: 844, texScale: 4 },
  { name: 'landscape', width: 1440, height: 900, texScale: 4 },
]

async function measure(page) {
  return page.evaluate(() => {
    const r = (el) => {
      if (!el) return null
      const b = el.getBoundingClientRect()
      return { x: b.x, y: b.y, w: b.width, h: b.height }
    }
    const q = (sel) => document.querySelector(sel)
    const main = q('main')
    const byClass = (frag, root = main) =>
      [...root.querySelectorAll('*')].find((e) => typeof e.className === 'string' && e.className.includes(frag)) ||
      [...root.querySelectorAll('*')].find((e) => e.className && e.className.baseVal && e.className.baseVal.includes(frag))
    const ribbon = byClass('ribbon')
    const bow = [...main.querySelectorAll('svg')].find((e) => e.className.baseVal.includes('bow'))
    const twine = byClass('twine')
    const tag = [...main.querySelectorAll('header')].find((e) => e.className.includes('heroTag'))
    const hang = tag.parentElement
    const title = tag.querySelector('h1')
    const lead = tag.querySelector('p')
    const shopper = [...main.querySelectorAll('section')][0]
    const cs = getComputedStyle(main)
    const holeY = parseFloat(cs.getPropertyValue('--hero-hole-y'))
    const lines = (el) => {
      const range = document.createRange()
      range.selectNodeContents(el)
      return [...range.getClientRects()].map((b) => ({ x: b.x, y: b.y, w: b.width, h: b.height }))
    }
    const tcs = getComputedStyle(title)
    return {
      viewport: { w: innerWidth, h: innerHeight, dpr: devicePixelRatio, scrollY },
      main: r(main),
      vars: {
        bandTop: cs.getPropertyValue('--band-top').trim(),
        bandH: cs.getPropertyValue('--band-h').trim(),
        tagTop: cs.getPropertyValue('--tag-top').trim(),
        holeY: cs.getPropertyValue('--hero-hole-y').trim(),
      },
      ribbon: r(ribbon),
      bow: r(bow),
      twine: r(twine),
      twineSpans: [...twine.children].map(r),
      hang: r(hang),
      hangTransform: getComputedStyle(hang).transform,
      tag: r(tag),
      tagOffset: { w: tag.offsetWidth, h: tag.offsetHeight, top: tag.offsetTop, left: tag.offsetLeft },
      hole: { cx: r(tag).x + tag.offsetWidth / 2, cy: r(tag).y + holeY, r: 8 },
      title: r(title),
      titleLines: lines(title),
      titleFont: { size: tcs.fontSize, family: tcs.fontFamily, lineHeight: tcs.lineHeight },
      titleText: title.textContent,
      lead: r(lead),
      leadLines: lines(lead),
      leadText: lead.textContent,
      shopper: r(shopper),
      fontsReady: document.fonts.status,
    }
  })
}

mkdirSync(OUT, { recursive: true })
const browser = await chromium.launch()
const all = {}
for (const L of LAYOUTS) {
  // 1) the page as the film fades into it: animations off, the name tag at its swing's start, rotate(5deg)
  for (const [tagState, css] of [
    ['rot5', KILL + '[class*=heroHang]{transform:rotate(5deg)!important}'],
    ['rot0', KILL],
  ]) {
    const ctx = await browser.newContext({ viewport: { width: L.width, height: L.height }, deviceScaleFactor: 1 })
    const page = await ctx.newPage()
    await page.goto(URL, { waitUntil: 'networkidle' })
    await page.addStyleTag({ content: css })
    await page.evaluate(() => document.fonts.ready)
    await page.waitForTimeout(400)
    all[`${L.name}_${tagState}`] = await measure(page)
    await page.screenshot({ path: join(OUT, `page_${L.name}_${tagState}.png`) })
    await ctx.close()
    if (tagState === 'rot5') {
      // the same at 2x, for close comparisons
      const ctx2 = await browser.newContext({ viewport: { width: L.width, height: L.height }, deviceScaleFactor: 2 })
      const p2 = await ctx2.newPage()
      await p2.goto(URL, { waitUntil: 'networkidle' })
      await p2.addStyleTag({ content: css })
      await p2.evaluate(() => document.fonts.ready)
      await p2.waitForTimeout(400)
      await p2.screenshot({ path: join(OUT, `page_${L.name}_${tagState}_2x.png`) })
      await ctx2.close()
    }
  }
  // 2) the name tag alone, as a texture: transparent page, everything else hidden
  const ctx = await browser.newContext({
    viewport: { width: L.width, height: L.height },
    deviceScaleFactor: L.texScale,
  })
  const page = await ctx.newPage()
  await page.goto(URL, { waitUntil: 'networkidle' })
  await page.addStyleTag({
    content:
      KILL +
      `html,body{background:transparent!important}
       *:not(header[class*=heroTag]){background-color:transparent!important;background-image:none!important;
         box-shadow:none!important;filter:none!important}
       *{visibility:hidden!important}
       header[class*=heroTag],header[class*=heroTag] *{visibility:visible!important}
       [class*=heroHang]{transform:none!important}`,
  })
  await page.evaluate(() => document.fonts.ready)
  await page.waitForTimeout(400)
  const tag = page.locator('header[class*=heroTag]')
  const box = await tag.boundingBox()
  await tag.screenshot({ path: join(OUT, `tag_${L.name}.png`), omitBackground: true })
  all[`${L.name}_tagtex`] = { box, scale: L.texScale }
  await ctx.close()
}
writeFileSync(join(OUT, 'page_geometry.json'), JSON.stringify(all, null, 2))
await browser.close()
console.log('wrote', OUT)
