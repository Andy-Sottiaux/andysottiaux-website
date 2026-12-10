// Oliver: the black-and-white curly cocker spaniel. A smooth show-off on skates with a big wind-up, a curly crown,
// long curly ears and a green "Oliver" bandana. Pure function of the pose: no state between calls.
import { TAU, clamp, contactShadow, drawCheek, drawEye, drawSkate, ellipsePath, rng, smooth, withT } from '../lib/kit.js'

export const HEIGHT = 1.0

// ------------------------------------------------------------------------------------------------ palette
const C = {
  black: '#2b2e3f',
  sheen: '#474d66',
  shade: '#1d2030',
  curlB: '#555c78',
  ring: '#3d4360',
  white: '#f3f0ea',
  whiteShade: '#c3cbdb',
  curlW: '#b5bfd1',
  muzzle: '#ece7e0',
  freckle: '#8c93a6',
  rimB: '#e0b980',
  rimW: '#ffe7c4',
  nose: '#241a1d',
  noseShine: '#6b5450',
  mouthLine: '#8a7686',
  mouthIn: '#8a3d3f',
  tongue: '#f07a8a',
  tongueDark: '#d55a6c',
  green: '#2f7a4c',
  greenShade: '#1f5636',
  greenLight: '#3f8f5d',
  letter: '#fff7ea',
  shaft: '#c9893f',
  shaftShade: '#a86d2f',
  tape: '#fbf6ee',
  tapeLine: '#d9cfc2',
}

// ------------------------------------------------------------------------------------------------ small helpers
const sgn = (v) => (v < 0 ? -1 : 1)

function ellipsePts(cx, cy, rx, ry, n = 96, warp = null) {
  const out = []
  for (let i = 0; i < n; i++) {
    const t = (i / n) * TAU
    let x = Math.cos(t)
    let y = Math.sin(t)
    if (warp) [x, y] = warp(x, y, t)
    out.push([cx + x * rx, cy + y * ry])
  }
  return out
}

/** A curly outline along any closed polygon: n round lobes of height h (units), each scaled by mask(x, y) 0..1 and
 *  by a seeded per-lobe size, so the same shape draws identically every frame. phase slides the lobes (jiggle). */
function curlyPath(ctx, pts, n, h, phase = 0, mask = null, seed = 1) {
  const m = pts.length
  const L = [0]
  let area = 0
  for (let i = 0; i < m; i++) {
    const a = pts[i]
    const b = pts[(i + 1) % m]
    L.push(L[i] + Math.hypot(b[0] - a[0], b[1] - a[1]))
    area += a[0] * b[1] - b[0] * a[1]
  }
  const total = L[m]
  const o = area > 0 ? 1 : -1
  const at = (d) => {
    d = ((d % total) + total) % total
    let lo = 0
    let hi = m - 1
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1
      if (L[mid] <= d) lo = mid
      else hi = mid - 1
    }
    const a = pts[lo]
    const b = pts[(lo + 1) % m]
    const seg = L[lo + 1] - L[lo] || 1e-6
    const t = (d - L[lo]) / seg
    const tx = (b[0] - a[0]) / seg
    const ty = (b[1] - a[1]) / seg
    return { x: a[0] + (b[0] - a[0]) * t, y: a[1] + (b[1] - a[1]) * t, tx, ty, nx: ty * o, ny: -tx * o }
  }
  const r = rng(seed)
  const seg = total / n
  ctx.beginPath()
  for (let k = 0; k < n; k++) {
    const d0 = (k + phase) * seg
    const A = at(d0)
    const B = at(d0 + seg)
    const M = at(d0 + seg / 2)
    const mm = mask ? clamp(mask(M.x, M.y)) : 1
    const hh = h * mm * (0.78 + 0.44 * r()) * 1.33
    if (k === 0) ctx.moveTo(A.x, A.y)
    ctx.bezierCurveTo(
      A.x + (A.tx * seg) / 3 + A.nx * hh, A.y + (A.ty * seg) / 3 + A.ny * hh,
      B.x - (B.tx * seg) / 3 + B.nx * hh, B.y - (B.ty * seg) / 3 + B.ny * hh,
      B.x, B.y,
    )
  }
  ctx.closePath()
}

/** One radial light per mass: light toward the upper left, base, then a shade at the far edge. */
function massFill(ctx, cx, cy, r, light, base, shade) {
  const g = ctx.createRadialGradient(cx - r * 0.4, cy - r * 0.45, r * 0.05, cx - r * 0.2, cy - r * 0.2, r * 1.45)
  g.addColorStop(0, light)
  g.addColorStop(0.55, base)
  g.addColorStop(1, shade)
  ctx.fillStyle = g
  ctx.fill()
}

/** Warm rim from behind: clip to the shape, stroke its own path, fading from the top to nothing 40 percent down. */
function rim(ctx, path, top, bottom, color, alpha, lw) {
  withT(ctx, () => {
    path()
    ctx.clip()
    path()
    const g = ctx.createLinearGradient(0, top, 0, top + (bottom - top) * 0.4)
    g.addColorStop(0, color)
    g.addColorStop(1, color + '00')
    ctx.globalAlpha *= alpha
    ctx.strokeStyle = g
    ctx.lineWidth = lw * 2
    ctx.lineJoin = 'round'
    ctx.stroke()
  })
}

/** A C-shaped curl mark. */
function curl(ctx, x, y, r, a, color, lw) {
  ctx.strokeStyle = color
  ctx.lineWidth = lw
  ctx.lineCap = 'round'
  ctx.beginPath()
  ctx.arc(x, y, r, a + 0.75, a + 0.75 + 4.2)
  ctx.stroke()
}

/** Damped spring follower for the choreographer: re-simulates x'' = k (target - x) - c x' from frame f0 to f
 *  (dt = 1/30). target(frame) gives the driving value. Defaults are Oliver's ears and curls (2.2 Hz, damping 0.45). */
export function followSpring(target, f, f0, hz = 2.2, damping = 0.45) {
  const w = TAU * hz
  const k = w * w
  const c = 2 * damping * w
  const dt = 1 / 30
  let x = target(f0)
  let v = 0
  const n = Math.max(0, Math.floor(f - f0))
  for (let i = 1; i <= n; i++) {
    const tg = target(f0 + i)
    v += (k * (tg - x) - c * v) * dt
    x += v * dt
  }
  const frac = f - f0 - n
  if (frac > 0) {
    const tg = target(f)
    const v2 = v + (k * (tg - x) - c * v) * dt * frac
    x += v2 * dt * frac
  }
  return x
}

// ------------------------------------------------------------------------------------------------ the rig
// Units: one world unit = s px. Body space is canvas-oriented (y down), origin on the ice between the skates, so a
// height h above the ice is y = -h. Screen = translate(x, y - bob s) * rotate(rot) * scale(s sqX, s sqY).
function rig(p) {
  const s = p.s
  const sink = clamp(p.sink || 0)
  const ph = (p.stride || 0) * TAU
  const amt = clamp(p.strideAmt || 0)
  const push = Math.sin(ph) * amt // + the right foot pushes, - the left
  const dip = 1 - 0.02 * Math.abs(push)
  const sqY = (p.squash == null ? 1 : p.squash) * dip * (1 - 0.03 * sink)
  const sqX = 1 / Math.sqrt(sqY)
  const dir = clamp(p.dir || 0, -1, 1)
  const side = (p.stickSide == null ? 1 : p.stickSide) < 0 ? -1 : 1
  const sa = p.stickAngle || 0
  const arms = p.arms || 'stick'
  const coil = arms === 'stick' ? side * sa * -0.07 : 0
  const rot = (p.lean || 0) + dir * 0.06 - push * 0.087 + coil
  const ox = p.x
  const oy = p.y - (p.bob || 0) * s
  const cr = Math.cos(rot)
  const sr = Math.sin(rot)
  const R = { s, sqX, sqY, rot, ox, oy, cr, sr, dir, side, sa, arms, push, amt, ph, sink, p }
  R.toScreen = (ux, uy) => {
    const x = ux * s * sqX
    const y = uy * s * sqY
    return { x: ox + x * cr - y * sr, y: oy + x * sr + y * cr }
  }
  R.toBody = (X, Y) => {
    const dx = X - ox
    const dy = Y - oy
    return { x: (dx * cr + dy * sr) / (s * sqX), y: (-dx * sr + dy * cr) / (s * sqY) }
  }
  // head: pivots at the neck, sinks into the shoulders for the "oops"
  R.neck = { x: 0, y: -0.6 }
  R.headDrop = 0.055 * sink
  R.tilt = p.headTilt || 0
  R.headToBody = (hx, hy) => {
    const dx = hx - R.neck.x
    const dy = hy - R.neck.y
    const ct = Math.cos(R.tilt)
    const st = Math.sin(R.tilt)
    return { x: R.neck.x + dx * ct - dy * st, y: R.neck.y + dx * st + dy * ct + R.headDrop }
  }
  // face features slide toward the turn side; the far half narrows
  const turn = clamp(p.turn || 0, -0.85, 0.85)
  R.turn = turn
  // past 0.4 a real three-quarter turn: the features carry on toward the turn and the far half (toward the turn)
  // foreshortens, so a look at a friend reads through the face, not just the pupils (identical up to 0.4, which is
  // above the overshoot of his pass-two turn)
  const ta = Math.min(Math.abs(turn), 0.4)
  const ext = Math.max(0, Math.abs(turn) - 0.4)
  const extK = Math.min(1, ext / 0.3)
  R.turnExt = Math.sign(turn) * ext
  R.fx = (x) => turn * 0.06 + Math.sign(turn) * ext * 0.12
    + x * (x * turn < 0 ? 1 - 0.3 * ta * (1 - extK) + 0.05 * ext : 1 + 0.04 * ta - 0.7 * ext)

  // arms and stick
  const shoulderY = -0.475 - 0.03 * sink
  R.shL = { x: -0.165, y: shoulderY }
  R.shR = { x: 0.165, y: shoulderY }
  const Lb = 0.5 // grip to heel
  const Lt = 0.12 // grip to the butt end
  const swing = sa < 0 ? -sa * 2.0 : -sa * 2.5 // + = blade further out and up on its side
  const base = side > 0 ? 0 : Math.PI
  let grip
  let pawA
  let pawB
  let hv // grip to heel, in units (screen-oriented)
  let Vang
  if (arms === 'up') {
    pawA = { x: -0.3, y: -0.7 }
    pawB = { x: 0.31, y: -0.72 }
    grip = R.toScreen(pawB.x, pawB.y)
    hv = { x: Math.sin(0.4) * Lb, y: -Math.cos(0.4) * Lb } // raised from the right paw, up and slightly out
    Vang = Math.atan2(hv.y, hv.x) - 0.95
  } else {
    let gB
    const sw = arms === 'stick' ? swing : swing * 0.5
    if (arms === 'stick') {
      const up = Math.sin(clamp(sw, 0, Math.PI / 2))
      gB = { x: side * 0.08 * up - side * 0.03 * Math.sin(clamp(-sw, 0, 1.5)), y: -0.4 - 0.07 * up }
    } else if (arms === 'down') {
      gB = { x: side * 0.2, y: -0.31 }
    } else if (arms === 'wave') {
      gB = { x: -0.19, y: -0.33 }
    } else {
      gB = { x: side * 0.19, y: -0.36 }
    }
    grip = R.toScreen(gB.x, gB.y)
    const h = (oy - grip.y) / s - 0.012
    const thR = Math.acos(clamp(h / Lb, -1, 1))
    const th = thR + sw
    hv = { x: side * Math.sin(th) * Lb, y: Math.cos(th) * Lb }
    // through the bottom of the arc the blade slides along the ice instead of going through it
    if (hv.y > h) hv.y = Math.max(0.02, h)
    if (th > thR) Vang = base - side * (th - thR)
    else if (th < -thR) Vang = base + side * (th + thR) * 0.8
    else Vang = base
    const Dn = Math.hypot(hv.x, hv.y)
    const low = R.toBody(grip.x + (hv.x / Dn) * 0.085 * s, grip.y + (hv.y / Dn) * 0.085 * s)
    if (arms === 'stick') {
      // the lower paw belongs to the arm on the blade's side
      if (side > 0) [pawA, pawB] = [gB, low]
      else [pawA, pawB] = [low, gB]
    } else if (arms === 'down') {
      pawA = { x: -side * 0.2, y: -0.31 }
      pawB = gB
      if (side < 0) [pawA, pawB] = [pawB, pawA]
    } else if (arms === 'wave') {
      pawA = gB
      pawB = { x: 0.3, y: -0.72 }
    } else {
      pawA = { x: -side * 0.17, y: -0.38 }
      pawB = gB
      if (side < 0) [pawA, pawB] = [pawB, pawA]
    }
  }
  // armUp 0..1 (with arms 'stick'): the free paw rises into a wave (phase p.wave) while the lower paw keeps the stick,
  // so a goodbye blends in from the stick pose with no pop
  const armUp = arms === 'stick' ? clamp(p.armUp || 0) : 0
  if (armUp > 0) {
    const wv = p.wave || 0
    const up = { x: -side * (0.3 + 0.035 * Math.sin(wv)), y: -0.72 - 0.015 * Math.cos(wv) }
    const k = side > 0 ? 'pawA' : 'pawB'
    const free = k === 'pawA' ? pawA : pawB
    const moved = { x: free.x + (up.x - free.x) * armUp, y: free.y + (up.y - free.y) * armUp }
    if (k === 'pawA') pawA = moved
    else pawB = moved
  }
  const Dl = Math.hypot(hv.x, hv.y)
  const D = { x: hv.x / Dl, y: hv.y / Dl }
  const V = { x: Math.cos(Vang), y: Math.sin(Vang) }
  const heel = { x: grip.x + hv.x * s, y: grip.y + hv.y * s }
  const butt = { x: grip.x - D.x * Lt * s, y: grip.y - D.y * Lt * s }
  R.stick = { grip, D, V, Vang, heel, butt, side }
  R.blade = { x: heel.x + V.x * 0.095 * s, y: heel.y + V.y * 0.095 * s }
  // which paw is on screen left (A) and right (B), for the arms
  R.pawA = pawA
  R.pawB = pawB
  return R
}

// ------------------------------------------------------------------------------------------------ anchors
export function noseTip(pose) {
  const R = rig(pose)
  const h = R.headToBody(R.fx(0), -0.672)
  return R.toScreen(h.x, h.y)
}
export function chinPoint(pose) {
  const R = rig(pose)
  const h = R.headToBody(R.fx(0) * 0.6, -0.565)
  return R.toScreen(h.x, h.y)
}
export function bladePoint(pose) {
  return { ...rig(pose).blade }
}

// ------------------------------------------------------------------------------------------------ parts
function curlPhase(p) {
  return (p.curl || 0) * 0.45 + (p.ear || 0) * 0.6 + ((p.squash == null ? 1 : p.squash) - 1) * 1.5
}

function drawTail(ctx, R) {
  const p = R.p
  const wag = Math.sin(p.tail || 0)
  const trail = clamp(1 - R.dir * 3.2, -1, 1)
  const x = trail * 0.19 + wag * 0.05
  const y = -0.25 + 0.015 * Math.abs(Math.cos(p.tail || 0))
  const a = wag * 0.35 + trail * 0.4
  withT(ctx, () => {
    ctx.translate(x, y)
    ctx.rotate(a)
    const path = () => curlyPath(ctx, ellipsePts(0, -0.02, 0.055, 0.06, 48), 7, 0.014, curlPhase(p) * 0.3, null, 31)
    path()
    massFill(ctx, 0, -0.02, 0.07, C.sheen, C.black, C.shade)
    // white tip
    withT(ctx, () => {
      path()
      ctx.clip()
      curlyPath(ctx, ellipsePts(0.0, -0.085, 0.05, 0.04, 40), 5, 0.012, 0, null, 33)
      ctx.fillStyle = C.white
      ctx.fill()
    })
    rim(ctx, path, -0.09, 0.04, C.rimB, 0.5, 0.012)
  })
}

function drawLegsAndSkates(ctx, R) {
  // hind legs from the hips (body space) to the boots (on the ice, unrotated)
  const p = R.p
  const s = R.s
  const feet = []
  for (const sd of [-1, 1]) {
    const pushK = Math.max(0, sd * Math.sin(R.ph)) * R.amt // this foot's push
    const fx = sd * 0.085 + sd * 0.1 * pushK + R.dir * 0.02
    const lift = 0.035 * pushK * pushK
    // toe direction: splayed when facing us, both toward travel when moving
    let f = clamp(R.dir * 3 + sd * 0.7, -1, 1)
    f = sgn(f) * (0.42 + 0.58 * Math.abs(f))
    feet.push({ sd, x: fx, lift, f, tilt: -sgn(f) * 0.25 * pushK })
  }
  const hipY = -0.16
  for (const ft of feet) {
    const hip = R.toScreen(ft.sd * 0.085, hipY)
    const bx = R.ox + ft.x * s
    const by = R.oy - (0.075 + ft.lift) * s
    ctx.lineCap = 'round'
    ctx.strokeStyle = C.whiteShade
    ctx.lineWidth = 0.1 * s
    ctx.beginPath()
    ctx.moveTo(hip.x, hip.y)
    ctx.lineTo(bx, by)
    ctx.stroke()
    ctx.strokeStyle = C.white
    ctx.lineWidth = 0.088 * s
    ctx.beginPath()
    ctx.moveTo(hip.x, hip.y)
    ctx.lineTo(bx, by)
    ctx.stroke()
  }
  for (const ft of feet) {
    withT(ctx, () => {
      ctx.translate(R.ox + ft.x * s, R.oy - ft.lift * s)
      ctx.rotate(ft.tilt)
      ctx.scale(ft.f, 1)
      drawSkate(ctx, 0, 0, 0.16 * s, 0)
    })
  }
}

function bodyPts() {
  // a bean: rounder and a touch wider at the belly, from 0.10 to 0.54 above the ice
  return ellipsePts(0, -0.32, 0.2, 0.22, 96, (x, y) => [x * (1 + 0.07 * Math.max(0, y)) * (1 - 0.05 * Math.max(0, -y)), y])
}

function drawBody(ctx, R) {
  const p = R.p
  const ph = curlPhase(p)
  const sideMask = (x, y) => 0.35 + 0.65 * clamp((Math.abs(x) - 0.05) / 0.1)
  const path = () => curlyPath(ctx, bodyPts(), 20, 0.016, ph * 0.5, sideMask, 11)
  path()
  massFill(ctx, -0.02, -0.34, 0.26, C.sheen, C.black, C.shade)
  // white bib and belly meeting the black in a scalloped edge
  const bx = R.turn * 0.03
  withT(ctx, () => {
    path()
    ctx.clip()
    curlyPath(ctx, ellipsePts(bx, -0.27, 0.15, 0.25, 80), 16, 0.016, 0.3 + ph * 0.3, null, 12)
    massFill(ctx, bx - 0.02, -0.33, 0.24, '#fbf9f4', C.white, C.whiteShade)
    // curl marks: a few on the white, two on the black
    const lw = 0.0065
    curl(ctx, bx - 0.06, -0.26, 0.018, 0.4, C.curlW, lw)
    curl(ctx, bx + 0.07, -0.2, 0.016, 2.8, C.curlW, lw)
    curl(ctx, bx - 0.02, -0.16, 0.017, 1.2, C.curlW, lw)
    curl(ctx, bx + 0.04, -0.31, 0.015, -0.6, C.curlW, lw)
    curl(ctx, bx - 0.09, -0.15, 0.014, 2.2, C.curlW, lw)
    curl(ctx, -0.17, -0.3, 0.016, 0.2, C.curlB, lw)
    curl(ctx, 0.17, -0.25, 0.016, 3.0, C.curlB, lw)
  })
  rim(ctx, path, -0.56, -0.1, C.rimB, 0.4, 0.009)
}

function drawBandana(ctx, R) {
  const p = R.p
  const s = R.s
  const y0 = -0.575
  const w = 0.36
  const h = 0.18
  const cx = R.turn * 0.025
  const tipX = cx - R.dir * 0.03 + (p.ear || 0) * 0.05
  const path = () => {
    ctx.beginPath()
    ctx.moveTo(cx - w / 2, y0)
    ctx.quadraticCurveTo(cx, y0 + h * 0.14, cx + w / 2, y0)
    ctx.quadraticCurveTo(cx + w * 0.22, y0 + h * 0.55, tipX + 0.03, y0 + h * 0.9)
    ctx.quadraticCurveTo(tipX, y0 + h * 1.04, tipX - 0.03, y0 + h * 0.9)
    ctx.quadraticCurveTo(cx - w * 0.22, y0 + h * 0.55, cx - w / 2, y0)
    ctx.closePath()
  }
  path()
  const g = ctx.createLinearGradient(0, y0, 0, y0 + h)
  g.addColorStop(0, C.green)
  g.addColorStop(1, C.greenShade)
  ctx.fillStyle = g
  ctx.fill()
  ctx.strokeStyle = g
  ctx.lineJoin = 'round'
  ctx.lineWidth = 0.016
  ctx.stroke()
  // a soft fold under the knot line
  withT(ctx, () => {
    path()
    ctx.clip()
    ctx.strokeStyle = C.greenShade
    ctx.lineWidth = 0.012
    ctx.beginPath()
    ctx.moveTo(cx - w / 2, y0 + 0.02)
    ctx.quadraticCurveTo(cx, y0 + h * 0.14 + 0.025, cx + w / 2, y0 + 0.02)
    ctx.stroke()
  })
  rim(ctx, path, y0, y0 + h, '#ffd9a0', 0.25, 0.007)
  // the name, set in px so small canvas font sizes stay crisp
  withT(ctx, () => {
    ctx.translate(cx + (tipX - cx) * 0.2, y0 + h * 0.3)
    ctx.rotate((tipX - cx) * 0.8)
    ctx.scale(1 / s, 1 / s)
    ctx.fillStyle = C.letter
    ctx.font = `700 ${(h * 0.29 * s).toFixed(1)}px "Arial Rounded MT Bold", "Avenir Next Rounded", "Avenir Next", Helvetica, sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText('Oliver', 0, 0)
  })
}

function earPts(len, wTop, wMid, wBot) {
  // hanging down from (0, 0): narrow at the root, fuller toward a round bottom
  const pts = []
  const n = 70
  for (let i = 0; i < n; i++) {
    const t = (i / n) * TAU
    const c = Math.cos(t)
    const sn = Math.sin(t)
    const v = (1 - c) / 2 // 0 at the top (t = 0?) -> use a param down the ear
    pts.push([sn, v])
  }
  // map unit pts to the ear: v 0..1 down the ear, sn -1..1 across
  return pts.map(([u, v]) => {
    const wv = v < 0.55 ? wTop + (wMid - wTop) * Math.sin((v / 0.55) * Math.PI * 0.5) : wMid + (wBot - wMid) * ((v - 0.55) / 0.45)
    return [u * wv * 0.5, -0.02 + v * len]
  })
}

function drawEar(ctx, R, sd) {
  const p = R.p
  const earUp = clamp(p.earUp || 0, -1, 1)
  const hang = (R.rot + R.tilt) * 0.6
  const swing = (p.ear || 0) - R.dir * 0.22 + hang
  const flare = sd * (0.08 + 0.3 * Math.max(0, earUp) + 0.03 * Math.min(0, earUp))
  let ang = swing + flare
  // an ear never swings in across the face: past a little, it swings back behind the head instead (shorter)
  let back = 0
  if (-sd * ang > 0.02) {
    back = Math.min(1, -sd * ang - 0.02)
    ang = -sd * 0.02 - sd * back * 0.2
  }
  const nearFar = R.turn * sd > 0 ? 0.02 * Math.abs(R.turn) : -0.03 * Math.abs(R.turn)
  const ax = sd * (0.235 + nearFar) + R.turn * 0.02
  const ay = -0.89 - 0.02 * Math.max(0, earUp)
  const len = 0.45 * (1 - 0.12 * Math.max(0, earUp)) * (1 - 0.3 * back)
  const ph = curlPhase(p) * (1 + 0.2 * sd)
  const base = ctx.getTransform()
  withT(ctx, () => {
    ctx.translate(ax, ay)
    ctx.rotate(-ang)
    // follow-through: the bottom lags the root a little more
    const lag = clamp(-(p.ear || 0) * 0.25 - R.dir * 0.05, -0.12, 0.12)
    ctx.transform(1, 0, lag, 1, 0, 0)
    const pts = earPts(len, 0.09, 0.158, 0.15)
    const path = () => curlyPath(ctx, pts, 14, 0.019, ph * 0.5, (x, y) => (y < 0.06 ? 0 : 1), 20 + sd)
    // a darker contact edge where the ear hangs over the head and shoulders (never against the sky)
    withT(ctx, () => {
      ctx.save()
      ctx.setTransform(base)
      headPath(ctx, R)
      ctx.restore()
      ctx.clip()
      path()
      const g = ctx.createLinearGradient(0, 0, 0, len * 0.3)
      g.addColorStop(0, C.shade + '00')
      g.addColorStop(1, C.shade)
      ctx.strokeStyle = g
      ctx.lineWidth = 0.016
      ctx.lineJoin = 'round'
      ctx.stroke()
    })
    path()
    massFill(ctx, -0.02, len * 0.38, len * 0.55, C.sheen, C.black, C.shade)
    withT(ctx, () => {
      path()
      ctx.clip()
      const lw = 0.0065
      curl(ctx, -0.025 * sd, len * 0.32, 0.019, 0.3 * sd, C.curlB, lw)
      curl(ctx, 0.03 * sd, len * 0.52, 0.018, 2.6, C.curlB, lw)
      curl(ctx, -0.02 * sd, len * 0.72, 0.018, 1.0, C.curlB, lw)
      curl(ctx, 0.035 * sd, len * 0.86, 0.015, -0.5, C.curlB, lw)
    })
    // warm rim down the outer edge (the root sits inside the head's silhouette, so no rim across the top)
    withT(ctx, () => {
      path()
      ctx.clip()
      path()
      const g = ctx.createLinearGradient(sd * 0.02, len * 0.1, sd * 0.1, len * 0.02)
      g.addColorStop(0, C.rimB + '00')
      g.addColorStop(1, C.rimB)
      ctx.globalAlpha *= 0.45
      ctx.strokeStyle = g
      ctx.lineWidth = 0.02
      ctx.stroke()
    })
  })
}

function headPts() {
  // a wide soft dome with chubby cheeks; chin at 0.57, top of the skull at 1.0
  return ellipsePts(0, -0.785, 0.25, 0.215, 110, (x, y) => [x * (1 + 0.06 * Math.max(0, y)), y * (y > 0 ? 1 - 0.06 * y * y : 1)])
}

function headPath(ctx, R) {
  const ph = curlPhase(R.p)
  const crownMask = (x, y) => clamp((-0.72 - y) / 0.08) * (0.55 + 0.45 * clamp(1 - Math.abs(x) / 0.3))
  curlyPath(ctx, headPts(), 26, 0.026, 0.15 + ph * 0.35, crownMask, 3)
  // the shoulders under the ears count too, for the ears' contact edge
  ctx.rect(-0.2, -0.6, 0.4, 0.5)
}

function drawHead(ctx, R) {
  const p = R.p
  const ph = curlPhase(p)
  const fx = R.fx
  const turn = R.turn
  // crown curls: across the top and the sides only, never the face
  const crownMask = (x, y) => clamp((-0.72 - y) / 0.08) * (0.55 + 0.45 * clamp(1 - Math.abs(x) / 0.3))
  const headPath = () => curlyPath(ctx, headPts(), 26, 0.026, 0.15 + ph * 0.35, crownMask, 3)
  const tuftPath = () => curlyPath(ctx, ellipsePts(-0.01 + turn * 0.02, -0.975, 0.085, 0.045, 48), 7, 0.022, 0.1 + ph * 0.4, (x, y) => (y < -0.965 ? 1 : 0.3), 5)
  tuftPath()
  massFill(ctx, -0.04, -1.0, 0.12, C.sheen, C.black, C.shade)
  rim(ctx, tuftPath, -1.04, -0.95, C.rimB, 0.42, 0.0075)
  headPath()
  massFill(ctx, -0.03, -0.81, 0.3, C.sheen, C.black, C.shade)
  // crown curl marks
  withT(ctx, () => {
    headPath()
    ctx.clip()
    const lw = 0.0065
    curl(ctx, -0.15, -0.9, 0.02, 0.2, C.curlB, lw)
    curl(ctx, 0.12, -0.93, 0.018, 2.9, C.curlB, lw)
    curl(ctx, -0.07, -0.96, 0.016, 1.6, C.curlB, lw)
    curl(ctx, 0.2, -0.83, 0.017, 3.6, C.curlB, lw)
    curl(ctx, -0.21, -0.8, 0.016, -0.3, C.curlB, lw)
  })
  rim(ctx, headPath, -1.02, -0.57, C.rimB, 0.42, 0.0075)

  withT(ctx, () => {
    headPath()
    ctx.clip()
    // eye rings: soft charcoal-blue pads so the eyes never sink into the black
    const er = 0.0575
    for (const sd of [-1, 1]) {
      const sc = sd * turn < 0 ? 1 - 0.12 * Math.min(Math.abs(turn), 0.4) * (1 - Math.min(1, Math.max(0, Math.abs(turn) - 0.4) / 0.3)) : 1 - 0.5 * Math.max(0, Math.abs(turn) - 0.4)
      ctx.fillStyle = C.ring
      ellipsePath(ctx, fx(sd * 0.105), -0.762, er * 0.86 * 1.24 * sc, er * 1.2)
      ctx.fill()
    }
    // the white blaze: a soft hourglass from the forehead into the muzzle
    const bz = [
      [0, -0.927], [0.019, -0.922], [0.026, -0.9], [0.029, -0.855], [0.05, -0.8], [0.066, -0.755],
      [0.09, -0.7], [0, -0.66], [-0.09, -0.7], [-0.066, -0.755], [-0.05, -0.8], [-0.029, -0.855],
      [-0.026, -0.9], [-0.019, -0.922],
    ].map(([x, y]) => [fx(x), y])
    blob(ctx, bz)
    massFill(ctx, fx(-0.02), -0.84, 0.14, '#fbf9f4', C.white, '#dcdfe8')
    // muzzle: two chubby puffs and a chin
    const mz = () => {
      ctx.beginPath()
      ctx.ellipse(fx(-0.075), -0.655, 0.1 * (turn < 0 ? 1 - 0.25 * -turn : 1), 0.078, 0, 0, TAU)
      ctx.ellipse(fx(0.075), -0.655, 0.1 * (turn > 0 ? 1 - 0.25 * turn : 1), 0.078, 0, 0, TAU)
      ctx.moveTo(fx(0.07), -0.6)
      ctx.ellipse(fx(0), -0.61, 0.07, 0.05, 0, 0, TAU)
    }
    mz()
    const g = ctx.createRadialGradient(fx(-0.05), -0.7, 0.01, fx(0), -0.65, 0.2)
    g.addColorStop(0, '#f8f5ef')
    g.addColorStop(0.6, C.muzzle)
    g.addColorStop(1, '#d3d6e0')
    ctx.fillStyle = g
    ctx.fill('nonzero')
  })

  // freckles: his senior salt-and-pepper
  ctx.fillStyle = C.freckle
  for (const [x, y, r] of [
    [-0.058, -0.672, 0.0072], [-0.088, -0.66, 0.0066], [-0.07, -0.643, 0.0062], [-0.106, -0.642, 0.0058],
    [0.06, -0.668, 0.0072], [0.09, -0.654, 0.0064], [0.074, -0.638, 0.006],
  ]) {
    ellipsePath(ctx, fx(x), y, r, r)
    ctx.fill()
  }

  // cheeks on the white
  const happy = clamp(p.happy || 0)
  drawCheek(ctx, fx(-0.15), -0.695 - 0.01 * happy, 0.05, 0.3 + 0.08 * happy)
  drawCheek(ctx, fx(0.15), -0.695 - 0.01 * happy, 0.05, 0.3 + 0.08 * happy)

  // eyes
  const eo = {
    blink: p.blink || 0,
    happy,
    lookX: p.lookX || 0,
    lookY: (p.lookY || 0) * 1.7, // a look up or down moves the highlights well clear (lookY is only used late)
    sparkle: p.sparkle == null ? 1 : p.sparkle,
  }
  for (const sd of [-1, 1]) {
    const sc = sd * turn < 0 ? 1 - 0.1 * Math.min(Math.abs(turn), 0.4) * (1 - Math.min(1, Math.max(0, Math.abs(turn) - 0.4) / 0.3)) : 1
    const far = sd * turn > 0 ? 1 - 0.55 * Math.max(0, Math.abs(turn) - 0.4) : 1
    if (far === 1 && !R.turnExt) {
      eyeO(ctx, fx(sd * 0.105), -0.76, 0.0575 * sc, eo)
      continue
    }
    withT(ctx, () => {
      // the far eye foreshortens (narrower, not smaller) in a three-quarter turn
      const ex = fx(sd * 0.105)
      ctx.translate(ex, -0.76)
      ctx.scale(far, 1)
      eyeO(ctx, 0, 0, 0.0575 * sc, { ...eo, lookX: clamp(eo.lookX + (R.turnExt || 0) * 0.8, -1, 1) + (R.turnExt || 0) * 1.6 })
    })
  }

  drawMouth(ctx, R)

  // nose: a rounded, slightly heart-topped oval with one shine dot
  const nx = fx(0)
  ctx.beginPath()
  ctx.moveTo(nx, -0.692)
  ctx.bezierCurveTo(nx + 0.03, -0.7, nx + 0.05, -0.694, nx + 0.046, -0.67)
  ctx.bezierCurveTo(nx + 0.042, -0.648, nx + 0.016, -0.636, nx, -0.635)
  ctx.bezierCurveTo(nx - 0.016, -0.636, nx - 0.042, -0.648, nx - 0.046, -0.67)
  ctx.bezierCurveTo(nx - 0.05, -0.694, nx - 0.03, -0.7, nx, -0.692)
  ctx.closePath()
  ctx.fillStyle = C.nose
  ctx.fill()
  ctx.fillStyle = C.noseShine
  ellipsePath(ctx, nx - 0.019, -0.681, 0.011, 0.0065, -0.2)
  ctx.fill()
}

/** The kit eye with a partial happy squint drawn as the cheek pushing up from below, then a crossfade to the arc.
 *  The kit's own partial squint fades the open eye to 40-70 percent, which shows as a hollow grey ring on his
 *  black fur, so here the open eye never drops below 0.85 until the lower lid has nearly closed it. */
function eyeO(ctx, x, y, r, o) {
  const h = clamp(o.happy || 0)
  if (h <= 0.001 || h >= 0.999 || (o.blink || 0) > 0.94) {
    drawEye(ctx, x, y, r, o)
    return
  }
  const arcA = smooth(0.6, 0.97, h)
  withT(ctx, () => {
    ctx.globalAlpha *= 1 - 0.15 * smooth(0, 0.6, h) - 0.85 * smooth(0.75, 0.97, h)
    // lower lid: everything above a wide circle that rises from below the eye
    const cy = y + r * (2.05 - 1.3 * h)
    ctx.beginPath()
    ctx.rect(x - r * 2, y - r * 2, r * 4, r * 4)
    ctx.arc(x, cy, r * 1.25, 0, TAU, true)
    ctx.clip('evenodd')
    drawEye(ctx, x, y, r, { ...o, happy: 0 })
  })
  if (arcA > 0) {
    withT(ctx, () => {
      ctx.globalAlpha *= arcA
      drawEye(ctx, x, y, r, { ...o, happy: 1 })
    })
  }
}

function blob(ctx, pts) {
  // a smooth closed curve through the points (Catmull-Rom)
  const n = pts.length
  ctx.beginPath()
  ctx.moveTo(pts[0][0], pts[0][1])
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n]
    const p1 = pts[i]
    const p2 = pts[(i + 1) % n]
    const p3 = pts[(i + 2) % n]
    ctx.bezierCurveTo(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6, p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, p2[0], p2[1])
  }
  ctx.closePath()
}

function drawMouth(ctx, R) {
  const p = R.p
  const fx = R.fx
  const m = p.mouth || 'smile'
  const x0 = fx(0)
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.strokeStyle = C.mouthLine
  ctx.lineWidth = 0.0075
  // philtrum
  ctx.beginPath()
  ctx.moveTo(x0, -0.638)
  ctx.lineTo(x0, m === 'o' ? -0.622 : -0.618)
  ctx.stroke()
  if (m === 'o') {
    ctx.fillStyle = C.mouthIn
    ellipsePath(ctx, x0, -0.598, 0.025, 0.029)
    ctx.fill()
    ctx.fillStyle = C.tongue
    ellipsePath(ctx, x0, -0.582, 0.014, 0.009)
    ctx.fill()
  } else if (m === 'open') {
    const w = 0.075
    ctx.beginPath()
    ctx.moveTo(x0 - w, -0.632)
    ctx.quadraticCurveTo(x0, -0.612, x0 + w, -0.632)
    ctx.bezierCurveTo(x0 + w * 0.8, -0.565, x0 - w * 0.8, -0.565, x0 - w, -0.632)
    ctx.closePath()
    ctx.fillStyle = C.mouthIn
    ctx.fill()
    withT(ctx, () => {
      ctx.clip()
      ctx.fillStyle = C.tongue
      ellipsePath(ctx, x0, -0.575, 0.045, 0.03)
      ctx.fill()
      ctx.strokeStyle = C.tongueDark
      ctx.lineWidth = 0.006
      ctx.beginPath()
      ctx.moveTo(x0, -0.6)
      ctx.lineTo(x0, -0.578)
      ctx.stroke()
    })
    ctx.strokeStyle = C.mouthLine
    ctx.beginPath()
    ctx.moveTo(x0 - w - 0.008, -0.638)
    ctx.quadraticCurveTo(x0 - w, -0.632, x0 - w + 0.004, -0.628)
    ctx.moveTo(x0 + w + 0.008, -0.638)
    ctx.quadraticCurveTo(x0 + w, -0.632, x0 + w - 0.004, -0.628)
    ctx.stroke()
  } else {
    // a soft "w"; the grin is wider with lifted corners
    const grin = m === 'grin'
    const w = grin ? 0.095 : 0.075
    const d = grin ? 0.03 : 0.02
    ctx.beginPath()
    ctx.moveTo(x0 - w, -0.628 - (grin ? 0.014 : 0.004))
    ctx.quadraticCurveTo(x0 - w * 0.55, -0.618 + d, x0, -0.618)
    ctx.quadraticCurveTo(x0 + w * 0.55, -0.618 + d, x0 + w, -0.628 - (grin ? 0.014 : 0.004))
    ctx.stroke()
  }
}

function drawStick(ctx, R) {
  const s = R.s
  const { grip, D, Vang, heel, butt, side } = R.stick
  const t = 0.03 * s
  // shaft
  ctx.lineCap = 'round'
  ctx.strokeStyle = C.shaft
  ctx.lineWidth = t
  ctx.beginPath()
  ctx.moveTo(butt.x, butt.y)
  ctx.lineTo(heel.x, heel.y)
  ctx.stroke()
  // shade stripe on the far side of the shaft
  const nx = -D.y
  const ny = D.x
  ctx.strokeStyle = C.shaftShade
  ctx.lineWidth = t * 0.35
  ctx.beginPath()
  ctx.moveTo(butt.x + nx * t * 0.3, butt.y + ny * t * 0.3)
  ctx.lineTo(heel.x + nx * t * 0.3, heel.y + ny * t * 0.3)
  ctx.stroke()
  // butt-end tape
  ctx.strokeStyle = C.tape
  ctx.lineWidth = t * 1.05
  ctx.beginPath()
  ctx.moveTo(butt.x, butt.y)
  ctx.lineTo(butt.x + D.x * 0.03 * s, butt.y + D.y * 0.03 * s)
  ctx.stroke()
  // blade: cream tape, rounded, the toe curling up a touch
  withT(ctx, () => {
    ctx.translate(heel.x, heel.y)
    ctx.rotate(Vang)
    if (side < 0) ctx.scale(1, -1)
    const L = 0.19 * s
    const hgt = 0.042 * s
    ctx.beginPath()
    ctx.moveTo(-0.01 * s, -hgt)
    ctx.lineTo(L - hgt * 0.6, -hgt * 1.05)
    ctx.quadraticCurveTo(L + hgt * 0.15, -hgt * 1.15, L, -hgt * 0.35)
    ctx.quadraticCurveTo(L - hgt * 0.1, 0, L - hgt * 0.6, 0)
    ctx.lineTo(0, 0)
    ctx.quadraticCurveTo(-0.02 * s, 0, -0.018 * s, -hgt * 0.5)
    ctx.closePath()
    ctx.fillStyle = C.tape
    ctx.fill()
    ctx.strokeStyle = C.tapeLine
    ctx.lineWidth = 0.006 * s
    ctx.beginPath()
    for (const u of [0.35, 0.6, 0.85]) {
      ctx.moveTo(L * u, -hgt * 0.88)
      ctx.lineTo(L * u - hgt * 0.25, -hgt * 0.12)
    }
    ctx.stroke()
  })
}

function drawArms(ctx, R) {
  const parts = [
    [R.shL, R.pawA],
    [R.shR, R.pawB],
  ]
  const paws = []
  for (const [sh, pw] of parts) {
    // a short sausage with a soft elbow bend
    const mx = (sh.x + pw.x) / 2 + sgn(sh.x) * 0.03
    const my = (sh.y + pw.y) / 2 + 0.01
    for (const [col, lw] of [[C.whiteShade, 0.092], [C.white, 0.08]]) {
      ctx.strokeStyle = col
      ctx.lineWidth = lw
      ctx.lineCap = 'round'
      ctx.beginPath()
      ctx.moveTo(sh.x, sh.y)
      ctx.quadraticCurveTo(mx, my, pw.x, pw.y)
      ctx.stroke()
    }
    paws.push({ pw, sh })
  }
  for (const { pw, sh } of paws) {
    // black ticking on the forearm, like his real legs
    ctx.fillStyle = C.freckle
    const ax = pw.x + (sh.x - pw.x) * 0.45
    const ay = pw.y + (sh.y - pw.y) * 0.45
    ellipsePath(ctx, ax - 0.012, ay, 0.0065, 0.0065)
    ctx.fill()
    ellipsePath(ctx, ax + 0.01, ay + 0.02, 0.0055, 0.0055)
    ctx.fill()
    // mitten paw
    ellipsePath(ctx, pw.x, pw.y, 0.054, 0.05)
    ctx.fillStyle = C.whiteShade
    ctx.fill()
    ellipsePath(ctx, pw.x, pw.y - 0.002, 0.048, 0.044)
    const g = ctx.createRadialGradient(pw.x - 0.02, pw.y - 0.02, 0.004, pw.x, pw.y, 0.06)
    g.addColorStop(0, '#fbf9f4')
    g.addColorStop(1, '#dfe2ea')
    ctx.fillStyle = g
    ctx.fill()
  }
}

// ------------------------------------------------------------------------------------------------ draw
export function drawOliver(ctx, pose) {
  const p = pose
  const R = rig(p)
  const s = R.s
  withT(ctx, () => {
    // contact shadow, shrinking and fading on a hop
    const lift = Math.max(0, p.bob || 0)
    const k = 1 / (1 + lift * 6)
    contactShadow(ctx, p.x, p.y, 0.3 * s * (0.6 + 0.4 * k), 0.055 * s * (0.6 + 0.4 * k), 0.35 * k)

    drawLegsAndSkates(ctx, R)

    const bodyFrame = (fn) =>
      withT(ctx, () => {
        ctx.translate(R.ox, R.oy)
        ctx.rotate(R.rot)
        ctx.scale(s * R.sqX, s * R.sqY)
        fn()
      })
    const headFrame = (fn) =>
      bodyFrame(() => {
        ctx.translate(R.neck.x, R.neck.y + R.headDrop)
        ctx.rotate(R.tilt)
        ctx.translate(-R.neck.x, -R.neck.y)
        fn()
      })

    bodyFrame(() => {
      drawTail(ctx, R)
      drawBody(ctx, R)
      drawBandana(ctx, R)
    })
    headFrame(() => {
      drawHead(ctx, R)
      drawEar(ctx, R, -1)
      drawEar(ctx, R, 1)
    })
    drawStick(ctx, R)
    bodyFrame(() => drawArms(ctx, R))
  })
}

// ------------------------------------------------------------------------------------------------ sheet
export function sheet(ctx, W, H, arg) {
  const arg2 = (arg || '').split(':')[1] || 'stick'
  if ((arg || '').startsWith('big')) {
    drawOliver(ctx, { x: W * 0.3, y: H * 0.95, s: H * 0.86 })
    drawOliver(ctx, { x: W * 0.75, y: H * 0.95, s: H * 0.86, headTilt: -0.33, happy: 1, mouth: 'grin', turn: -0.3, tail: 1, arms: arg2 })
    return
  }
  if (arg === 'arms') {
    const list = [{ arms: 'down' }, { arms: 'wave', happy: 1, mouth: 'grin' }, { arms: 'forward', lookY: 0.5 }, { turn: -0.5, lookX: -0.6 },
      { turn: 0.5, lookX: 0.6, mouth: 'grin' }, { bob: 0.12, squash: 1.15, arms: 'up', mouth: 'open' }, { squash: 0.85, curl: 1, ear: 0.3 }, { dir: -0.8, lean: -0.15, stickSide: -1, ear: 0.3 }]
    list.forEach((ps, i) => drawOliver(ctx, { x: W * (0.07 + i * 0.122), y: H * 0.8, s: H * 0.55, ...ps }))
    return
  }
  if (arg === 'strip') {
    // continuity checks: the swing from wind-up to follow-through, a stride cycle, and the timing
    const sw = [-0.8, -0.6, -0.4, -0.2, 0, 0.15, 0.3, 0.45, 0.6]
    sw.forEach((a, i) => drawOliver(ctx, { x: W * (0.06 + i * 0.11), y: H * 0.45, s: H * 0.3, stickAngle: a, stickSide: -1 }))
    for (let i = 0; i < 9; i++) drawOliver(ctx, { x: W * (0.06 + i * 0.11), y: H * 0.92, s: H * 0.3, dir: 0.5, stride: i / 8, strideAmt: 1, lean: 0.1, tail: i })
    const t0 = performance.now()
    for (let i = 0; i < 100; i++) drawOliver(ctx, { x: -5000, y: -5000, s: 900, stride: i / 10, strideAmt: 1, ear: 0.2 })
    const ms = (performance.now() - t0) / 100
    ctx.fillStyle = '#fff'
    ctx.font = '600 28px Helvetica'
    ctx.fillText(`${ms.toFixed(2)} ms per draw at 900 px`, 30, 40)
    return
  }
  const cols = 6
  const cw = W / cols
  const s = H * 0.3
  const rows = [H * 0.43, H * 0.9]
  const poses = [
    ['neutral', {}],
    ['mid-push', { dir: 0.7, stride: 0.25, strideAmt: 1, lean: 0.12, ear: -0.2, tail: 1.2 }],
    ['glide (carve)', { dir: 0.6, lean: 0.1, ear: -0.15, tail: 2, stickSide: 1 }],
    ['head tilt', { headTilt: -0.33, ear: 0.12, lookX: -0.2 }],
    ['blink', { blink: 1, headTilt: 0.05 }],
    ['happy squint', { happy: 1, mouth: 'grin', tail: 0.8 }],
    ['cheer', { arms: 'up', mouth: 'open', happy: 1, bob: 0.1, squash: 1.06, earUp: 0.6, tail: 1.5 }],
    ['big wind-up', { stickAngle: -0.8, squash: 0.9, happy: 0.3, mouth: 'grin', headTilt: 0.08, turn: 0.3, lookX: 0.6, stickSide: -1 }],
    ['the slap', { stickAngle: 0.6, lean: 0.08, mouth: 'grin', turn: 0.3, lookX: 0.8, ear: -0.25, stickSide: -1 }],
    ['"oops"', { earUp: 1, mouth: 'o', sink: 1, lookX: 0.7, turn: 0.25, sparkle: 1.15 }],
    ['sheepish squint', { happy: 0.75, mouth: 'smile', sink: 0.5, headTilt: -0.12, earUp: -0.3 }],
  ]
  ctx.textAlign = 'center'
  poses.forEach(([label, ps], i) => {
    const r = Math.floor(i / cols)
    const c = i % cols
    const x = cw * (c + 0.5)
    const y = rows[r]
    drawOliver(ctx, { x, y, s, ...ps })
    ctx.fillStyle = r === 0 ? '#e6eef8' : '#1b3150'
    ctx.font = `600 ${Math.round(H * 0.026)}px "Avenir Next", Helvetica, sans-serif`
    ctx.fillText(label, x, y + H * 0.045)
  })
  // the readability check: a solid silhouette at 120 px tall, and the colour version at 150 px
  const x = cw * 5.5
  const y = rows[1]
  const off = document.createElement('canvas')
  off.width = 220
  off.height = 200
  const o = off.getContext('2d')
  drawOliver(o, { x: 110, y: 180, s: 120 })
  o.globalCompositeOperation = 'source-in'
  o.fillStyle = '#000'
  o.fillRect(0, 0, 220, 200)
  ctx.drawImage(off, x - 160, y - 180)
  drawOliver(ctx, { x: x + 70, y, s: 150, sparkle: 1.4 })
  ctx.fillStyle = '#1b3150'
  ctx.fillText('120 px / 150 px', x, y + H * 0.045)
}
