// Nala: senior golden cocker spaniel on skates, with her hockey stick and her tongue out on the viewer's left.
// Drawn in world units (1.0 = her height on skates) through one affine rig, so the drawing and the anchor points
// (noseTip, chinPoint, bladePoint) always agree. Every spring and lag is a pure function of the pose: no state.
import { P, TAU, clamp, contactShadow, drawCheek, drawEye, drawSkate, ellipsePath, lerp, smooth, withT } from '../lib/kit.js'

export const HEIGHT = 1.0

// ------------------------------------------------------------------------------------------------ colours
const C = {
  fur: '#e2a463',
  furLight: '#f3c78e',
  furShadow: '#b8764d',
  furGradHi: '#efb877', // radial light centre (about 12 percent above base)
  furGradLo: '#d89a5a',
  ear: '#d4914f',
  earHi: '#e09f5e',
  earLo: '#c7864a',
  earLine: '#a9693c',
  leg: '#d99b5b',
  cream: '#f7deb3',
  creamLine: '#c98e5f',
  rim: '255, 217, 160',
  nose: '#2b1d1a',
  noseShine: '#6b5450',
  mouth: '#8a3d3f',
  band: '#e8662c',
  bandShade: '#b9471b',
  bandStripe: '#f8dcb8',
  bandText: '#fff7ea',
  shaft: '#c9893f',
  shaftShade: '#a86d2f',
  tape: '#fbf6ee',
  tapeShade: '#e2d6c4',
}

// ------------------------------------------------------------------------------------------------ tiny affine rig
// Matrices are canvas-style [a, b, c, d, e, f]: x' = a x + c y + e, y' = b x + d y + f. Local y points down.
const mul = (m, n) => [
  m[0] * n[0] + m[2] * n[1],
  m[1] * n[0] + m[3] * n[1],
  m[0] * n[2] + m[2] * n[3],
  m[1] * n[2] + m[3] * n[3],
  m[0] * n[4] + m[2] * n[5] + m[4],
  m[1] * n[4] + m[3] * n[5] + m[5],
]
const T = (x, y) => [1, 0, 0, 1, x, y]
const S = (a, b) => [a, 0, 0, b, 0, 0]
const R = (t) => [Math.cos(t), Math.sin(t), -Math.sin(t), Math.cos(t), 0, 0]
const chain = (...ms) => ms.reduce(mul)
const ap = (m, x, y) => [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]]
const inFrame = (ctx, m, fn) =>
  withT(ctx, () => {
    ctx.transform(m[0], m[1], m[2], m[3], m[4], m[5])
    fn()
  })
const frac = (v) => v - Math.floor(v)

// Head pivot (the neck) and stick sizes, world units with y down.
const NECK = -0.585
const SHAFT_BELOW = 0.56 // shaft length from the paws to the heel
const SHAFT_ABOVE = 0.07
const BLADE = 0.19
const GAZE_Y = 1.7 // how far a look up or down moves the eye highlights

/** Everything about a pose that both the drawing and the anchor points need. */
function rig(pose) {
  const s = pose.s
  const q = pose.squash == null ? 1 : pose.squash
  const dir = clamp(pose.dir || 0, -1, 1)
  const sgn = dir < 0 ? -1 : 1
  const amt = clamp(pose.strideAmt || 0)
  const stride = pose.stride || 0
  const p = frac(stride)
  const turn = clamp(pose.turn || 0, -0.85, 0.85)
  const side = (pose.stickSide == null ? 1 : pose.stickSide) < 0 ? -1 : 1
  const a = pose.stickAngle || 0
  const arms = pose.arms || 'stick'

  // body sway foot to foot (lean toward the standing foot), and the 2 percent dip on each push
  const sway = 0.087 * amt * Math.sin(TAU * p)
  const swayLag = 0.087 * amt * Math.sin(TAU * (p - 0.08)) // ~4 frames behind on the 56-frame stroke
  const dip = 0.02 * amt * Math.pow(Math.sin(TAU * p), 2)
  // the body twists a little with the stick swing (wind-up coils away from the pass, follow-through opens toward it)
  const twist = arms === 'stick' ? side * a * 0.07 : 0
  const bodyRot = dir * 0.12 + (pose.lean || 0) + sway + twist
  const bob = (pose.bob || 0) - dip
  const bodyLocal = chain(T(0, -bob), S(1 / Math.sqrt(q), q), R(bodyRot))
  // the head counters part of the sway and the travel lean, and pulls back a touch on a wind-up
  const headRot = (pose.headTilt || 0) - 0.5 * sway - 0.35 * dir * 0.12 - twist * 0.6 + (a < 0 ? side * a * 0.05 : 0)
  const headLocal = chain(bodyLocal, T(0, NECK), R(headRot), T(0, -NECK - (a < 0 ? a * 0.01 : 0)))
  const headWorld = bodyRot + headRot
  const headWorldLag = dir * 0.12 + (pose.lean || 0) + swayLag + twist * 0.4 + (pose.headTilt || 0) - 0.5 * swayLag

  // feet: neutral toes-out, both toes toward travel when moving; the pushing foot kicks out behind and lifts
  const feet = [-1, 1].map((i) => {
    const u = i < 0 ? (p < 0.5 ? p * 2 : 0) : p >= 0.5 ? p * 2 - 1 : 0
    const pushing = i < 0 ? p < 0.5 : p >= 0.5
    const k = pushing ? Math.sin(Math.PI * u) : 0
    const dx = -sgn * 0.085 * amt * k
    const lift = 0.032 * amt * (pushing ? smooth(0.25, 0.6, u) * Math.sin(Math.PI * u) : 0)
    const face = lerp(i * 0.62, sgn, smooth(0, 0.55, Math.abs(dir)))
    return { x: i * 0.078 + dx + Math.sin(bodyRot) * 0.02, y: -lift - Math.max(0, pose.bob || 0), kx: Math.sign(face || i) * Math.max(0.32, Math.abs(face)), tilt: -lift * 4 * Math.sign(face || i) }
  })

  // paws and stick, in the root frame (world units, y down, origin on the ice between the skates)
  const B = (x, y) => ap(bodyLocal, x, y)
  const shoulders = [B(-0.145, -0.47), B(0.145, -0.47)]
  let paws, grip, phi
  const sidePawIdx = side < 0 ? 0 : 1
  const wave = pose.wave == null ? pose.tail || 0 : pose.wave
  // armsOut 0..1 (with arms 'stick'): blends to the balance pose, paws out wide, the stick dangling from the side paw
  const armsOut = arms === 'stick' ? clamp(pose.armsOut || 0) : 0
  const outPaws = [B(-0.33, -0.45), B(0.33, -0.45)]
  if (arms === 'stick') {
    grip = B(side * (0.05 + a * 0.05), -0.385 + Math.abs(a) * 0.02)
    if (armsOut > 0) grip = [lerp(grip[0], outPaws[sidePawIdx][0], armsOut), lerp(grip[1], outPaws[sidePawIdx][1], armsOut)]
  } else if (arms === 'up') {
    paws = [B(-0.29, -0.66), B(0.29, -0.66)]
  } else if (arms === 'out') {
    paws = [B(-0.33, -0.45), B(0.33, -0.45)]
  } else if (arms === 'forward') {
    paws = [B(-0.1, -0.41), B(0.1, -0.41)]
  } else if (arms === 'wave') {
    paws = side > 0 ? [B(-0.29 + 0.03 * Math.sin(wave), -0.66), B(0.19, -0.33)] : [B(-0.19, -0.33), B(0.29 + 0.03 * Math.sin(wave), -0.66)]
  } else {
    paws = [B(-0.19, -0.3), B(0.19, -0.3)]
  }
  if (!grip) grip = paws[sidePawIdx]
  const h = -grip[1]
  const phi0 = Math.acos(clamp((h - 0.014) / SHAFT_BELOW, -1, 1))
  phi = arms === 'up' ? Math.PI - 0.55 + a : phi0 + a
  const sdir = [side * Math.sin(phi), Math.cos(phi)]
  const heel = [grip[0] + sdir[0] * SHAFT_BELOW, grip[1] + sdir[1] * SHAFT_BELOW]
  const lift = 0.014 + Math.max(0, -a) * 0.24
  if (arms !== 'up' && heel[1] > -lift) heel[1] = -lift // swung back in depth: the shaft foreshortens, the blade lifts
  const shaftTop = [grip[0] - sdir[0] * SHAFT_ABOVE, grip[1] - sdir[1] * SHAFT_ABOVE]
  const delta = (phi - phi0) * (a < 0 ? 0.45 : 0.8)
  const bvec = arms === 'up' ? [side * 0.35, -0.94] : [side * Math.cos(delta), -Math.sin(delta)]
  const bladeMid = [heel[0] + bvec[0] * BLADE * 0.5, heel[1] + bvec[1] * BLADE * 0.5]
  if (arms === 'stick') {
    // both mitten paws on the shaft, one above the other
    const len = Math.hypot(heel[0] - grip[0], heel[1] - grip[1]) || 1
    const u = [(heel[0] - grip[0]) / len, (heel[1] - grip[1]) / len]
    const up = [grip[0] - u[0] * 0.035, grip[1] - u[1] * 0.035]
    const lo = [grip[0] + u[0] * 0.06, grip[1] + u[1] * 0.06]
    paws = side > 0 ? [up, lo] : [lo, up]
    if (armsOut > 0) {
      const o = 1 - sidePawIdx
      paws[o] = [lerp(paws[o][0], outPaws[o][0], armsOut), lerp(paws[o][1], outPaws[o][1], armsOut)]
      paws[sidePawIdx] = [lerp(paws[sidePawIdx][0], grip[0], armsOut), lerp(paws[sidePawIdx][1], grip[1], armsOut)]
    }
    // armsWave 0..1 (with arms 'stick'): the free paw rises into a wave (phase pose.wave) while the other keeps the
    // stick, so a goodbye blends in from the stick pose with no pop
    const armsWave = clamp(pose.armsWave || 0)
    if (armsWave > 0) {
      const o = 1 - sidePawIdx
      const wp = B(-side * (0.29 + 0.035 * Math.sin(wave)), -0.66 - 0.015 * Math.cos(wave))
      paws[o] = [lerp(paws[o][0], wp[0], armsWave), lerp(paws[o][1], wp[1], armsWave)]
      paws[sidePawIdx] = [lerp(paws[sidePawIdx][0], grip[0], armsWave), lerp(paws[sidePawIdx][1], grip[1], armsWave)]
    }
  }

  return {
    s, q, dir, sgn, amt, stride, p, turn, side, a, arms, bodyRot, bodyLocal, headLocal, headWorld, headWorldLag,
    feet, shoulders, paws, grip, heel, shaftTop, bvec, bladeMid, sidePawIdx, swayLag, wave,
  }
}

const toScreen = (pose, pt) => ({ x: pose.x + pt[0] * pose.s, y: pose.y + pt[1] * pose.s })

// Face feature x mapping for the three-quarter turn: features slide toward the turn and the far half narrows.
function fx(turn, x, shift = 0.06) {
  const far = x * turn > 0
  // past 0.35 the features carry on round toward the turn (a real three-quarter look; identical up to 0.35)
  const ext = Math.max(0, Math.abs(turn) - 0.35)
  return turn * shift + Math.sign(turn) * ext * shift * 1.3 + x * (far ? 1 - 0.38 * Math.abs(turn) - 0.15 * ext : 1 + 0.06 * Math.abs(turn))
}

// ------------------------------------------------------------------------------------------------ anchors
export function noseTip(pose) {
  const r = rig(pose)
  return toScreen(pose, ap(r.headLocal, fx(r.turn, 0, 0.075), -0.668))
}
export function chinPoint(pose) {
  const r = rig(pose)
  return toScreen(pose, ap(r.headLocal, fx(r.turn, 0, 0.05), -0.565))
}
export function bladePoint(pose) {
  const r = rig(pose)
  return toScreen(pose, r.bladeMid)
}

// ------------------------------------------------------------------------------------------------ shape helpers
/** Rim light: clip to the shape and stroke its own outline with a warm gradient fading 40 percent of the way down. */
function rim(ctx, pathFn, y0, y1, alpha = 0.6, w = 0.024) {
  withT(ctx, () => {
    pathFn(ctx)
    ctx.clip()
    pathFn(ctx)
    const g = ctx.createLinearGradient(0, y0, 0, y0 + (y1 - y0) * 0.4)
    g.addColorStop(0, `rgba(${C.rim}, ${alpha})`)
    g.addColorStop(1, `rgba(${C.rim}, 0)`)
    ctx.strokeStyle = g
    ctx.lineWidth = w
    ctx.lineJoin = 'round'
    ctx.stroke()
  })
}
function radial(ctx, lx, ly, r, hi, lo) {
  const g = ctx.createRadialGradient(lx, ly, 0, lx, ly, r)
  g.addColorStop(0, hi)
  g.addColorStop(1, lo)
  ctx.fillStyle = g
  ctx.fill()
}
/** A smooth closed curve through points (Catmull-Rom), path only. */
function smoothPath(ctx, pts, closed = true, begin = true) {
  const n = pts.length
  if (begin) ctx.beginPath()
  ctx.moveTo(pts[0][0], pts[0][1])
  const last = closed ? n : n - 1
  for (let i = 0; i < last; i++) {
    const p0 = pts[(i - 1 + n) % n]
    const p1 = pts[i]
    const p2 = pts[(i + 1) % n]
    const p3 = pts[(i + 2) % n]
    const q0 = !closed && i === 0 ? p1 : p0
    const q3 = !closed && i === n - 2 ? p2 : p3
    ctx.bezierCurveTo(p1[0] + (p2[0] - q0[0]) / 6, p1[1] + (p2[1] - q0[1]) / 6, p2[0] - (q3[0] - p1[0]) / 6, p2[1] - (q3[1] - p1[1]) / 6, p2[0], p2[1])
  }
  if (closed) ctx.closePath()
}
const line = (ctx, pts, w, color) => {
  smoothPath(ctx, pts, false)
  ctx.strokeStyle = color
  ctx.lineWidth = w
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.stroke()
}
/** Draw with kit helpers in pixel-like units so their minimum sizes and font sizes behave at world scale. */
const K = 1000
const px = (ctx, fn) =>
  withT(ctx, () => {
    ctx.scale(1 / K, 1 / K)
    fn()
  })

/** The kit eye, with a partial happy squint drawn as the cheek pushing up from below (the kit fades the open eye
 *  out instead, which reads ghostly at 0.2 to 0.6). Drawn at the origin, r in px-like units. */
function eyeN(ctx, r, o) {
  const h = clamp(o.happy || 0)
  if (h <= 0.001 || h >= 0.999 || (o.blink || 0) > 0.94) {
    drawEye(ctx, 0, 0, r, o)
    return
  }
  const arcA = smooth(0.55, 0.95, h)
  withT(ctx, () => {
    ctx.globalAlpha *= 1 - arcA
    // lower lid: everything above a wide circle that rises from below the eye
    // past 0.5 the lid rises faster, so little of the open eye is left when the arc fades in (no ghosting)
    const cy = r * (2.05 - 1.25 * h - 0.9 * smooth(0.5, 0.95, h))
    ctx.beginPath()
    ctx.rect(-r * 2, -r * 2, r * 4, r * 4)
    ctx.arc(0, cy, r * 1.25, 0, TAU, true)
    ctx.clip('evenodd')
    drawEye(ctx, 0, 0, r, { ...o, happy: 0 })
  })
  if (arcA > 0) {
    withT(ctx, () => {
      ctx.globalAlpha *= arcA
      drawEye(ctx, 0, 0, r, { ...o, happy: 1 })
    })
  }
}

// ------------------------------------------------------------------------------------------------ parts
const HEAD_PTS = [
  [0, -1.0], [0.036, -0.978], [0.074, -0.99], [0.112, -0.962], [0.175, -0.94], [0.226, -0.89], [0.252, -0.81],
  [0.258, -0.725], [0.24, -0.645], [0.19, -0.59], [0.1, -0.565], [0, -0.558],
  [-0.1, -0.565], [-0.19, -0.59], [-0.24, -0.645], [-0.258, -0.725], [-0.252, -0.81], [-0.226, -0.89], [-0.175, -0.94],
  [-0.112, -0.962], [-0.074, -0.99], [-0.036, -0.978],
]
const headPath = (ctx) => smoothPath(ctx, HEAD_PTS)

// body bean, 0.40 wide from 0.10 to 0.54, with two soft feather waves along the bottom
const BODY_PTS = [
  [0, -0.555], [0.13, -0.535], [0.19, -0.46], [0.212, -0.36], [0.218, -0.27], [0.198, -0.2], [0.152, -0.158],
  [0.098, -0.152], [0.048, -0.138], [0, -0.148], [-0.048, -0.138], [-0.098, -0.152], [-0.152, -0.158], [-0.198, -0.2],
  [-0.218, -0.27], [-0.212, -0.36], [-0.19, -0.46], [-0.13, -0.535],
]
const bodyPath = (ctx) => smoothPath(ctx, BODY_PTS)

// one ear in its own frame: attached at the origin, hanging down 0.44, bell-flared, 4 waves on the outer (-x) edge
const EAR_PTS = [
  [0.035, -0.02], [0.06, 0.06], [0.07, 0.16], [0.075, 0.26], [0.09, 0.35], [0.085, 0.405], [0.05, 0.43], [0.01, 0.415],
  [-0.03, 0.44], [-0.075, 0.425], [-0.115, 0.43], [-0.14, 0.39], [-0.125, 0.345], [-0.138, 0.29], [-0.115, 0.24],
  [-0.12, 0.18], [-0.095, 0.13], [-0.098, 0.07], [-0.07, 0.02], [-0.03, -0.025],
]
const earPath = (ctx) => smoothPath(ctx, EAR_PTS)

function drawEar(ctx, m, mirror, rot, scaleY) {
  inFrame(ctx, chain(m, S(mirror, 1)), () => {
    ctx.rotate(rot * mirror)
    ctx.scale(1, scaleY)
    earPath(ctx)
    radial(ctx, -0.02, 0.05, 0.42, C.earHi, C.earLo)
    // underside shade along the inner edge, where the ear meets the cheek
    withT(ctx, () => {
      earPath(ctx)
      ctx.clip()
      ctx.fillStyle = C.furShadow
      ctx.globalAlpha = 0.35
      ellipsePath(ctx, 0.085, 0.22, 0.045, 0.24, -0.08)
      ctx.fill()
    })
    line(ctx, [[-0.03, 0.08], [-0.05, 0.17], [-0.035, 0.26], [-0.055, 0.35]], 0.0075, C.earLine)
    line(ctx, [[0.02, 0.16], [0.005, 0.25], [0.025, 0.32], [0.012, 0.385]], 0.0075, C.earLine)
    rim(ctx, earPath, -0.03, 0.44, 0.55)
  })
}

function drawTail(ctx, r, pose) {
  // wag: a side-to-side sweep behind the body; the plume trails travel and its tip lags the sweep (cos = velocity)
  const ph = (pose.tail || 0) + 0.9
  const A = clamp(0.95 * Math.sin(ph) - r.dir * 0.5, -1.1, 1.1)
  const lagBend = -0.45 * Math.cos(ph)
  const curl = -Math.sign(A) * 0.35 * smooth(0.3, 1.1, Math.abs(A)) // the tip curls back up toward the sky
  inFrame(ctx, chain(r.bodyLocal, T(0, -0.26)), () => {
    ctx.rotate(A)
    // a feathered plume along a curved spine, 0.30 long
    const spine = [[0, 0, 0]]
    for (let i = 1; i <= 3; i++) {
      const ang = ((lagBend + curl) * i) / 3
      const [px0, py0] = spine[i - 1]
      spine.push([px0 + Math.sin(ang) * 0.1, py0 - Math.cos(ang) * 0.1, ang])
    }
    spine[0][2] = 0
    const wid = [0.028, 0.05, 0.062, 0.05]
    const right = spine.map(([x, y, a], i) => [x + Math.cos(a) * wid[i], y + Math.sin(a) * wid[i]])
    const left = spine.map(([x, y, a], i) => [x - Math.cos(a) * wid[i] * 0.9, y - Math.sin(a) * wid[i] * 0.9])
    const tip = spine[3]
    const pts = [
      left[0], left[1], [left[2][0] - 0.012, left[2][1]], left[3],
      [tip[0] + Math.sin(tip[2]) * 0.06, tip[1] - Math.cos(tip[2]) * 0.06],
      right[3], [right[2][0] + 0.014, right[2][1]], right[1], right[0],
    ]
    const path = () => smoothPath(ctx, pts)
    path()
    radial(ctx, -0.02, -0.22, 0.25, C.furLight, C.fur)
    line(ctx, [[spine[1][0], spine[1][1]], [spine[2][0], spine[2][1]], [spine[3][0], spine[3][1]]], 0.007, C.furShadow)
    rim(ctx, path, -0.36, 0, 0.6)
  })
}

function drawLegsAndSkates(ctx, r) {
  for (let k = 0; k < 2; k++) {
    const f = r.feet[k]
    const hip = ap(r.bodyLocal, (k ? 1 : -1) * 0.085, -0.21)
    const top = [f.x, f.y - 0.1]
    ctx.strokeStyle = C.leg
    ctx.lineCap = 'round'
    ctx.lineWidth = 0.092
    ctx.beginPath()
    ctx.moveTo(hip[0], hip[1])
    ctx.lineTo(top[0], top[1])
    ctx.stroke()
  }
  for (let k = 0; k < 2; k++) {
    const f = r.feet[k]
    withT(ctx, () => {
      ctx.translate(f.x, f.y)
      ctx.scale(f.kx, 1)
      drawSkate(ctx, 0, 0, 0.16, f.tilt)
    })
    // a fluffy feathered cuff over the boot top
    const cx = f.x - f.kx * 0.01
    const cy = f.y - 0.108
    ctx.fillStyle = C.leg
    smoothPath(ctx, [[cx - 0.05, cy - 0.022], [cx + 0.05, cy - 0.022], [cx + 0.058, cy + 0.008], [cx + 0.03, cy + 0.024],
      [cx + 0.012, cy + 0.014], [cx - 0.006, cy + 0.028], [cx - 0.026, cy + 0.016], [cx - 0.048, cy + 0.024], [cx - 0.06, cy + 0.004]])
    ctx.fill()
  }
}

function drawBody(ctx, r) {
  inFrame(ctx, r.bodyLocal, () => {
    bodyPath(ctx)
    radial(ctx, -0.09, -0.42, 0.38, C.furGradHi, C.furGradLo)
    withT(ctx, () => {
      bodyPath(ctx)
      ctx.clip()
      // lighter chest, a soft feathered bib
      ctx.fillStyle = C.furLight
      ctx.globalAlpha = 0.75
      smoothPath(ctx, [[0, -0.5], [0.1, -0.45], [0.115, -0.36], [0.075, -0.29], [0.035, -0.28], [0, -0.255], [-0.035, -0.28], [-0.075, -0.29], [-0.115, -0.36], [-0.1, -0.45]])
      ctx.fill()
      // form shadow on the side away from the moon, and under the belly
      // (the body minus itself shifted toward the light: a crescent that follows the silhouette)
      ctx.globalAlpha = 0.3
      ctx.fillStyle = C.furShadow
      ctx.beginPath()
      ctx.rect(-1, -1, 2, 2)
      ctx.save()
      ctx.translate(-0.045, -0.04)
      smoothPath(ctx, BODY_PTS, true, false)
      ctx.restore()
      ctx.fill('evenodd')
      // the head's soft rose-brown shadow under the collar
      ctx.globalAlpha = 0.5
      ctx.fillStyle = C.furShadow
      ellipsePath(ctx, 0, -0.56, 0.2, 0.07)
      ctx.fill()
    })
    rim(ctx, bodyPath, -0.555, -0.08, 0.55)
  })
}

function drawBandanaN(ctx, r, pose) {
  const sw = -r.dir * 0.035 + r.swayLag * 0.25 + (1 - r.q) * 0.0
  inFrame(ctx, r.bodyLocal, () => {
    const y = -0.575
    const w = 0.36
    const h = 0.18
    const tipX = sw
    const path = () => {
      ctx.beginPath()
      ctx.moveTo(-w / 2, y)
      ctx.quadraticCurveTo(0, y + h * 0.1, w / 2, y)
      ctx.quadraticCurveTo(w * 0.2 + tipX * 0.5, y + h * 0.62, tipX + 0.025, y + h * 0.96)
      ctx.quadraticCurveTo(tipX, y + h * 1.04, tipX - 0.025, y + h * 0.96)
      ctx.quadraticCurveTo(-w * 0.2 + tipX * 0.5, y + h * 0.62, -w / 2, y)
      ctx.closePath()
    }
    path()
    ctx.fillStyle = C.band
    ctx.fill()
    withT(ctx, () => {
      path()
      ctx.clip()
      // shade on the far-from-light side and one cream plaid stripe
      ctx.fillStyle = C.bandShade
      ctx.globalAlpha = 0.45
      ctx.beginPath()
      ctx.moveTo(w * 0.05 + tipX * 0.5, y)
      ctx.lineTo(w / 2, y - 0.01)
      ctx.lineTo(tipX + 0.03, y + h * 1.1)
      ctx.closePath()
      ctx.fill()
      ctx.globalAlpha = 1
      ctx.strokeStyle = C.bandStripe
      ctx.lineWidth = 0.011
      ctx.beginPath()
      ctx.moveTo(-w / 2, y + h * 0.22)
      ctx.quadraticCurveTo(0, y + h * 0.31, w / 2, y + h * 0.22)
      ctx.stroke()
      ctx.globalAlpha = 0.55
      ctx.lineWidth = 0.007
      ctx.beginPath()
      ctx.moveTo(-w * 0.31, y)
      ctx.quadraticCurveTo(-w * 0.26 + tipX * 0.3, y + h * 0.5, -w * 0.12 + tipX * 0.6, y + h)
      ctx.stroke()
    })
    // the name, in cream rounded letters
    px(ctx, () => {
      ctx.fillStyle = C.bandText
      ctx.font = `700 ${h * 0.3 * K}px "Avenir Next Rounded", "Arial Rounded MT Bold", "Avenir Next", "Varela Round", Helvetica, sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.translate((tipX * 0.35) * K, (y + h * 0.5) * K)
      ctx.rotate(-tipX * 0.6)
      ctx.fillText('Nala', 0, 0)
    })
    // rolled collar band under the chin
    ctx.fillStyle = C.bandShade
    ctx.beginPath()
    ctx.roundRect(-0.16, y - 0.03, 0.32, 0.045, 0.022)
    ctx.fill()
  })
}

function drawHead(ctx, r, pose) {
  const turn = r.turn
  const q = r.q
  const earUp = clamp(pose.earUp || 0, -1, 1)
  const autoSwing = -r.dir * 0.32 - r.side * r.a * (r.arms === 'stick' ? 0.3 : 0)
  const earSwing = (pose.ear || 0) + autoSwing
  const grav = -r.headWorldLag * 0.8 - (r.headWorld - r.headWorldLag) * 0.3
  const splay = (1 - q) * 1.3 + earUp * 0.18
  const earStretch = clamp(1 + (q - 1) * 0.6 - earUp * 0.03, 0.9, 1.08)
  const hl = r.headLocal

  inFrame(ctx, hl, () => {
    // ---- the dome
    headPath(ctx)
    radial(ctx, -0.1, -0.88, 0.42, C.furGradHi, C.furGradLo)
    withT(ctx, () => {
      headPath(ctx)
      ctx.clip()
      // cool sky-lit crown is too subtle on gold; instead a lighter forehead patch for the cocker sheen
      ctx.fillStyle = C.furLight
      ctx.globalAlpha = 0.22
      ellipsePath(ctx, fx(turn, -0.05), -0.905, 0.11, 0.05, -0.2)
      ctx.fill()
    })
    rim(ctx, headPath, -1.0, -0.56, 0.65)
    // a soft shade under the jaw where the head turns away from the moon
    withT(ctx, () => {
      headPath(ctx)
      ctx.clip()
      ctx.globalAlpha = 0.28
      ctx.fillStyle = C.furShadow
      ellipsePath(ctx, 0.05, -0.555, 0.24, 0.06)
      ctx.fill()
    })
  })

  // ---- ears (over the head's sides, like a cocker's hair frame)
  const attachY = -0.915 - earUp * 0.02
  for (const i of [-1, 1]) {
    const ax = i * (0.2 - (i * turn > 0 ? 0.03 : -0.015) * Math.abs(turn) * 2) + turn * 0.02
    const rot = grav - earSwing * 1 + splay * (i < 0 ? 1 : -1)
    // drawEar mirrors x for the right ear and compensates the rotation, so rot is the on-screen swing for both
    drawEar(ctx, chain(hl, T(ax, attachY)), i < 0 ? 1 : -1, rot, earStretch)
  }

  inFrame(ctx, hl, () => {
    // ---- senior cream: muzzle, the blaze fading up between the eyes, brows
    const mx = fx(turn, 0, 0.065)
    ctx.fillStyle = C.cream
    withT(ctx, () => {
      ctx.globalAlpha = 0.4
      smoothPath(ctx, [[mx, -0.835], [mx + 0.035, -0.8], [mx + 0.055, -0.73], [mx, -0.7], [mx - 0.055, -0.73], [mx - 0.035, -0.8]])
      ctx.fill()
      ctx.globalAlpha = 0.55
      // brow patches: lift for surprise, tip in for "oops"
      const brow = pose.brow == null ? clamp(((pose.sparkle || 1) - 1) * 1.5 + earUp * 0.4 - (pose.mouth === 'o' ? 0.3 : 0), -1, 1) : pose.brow
      for (const i of [-1, 1]) {
        const bx = fx(turn, i * 0.11)
        ellipsePath(ctx, bx, -0.848 - brow * 0.018, 0.04 * (i * turn > 0 ? 1 - Math.abs(turn) * 0.4 : 1), 0.022, i * (0.25 + (brow < 0 ? -brow * 0.35 : 0)))
        ctx.fill()
      }
    })
    // muzzle pad: two soft lobes and a chin
    const muzzle = () => {
      ctx.beginPath()
      ctx.ellipse(mx - 0.055, -0.655, 0.075, 0.068, 0, 0, TAU)
      ctx.ellipse(mx + 0.055, -0.655, 0.075, 0.068, 0, 0, TAU)
      ctx.ellipse(mx, -0.632, 0.07, 0.055, 0, 0, TAU)
      ctx.ellipse(mx, -0.69, 0.06, 0.045, 0, 0, TAU)
    }
    muzzle()
    ctx.fillStyle = C.cream
    ctx.fill()

    // ---- cheeks
    px(ctx, () => {
      for (const i of [-1, 1]) drawCheek(ctx, fx(turn, i * 0.165) * K, -0.7 * K, 0.05 * K * (i * turn > 0 ? 1 - Math.abs(turn) * 0.4 : 1), 0.36)
    })

    // ---- eyes
    const autoSp = r.s * HEIGHT < 300 ? lerp(1.45, 1.0, clamp((r.s * HEIGHT - 150) / 150)) : 1
    const sp = Math.max(pose.sparkle == null ? 1 : pose.sparkle, autoSp)
    // past |turn| 0.35 the highlights carry on round with the turn, and a look down moves them further (lookY is
    // only used from the line-up on), so on these solid eyes the gaze reads as aimed at something, not at the lens
    const extT = Math.sign(turn) * Math.max(0, Math.abs(turn) - 0.35)
    const look = { blink: pose.blink || 0, happy: pose.happy || 0, lookX: clamp((pose.lookX || 0) + turn * 0.6, -1, 1) + extT * 1.6, lookY: (pose.lookY || 0) * GAZE_Y, sparkle: sp }
    for (const i of [-1, 1]) {
      const ex = fx(turn, i * 0.105, 0.05)
      const squeeze = i * turn > 0 ? 1 - Math.abs(turn) * 0.45 : 1
      withT(ctx, () => {
        ctx.translate(ex, -0.76)
        ctx.scale(squeeze / K, 1 / K)
        eyeN(ctx, 0.0575 * K, look)
      })
    }

    // ---- nose
    const nx = fx(turn, 0, 0.075)
    ctx.fillStyle = C.nose
    ctx.beginPath()
    // a soft rounded triangle: wide top, round bottom
    ctx.moveTo(nx - 0.026, -0.699)
    ctx.lineTo(nx + 0.026, -0.699)
    ctx.quadraticCurveTo(nx + 0.05, -0.699, nx + 0.046, -0.68)
    ctx.quadraticCurveTo(nx + 0.04, -0.646, nx, -0.636)
    ctx.quadraticCurveTo(nx - 0.04, -0.646, nx - 0.046, -0.68)
    ctx.quadraticCurveTo(nx - 0.05, -0.699, nx - 0.026, -0.699)
    ctx.fill()
    ctx.fillStyle = C.noseShine
    ellipsePath(ctx, nx - 0.018, -0.684, 0.014, 0.009, -0.2)
    ctx.fill()

    // ---- mouth: always a small open D (the tongue lives here)
    const mouth = pose.mouth || 'smile'
    const tongue = clamp(pose.tongue == null ? 1 : pose.tongue)
    const mw = mouth === 'open' ? 0.06 : mouth === 'grin' ? 0.065 : mouth === 'o' ? 0.025 : 0.045
    const md = mouth === 'open' ? 0.055 : mouth === 'grin' ? 0.03 : mouth === 'o' ? 0.04 : 0.03
    const mtop = -0.624
    line(ctx, [[nx, -0.64], [nx, mtop + 0.002]], 0.007, C.creamLine)
    ctx.fillStyle = C.mouth
    ctx.beginPath()
    if (mouth === 'o') {
      ctx.ellipse(nx, mtop + md * 0.5, mw, md * 0.5, 0, 0, TAU)
    } else {
      ctx.moveTo(nx - mw, mtop)
      ctx.quadraticCurveTo(nx, mtop + 0.008, nx + mw, mtop)
      ctx.bezierCurveTo(nx + mw * 0.95, mtop + md * 1.2, nx - mw * 0.95, mtop + md * 1.2, nx - mw, mtop)
      ctx.closePath()
    }
    ctx.fill()
    if (mouth !== 'o') {
      // upturned corners
      ctx.strokeStyle = C.creamLine
      ctx.lineWidth = 0.007
      ctx.lineCap = 'round'
      for (const i of [-1, 1]) {
        ctx.beginPath()
        ctx.moveTo(nx + i * mw, mtop)
        ctx.quadraticCurveTo(nx + i * (mw + 0.014), mtop - 0.002, nx + i * (mw + 0.018), mtop - 0.014)
        ctx.stroke()
      }
    }

    // ---- the tongue, always on the viewer's left, hanging with gravity and fluttering on its spring
    if (tongue > 0.01) {
      const flutter = 0.22 * r.amt * Math.sin(TAU * (r.stride * 2 - 0.12)) + (1 - q) * 1.6 + (pose.tongueFlap || 0)
      const hang = clamp(-r.headWorldLag * 0.85 + r.dir * 0.3 + 0.12 + flutter, -0.6, 1.0)
      const tx = nx - mw * 0.55 - 0.004
      const ty = mtop + md * 0.55
      withT(ctx, () => {
        ctx.translate(tx, ty)
        ctx.rotate(hang)
        ctx.scale(1, tongue * clamp(1 - (1 - q) * 0.6, 0.85, 1))
        const L = 0.062 + 0.004
        const wT = 0.035
        ctx.beginPath()
        ctx.moveTo(-wT * 0.92, -0.012)
        ctx.lineTo(-wT, L - wT)
        ctx.arc(0, L - wT, wT, Math.PI, 0, true)
        ctx.lineTo(wT * 0.92, -0.012)
        ctx.closePath()
        ctx.fillStyle = P.tongue
        ctx.fill()
        // edge shade on the right half and the centre groove
        withT(ctx, () => {
          ctx.clip()
          ctx.fillStyle = P.tongueDark
          ctx.globalAlpha = 0.45
          ellipsePath(ctx, wT * 0.95, L * 0.45, wT * 0.35, L * 0.8)
          ctx.fill()
        })
        line(ctx, [[0, 0.004], [0, L * 0.5]], 0.0065, P.tongueDark)
      })
      // upper lip over the tongue root, so it comes out of the mouth
      ctx.fillStyle = C.cream
      ctx.beginPath()
      ctx.ellipse(nx - mw * 0.4, mtop - 0.004, mw * 0.75, 0.01, 0, 0, TAU)
      ctx.fill()
    }
  })
}

function drawStickAndArms(ctx, r) {
  const { grip, heel, shaftTop, bvec, side } = r
  // shaft
  const ang = Math.atan2(heel[1] - shaftTop[1], heel[0] - shaftTop[0]) - Math.PI / 2
  const len = Math.hypot(heel[0] - shaftTop[0], heel[1] - shaftTop[1])
  const t = 0.03
  withT(ctx, () => {
    ctx.translate(shaftTop[0], shaftTop[1])
    ctx.rotate(ang)
    ctx.fillStyle = C.shaft
    ctx.beginPath()
    ctx.roundRect(-t / 2, 0, t, len + 0.01, t / 2)
    ctx.fill()
    ctx.fillStyle = C.shaftShade
    ctx.beginPath()
    ctx.roundRect(t * 0.12, t * 0.3, t * 0.38, len - t * 0.2, t * 0.19)
    ctx.fill()
    // a cream tape knob at the top end
    ctx.fillStyle = C.tape
    ctx.beginPath()
    ctx.roundRect(-t * 0.65, -0.004, t * 1.3, 0.04, t * 0.5)
    ctx.fill()
  })
  // blade: a rounded slab with cream tape, curving up from the heel
  withT(ctx, () => {
    ctx.translate(heel[0], heel[1])
    ctx.rotate(Math.atan2(bvec[1], bvec[0]) * 1)
    if (bvec[0] < 0) ctx.scale(1, -1)
    const bh = 0.046
    const path = () => {
      ctx.beginPath()
      ctx.moveTo(-0.02, -bh * 0.5)
      ctx.quadraticCurveTo(-0.03, 0.012, 0.0, 0.012)
      ctx.lineTo(BLADE - 0.03, 0.012)
      ctx.quadraticCurveTo(BLADE + 0.005, 0.012, BLADE, -bh * 0.6)
      ctx.quadraticCurveTo(BLADE - 0.004, -bh * 1.05, BLADE - 0.03, -bh * 0.95)
      ctx.lineTo(0.02, -bh * 0.95)
      ctx.quadraticCurveTo(-0.005, -bh * 0.95, -0.02, -bh * 0.5)
      ctx.closePath()
    }
    path()
    ctx.fillStyle = C.shaft
    ctx.fill()
    withT(ctx, () => {
      path()
      ctx.clip()
      ctx.fillStyle = C.tape
      ctx.fillRect(0.035, -0.1, BLADE, 0.2)
      ctx.fillStyle = C.tapeShade
      ctx.fillRect(0.035, -0.004, BLADE, 0.02)
      ctx.strokeStyle = C.tapeShade
      ctx.lineWidth = 0.005
      for (let k = 0; k < 3; k++) {
        ctx.beginPath()
        ctx.moveTo(0.07 + k * 0.035, -bh)
        ctx.lineTo(0.06 + k * 0.035, 0.012)
        ctx.stroke()
      }
    })
  })
  drawArms(ctx, r)
}

function drawArms(ctx, r) {
  for (let k = 0; k < 2; k++) {
    const sh = r.shoulders[k]
    const pw = r.paws[k]
    // a short thick sausage, a touch shorter if the paw is close (it bends toward the camera)
    ctx.strokeStyle = C.leg
    ctx.lineCap = 'round'
    ctx.lineWidth = 0.082
    ctx.beginPath()
    ctx.moveTo(sh[0], sh[1])
    ctx.quadraticCurveTo((sh[0] + pw[0]) / 2 + (k ? 0.02 : -0.02), (sh[1] + pw[1]) / 2 + 0.02, pw[0], pw[1])
    ctx.stroke()
  }
  for (let k = 0; k < 2; k++) {
    const pw = r.paws[k]
    const big = r.arms === 'forward' ? 1.15 : 1
    // round mitten paw: base, a light top, a cool shade underneath
    ctx.fillStyle = C.fur
    ellipsePath(ctx, pw[0], pw[1], 0.052 * big, 0.047 * big)
    ctx.fill()
    ctx.fillStyle = C.furLight
    ellipsePath(ctx, pw[0] - 0.01, pw[1] - 0.014, 0.034 * big, 0.022 * big)
    ctx.fill()
    // a soft shade along the underside, following the paw
    withT(ctx, () => {
      ellipsePath(ctx, pw[0], pw[1], 0.052 * big, 0.047 * big)
      ctx.clip()
      ctx.fillStyle = C.furShadow
      ctx.globalAlpha = 0.4
      ellipsePath(ctx, pw[0] + 0.012, pw[1] + 0.03 * big, 0.05 * big, 0.03 * big)
      ctx.fill()
    })
  }
}

// ------------------------------------------------------------------------------------------------ draw
export function drawNala(ctx, pose) {
  const r = rig(pose)
  const { x, y, s } = pose
  const bob = Math.max(0, pose.bob || 0)
  if (pose.shadow !== false) {
    const k = clamp(1 - bob * 2.5, 0.4, 1)
    contactShadow(ctx, x, y, 0.3 * s * k, 0.065 * s * k, 0.35 * k)
  }
  withT(ctx, () => {
    ctx.translate(x, y)
    ctx.scale(s, s)
    drawTail(ctx, r, pose)
    drawLegsAndSkates(ctx, r)
    drawBody(ctx, r)
    drawBandanaN(ctx, r, pose)
    const armsFirst = r.arms === 'down' || r.arms === 'out' || r.arms === 'forward'
    if (armsFirst) drawStickAndArms(ctx, r)
    drawHead(ctx, r, pose)
    if (!armsFirst) drawStickAndArms(ctx, r)
  })
}

// ------------------------------------------------------------------------------------------------ sheet
const SHEET_POSES = [
  ['neutral', {}],
  ['mid-push', { dir: 0.7, stride: 0.22, strideAmt: 1, lean: 0.06, tail: 1.2, mouth: 'smile' }],
  ['glide', { dir: 0.7, stride: 0.75, strideAmt: 0, lean: -0.02, tail: 2.4, happy: 0.3 }],
  ['head tilt', { headTilt: 0.3, lookX: 0.2, sparkle: 1.2, ear: 0.15 }],
  ['blink', { blink: 1, tail: 0.8 }],
  ['happy squint', { happy: 1, mouth: 'grin', tail: -1, earUp: 0.2 }],
  ['cheer', { arms: 'up', mouth: 'open', happy: 1, bob: 0.08, squash: 1.08, earUp: 0.5, tail: 1.6 }],
  ['pass wind-up', { stickAngle: -0.45, happy: 0.3, squash: 0.95, lookX: 0.6, ear: 0.1 }],
  ['release', { stickAngle: 0.35, lean: 0.08, ear: -0.35, lookX: 0.6, tongueFlap: 0.3 }],
  ['wobble', { arms: 'out', lean: -0.2, headTilt: 0.15, mouth: 'o', earUp: 0.6, ear: 0.4, brow: 0.8 }],
  ['relieved blink', { arms: 'out', lean: 0.04, blink: 1, ear: -0.15 }],
  ['putt wind-up', { stickAngle: -0.3, headTilt: 0.08, lookY: 0.5, lookX: 0.3, squash: 0.97 }],
  ['gentle putt', { stickAngle: 0.25, happy: 1, ear: -0.25, tongueFlap: 0.4, squash: 1.02 }],
  ['turn left', { turn: -0.5, lookX: -0.3, tail: 2 }],
  ['turn right', { turn: 0.5, lookX: 0.3, stickSide: -1 }],
]

export function sheet(ctx, W, H, arg) {
  if (arg === 'big') {
    drawNala(ctx, { x: W * 0.5, y: H * 0.95, s: H * 0.82 })
    return
  }
  if (arg === 'perf') {
    // timing and anchor check: dots on noseTip (white), chinPoint (pink), bladePoint (cyan)
    const t0 = performance.now()
    for (let i = 0; i < 100; i++) drawNala(ctx, { x: W * 0.5, y: H * 0.9, s: H * 0.7, stride: i / 30, strideAmt: 1, dir: 0.5 })
    console.warn(`nala draw at ${Math.round(H * 0.7)} px: ${((performance.now() - t0) / 100).toFixed(2)} ms`)
    ctx.fillStyle = '#1b3150'
    ctx.fillRect(0, 0, W, H)
    SHEET_POSES.slice(0, 10).forEach(([, p], i) => {
      const pose = { x: W * (0.07 + i * 0.095), y: H * 0.8, s: H * 0.4, ...p }
      drawNala(ctx, pose)
      for (const [fn, col] of [[noseTip, '#fff'], [chinPoint, '#f6a'], [bladePoint, '#0ff']]) {
        const q = fn(pose)
        ctx.fillStyle = col
        ctx.beginPath()
        ctx.arc(q.x, q.y, 4, 0, TAU)
        ctx.fill()
      }
    })
    return
  }
  if (arg === 'strip') {
    // a stroke cycle (top) and a pass (bottom), to check for pops between neighbouring poses
    for (let i = 0; i < 8; i++) {
      drawNala(ctx, { x: W * (0.06 + i * 0.12), y: H * 0.46, s: H * 0.36, dir: 0.6, stride: i / 8, strideAmt: 1, tail: i * 0.8 })
      const a = [-0.1, -0.3, -0.45, -0.2, 0.15, 0.35, 0.25, 0.1][i]
      drawNala(ctx, { x: W * (0.06 + i * 0.12), y: H * 0.95, s: H * 0.36, stickAngle: a, happy: a < 0 ? 0.3 : 0, ear: a > 0 ? -a : 0 })
    }
    return
  }
  if (arg === 'big2') {
    drawNala(ctx, { x: W * 0.28, y: H * 0.95, s: H * 0.8, ...SHEET_POSES[1][1] })
    drawNala(ctx, { x: W * 0.74, y: H * 0.95, s: H * 0.8, ...SHEET_POSES[6][1] })
    return
  }
  const cols = 6
  const rows = 3
  const cw = W / cols
  const rh = H / rows
  const s = Math.min(rh * 0.7, cw * 0.78)
  const label = (txt, cx, cy) => {
    ctx.fillStyle = '#fff4d6'
    ctx.font = `600 ${Math.round(Math.max(12, rh * 0.06))}px "Avenir Next", Helvetica, sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'alphabetic'
    ctx.lineJoin = 'round'
    ctx.lineWidth = 4
    ctx.strokeStyle = 'rgba(20, 36, 60, 0.85)'
    ctx.strokeText(txt, cx, cy)
    ctx.fillText(txt, cx, cy)
  }
  SHEET_POSES.forEach(([name, p], i) => {
    const cx = cw * ((i % cols) + 0.5)
    const top = rh * Math.floor(i / cols)
    drawNala(ctx, { x: cx, y: top + rh * 0.86, s, ...p })
    label(name, cx, top + rh * 0.97)
  })
  // silhouette check at 120 px, and a colour read at 150 px
  const i0 = SHEET_POSES.length
  const cx = cw * ((i0 % cols) + 0.5)
  const top = rh * Math.floor(i0 / cols)
  const off = document.createElement('canvas')
  off.width = Math.ceil(cw * 2)
  off.height = Math.ceil(rh)
  const o = off.getContext('2d')
  drawNala(o, { x: cw * 0.5, y: rh * 0.86, s: 120, shadow: false })
  drawNala(o, { x: cw * 0.5 + 115, y: rh * 0.86, s: 120, shadow: false, stickSide: -1, headTilt: 0.3 })
  o.globalCompositeOperation = 'source-in'
  o.fillStyle = '#000'
  o.fillRect(0, 0, off.width, off.height)
  ctx.drawImage(off, cx - cw * 0.5 - 50, top)
  label('120 px silhouette', cx, top + rh * 0.97)
  const cx2 = cw * (((i0 + 1) % cols) + 0.5)
  drawNala(ctx, { x: cx2 + 20, y: top + rh * 0.86, s: 150, happy: 0.0, tail: 1 })
  label('150 px', cx2, top + rh * 0.97)
}
