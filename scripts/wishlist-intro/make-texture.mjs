// Renders the wish list page's sparkle tile as a white-on-black mask for the Blender scene, so the
// present in the intro film is wrapped in exactly the page's paper.
//
//   node scripts/wishlist-intro/make-texture.mjs
//
// The shapes are the 168 x 168 tile in components/wishlist/wishlist.module.css (.page background).
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '@playwright/test'

const here = dirname(fileURLToPath(import.meta.url))
const shapes = `
<path d='M30 18Q30 30 42 30Q30 30 30 42Q30 30 18 30Q30 30 30 18Z'/>
<path d='M118 72Q118 80 126 80Q118 80 118 88Q118 80 110 80Q118 80 118 72Z'/>
<path d='M64 118Q64 128 74 128Q64 128 64 138Q64 128 54 128Q64 128 64 118Z'/>
<path d='M150 144Q150 149 155 149Q150 149 150 154Q150 149 145 149Q150 149 150 144Z'/>
<circle cx='92' cy='26' r='1.8'/><circle cx='18' cy='92' r='1.5'/><circle cx='138' cy='118' r='2'/>
<circle cx='84' cy='80' r='1.3'/><circle cx='152' cy='40' r='1.4'/><circle cx='34' cy='150' r='1.6'/>`

const browser = await chromium.launch()
try {
  const page = await browser.newPage({ viewport: { width: 2048, height: 2048 } })
  await page.setContent(`<body style="margin:0;background:#000">
    <svg xmlns='http://www.w3.org/2000/svg' width='2048' height='2048' viewBox='0 0 168 168' style='display:block'>
    <g fill='#fff'>${shapes}</g></svg></body>`)
  await page.screenshot({ path: join(here, 'tex', 'sparkle_mask.png'), clip: { x: 0, y: 0, width: 2048, height: 2048 } })
} finally {
  await browser.close()
}
