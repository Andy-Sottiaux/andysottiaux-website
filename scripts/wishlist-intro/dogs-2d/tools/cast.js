// A cast line-up for a quick look: node tools/render.mjs sheet tools/cast.js out/cast.png 1600 1000
// Oliver, Nala and Piper side by side, plus a few expressions, using the real modules as they stand.
import { drawNala } from '../dogs/nala.js'
import { drawOliver } from '../dogs/oliver.js'
import { drawPiper } from '../dogs/piper.js'

export function sheet(ctx, W, H) {
  const s = H * 0.62
  const y = H * 0.9
  drawOliver(ctx, { x: W * 0.2, y, s, headTilt: -0.18, arms: 'stick' })
  drawNala(ctx, { x: W * 0.47, y, s, headTilt: 0.15, arms: 'stick' })
  drawPiper(ctx, { x: W * 0.72, y, s, headTilt: 0.2, blep: 1 })
  drawPiper(ctx, { x: W * 0.9, y, s: s * 0.8, happy: 1, arms: 'up' })
}
