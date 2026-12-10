// Shared math, camera and drawing helpers for the 2D dog film. Every module imports from here, so the three dogs,
// the world and the present share one look. Units: frames at 30 fps; world units where a spaniel standing on skates
// is 1.0 tall; screen pixels in the canvas (1080 x 1920 portrait, 1920 x 1080 landscape).

export const FPS = 30
export const FRAMES = 300

// ------------------------------------------------------------------------------------------------ math
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x))
export const lerp = (a, b, t) => a + (b - a) * t
export const invLerp = (a, b, x) => (b === a ? (x >= b ? 1 : 0) : clamp((x - a) / (b - a)))
export const smooth = (a, b, x) => {
  const t = invLerp(a, b, x)
  return t * t * (3 - 2 * t)
}
export const smoother = (a, b, x) => {
  const t = invLerp(a, b, x)
  return t * t * t * (t * (t * 6 - 15) + 10)
}
export const TAU = Math.PI * 2

export const ease = {
  linear: (t) => t,
  in: (t) => t * t,
  out: (t) => 1 - (1 - t) * (1 - t),
  inOut: (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2),
  inCubic: (t) => t * t * t,
  outCubic: (t) => 1 - Math.pow(1 - t, 3),
  inOutCubic: (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
  outBack: (t) => {
    const k = 1.70158
    return 1 + (k + 1) * Math.pow(t - 1, 3) + k * Math.pow(t - 1, 2)
  },
  outElastic: (t) =>
    t <= 0 ? 0 : t >= 1 ? 1 : Math.pow(2, -10 * t) * Math.sin(((t * 10 - 0.75) * TAU) / 3) + 1,
  hold: (t) => (t < 1 ? 0 : 1),
}

const mix = (a, b, t) => (Array.isArray(a) ? a.map((v, i) => lerp(v, b[i], t)) : lerp(a, b, t))

/** Keyframed value at frame f. list: [[frame, value, easeIntoThisKey?], ...] sorted by frame; values are numbers or
 *  arrays of numbers. Before the first key it holds the first value, after the last it holds the last. */
export function keys(list, f, defEase = ease.inOut) {
  if (f <= list[0][0]) return list[0][1]
  for (let i = 1; i < list.length; i++) {
    const [f1, v1, e] = list[i]
    if (f <= f1) {
      const [f0, v0] = list[i - 1]
      return mix(v0, v1, (e || defEase)(invLerp(f0, f1, f)))
    }
  }
  return list[list.length - 1][1]
}

/** A decaying wobble that starts at frame f0: amp * e^(-decay * t) * sin(freq * t), t in seconds. */
export function wobble(f, f0, amp, freqHz = 3, decay = 4) {
  if (f < f0) return 0
  const t = (f - f0) / FPS
  return amp * Math.exp(-decay * t) * Math.sin(TAU * freqHz * t)
}

/** Seeded random numbers (mulberry32): const r = rng(7); r() -> [0, 1). */
export function rng(seed) {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

// ------------------------------------------------------------------------------------------------ camera
/** A pinhole camera looking along +z from (camX, camY, camZ), focal length F in px, with the horizon (eye level) at
 *  screen y = horizonY. Ground is y = 0; +x is screen right; +z goes away from the camera.
 *  Returns screen x, y, the scale s (px per world unit at that depth) and the depth d. */
export function project(view, x, y, z) {
  const d = Math.max(1e-3, z - view.camZ)
  const s = view.F / d
  return { sx: view.W / 2 + (x - view.camX) * s, sy: view.horizonY - (y - view.camY) * s, s, d }
}

// ------------------------------------------------------------------------------------------------ palette
// A warm, soft night palette; STYLE.md may refine it. Modules should take colours from here so the film matches.
export const P = {
  ink: '#2a1d1a', // soft dark outline / features (never pure black)
  eye: '#1f1512',
  eyeWarm: '#4a2c1e',
  white: '#fffaf2',
  cheek: '#ff8f8f',
  tongue: '#f07a8a',
  tongueDark: '#d55a6c',
  nose: '#2b1d1a',
  skateBoot: '#fbf6ee',
  skateLace: '#d9cfc2',
  blade: '#cfd8e3',
  bladeShine: '#ffffff',
  shadow: 'rgba(10, 25, 50, 0.35)',
  // present (matches the wish list page)
  pine: '#1e4d38',
  pineDark: '#143a2a',
  sparkle: '#c9a84a',
  ribbon: '#b4283a',
  ribbonDark: '#7d141d',
  ribbonLight: '#e04a5c',
  kraft: '#d5bb93',
  kraftDark: '#b89a6e',
  inkBrown: '#2b1c10',
}

// ------------------------------------------------------------------------------------------------ drawing
export function withT(ctx, fn) {
  ctx.save()
  try {
    fn()
  } finally {
    ctx.restore()
  }
}

export function ellipsePath(ctx, x, y, rx, ry, rot = 0) {
  ctx.beginPath()
  ctx.ellipse(x, y, Math.max(0.01, rx), Math.max(0.01, ry), rot, 0, TAU)
}

/** A closed smooth curve through points [[x, y], ...] (Catmull-Rom as Beziers). Leaves the path open for fill(). */
export function blobPath(ctx, pts, tension = 1) {
  const n = pts.length
  ctx.beginPath()
  ctx.moveTo(pts[0][0], pts[0][1])
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n]
    const p1 = pts[i]
    const p2 = pts[(i + 1) % n]
    const p3 = pts[(i + 2) % n]
    const c1x = p1[0] + ((p2[0] - p0[0]) / 6) * tension
    const c1y = p1[1] + ((p2[1] - p0[1]) / 6) * tension
    const c2x = p2[0] - ((p3[0] - p1[0]) / 6) * tension
    const c2y = p2[1] - ((p3[1] - p1[1]) / 6) * tension
    ctx.bezierCurveTo(c1x, c1y, c2x, c2y, p2[0], p2[1])
  }
  ctx.closePath()
}

/** Fill the current path with a vertical gradient from `top` to `bottom` colour between y0 and y1. */
export function fillV(ctx, y0, y1, top, bottom) {
  const g = ctx.createLinearGradient(0, y0, 0, y1)
  g.addColorStop(0, top)
  g.addColorStop(1, bottom)
  ctx.fillStyle = g
  ctx.fill()
}

/** Fill the current path with a soft radial light: `light` at (lx, ly), fading to `base` at radius r. */
export function fillR(ctx, lx, ly, r, light, base) {
  const g = ctx.createRadialGradient(lx, ly, 0, lx, ly, r)
  g.addColorStop(0, light)
  g.addColorStop(1, base)
  ctx.fillStyle = g
  ctx.fill()
}

/** A soft oval contact shadow on the ice. */
export function contactShadow(ctx, x, y, rx, ry, alpha = 0.35) {
  withT(ctx, () => {
    const g = ctx.createRadialGradient(x, y, 0, x, y, rx)
    g.addColorStop(0, `rgba(8, 20, 40, ${alpha})`)
    g.addColorStop(1, 'rgba(8, 20, 40, 0)')
    ctx.translate(x, y)
    ctx.scale(1, ry / rx)
    ctx.translate(-x, -y)
    ctx.fillStyle = g
    ctx.beginPath()
    ctx.arc(x, y, rx, 0, TAU)
    ctx.fill()
  })
}

/** An additive glow (for bulbs, the moon, sparkles). color as 'r,g,b'. */
export function glow(ctx, x, y, r, rgb, alpha = 1) {
  withT(ctx, () => {
    ctx.globalCompositeOperation = 'lighter'
    const g = ctx.createRadialGradient(x, y, 0, x, y, r)
    g.addColorStop(0, `rgba(${rgb}, ${0.55 * alpha})`)
    g.addColorStop(0.35, `rgba(${rgb}, ${0.18 * alpha})`)
    g.addColorStop(1, `rgba(${rgb}, 0)`)
    ctx.fillStyle = g
    ctx.beginPath()
    ctx.arc(x, y, r, 0, TAU)
    ctx.fill()
  })
}

/** The house cartoon eye: a big dark oval with a warm glow at the bottom and two highlights, no visible white.
 *  r: eye height radius in px. o: { blink 0..1, lookX/lookY -1..1, happy 0..1 (^ arc), cross -1..1 (pupil toward
 *  the nose: +1 means toward screen right), sparkle (highlight scale, default 1), color }. */
export function drawEye(ctx, x, y, r, o = {}) {
  const blink = clamp(o.blink || 0)
  const happy = clamp(o.happy || 0)
  const lx = (o.lookX || 0) * r * 0.22 + (o.cross || 0) * r * 0.3
  const ly = (o.lookY || 0) * r * 0.18
  const rx = r * 0.86
  const open = 1 - blink
  withT(ctx, () => {
    if (open > 0.06 && happy < 0.999) {
      ctx.globalAlpha *= 1 - happy
      const ry = r * open
      ellipsePath(ctx, x + lx * 0.4, y + ly * 0.4 + r * (1 - open) * 0.35, rx, ry)
      const g = ctx.createRadialGradient(x + lx, y + ry * 0.45, r * 0.1, x + lx, y + ry * 0.2, r * 1.15)
      g.addColorStop(0, o.warm || P.eyeWarm)
      g.addColorStop(0.55, o.color || P.eye)
      g.addColorStop(1, o.color || P.eye)
      ctx.fillStyle = g
      ctx.fill()
      // highlights: a big one upper-left, a small one lower-right
      const sp = o.sparkle == null ? 1 : o.sparkle
      if (open > 0.35) {
        ctx.fillStyle = P.white
        ellipsePath(ctx, x + lx - r * 0.3, y + ly - r * 0.36 * open, r * 0.3 * sp, r * 0.3 * sp * Math.min(1, open * 1.2))
        ctx.fill()
        ellipsePath(ctx, x + lx + r * 0.32, y + ly + r * 0.3 * open, r * 0.12 * sp, r * 0.12 * sp)
        ctx.fill()
      }
    }
    // closed or happy: a soft upturned arc (a happy squint reads cute; a flat line reads sleepy)
    const arcA = Math.max(happy, open <= 0.06 ? 1 : 0)
    if (arcA > 0) {
      ctx.globalAlpha = arcA
      ctx.strokeStyle = o.color || P.eye
      ctx.lineCap = 'round'
      ctx.lineWidth = r * 0.28
      ctx.beginPath()
      if (happy > 0) ctx.arc(x, y + r * 0.35, r * 0.72, Math.PI * 1.15, Math.PI * 1.85)
      else ctx.arc(x, y - r * 0.15, r * 0.72, Math.PI * 0.15, Math.PI * 0.85)
      ctx.stroke()
    }
  })
}

export function drawCheek(ctx, x, y, r, alpha = 0.45, color = P.cheek) {
  withT(ctx, () => {
    const g = ctx.createRadialGradient(x, y, 0, x, y, r)
    g.addColorStop(0, color)
    g.addColorStop(1, 'rgba(255,143,143,0)')
    ctx.globalAlpha *= alpha
    ctx.fillStyle = g
    ellipsePath(ctx, x, y, r, r * 0.72)
    ctx.fill()
  })
}

/** A little white skate boot with a silver blade, toe pointing along `angle` (0 = toward screen right). w = boot
 *  length in px; (x, y) = the blade's contact point on the ice. */
export function drawSkate(ctx, x, y, w, angle = 0, boot = P.skateBoot) {
  withT(ctx, () => {
    ctx.translate(x, y)
    ctx.rotate(angle)
    const h = w * 0.55
    ctx.fillStyle = P.blade
    ctx.beginPath()
    ctx.roundRect(-w * 0.5, -w * 0.08, w * 1.0, w * 0.08, w * 0.04)
    ctx.fill()
    ctx.fillStyle = P.bladeShine
    ctx.fillRect(-w * 0.4, -w * 0.075, w * 0.5, w * 0.02)
    ctx.fillStyle = '#9aa6b5'
    ctx.fillRect(-w * 0.32, -w * 0.18, w * 0.06, w * 0.11)
    ctx.fillRect(w * 0.22, -w * 0.18, w * 0.06, w * 0.11)
    ctx.beginPath()
    ctx.moveTo(-w * 0.42, -w * 0.16)
    ctx.quadraticCurveTo(-w * 0.46, -w * 0.16 - h, -w * 0.18, -w * 0.18 - h)
    ctx.lineTo(w * 0.05, -w * 0.18 - h * 0.95)
    ctx.quadraticCurveTo(w * 0.12, -w * 0.4, w * 0.4, -w * 0.32)
    ctx.quadraticCurveTo(w * 0.52, -w * 0.26, w * 0.46, -w * 0.16)
    ctx.closePath()
    ctx.fillStyle = boot
    ctx.fill()
    ctx.strokeStyle = 'rgba(120, 110, 100, 0.35)'
    ctx.lineWidth = w * 0.03
    ctx.stroke()
  })
}

/** A triangle bandana tied at the neck: (x, y) = the knot line's centre, w = width, h = point depth, with the name
 *  written across it. */
export function drawBandana(ctx, x, y, w, h, color, text = '', textColor = '#fff7ea', dark = null) {
  withT(ctx, () => {
    ctx.beginPath()
    ctx.moveTo(x - w / 2, y)
    ctx.quadraticCurveTo(x, y + h * 0.12, x + w / 2, y)
    ctx.quadraticCurveTo(x + w * 0.18, y + h * 0.7, x, y + h)
    ctx.quadraticCurveTo(x - w * 0.18, y + h * 0.7, x - w / 2, y)
    ctx.closePath()
    fillV(ctx, y, y + h, color, dark || color)
    if (text) {
      ctx.fillStyle = textColor
      ctx.font = `700 ${Math.round(h * 0.3)}px "Avenir Next Rounded", "Arial Rounded MT Bold", "Avenir Next", Helvetica, sans-serif`
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(text, x, y + h * 0.36)
    }
  })
}

/** A kid-size hockey stick: grip at (x, y), shaft length len px along `angle` (0 = straight down), blade toward
 *  `bladeDir` (+1 right, -1 left). */
export function drawStick(ctx, x, y, len, angle, bladeDir = 1, shaft = '#c9893f', tape = '#fbf6ee') {
  withT(ctx, () => {
    ctx.translate(x, y)
    ctx.rotate(angle)
    const t = len * 0.045
    ctx.fillStyle = shaft
    ctx.beginPath()
    ctx.roundRect(-t / 2, 0, t, len, t / 2)
    ctx.fill()
    ctx.beginPath()
    ctx.moveTo(-t / 2, len - t * 0.5)
    ctx.quadraticCurveTo(0, len + t * 1.2, bladeDir * len * 0.3, len + t * 0.6)
    ctx.lineTo(bladeDir * len * 0.3, len - t * 0.6)
    ctx.quadraticCurveTo(bladeDir * t, len - t * 0.2, t / 2, len - t * 1.4)
    ctx.closePath()
    ctx.fillStyle = tape
    ctx.fill()
    ctx.fillStyle = 'rgba(0,0,0,0.12)'
    ctx.fillRect(-t / 2, 0, t, len * 0.12)
  })
}

/** A curly (scalloped) outline around an ellipse: n bumps of relative depth. For Oliver's curls and fluffy edges. */
export function scallopPath(ctx, cx, cy, rx, ry, n = 14, depth = 0.12, phase = 0) {
  ctx.beginPath()
  for (let i = 0; i <= n; i++) {
    const a0 = phase + (i / n) * TAU
    const a1 = phase + ((i + 0.5) / n) * TAU
    const a2 = phase + ((i + 1) / n) * TAU
    const p0 = [cx + Math.cos(a0) * rx, cy + Math.sin(a0) * ry]
    const p2 = [cx + Math.cos(a2) * rx, cy + Math.sin(a2) * ry]
    const c = [cx + Math.cos(a1) * rx * (1 + depth * 2), cy + Math.sin(a1) * ry * (1 + depth * 2)]
    if (i === 0) ctx.moveTo(p0[0], p0[1])
    if (i < n) ctx.quadraticCurveTo(c[0], c[1], p2[0], p2[1])
  }
  ctx.closePath()
}
