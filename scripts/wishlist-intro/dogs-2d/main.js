// The film page: index.html?aspect=portrait|landscape[&play=1][&frame=N]. tools/render.mjs drives it frame by frame
// through window.renderFrame(f); &play=1 plays it in real time for a look in a browser.
import { FPS, FRAMES } from './lib/kit.js'
import { drawFrame, preload } from './timeline.js'

const params = new URLSearchParams(location.search)
const aspect = params.get('aspect') === 'landscape' ? 'landscape' : 'portrait'
const [W, H] = aspect === 'portrait' ? [1080, 1920] : [1920, 1080]
const canvas = document.getElementById('c')
canvas.width = W
canvas.height = H
const ctx = canvas.getContext('2d')
const assets = {}

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const im = new Image()
    im.onload = () => resolve(im)
    im.onerror = () => reject(new Error(`could not load ${src}`))
    im.src = src
  })
}

window.ANIM = { FPS, FRAMES, W, H, aspect }
window.ready = (async () => {
  assets.end = await loadImage(`assets/end_${aspect}.png`)
  assets.loadImage = loadImage
  if (preload) await preload(assets, aspect)
  await document.fonts.ready
})()

window.renderFrame = async (f) => {
  await window.ready
  ctx.setTransform(1, 0, 0, 1, 0, 0)
  ctx.globalAlpha = 1
  ctx.globalCompositeOperation = 'source-over'
  ctx.clearRect(0, 0, W, H)
  drawFrame(ctx, f, { W, H, aspect, assets })
  return true
}

if (params.get('play') === '1') {
  window.ready.then(() => {
    const t0 = performance.now()
    const tick = () => {
      const f = 1 + (Math.floor(((performance.now() - t0) / 1000) * FPS) % FRAMES)
      window.renderFrame(f)
      requestAnimationFrame(tick)
    }
    tick()
  })
} else if (params.get('frame')) {
  window.renderFrame(Number(params.get('frame')))
}
