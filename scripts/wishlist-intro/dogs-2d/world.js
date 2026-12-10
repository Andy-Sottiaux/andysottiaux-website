// The set: a moonlit night sky, popcorn firs hung with warm string lights, soft snowbanks, the frozen pond and its
// reflections, and three tiers of falling snow. Everything is placed in world units and drawn through project(), so
// the camera's truck, ease-in and look-down give parallax for free. Every frame is a pure function of (f, view).
//
// Exports (CONTRACT.md): lightsOn, drawBackground, drawForeground, sheet. Extras: nominalView (the camera this set
// was laid out for), STAR_TREE (the star's world position), TREES (the six lit trees, in lighting order).
import { TAU, clamp, ease, ellipsePath, glow, invLerp, lerp, project, rng, smooth, withT } from './lib/kit.js'

// ------------------------------------------------------------------------------------------------ palette
const C = {
  sky: ['#0e1a2a', '#15233f', '#22385c', '#35587c'],
  haze: 'rgba(74, 113, 147, 0.3)',
  star: '255, 244, 214',
  moon: '#fff3d6',
  moonShade: '#efdcae',
  moonGlow: '255, 236, 196',
  far: { base: '#1c3a4a', lit: '#24485a', snow: '#c9d8ea', snowShade: '#9fb4cf' },
  near: { base: '#123038', lit: '#1b4148', snow: '#e3ecf6', snowShade: '#a9bdd8' },
  trunk: '#2a2433',
  starCore: '#ffd76a',
  starGlow: '255, 214, 120',
  bankTop: '#dfe8f3', // a touch below the STYLE value, so Oliver's white fur separates from the bank
  bank: '#cbd8ea',
  bankShade: '#a9bcd8',
  bankDeep: '#8299bf',
  field: '#5d7da3',
  pool: '255, 217, 160',
  ice: ['#6f93b6', '#9dbcd6', '#cfe0ee'],
  trail: '242, 248, 255',
  bulbRefl: '255, 210, 150',
  moonRefl: '230, 240, 255',
  flake: '244, 248, 255',
  bulbs: {
    warm: ['#fff4d8', '255, 200, 120'],
    amber: ['#ffd27a', '255, 180, 90'],
    red: ['#ff5b52', '255, 90, 80'],
    green: ['#63d68e', '95, 210, 140'],
  },
  glass: '#3b4658',
  wire: '#182430',
}

// ------------------------------------------------------------------------------------------------ framing
// The camera the set was laid out for (STYLE.md 5a): spaniels 380 px (portrait) / 325 px (landscape) tall on the
// lane z = 2.2, skate line at 59 % / 69 %, horizon at 48 % / 52 %, camY 0.55, camZ -3.
const NOM = {
  portrait: { hz: 0.48, F: 1976, moon: [0.18, 0.11] },
  landscape: { hz: 0.52, F: 1690, moon: [0.13, 0.15] },
}
const aspectOf = (view, env) => (env && env.aspect) || (view.W >= view.H ? 'landscape' : 'portrait')

export function nominalView(W, H, aspect, camX = 0) {
  const n = NOM[aspect] || NOM.portrait
  return { W, H, camX, camY: 0.55, camZ: -3, F: n.F * (W / (aspect === 'landscape' ? 1920 : 1080)), horizonY: H * n.hz }
}

// ------------------------------------------------------------------------------------------------ lights on
// Right to left: tree 0 (rightmost) at frame 8 ... tree 5 (leftmost) at frame 40. Each pop: 0 -> 1.15 -> 1 in 4 frames.
const POP = [8, 14, 21, 27, 34, 40]
export function lightsOn(f, i, n = 6) {
  const f0 = n === 6 ? POP[clamp(i, 0, 5)] : 8 + (32 * clamp(i, 0, n - 1)) / Math.max(1, n - 1)
  const t = f - f0
  if (t <= 0) return 0
  if (t < 2) return 1.15 * ease.out(t / 2)
  if (t < 4) return lerp(1.15, 1, ease.inOut((t - 2) / 2))
  return 1
}
const lit01 = (f, i) => Math.min(1, lightsOn(f, i, 6))
// a flash of warmth for the first 6 frames of each tree's pop (1 at the pop, settling to 0)
const popFlash = (f, i) => {
  const t = f - POP[clamp(i, 0, 5)]
  return t <= 0 || t >= 6 ? 0 : 1 - smooth(0, 6, t)
}
// how unlit the scene is at screen x: each of the six trees' sections stays in moonlit shadow until it pops.
// Returns a horizontal gradient of the night overlay's alpha (0 = fully lit) for a fill over the snow or the ice.
function nightGradient(ctx, f, view, S, a0) {
  const pts = []
  for (const t of S.trees) {
    const p = project(view, t.x, 0, t.z)
    pts.push([p.sx, 1 - lit01(f, t.light), t.hw * 1.6 * p.s])
  }
  if (pts.every((q) => q[1] <= 0.001)) return null
  // a soft, gaussian-weighted blend of the trees' states, sampled across the frame (no hard seams between sections)
  const g = ctx.createLinearGradient(0, 0, view.W, 0)
  const N = 24
  for (let k = 0; k <= N; k++) {
    const x = (k / N) * view.W
    let wsum = 0
    let un = 0
    for (const [px, u, sg] of pts) {
      const w = Math.exp(-(((x - px) / sg) ** 2))
      wsum += w
      un += w * u
    }
    const unlit = wsum > 1e-6 ? un / wsum : 1
    g.addColorStop(k / N, `rgba(28, 44, 82, ${(a0 * unlit).toFixed(3)})`)
  }
  return g
}

// ------------------------------------------------------------------------------------------------ scene data
// Constant, seeded layout (built once per aspect; never changes between frames).
const SCENES = {}
function scene(aspect) {
  if (SCENES[aspect]) return SCENES[aspect]
  const port = aspect === 'portrait'
  const r = rng(port ? 1201 : 1202)
  const TZ = 11 // near tree row depth
  const sp = port ? 1.25 : 2.35 // spacing of the six lit trees (all six in the opening frame)
  const hs = port ? 1 : 0.86 // height scale
  const heroH = [3.0, 3.45, 4.0, 3.3, 2.95, 3.35] // right to left; index 2 is the tallest, with the star
  const trees = []
  for (let i = 0; i < 6; i++) {
    const x = (2.5 - i) * sp + (port ? -0.3 : 0.18)
    trees.push({ x, z: TZ + (i % 2 ? 0.55 : -0.2), h: heroH[i] * hs, light: i, star: i === 2 })
  }
  // more lit trees beyond the six, for the truck (-0.5 .. 3.0) and the line-up
  for (let k = 1; k <= 7; k++) {
    trees.push({ x: trees[0].x + k * sp * (0.95 + r() * 0.2), z: TZ + (k % 2 ? -0.35 : 0.45), h: (2.7 + r() * 0.7) * hs, light: 0 })
    trees.push({ x: trees[5].x - k * sp * (0.95 + r() * 0.2), z: TZ + (k % 2 ? -0.35 : 0.45), h: (2.7 + r() * 0.7) * hs, light: 5 })
  }
  for (const t of trees) {
    t.hw = t.h * ((port ? 0.31 : 0.34) + r() * 0.04)
    t.tiers = t.h > 3.2 * hs ? 4 : 3
    t.seed = Math.floor(r() * 1e6)
    t.phase = r() * TAU
    t.bulbs = treeBulbs(t, rng(t.seed + 7))
  }
  trees.sort((a, b) => a.x - b.x)
  // swags between neighbours; each lights with the later-lit of its two trees
  const swags = []
  for (let k = 0; k < trees.length - 1; k++) {
    const a = trees[k]
    const b = trees[k + 1]
    const rr = rng(a.seed + 3)
    const ya = a.h * 0.3
    const yb = b.h * 0.3
    const pts = []
    const N = 7
    const gap = b.x - a.x
    const x0 = a.x + gap * 0.2
    const x1 = b.x - gap * 0.2
    const sag = 0.1 + (x1 - x0) * 0.16
    for (let j = 1; j < N; j++) {
      const t = j / N
      pts.push({ t, col: bulbColor(rr), dz: 0 })
    }
    swags.push({ a, b, x0, x1, ya, yb, za: a.z - a.hw * 0.7, zb: b.z - b.hw * 0.7, sag, pts, light: Math.max(a.light, b.light) })
  }
  // the far row of small unlit firs
  const far = []
  for (let x = -34; x < 40; x += 0.75 + r() * 0.75) {
    const h = 1.1 + r() * 1.4
    far.push({ x, z: 20 + r() * 6, h, hw: h * (0.3 + r() * 0.05), tiers: h > 1.9 ? 3 : 2, seed: Math.floor(r() * 1e6) })
  }
  far.sort((a, b) => b.z - a.z)
  // snowbank mounds along the far shore
  const mounds = []
  for (let x = -36; x < 42; ) {
    const w = 1.3 + r() * 1.6
    mounds.push({ x: x + w / 2, z: 5.0 + r() * 0.5, w, h: 0.26 + r() * 0.2, lean: (r() - 0.5) * 0.3 })
    x += w * (0.5 + r() * 0.2)
  }
  mounds.sort((a, b) => b.z - a.z)
  // ice sheen bands and old skate scratches (on the ice plane)
  const sheens = []
  for (let x = -20; x < 26; x += 3.2 + r() * 2.2) sheens.push({ x, w: 0.35 + r() * 0.8, a: 0.14 + r() * 0.08 })
  const scratches = []
  for (let k = 0; k < 16; k++) {
    scratches.push({ x: -6 + r() * 15, z: 0.2 + r() * 4.0, rx: 0.5 + r() * 1.2, rz: 0.12 + r() * 0.3, a0: r() * TAU, len: 0.9 + r() * 1.6, al: 0.16 + r() * 0.14 })
  }
  // stars (screen-anchored, in fractions of the sky)
  const stars = []
  const moon = NOM[aspect].moon
  while (stars.length < 44) {
    const u = r() * 1.2 - 0.1
    const v = Math.pow(r(), 1.3) * 0.82
    const dx = (u - moon[0]) * (port ? 1 : 1.78)
    const dy = v * NOM[aspect].hz - moon[1]
    if (Math.hypot(dx, dy * (port ? 1.78 : 1)) < 0.12) continue
    stars.push({ u, v, r: 0.0011 + r() * 0.0011, a: 0.35 + r() * 0.55, ph: r() * TAU, hz: 0.25 + r() * 0.6, big: r() < 0.14 })
  }
  // snow, defined by depth from the camera so the tiers keep their look whatever camZ the timeline uses
  const tiers = [
    { name: 'far', n: port ? 170 : 210, d: [6.5, 16], sz: [0.022, 0.034], a: 0.45, v: [0.16, 0.24], soft: false, bg: true },
    { name: 'midBack', n: port ? 46 : 60, d: [4.0, 6.5], sz: [0.016, 0.024], a: 0.8, v: [0.22, 0.3], soft: false, bg: true },
    { name: 'midFront', n: port ? 26 : 34, d: [2.3, 4.0], sz: [0.016, 0.022], a: 0.8, v: [0.24, 0.32], soft: false, bg: false },
    { name: 'near', n: port ? 9 : 11, d: [1.05, 2.0], sz: [0.018, 0.026], a: 0.6, v: [0.3, 0.42], soft: true, bg: false },
  ]
  const flakes = []
  for (const tr of tiers) {
    const rf = rng(port ? 77 + tr.n : 91 + tr.n)
    for (let k = 0; k < tr.n; k++) {
      flakes.push({
        tier: tr,
        d: lerp(tr.d[0], tr.d[1], rf()),
        u: rf(),
        v: rf(),
        sz: lerp(tr.sz[0], tr.sz[1], rf()),
        vy: lerp(tr.v[0], tr.v[1], rf()),
        sw: 0.03 + rf() * 0.05,
        swHz: 0.15 + rf() * 0.25,
        ph: rf() * TAU,
      })
    }
  }
  SCENES[aspect] = { trees, swags, far, mounds, sheens, scratches, stars, flakes, TZ }
  return SCENES[aspect]
}

function bulbColor(r) {
  const k = r()
  if (k < 0.1) return 'red'
  if (k < 0.2) return 'green'
  return r() < 0.2 ? 'amber' : 'warm'
}

// Bulbs on a loose spiral garland round the tree, with little droops between tie points.
function treeBulbs(t, r) {
  const bulbs = []
  const turns = 2.3
  const N = 46
  for (let k = 0; k < N; k++) {
    const u = (k + 0.5) / N
    bulbs.push({ u, k, col: bulbColor(r), dl: u * 1.6 })
  }
  return bulbs
}

function spiralPoint(t, u) {
  const turns = 2.3
  const y = t.h * (0.16 + 0.72 * u)
  const th = t.phase + u * turns * TAU
  const rad = t.hw * 1.02 * (1 - y / t.h) + 0.05
  const droop = -0.03 * (1 - Math.cos(th * 3)) * 0.5
  return { x: t.x + Math.sin(th) * rad, y: y + droop + (1 - u) * 0.0, z: t.z - Math.cos(th) * rad, front: Math.cos(th) }
}

// ------------------------------------------------------------------------------------------------ helpers
const rgba = (rgb, a) => `rgba(${rgb}, ${a})`
const hex3 = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16))
const mix3 = (a, b, t) => a.map((v, i) => lerp(v, b[i], t))
const css3 = (c, a = 1) => `rgba(${c.map(Math.round).join(', ')}, ${a})`
// the ice's three stops, warmed toward rosy cream as the lights come on
function iceStops(warm, L, port = false) {
  const dim = (1 - L) * 0.16
  const night = hex3('#3f5f8a')
  // portrait has a lot of ice below the dogs: there the near ice is a deeper cool tone, between the far and middle
  // stops, so the reflections show and the bottom of a phone screen isn't a pale slab
  const near = port ? mix3(hex3(C.ice[1]), hex3(C.ice[0]), 0.5) : hex3(C.ice[2])
  return [
    mix3(mix3(hex3(C.ice[0]), hex3('#8f8aa8'), warm * 0.6), night, dim),
    mix3(mix3(hex3(C.ice[1]), hex3('#c2b9c0'), warm * 0.5), night, dim),
    mix3(mix3(near, hex3(port ? '#b7a9b4' : '#e6dcd6'), warm * 0.4), night, dim * 0.8),
  ]
}
function iceAt(st, q) {
  return q < 0.45 ? mix3(st[0], st[1], q / 0.45) : mix3(st[1], st[2], (q - 0.45) / 0.55)
}
function totalLight(f) {
  let s = 0
  for (let i = 0; i < 6; i++) s += lit01(f, i)
  return s / 6
}
const mod = (a, n) => ((a % n) + n) % n

// A popcorn fir: stacked puffy skirts with scalloped hems, a rounded tip and snow on every shoulder. With
// `silhouette` set it fills every skirt in that one colour (for the reflection on the ice).
function drawFir(ctx, view, t, pal, lightB = 0, silhouette = null) {
  const base = project(view, t.x, 0, t.z)
  const s = base.s
  if (base.sx + t.hw * 1.3 * s < -50 || base.sx - t.hw * 1.3 * s > view.W + 50) return
  const cx = base.sx
  const by = base.sy
  const h = t.h * s
  const hw = t.hw * s
  const T = t.tiers
  const r = rng(t.seed)
  if (!silhouette) {
    ctx.fillStyle = C.trunk
    ctx.beginPath()
    ctx.roundRect(cx - hw * 0.09, by - h * 0.12, hw * 0.18, h * 0.13, hw * 0.05)
    ctx.fill()
  }
  const step = 0.6 / (T - 1)
  for (let k = 0; k < T; k++) {
    const b0 = 0.1 + k * step
    const b = b0 * h
    const top = k === T - 1 ? h : (0.1 + (k + 1) * step) * h + step * h * 0.5
    const wb = hw * (1 - b0 * 0.98) * (1.04 + (r() - 0.5) * 0.08)
    const wt = k === T - 1 ? hw * 0.1 : hw * (1 - (b0 + step) * 0.98) * 0.42
    const yb = by - b
    const yt = by - top
    const th = yb - yt
    const nb = Math.max(3, Math.round((wb * 2) / (h * 0.15)))
    const dep = Math.min(th * 0.13, ((wb * 2) / nb) * 0.3)
    const jit = []
    for (let j = 0; j < nb; j++) jit.push(0.85 + 0.3 * r())
    const path = () => {
      ctx.beginPath()
      ctx.moveTo(cx - wb, yb)
      ctx.bezierCurveTo(cx - wb * 0.97, yb - th * 0.3, cx - wt - (wb - wt) * 0.3, yt + th * 0.12, cx - wt, yt + th * 0.04)
      ctx.bezierCurveTo(cx - wt * 0.6, yt - th * 0.05, cx + wt * 0.6, yt - th * 0.05, cx + wt, yt + th * 0.04)
      ctx.bezierCurveTo(cx + wt + (wb - wt) * 0.3, yt + th * 0.12, cx + wb * 0.97, yb - th * 0.3, cx + wb, yb)
      for (let j = 0; j < nb; j++) {
        const x0 = cx + wb - (j / nb) * wb * 2
        const x1 = cx + wb - ((j + 1) / nb) * wb * 2
        ctx.quadraticCurveTo((x0 + x1) / 2, yb + dep * 2 * jit[j], x1, yb)
      }
      ctx.closePath()
    }
    if (silhouette) {
      path()
      ctx.fillStyle = silhouette
      ctx.fill()
      continue
    }
    withT(ctx, () => {
      path()
      ctx.fillStyle = pal.base
      ctx.fill()
      ctx.clip()
      // lit side: the moon side (left), a broad lobe
      ctx.fillStyle = pal.lit
      ellipsePath(ctx, cx - wb * 0.6, yb - th * 0.3, wb * 0.72, th * 0.95, -0.2)
      ctx.fill()
      // snow on the shoulders: shade tone first, then the lit tone on the moon side
      const sy0 = yt + th * (k === T - 1 ? 0.3 : 0.5)
      const nd = k === T - 1 ? 3 : 4
      const sag = th * 0.16
      const edgeY = (q) => sy0 - sag * Math.abs(q * 2 - 1)
      const drip = []
      for (let j = 0; j < nd; j++) drip.push(th * (0.12 + 0.08 * r()))
      const snowPath = () => {
        ctx.beginPath()
        ctx.moveTo(cx - wb * 1.2, yt - th)
        ctx.lineTo(cx + wb * 1.2, yt - th)
        ctx.lineTo(cx + wb * 1.2, edgeY(1))
        for (let j = 0; j < nd; j++) {
          const q0 = 1 - j / nd
          const q1 = 1 - (j + 1) / nd
          const x1 = cx + (q1 * 2 - 1) * wb * 1.2
          const xm = cx + (((q0 + q1) / 2) * 2 - 1) * wb * 1.2
          ctx.quadraticCurveTo(xm, edgeY((q0 + q1) / 2) + drip[j] * 2, x1, edgeY(q1))
        }
        ctx.closePath()
      }
      snowPath()
      ctx.fillStyle = pal.snowShade
      ctx.fill()
      ctx.save()
      ellipsePath(ctx, cx - wb * 0.3, yt + th * 0.05, wb * 0.92, th * 0.85)
      ctx.clip()
      snowPath()
      ctx.fillStyle = pal.snow
      ctx.fill()
      ctx.restore()
      if (lightB > 0) {
        // the string lights warm the hem a touch
        ctx.globalCompositeOperation = 'lighter'
        const g = ctx.createLinearGradient(0, yb + dep * 2, 0, yt)
        g.addColorStop(0, rgba('255, 190, 110', 0.12 * lightB))
        g.addColorStop(0.55, rgba('255, 190, 110', 0))
        ctx.fillStyle = g
        ctx.fillRect(cx - wb * 1.2, yt, wb * 2.4, th + dep * 2)
      }
    })
  }
}

function bulbAt(ctx, x, y, rb, col, b, front) {
  const [core, rgb] = C.bulbs[col]
  const on = clamp(b)
  if (on < 1) {
    ctx.fillStyle = C.glass
    ellipsePath(ctx, x, y, rb * 0.82, rb)
    ctx.fill()
    ctx.fillStyle = 'rgba(160, 178, 205, 0.55)'
    ellipsePath(ctx, x - rb * 0.3, y - rb * 0.35, rb * 0.25, rb * 0.25)
    ctx.fill()
  }
  if (b > 0) {
    ctx.globalAlpha = on
    ctx.fillStyle = core
    ellipsePath(ctx, x, y, rb * 0.82, rb)
    ctx.fill()
    ctx.fillStyle = '#fffaf0'
    ellipsePath(ctx, x - rb * 0.15, y - rb * 0.2, rb * 0.38, rb * 0.42)
    ctx.fill()
    ctx.globalAlpha = 1
    glow(ctx, x, y, rb * 6.5 * (0.8 + 0.2 * b), rgb, b * 0.7 * front)
  }
}

function drawStar(ctx, x, y, R, b, f, f0) {
  // a soft five-point star; unlit it is a dull gold
  const ping = f0 == null ? 0 : keysPing(f - f0)
  const sc = 1 + (b > 0 ? 0 : 0)
  withT(ctx, () => {
    ctx.translate(x, y)
    ctx.beginPath()
    for (let k = 0; k < 10; k++) {
      const a = -Math.PI / 2 + (k * Math.PI) / 5
      const rr = (k % 2 ? R * 0.48 : R) * sc
      ctx.lineTo(Math.cos(a) * rr, Math.sin(a) * rr)
    }
    ctx.closePath()
    ctx.lineJoin = 'round'
    ctx.lineWidth = R * 0.22
    const col = b > 0 ? C.starCore : '#6b6350'
    ctx.fillStyle = col
    ctx.strokeStyle = col
    ctx.fill()
    ctx.stroke()
    if (b > 0) {
      ctx.fillStyle = '#fff3c4'
      ellipsePath(ctx, -R * 0.15, -R * 0.15, R * 0.28, R * 0.28)
      ctx.fill()
    }
  })
  if (b > 0) {
    glow(ctx, x, y, R * 7, C.starGlow, b)
    // the 4-point glint: 0 -> 1.3 -> 1 over 6 frames, then a slow breathing twinkle
    const tw = ping * (1 + 0.08 * Math.sin(f * 0.21))
    if (tw > 0) glint(ctx, x, y, R * 2.1 * tw, 'rgba(255, 246, 214, 0.9)')
  }
}
function keysPing(t) {
  if (t <= 0) return 0
  if (t < 3) return 1.3 * ease.out(t / 3)
  if (t < 6) return lerp(1.3, 1, ease.inOut((t - 3) / 3))
  return 1
}
function glint(ctx, x, y, L, col) {
  withT(ctx, () => {
    ctx.translate(x, y)
    ctx.fillStyle = col
    for (let k = 0; k < 2; k++) {
      ctx.beginPath()
      const w = L * 0.09
      if (k === 0) {
        ctx.moveTo(0, -L)
        ctx.quadraticCurveTo(w, -w, L * 0.62, 0)
        ctx.quadraticCurveTo(w, w, 0, L)
        ctx.quadraticCurveTo(-w, w, -L * 0.62, 0)
        ctx.quadraticCurveTo(-w, -w, 0, -L)
      }
      ctx.fill()
    }
  })
}

// ------------------------------------------------------------------------------------------------ background
export function drawBackground(ctx, f, view, env) {
  const aspect = aspectOf(view, env)
  const S = scene(aspect)
  const { W, H } = view
  const hz = view.horizonY
  const L = totalLight(f)
  withT(ctx, () => {
    drawSky(ctx, f, view, aspect, S)
    // far snowfield and the far row of firs
    const fieldTop = hz - 2
    const g = ctx.createLinearGradient(0, fieldTop, 0, hz + 0.55 * project(view, 0, 0, 5).s)
    g.addColorStop(0, '#47668c')
    g.addColorStop(1, '#7c98bd')
    ctx.fillStyle = g
    ctx.fillRect(0, fieldTop, W, H - fieldTop)
    for (const t of S.far) drawFir(ctx, view, t, C.far)
    // horizon haze: a soft band just above the far trees, then a mist at their feet
    const hg = ctx.createLinearGradient(0, hz - H * 0.09, 0, hz + H * 0.02)
    hg.addColorStop(0, 'rgba(74, 113, 147, 0)')
    hg.addColorStop(0.65, C.haze)
    hg.addColorStop(1, 'rgba(74, 113, 147, 0.12)')
    ctx.fillStyle = hg
    ctx.fillRect(0, hz - H * 0.09, W, H * 0.11)
    drawNearTrees(ctx, f, view, S)
    drawIce(ctx, f, view, aspect, S, L)
    drawBanks(ctx, f, view, S, L)
    drawSnow(ctx, f, view, aspect, S, true, 1)
  })
}

function drawSky(ctx, f, view, aspect, S) {
  const { W, H } = view
  const hz = view.horizonY
  const n = NOM[aspect]
  const g = ctx.createLinearGradient(0, 0, 0, Math.max(hz, H * 0.05))
  g.addColorStop(0, C.sky[0])
  g.addColorStop(0.4, C.sky[1])
  g.addColorStop(0.75, C.sky[2])
  g.addColorStop(1, C.sky[3])
  ctx.fillStyle = g
  ctx.fillRect(0, 0, W, Math.max(hz, 0) + 4)
  // sky objects ride with the horizon (so they lift away in the look-down) and drift a touch with the truck
  // things at infinity: a zoom (F) spreads them out from the frame centre like a real lens; a look-down (horizonY)
  // carries them up with the horizon
  const zk = view.F / (n.F * (W / (aspect === 'landscape' ? 1920 : 1080)))
  const skyH = n.hz * H
  const px = -view.camX * W * 0.012
  for (const st of S.stars) {
    const x = W / 2 + (mod(st.u * W + px + W * 0.1, W * 1.2) - W * 0.1 - W / 2) * zk
    const y = hz - (skyH - st.v * skyH) * zk
    if (y < -10 || y > hz - H * 0.04) continue
    const tw = 0.65 + 0.35 * Math.sin(TAU * st.hz * (f / 30) + st.ph)
    const a = st.a * tw * smooth(hz - H * 0.04, hz - H * 0.12, y)
    const rr = st.r * H
    ctx.fillStyle = rgba(C.star, a)
    ctx.beginPath()
    ctx.arc(x, y, rr, 0, TAU)
    ctx.fill()
    if (st.big) {
      glint(ctx, x, y, rr * 4.2 * (0.8 + 0.3 * tw), rgba(C.star, a * 0.8))
      glow(ctx, x, y, rr * 6, C.star, a * 0.35)
    }
  }
  // moon, upper left
  const R = 48 * (Math.min(W, H) / 1080)
  const mx = W / 2 + (n.moon[0] * W + px * 0.6 - W / 2) * zk
  const my = hz - (skyH - n.moon[1] * H) * zk
  glow(ctx, mx, my, R * 4, C.moonGlow, 0.75)
  glow(ctx, mx, my, R * 1.7, C.moonGlow, 0.5)
  withT(ctx, () => {
    ctx.fillStyle = C.moon
    ctx.beginPath()
    ctx.arc(mx, my, R, 0, TAU)
    ctx.fill()
    ctx.clip()
    // the one shade tone: a soft inner crescent toward the lower right
    ctx.fillStyle = C.moonShade
    ctx.beginPath()
    ctx.arc(mx, my, R, 0, TAU)
    ctx.arc(mx - R * 0.28, my - R * 0.24, R * 1.02, 0, TAU, true)
    ctx.fill('evenodd')
    // two soft dimples
    ctx.globalAlpha = 0.55
    ellipsePath(ctx, mx - R * 0.32, my + R * 0.1, R * 0.17, R * 0.15)
    ctx.fill()
    ellipsePath(ctx, mx + R * 0.12, my - R * 0.38, R * 0.11, R * 0.1)
    ctx.fill()
  })
}

function drawNearTrees(ctx, f, view, S) {
  const order = [...S.trees].sort((a, b) => b.z - a.z)
  // bloom behind each lit tree
  for (const t of order) {
    const b = lightsOn(f, t.light)
    if (b <= 0) continue
    const p = project(view, t.x, t.h * 0.45, t.z)
    const fl = popFlash(f, t.light)
    glow(ctx, p.sx, p.sy, t.h * 0.8 * p.s * (0.9 + 0.1 * b) * (1 + 0.4 * fl), '255, 196, 120', 0.22 * b * (1 + 0.8 * fl))
  }
  for (const t of order) {
    const b = lit01(f, t.light)
    drawFir(ctx, view, t, C.near, b)
    drawGarland(ctx, f, view, t)
  }
  for (const sw of S.swags) drawSwag(ctx, f, view, sw)
}

function bulbRadius(s) {
  return Math.max(2.2, 0.042 * s)
}

function drawGarland(ctx, f, view, t) {
  const p0 = project(view, t.x, 0, t.z)
  if (p0.sx + t.hw * 1.4 * p0.s < -60 || p0.sx - t.hw * 1.4 * p0.s > view.W + 60) return
  // wire: front arcs only
  ctx.strokeStyle = C.wire
  ctx.lineWidth = Math.max(1, 0.012 * p0.s)
  ctx.lineCap = 'round'
  ctx.beginPath()
  let pen = false
  for (let k = 0; k <= 160; k++) {
    const u = k / 160
    const q = spiralPoint(t, u)
    if (q.front > 0.2) {
      const p = project(view, q.x, q.y, q.z)
      if (pen) ctx.lineTo(p.sx, p.sy)
      else ctx.moveTo(p.sx, p.sy)
      pen = true
    } else pen = false
  }
  ctx.stroke()
  for (const bl of t.bulbs) {
    const q = spiralPoint(t, bl.u)
    if (q.front <= 0.12) continue
    const p = project(view, q.x, q.y - 0.03, q.z)
    const b = lightsOn(f - bl.dl, t.light)
    bulbAt(ctx, p.sx, p.sy, bulbRadius(p.s), bl.col, b, smooth(0.12, 0.4, q.front))
  }
  if (t.star) {
    const p = project(view, t.x, t.h + 0.12, t.z)
    const b = lightsOn(f, t.light)
    drawStar(ctx, p.sx, p.sy, 0.19 * p.s, b, f, POP[t.light])
  }
}

function swagPoint(sw, t) {
  return {
    x: lerp(sw.x0, sw.x1, t),
    y: lerp(sw.ya, sw.yb, t) - sw.sag * 4 * t * (1 - t),
    z: lerp(sw.za, sw.zb, t),
  }
}
function drawSwag(ctx, f, view, sw) {
  const pa = project(view, sw.x0, 0, sw.za)
  const pb = project(view, sw.x1, 0, sw.zb)
  if (Math.max(pa.sx, pb.sx) < -60 || Math.min(pa.sx, pb.sx) > view.W + 60) return
  ctx.strokeStyle = C.wire
  ctx.lineWidth = Math.max(1, 0.012 * pa.s)
  ctx.beginPath()
  for (let k = 0; k <= 24; k++) {
    const q = swagPoint(sw, k / 24)
    const p = project(view, q.x, q.y, q.z)
    if (k) ctx.lineTo(p.sx, p.sy)
    else ctx.moveTo(p.sx, p.sy)
  }
  ctx.stroke()
  for (const bp of sw.pts) {
    const q = swagPoint(sw, bp.t)
    const p = project(view, q.x, q.y - 0.03, q.z)
    const b = lightsOn(f - bp.t * 1.5, sw.light)
    bulbAt(ctx, p.sx, p.sy, bulbRadius(p.s), bp.col, b, 1)
  }
}

// The pond: a gradient that warms as the lights come on, sheen bands, old scratch arcs, and the reflections.
function iceTopY(view) {
  return project(view, 0, 0, 5.6).sy
}
function drawIce(ctx, f, view, aspect, S, L) {
  const { W, H } = view
  const top = iceTopY(view)
  const bot = Math.max(H, top + 10)
  const warm = 0.22 * L
  const g = ctx.createLinearGradient(0, top, 0, bot)
  const ist = iceStops(warm, L, aspect === 'portrait')
  g.addColorStop(0, css3(ist[0]))
  g.addColorStop(0.45, css3(ist[1]))
  g.addColorStop(1, css3(ist[2]))
  ctx.fillStyle = g
  ctx.fillRect(0, top, W, bot - top)
  withT(ctx, () => {
    ctx.beginPath()
    ctx.rect(0, top, W, bot - top)
    ctx.clip()
    // a dim cool band at the far edge: the bank's shadow
    const sg = ctx.createLinearGradient(0, top, 0, top + (bot - top) * 0.18)
    sg.addColorStop(0, 'rgba(74, 98, 150, 0.35)')
    sg.addColorStop(1, 'rgba(74, 98, 150, 0)')
    ctx.fillStyle = sg
    ctx.fillRect(0, top, W, (bot - top) * 0.18)
    // the trees' mirror images: soft deep-blue silhouettes flipped about each tree's base line
    withT(ctx, () => {
      ctx.globalAlpha = 0.3
      for (const t of S.trees) {
        const pb = project(view, t.x, 0, t.z)
        if (pb.sx < -W * 0.4 || pb.sx > W * 1.4) continue
        withT(ctx, () => {
          ctx.translate(0, pb.sy * 2)
          ctx.scale(1, -1)
          drawFir(ctx, view, t, C.near, 0, '#2a4a6c')
        })
      }
    })
    const fade = ctx.createLinearGradient(0, top, 0, bot)
    for (let k = 0; k <= 8; k++) {
      const q = k / 8
      fade.addColorStop(q, css3(iceAt(ist, q), smooth(0, 0.42, q) * 0.92))
    }
    ctx.fillStyle = fade
    ctx.fillRect(0, top, W, bot - top)
    // sheen: broad diagonal bands on the ice plane
    const zn = view.camZ + 0.35
    const slope = 3.2 / 6.9
    for (const sh of S.sheens) {
      const xn = sh.x - slope * (5.4 - zn)
      const lg = ctx.createLinearGradient(0, top, 0, bot)
      lg.addColorStop(0, 'rgba(255, 255, 255, 0)')
      lg.addColorStop(0.35, `rgba(255, 255, 255, ${sh.a * 0.4})`)
      lg.addColorStop(1, `rgba(255, 255, 255, ${sh.a * 0.22})`)
      ctx.fillStyle = lg
      // three nested passes give the band soft edges
      for (const k of [1.7, 1.0, 0.45]) {
        const e = (sh.w * (k - 1)) / 2
        const a = project(view, sh.x - e, 0, 5.4)
        const b = project(view, sh.x + sh.w + e, 0, 5.4)
        const c = project(view, xn + sh.w + e, 0, zn)
        const d = project(view, xn - e, 0, zn)
        if (Math.max(a.sx, b.sx, c.sx, d.sx) < 0 || Math.min(a.sx, b.sx, c.sx, d.sx) > W) break
        ctx.beginPath()
        ctx.moveTo(a.sx, a.sy)
        ctx.lineTo(b.sx, b.sy)
        ctx.lineTo(c.sx, c.sy)
        ctx.lineTo(d.sx, d.sy)
        ctx.closePath()
        ctx.fill()
      }
    }
    // old skate scratches
    ctx.lineCap = 'round'
    for (const sc of S.scratches) {
      ctx.beginPath()
      let started = false
      for (let k = 0; k <= 18; k++) {
        const a = sc.a0 + (k / 18) * sc.len
        const p = project(view, sc.x + Math.cos(a) * sc.rx, 0, sc.z + Math.sin(a) * sc.rz)
        if (started) ctx.lineTo(p.sx, p.sy)
        else ctx.moveTo(p.sx, p.sy)
        started = true
      }
      const pm = project(view, sc.x, 0, sc.z)
      ctx.strokeStyle = rgba(C.trail, sc.al)
      ctx.lineWidth = Math.max(1, 0.008 * pm.s)
      ctx.stroke()
    }
    // the moon's streak
    const n = NOM[aspect]
    const zk = view.F / (n.F * (W / (aspect === 'landscape' ? 1920 : 1080)))
    const mx = W / 2 + (n.moon[0] * W - view.camX * W * 0.0072 - W / 2) * zk
    reflStreak(ctx, mx, top + (bot - top) * 0.12, W * 0.03, (bot - top) * 0.3, C.moonRefl, 0.25)
    // before its tree pops, each section of ice is darker and cooler (about 70 percent); the pops warm it
    const ng = nightGradient(ctx, f, view, S, 0.38)
    if (ng) {
      ctx.fillStyle = ng
      ctx.fillRect(0, top, W, bot - top)
    }
    // warm light on the far ice as the lights come on
    if (L > 0) {
      ctx.globalCompositeOperation = 'lighter'
      const wg = ctx.createLinearGradient(0, top, 0, top + (bot - top) * 0.7)
      wg.addColorStop(0, rgba('255, 196, 130', 0.1 * L))
      wg.addColorStop(1, rgba('255, 196, 130', 0))
      ctx.fillStyle = wg
      ctx.fillRect(0, top, W, bot - top)
      ctx.globalCompositeOperation = 'source-over'
    }
    // the lights' reflections: soft pools under each tree plus a tall streak under every front bulb
    for (const t of S.trees) {
      const b = lit01(f, t.light)
      if (b <= 0) continue
      const pb = project(view, t.x, 0, t.z)
      if (pb.sx < -W * 0.3 || pb.sx > W * 1.3) continue
      const pm = project(view, t.x, -t.h * 0.5, t.z)
      reflStreak(ctx, pm.sx, pm.sy, t.hw * pm.s * 0.85, t.h * 0.6 * pm.s, C.bulbRefl, 0.22 * b, 'source-over')
      for (const bl of t.bulbs) {
        const q = spiralPoint(t, bl.u)
        if (q.front <= 0.12) continue
        const bb = Math.min(1, lightsOn(f - bl.dl, t.light))
        if (bb <= 0) continue
        const p = project(view, q.x, -q.y, q.z)
        const rb = bulbRadius(p.s)
        if (bl.k % 2) continue
        reflStreak(ctx, p.sx, p.sy, rb * 1.2, rb * 4.5 + q.y * p.s * 0.08, C.bulbs[bl.col][1], (bl.col === 'red' || bl.col === 'green' ? 0.26 : 0.42) * bb, 'source-over')
      }
      if (t.star) {
        const ps = project(view, t.x, -t.h - 0.12, t.z)
        reflStreak(ctx, ps.sx, ps.sy, 0.12 * ps.s, 0.5 * ps.s, C.starGlow, 0.35 * b)
      }
    }
    for (const sw of S.swags) {
      const b = lit01(f, sw.light)
      if (b <= 0) continue
      for (const bp of sw.pts) {
        const q = swagPoint(sw, bp.t)
        const p = project(view, q.x, -q.y, q.z)
        if (p.sx < -40 || p.sx > W + 40) continue
        const rb = bulbRadius(p.s)
        reflStreak(ctx, p.sx, p.sy, rb * 1.2, rb * 4.5, C.bulbs[bp.col][1], 0.4 * b, 'source-over')
      }
    }
    iceVignette(ctx, view, top, bot)
  })
}

function iceVignette(ctx, view, top, bot) {
  const { W } = view
  const hgt = bot - top
  withT(ctx, () => {
    const g = ctx.createRadialGradient(W / 2, top + hgt * 0.2, Math.min(W, hgt) * 0.35, W / 2, top + hgt * 0.35, Math.max(W, hgt) * 0.95)
    g.addColorStop(0, 'rgba(79, 111, 150, 0)')
    g.addColorStop(1, 'rgba(79, 111, 150, 0.32)')
    ctx.fillStyle = g
    ctx.fillRect(0, top, W, hgt)
  })
}

function reflStreak(ctx, x, y, rx, ry, rgb, a, mode = 'lighter') {
  if (a <= 0.003) return
  withT(ctx, () => {
    ctx.globalCompositeOperation = mode
    ctx.translate(x, y)
    ctx.scale(1, ry / rx)
    const g = ctx.createRadialGradient(0, 0, 0, 0, 0, rx)
    g.addColorStop(0, rgba(rgb, a))
    g.addColorStop(0.45, rgba(rgb, a * 0.4))
    g.addColorStop(1, rgba(rgb, 0))
    ctx.fillStyle = g
    ctx.beginPath()
    ctx.arc(0, 0, rx, 0, TAU)
    ctx.fill()
  })
}

// Soft rounded snowbanks along the far shore, with warm pools under the lit trees.
function drawBanks(ctx, f, view, S, L) {
  const { W } = view
  for (const m of S.mounds) {
    const p = project(view, m.x, 0, m.z)
    const rx = (m.w / 2) * p.s
    if (p.sx + rx < -10 || p.sx - rx > W + 10) continue
    const ry = m.h * p.s
    const footY = project(view, m.x, 0, 4.8).sy + 2
    const dome = (dx = 0, dy = 0, k = 1) => {
      ctx.beginPath()
      ctx.ellipse(p.sx + dx, p.sy + dy, rx * k, ry * k, m.lean * 0.15, Math.PI, TAU)
      ctx.lineTo(p.sx + dx + rx * k, footY)
      ctx.lineTo(p.sx + dx - rx * k, footY)
      ctx.closePath()
    }
    // crevice: the deep shadow this mound casts on the one behind it
    dome(rx * 0.035, ry * 0.04, 1)
    ctx.fillStyle = C.bankDeep
    ctx.fill()
    withT(ctx, () => {
      dome()
      ctx.fillStyle = C.bank
      ctx.fill()
      ctx.clip()
      // blue shadow along the foot and the right flank
      ctx.fillStyle = C.bankShade
      ellipsePath(ctx, p.sx + rx * 0.55, p.sy + ry * 0.15, rx * 0.95, ry * 0.62)
      ctx.fill()
      // lit top toward the moon
      ctx.fillStyle = C.bankTop
      ellipsePath(ctx, p.sx - rx * 0.22, p.sy - ry * 0.78, rx * 0.72, ry * 0.42)
      ctx.fill()
    })
  }
  // the bank's continuous front lip: blue-shaded face, a deep crease where the snow meets the ice
  const x0 = view.camX - (view.W / 2 / project(view, 0, 0, 4.8).s) - 1
  const x1 = view.camX + (view.W / 2 / project(view, 0, 0, 4.8).s) + 1
  const top = []
  const foot = []
  for (let x = x0; x <= x1 + 0.2; x += 0.2) {
    top.push(project(view, x, 0.075 + 0.03 * Math.sin(1.7 * x + 0.5) + 0.02 * Math.sin(3.3 * x + 2), 4.95))
    foot.push(project(view, x, 0, 4.8 - 0.04 * (1 + Math.sin(2.3 * x + 1))))
  }
  const lip = () => {
    ctx.beginPath()
    ctx.moveTo(top[0].sx, top[0].sy)
    for (const q of top) ctx.lineTo(q.sx, q.sy)
    for (let k = foot.length - 1; k >= 0; k--) ctx.lineTo(foot[k].sx, foot[k].sy)
    ctx.closePath()
  }
  lip()
  ctx.fillStyle = C.bankShade
  ctx.fill()
  ctx.strokeStyle = C.bankDeep
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.lineWidth = Math.max(1.5, 0.014 * foot[0].s)
  ctx.beginPath()
  foot.forEach((q, k) => (k ? ctx.lineTo(q.sx, q.sy) : ctx.moveTo(q.sx, q.sy)))
  ctx.stroke()
  ctx.strokeStyle = C.bank
  ctx.lineWidth = Math.max(1, 0.01 * foot[0].s)
  ctx.beginPath()
  top.forEach((q, k) => (k ? ctx.lineTo(q.sx, q.sy) : ctx.moveTo(q.sx, q.sy)))
  ctx.stroke()
  // before its tree pops, each section of bank sits in the moon's blue shadow
  const ng = nightGradient(ctx, f, view, S, 0.42)
  if (ng) {
    withT(ctx, () => {
      ctx.beginPath()
      let y0 = view.H
      let y1 = 0
      for (const m of S.mounds) {
        const p = project(view, m.x, 0, m.z)
        const rx = (m.w / 2) * p.s
        if (p.sx + rx < -10 || p.sx - rx > W + 10) continue
        const ry = m.h * p.s
        const footY = project(view, m.x, 0, 4.8).sy + 2
        ctx.moveTo(p.sx - rx, p.sy)
        ctx.ellipse(p.sx, p.sy, rx, ry, m.lean * 0.15, Math.PI, TAU)
        ctx.lineTo(p.sx + rx, footY)
        ctx.lineTo(p.sx - rx, footY)
        ctx.closePath()
        y0 = Math.min(y0, p.sy - ry * 1.2)
        y1 = Math.max(y1, footY)
      }
      ctx.moveTo(top[0].sx, top[0].sy)
      for (const q of top) ctx.lineTo(q.sx, q.sy)
      for (let k = foot.length - 1; k >= 0; k--) ctx.lineTo(foot[k].sx, foot[k].sy)
      ctx.closePath()
      for (const q of foot) y1 = Math.max(y1, q.sy + 4)
      ctx.clip('nonzero')
      ctx.fillStyle = ng
      ctx.fillRect(0, Math.max(0, y0), W, Math.max(1, y1 - Math.max(0, y0)))
    })
  }
  // the warm pools
  withT(ctx, () => {
    ctx.globalCompositeOperation = 'lighter'
    for (const t of S.trees) {
      const b = lit01(f, t.light)
      if (b <= 0) continue
      const p = project(view, t.x, 0.15, 5.2)
      if (p.sx < -W * 0.3 || p.sx > W * 1.3) continue
      const rx = t.hw * 1.9 * p.s
      withT(ctx, () => {
        ctx.translate(p.sx, p.sy)
        ctx.scale(1, 0.35)
        const g = ctx.createRadialGradient(0, 0, 0, 0, 0, rx)
        g.addColorStop(0, rgba(C.pool, (0.3 + 0.15 * popFlash(f, t.light)) * b))
        g.addColorStop(1, rgba(C.pool, 0))
        ctx.fillStyle = g
        ctx.beginPath()
        ctx.arc(0, 0, rx, 0, TAU)
        ctx.fill()
      })
    }
  })
}

// ------------------------------------------------------------------------------------------------ snow
// Each flake lives at a fixed depth from the camera, falls in world units and wraps in x around camX, so trucking
// gives parallax (near flakes slide fastest) and any frame is computable from f alone. Fractional f is fine.
function drawSnow(ctx, f, view, aspect, S, back, alpha) {
  const n = NOM[aspect]
  const Fn = n.F * (view.W / (aspect === 'landscape' ? 1920 : 1080))
  const t = f / 30
  withT(ctx, () => {
    for (const fl of S.flakes) {
      if (fl.tier.bg !== back) continue
      const d = fl.d
      const s = view.F / d
      const sn = Fn / d
      const span = (1.5 * view.W) / sn
      const top = view.camY + (1.15 * view.H) / sn
      const bottom = fl.tier.name === 'near' ? view.camY - (view.H * 0.75) / sn : 0
      const range = top - bottom
      const y = top - mod(fl.v * range + fl.vy * t, range)
      const x0 = fl.u * span + Math.sin(TAU * fl.swHz * t + fl.ph) * fl.sw - 0.04 * t
      const x = view.camX + mod(x0 - view.camX, span) - span / 2
      const z = view.camZ + d
      const p = project(view, x, y, z)
      const r = Math.max(1.1, (fl.sz * s) / 2)
      if (p.sx < -r * 3 || p.sx > view.W + r * 3 || p.sy < -r * 3 || p.sy > view.H + r * 3) continue
      const land = bottom === 0 ? smooth(0, 0.06, y) : 1
      let a = fl.tier.a * alpha * land
      if (fl.tier.name === 'near' && f > 134 && f < 272) {
        // the line-up and the close-ups: a big soft flake over an eye reads as a clouded eye, so the near flakes
        // keep to the outer 15 percent of the frame and go fainter
        const w = smooth(134, 144, f) * (1 - smooth(262, 272, f))
        const edge = Math.min(p.sx, view.W - p.sx) / view.W
        a *= 1 - w * (0.36 + 0.64 * smooth(0.08, 0.16, edge))
      }
      if (a <= 0.01) continue
      if (fl.tier.soft) {
        const g = ctx.createRadialGradient(p.sx, p.sy, r * 0.2, p.sx, p.sy, r * 1.5)
        g.addColorStop(0, rgba(C.flake, a))
        g.addColorStop(0.6, rgba(C.flake, a * 0.9))
        g.addColorStop(1, rgba(C.flake, 0))
        ctx.fillStyle = g
        ctx.beginPath()
        ctx.arc(p.sx, p.sy, r * 1.5, 0, TAU)
        ctx.fill()
      } else {
        ctx.fillStyle = rgba(C.flake, a)
        ctx.beginPath()
        ctx.arc(p.sx, p.sy, r, 0, TAU)
        ctx.fill()
      }
    }
  })
}

// The snow in front of everything: the near half of the mid tier and a few big soft near flakes. Set
// env.fgSnow (0..1) to fade it, e.g. for the end (STYLE 5e: gone by frame 283).
export function drawForeground(ctx, f, view, env) {
  const aspect = aspectOf(view, env)
  const a = env && env.fgSnow != null ? clamp(env.fgSnow) : 1
  if (a <= 0) return
  drawSnow(ctx, f, view, aspect, scene(aspect), false, a)
}

// ------------------------------------------------------------------------------------------------ sheet
// sheet(ctx, W, H): the set in both framings at frames 1, 20 and 60. With arg 'aspect,f,camX,zoom,lift' it draws one
// full-size view instead (zoom scales F about the lane; lift raises the horizon by that fraction of H), with grey
// stand-ins on the dogs' lane for scale.
export function sheet(ctx, W, H, arg) {
  if (arg) {
    const [aspect, fs, cx, zs, ls] = String(arg).split(',')
    const f = Number(fs || 60)
    const v = nominalView(W, H, aspect, Number(cx || 0))
    const zoom = Number(zs || 1)
    const lane = project(v, v.camX, 0, 2.2)
    v.F *= zoom
    v.horizonY = lane.sy - (lane.sy - v.horizonY) * zoom - Number(ls || 0) * H
    drawBackground(ctx, f, v, { W, H, aspect })
    standIns(ctx, v)
    drawForeground(ctx, f, v, { W, H, aspect })
    return
  }
  ctx.fillStyle = '#0b1422'
  ctx.fillRect(0, 0, W, H)
  const frames = [1, 20, 60]
  const gap = 14
  const lw = (W - gap * 4) / 3
  const lh = (lw * 9) / 16
  const ph = H - lh - gap * 3 - 56
  const pw = (ph * 9) / 16
  const label = (txt, x, y) => {
    ctx.fillStyle = '#cfe0ee'
    ctx.font = '600 15px "Avenir Next", Helvetica, sans-serif'
    ctx.textBaseline = 'top'
    ctx.fillText(txt, x, y)
  }
  const panel = (aspect, f, x, y, w, h) => {
    const [cw, ch] = aspect === 'portrait' ? [1080, 1920] : [1920, 1080]
    const c = document.createElement('canvas')
    c.width = cw
    c.height = ch
    const cc = c.getContext('2d')
    const camX = lerp(-0.25, 0, ease.out(invLerp(1, 60, f)))
    const v = nominalView(cw, ch, aspect, camX)
    drawBackground(cc, f, v, { W: cw, H: ch, aspect })
    standIns(cc, v)
    drawForeground(cc, f, v, { W: cw, H: ch, aspect })
    ctx.drawImage(c, x, y, w, h)
    label(`${aspect}  f${f}`, x, y + h + 4)
  }
  const px0 = (W - (pw * 3 + gap * 2)) / 2
  frames.forEach((f, i) => panel('portrait', f, px0 + i * (pw + gap), gap, pw, ph))
  frames.forEach((f, i) => panel('landscape', f, gap + i * (lw + gap), gap * 2 + ph + 24, lw, lh))
}

// Grey capsules where the dogs stand (spaniels on z 2.2, Piper on z 1.85), for checking the framing only.
function standIns(ctx, v) {
  const at = [[-0.55, 2.2, 1], [0.55, 2.2, 1], [0, 1.85, 0.58]]
  for (const [dx, z, h] of at) {
    const p = project(v, v.camX + dx, 0, z)
    ctx.fillStyle = 'rgba(40, 30, 40, 0.35)'
    ctx.beginPath()
    ctx.roundRect(p.sx - 0.2 * p.s, p.sy - h * p.s, 0.4 * p.s, h * p.s, 0.2 * p.s)
    ctx.fill()
  }
}
