// Renders the 2D film or a pose sheet to PNG with headless Chromium (Playwright), serving this folder over HTTP.
//
//   node tools/render.mjs film portrait out/portrait            every frame, out/portrait/f0001.png ...
//   node tools/render.mjs film landscape out/test 1,62,150-160  chosen frames (comma list, ranges allowed)
//   node tools/render.mjs sheet dogs/nala.js out/nala.png 1600 1000 [arg]
//
// Page errors and console errors are printed, and any page error makes the run fail.
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import http from 'node:http'
import { dirname, extname, join, normalize, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '@playwright/test'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.json': 'application/json', '.css': 'text/css', '.svg': 'image/svg+xml' }

const server = http.createServer(async (req, res) => {
  try {
    const path = normalize(decodeURIComponent(new URL(req.url, 'http://x').pathname)).replace(/^([/\\])+/, '')
    const file = join(ROOT, path)
    if (!file.startsWith(ROOT)) throw new Error('outside root')
    const body = await readFile(file)
    res.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream', 'cache-control': 'no-store' })
    res.end(body)
  } catch {
    res.writeHead(404)
    res.end('not found')
  }
})
await new Promise((r) => server.listen(0, '127.0.0.1', r))
const base = `http://127.0.0.1:${server.address().port}`

function frameList(spec, total = 300) {
  if (!spec || spec === 'all') return Array.from({ length: total }, (_, i) => i + 1)
  const out = []
  for (const part of spec.split(',')) {
    if (!part.trim()) continue
    const [a, b] = part.split('-').map(Number)
    if (b) for (let f = a; f <= b; f++) out.push(f)
    else out.push(a)
  }
  return out
}

const [mode, a1, a2, a3, a4, a5] = process.argv.slice(2)
const browser = await chromium.launch()
let failed = false
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 900 } })
  page.on('pageerror', (e) => {
    failed = true
    console.error('PAGE ERROR:', e.message)
  })
  page.on('console', (m) => {
    if (m.type() === 'error' || m.type() === 'warning') console.error(`console.${m.type()}:`, m.text())
  })
  if (mode === 'film') {
    const aspect = a1 === 'landscape' ? 'landscape' : 'portrait'
    const out = resolve(a2 || `out/${aspect}`)
    await mkdir(out, { recursive: true })
    await page.goto(`${base}/index.html?aspect=${aspect}`)
    await page.evaluate(() => window.ready)
    const frames = frameList(a3)
    const t0 = Date.now()
    for (const f of frames) {
      const url = await page.evaluate(async (fr) => {
        await window.renderFrame(fr)
        return document.getElementById('c').toDataURL('image/png')
      }, f)
      await writeFile(join(out, `f${String(f).padStart(4, '0')}.png`), Buffer.from(url.split(',')[1], 'base64'))
      if (failed) break
    }
    console.log(`rendered ${frames.length} ${aspect} frames to ${out} in ${((Date.now() - t0) / 1000).toFixed(1)} s`)
  } else if (mode === 'sheet') {
    const out = resolve(a2 || 'out/sheet.png')
    await mkdir(dirname(out), { recursive: true })
    const q = new URLSearchParams({ module: a1, w: a3 || '1600', h: a4 || '1000', ...(a5 ? { arg: a5 } : {}) })
    await page.goto(`${base}/sheet.html?${q}`)
    await page.evaluate(() => window.ready)
    const url = await page.evaluate(() => document.getElementById('c').toDataURL('image/png'))
    await writeFile(out, Buffer.from(url.split(',')[1], 'base64'))
    console.log(`sheet ${a1} -> ${out}`)
  } else {
    console.error('usage: render.mjs film <portrait|landscape> <outdir> [frames] | sheet <module> <out.png> [W] [H] [arg]')
    failed = true
  }
} finally {
  await browser.close()
  server.close()
}
process.exit(failed ? 1 : 0)
