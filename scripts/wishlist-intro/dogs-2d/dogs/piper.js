// Piper: a small senior chocolate chihuahua in a pink knit sweater and a red snowflake bandana. Flat, round cartoon
// shapes per STYLE.md section 3. Everything is drawn in world units (ctx scaled by pose.s) with y pointing down, so a
// height h above the ice is local y = -h. Every spring and wobble is computed from the pose alone; nothing is kept
// between calls.
import { TAU, clamp, lerp, ease, keys, ellipsePath, blobPath, withT, drawCheek, drawSkate, drawBandana,
  contactShadow, glow, rng } from '../lib/kit.js'

export const HEIGHT = 0.58

const C = {
  fur: '#6e4029', furLight: '#8d5a3d', furShade: '#4a2a20', furMid: '#7a4a31',
  tan: '#c58f5a', tanShade: '#a87244', cream: '#f2dcc0', frost: '#fbeedd',
  ear: '#e5a49c', earShade: '#c47f7a', cheek: '#ff6f8f', rim: '255, 207, 154',
  sweater: '#f49cb9', rib: '#d97898', sweaterHi: '#ffc6d8', band: '#e98aab',
  red: '#d8343f', redShade: '#a5222c', flake: '#fff7ea',
  nose: '#2b1d1a', noseShine: '#6b5450', mouthIn: '#8a3d3f', mouthLine: '#9a6a50',
  tongue: '#f07a8a', tongueDark: '#d55a6c', eye: '#1f1512', eyeWarm: '#4a2c1e', white: '#fffaf2',
}

// ------------------------------------------------------------------------------------------------ 2D affine matrices
// [a, b, c, d, e, f] as canvas transform(): x' = a x + c y + e, y' = b x + d y + f.
const mul = (m, n) => [
  m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1],
  m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3],
  m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5],
]
const T = (x, y) => [1, 0, 0, 1, x, y]
const S = (x, y = x) => [x, 0, 0, y, 0, 0]
const R = (a) => {
  const c = Math.cos(a)
  const s = Math.sin(a)
  return [c, s, -s, c, 0, 0]
}
const chain = (...ms) => ms.reduce(mul)
const ap = (m, x, y) => ({ x: m[0] * x + m[2] * y + m[4], y: m[1] * x + m[3] * y + m[5] })
const inFrame = (ctx, m, fn) => withT(ctx, () => {
  ctx.transform(m[0], m[1], m[2], m[3], m[4], m[5])
  fn()
})

// ------------------------------------------------------------------------------------------------ the rig
// Turns a pose into frames and part placements. Used by drawPiper and by the anchor functions, so they agree.
function rig(p) {
  const s = p.s
  const dir = clamp(p.dir || 0, -1, 1)
  const sl = clamp(p.slide || 0)
  const d = dir < 0 ? -1 : 1
  const stride = p.stride || 0
  const sa = clamp(p.strideAmt || 0)
  const sn = clamp(p.sneeze || 0)

  // sneeze phases (STYLE 4): build-up 0-0.55, choo 0.55-0.7, recovery 0.7-1
  const hb = sn <= 0 ? 0 : sn < 0.55 ? ease.inOut(sn / 0.55) : sn < 0.7 ? 1 - ease.out((sn - 0.55) / 0.15) : 0
  const choo = sn < 0.55 ? 0 : sn < 0.7 ? ease.out((sn - 0.55) / 0.15) : clamp(1 - ((sn - 0.7) / 0.3) * 2.2)
  const rec = sn >= 0.7 && sn < 1 ? (sn - 0.7) / 0.3 : 0
  let snSq = 1
  if (sn > 0 && sn < 0.55) snSq = 1 + 0.035 * hb
  else if (sn >= 0.55 && sn < 0.7) snSq = lerp(1.035, 0.82, choo)
  else if (sn >= 0.7 && sn < 1) snSq = keys([[0, 0.82], [0.3, 1.06, ease.out], [0.6, 0.96], [1, 1]], rec)
  const wiggle = rec > 0.55 ? Math.sin(((rec - 0.55) / 0.45) * TAU * 1.5) * 0.07 * (1 - (rec - 0.55) / 0.45) : 0
  const recWob = rec > 0 ? Math.sin(rec * TAU * 2.2) * Math.exp(-3.5 * rec) : 0

  const q = (p.squash == null ? 1 : p.squash) * snSq
  const hip = Math.sin(TAU * stride) * 0.1 * sa // swizzle hip wiggle, alternating per stroke
  const leanT = (1 - sl) * ((p.lean || 0) + dir * 0.12 + hip + wiggle)
  const M0 = chain(T(p.x, p.y - (p.bob || 0) * s), S(s), S(1 / Math.sqrt(q), q), R(leanT))

  // body frame: a bean, standing upright or lying along the ice toward d
  const body = {
    cx: lerp(0, -d * 0.05, sl), cy: lerp(-0.195, -0.088, sl),
    a: lerp(0, d * Math.PI * 0.46, sl), hw: lerp(0.125, 0.088, sl), hh: lerp(0.125, 0.175, sl),
  }
  const bp = (u, v) => {
    const c = Math.cos(body.a)
    const sn2 = Math.sin(body.a)
    const x = u * body.hw
    const y = v * body.hh
    return [body.cx + c * x - sn2 * y, body.cy + sn2 * x + c * y]
  }

  // head: pivot at the neck, centred 0.425 up when standing; low and forward with the chin up in the slide
  let hx = lerp(0, d * 0.155, sl)
  let hy = lerp(-0.425, -0.205, sl)
  const nx = lerp(0, d * 0.1, sl)
  const ny = lerp(-0.3, -0.12, sl)
  hy += -0.012 * hb + 0.022 * choo
  if (p.tremble) {
    const r = rng(Math.floor(p.f || 0) * 7919 + 3)
    hx += (r() - 0.5) * 0.006 * p.tremble
    hy += (r() - 0.5) * 0.006 * p.tremble
  }
  const hr = (p.headTilt || 0) - 0.5 * (1 - sl) * hip + wiggle * 1.4 - d * 0.12 * sl + 0.05 * recWob
  const hsq = 1 + 0.03 * hb - 0.06 * choo
  const Mh = chain(M0, T(nx, ny), R(hr), T(hx - nx, hy - ny), S(1 / Math.sqrt(hsq), hsq))
  const turn = clamp((p.turn || 0) + sl * d * 0.3, -0.85, 0.85)
  const fy = -0.016 * hb + 0.01 * choo // features ride up as the head tips back, down on the choo

  // the same head with only 30 percent of the tilt: the bandana hangs from this, so it stays with the body
  const hrB = hr - 0.7 * (p.headTilt || 0)
  const MhB = chain(M0, T(nx, ny), R(hrB), T(hx - nx, hy - ny), S(1 / Math.sqrt(hsq), hsq))

  return { p, s, dir, d, sl, stride, sa, sn, hb, choo, rec, recWob, q, M0, body, bp, Mh, MhB, hr, hrB, turn, fy, hip }
}

// feature x placement under the three-quarter turn: shift toward the turn, compress the far half
function fx(r, x) {
  const t = r.turn
  return t * 0.09 + x * (x * t > 0 ? 1 - 0.35 * Math.abs(t) : 1 + 0.05 * Math.abs(t))
}

// ------------------------------------------------------------------------------------------------ anchors
/** Screen px of the top of her nose, where the hero snowflake sits. */
export function noseTip(pose) {
  const r = rig(pose)
  return ap(r.Mh, fx(r, 0), 0.052 + r.fy)
}
/** Screen px just under her chin (the present is trapped here in the slide). */
export function chinPoint(pose) {
  const r = rig(pose)
  return ap(r.Mh, fx(r, 0) * 0.5, 0.155)
}
/** Piper has no stick: the point on the ice between her skates (or under her chest in the slide). */
export function bladePoint(pose) {
  const r = rig(pose)
  const sl = r.sl
  return { x: pose.x + r.d * 0.12 * sl * pose.s, y: pose.y }
}
/** Screen px of a front paw's centre (side -1 = screen left, +1 = screen right), e.g. for the pat on the present. */
export function pawPoint(pose, side = 1) {
  const r = rig(pose)
  const a = armGeom(r, side)
  return ap(r.M0, a.paw[0], a.paw[1])
}
/** Optional helper: re-simulates Piper's ear spring (5 Hz, damping 0.6) from f0 to f against a driving angle
 *  (e.g. her head tilt plus lean as functions of frame) and returns the lag to pass as pose.ear. */
export function earFollow(drive, f, f0, hz = 5, damping = 0.6) {
  const k = (TAU * hz) ** 2
  const c = 2 * damping * TAU * hz
  const dt = 1 / 30
  let x = drive(f0)
  let v = 0
  const n = Math.max(0, Math.min(400, Math.floor(f - f0)))
  for (let i = 1; i <= n; i++) {
    const tgt = drive(f0 + i)
    for (let j = 0; j < 4; j++) {
      v += (k * (tgt - x) - c * v) * (dt / 4)
      x += v * (dt / 4)
    }
  }
  return x - drive(f0 + n)
}

// ------------------------------------------------------------------------------------------------ parts
function armGeom(r, side) {
  const { p, sl, d, bp } = r
  const sh = bp(side * 0.78, -0.5)
  const mode = p.arms || 'down'
  let paw
  let pawScale = 1
  if (mode === 'up') paw = [side * 0.215, -0.345]
  else if (mode === 'out') paw = [side * 0.17, -0.195] // short, drooping a little at the elbow: balance, not a T-pose
  else if (mode === 'forward') {
    paw = [side * 0.062, -0.205]
    pawScale = 1.25
  } else if (mode === 'wave' && side === 1) {
    const w = Math.sin((p.tail || 0) * 0.6)
    paw = [0.19 + 0.03 * w, -0.38 + 0.01 * Math.abs(w)]
  } else paw = [side * 0.062, -0.142]
  // slide: both paws peek out under the chin, hugging whatever is there
  const lead = side === d
  const slidePaw = [d * (lead ? 0.2 : 0.04), lead ? -0.03 : -0.028]
  paw = [lerp(paw[0], slidePaw[0], sl), lerp(paw[1], slidePaw[1], sl)]
  pawScale = lerp(pawScale, 1.05, sl)
  return { sh, paw, pawScale }
}

function drawArm(ctx, r, side, onlyPaw = false) {
  const { sh, paw, pawScale } = armGeom(r, side)
  const dx = paw[0] - sh[0]
  const dy = paw[1] - sh[1]
  const len = Math.hypot(dx, dy) || 1
  const ux = dx / len
  const uy = dy / len
  const wrist = [paw[0] - ux * 0.018, paw[1] - uy * 0.018]
  const st = [sh[0] + ux * 0.03, sh[1] + uy * 0.03]
  // arms out for balance bend a little at the elbow (it droops), so they never read as stiff rods
  const bend = (r.p.arms === 'out' ? 0.032 : 0) * (1 - r.sl)
  const elbow = [sh[0] + dx * 0.5, sh[1] + dy * 0.5 + bend * 2]
  const mid = [sh[0] + dx * 0.5, sh[1] + dy * 0.5 + bend]
  ctx.lineCap = 'round'
  if (!onlyPaw) {
    ctx.lineWidth = 0.046
    ctx.strokeStyle = C.fur
    ctx.beginPath()
    ctx.moveTo(st[0], st[1])
    ctx.quadraticCurveTo(elbow[0], elbow[1], wrist[0], wrist[1])
    ctx.stroke()
    ctx.strokeStyle = C.tan
    ctx.lineWidth = 0.043
    ctx.beginPath()
    ctx.moveTo(mid[0], mid[1])
    ctx.quadraticCurveTo((mid[0] + wrist[0]) / 2, (mid[1] + wrist[1]) / 2 + bend * 0.5, wrist[0], wrist[1])
    ctx.stroke()
  }
  // paw: a round mitten
  const pr = 0.0325 * pawScale
  ctx.fillStyle = C.tan
  ellipsePath(ctx, paw[0], paw[1], pr, pr * 0.86, Math.atan2(uy, ux))
  ctx.fill()
  ctx.fillStyle = 'rgba(255, 230, 190, 0.35)'
  ellipsePath(ctx, paw[0] - pr * 0.25, paw[1] - pr * 0.3, pr * 0.45, pr * 0.3)
  ctx.fill()
  if (onlyPaw) return
  // short ribbed sleeve over the shoulder
  const cx = sh[0] + ux * 0.03
  const cy = sh[1] + uy * 0.03
  const ang = Math.atan2(uy, ux)
  withT(ctx, () => {
    ctx.translate(cx, cy)
    ctx.rotate(ang)
    ctx.fillStyle = C.band
    ctx.beginPath()
    ctx.roundRect(-0.032, -0.036, 0.056, 0.072, 0.026)
    ctx.fill()
    ctx.strokeStyle = C.rib
    ctx.lineWidth = 0.006
    ctx.lineCap = 'round'
    for (const t of [-0.018, 0, 0.018]) {
      ctx.beginPath()
      ctx.moveTo(0.012, t)
      ctx.lineTo(-0.018, t * 1.05)
      ctx.stroke()
    }
  })
}

function legGeom(r, side) {
  const { p, sl, d, stride, sa, dir, bp } = r
  const hipPt = bp(side * 0.45, 0.82)
  // swizzle: feet out for 9 frames, in for 9 (two strokes per cycle)
  const ph = TAU * 2 * stride
  const sep = 0.052 + sa * 0.05 * (0.5 - 0.5 * Math.cos(ph))
  const toe = sa * Math.sin(ph) // + while the feet open
  let foot = [side * sep, 0]
  let facing = clamp(side * (0.55 + 0.25 * toe) + dir * 2.2, -1, 1)
  let rot = side * 0.04 * toe
  if (p.arms === 'up' && (p.bob || 0) > 0.01) rot += side * 0.12
  // slide: legs trail behind, soles up
  const sFoot = [-d * (side === d ? 0.25 : 0.31), side === d ? -0.075 : -0.13]
  foot = [lerp(foot[0], sFoot[0], sl), lerp(foot[1], sFoot[1], sl)]
  if (sl > 0) {
    facing = lerp(facing, d, sl)
    rot = lerp(rot, Math.PI - d * 0.35, sl)
  }
  const fw = Math.sign(facing || 1) * Math.max(0.4, Math.abs(facing))
  return { hipPt, foot, fw, rot }
}

function drawLeg(ctx, r, side) {
  const { hipPt, foot, fw, rot } = legGeom(r, side)
  const w = 0.11
  // the ankle: just above the boot top in the skate's own frame
  const ax = -0.12 * w * fw
  const ay = -0.62 * w
  const c = Math.cos(rot)
  const sn = Math.sin(rot)
  const ankle = [foot[0] + c * ax - sn * ay, foot[1] + sn * ax + c * ay]
  ctx.lineCap = 'round'
  ctx.lineWidth = 0.06
  ctx.strokeStyle = C.fur
  ctx.beginPath()
  ctx.moveTo(hipPt[0], hipPt[1])
  ctx.lineTo(lerp(hipPt[0], ankle[0], 0.5), lerp(hipPt[1], ankle[1], 0.5))
  ctx.stroke()
  ctx.strokeStyle = C.tan
  ctx.beginPath()
  ctx.moveTo(lerp(hipPt[0], ankle[0], 0.45), lerp(hipPt[1], ankle[1], 0.45))
  ctx.lineTo(ankle[0], ankle[1])
  ctx.stroke()
  withT(ctx, () => {
    ctx.translate(foot[0], foot[1])
    ctx.rotate(rot)
    ctx.scale(fw, 1)
    drawSkate(ctx, 0, 0, w, 0)
  })
}

function drawTail(ctx, r) {
  const { p, dir, sl, d, bp, body } = r
  const side = sl > 0.5 ? -d : dir > 0.1 ? -1 : dir < -0.1 ? 1 : -1
  const base = bp(side * 0.5, 0.5)
  // fastest wag in the cast: the phase comes in, the module turns it into a swing about the base
  const wag = 0.42 * Math.sin(p.tail || 0)
  const ang = body.a + wag * side
  withT(ctx, () => {
    ctx.translate(base[0], base[1])
    ctx.rotate(ang)
    ctx.scale(side, 1)
    // sickle centreline (cubic), tapered fill, slight curl at the tip
    const P0 = [0, 0]
    const P1 = [0.07, -0.01]
    const P2 = [0.15, -0.08]
    const P3 = [0.12, -0.155]
    const pts = []
    const N = 18
    for (let i = 0; i <= N; i++) {
      const t = i / N
      const mt = 1 - t
      const x = mt ** 3 * P0[0] + 3 * mt * mt * t * P1[0] + 3 * mt * t * t * P2[0] + t ** 3 * P3[0]
      const y = mt ** 3 * P0[1] + 3 * mt * mt * t * P1[1] + 3 * mt * t * t * P2[1] + t ** 3 * P3[1]
      pts.push([x, y, 0.016 * (1 - t) + 0.006])
    }
    const left = []
    const right = []
    for (let i = 0; i <= N; i++) {
      const a = pts[Math.max(0, i - 1)]
      const b = pts[Math.min(N, i + 1)]
      let nx = -(b[1] - a[1])
      let ny = b[0] - a[0]
      const l = Math.hypot(nx, ny) || 1
      nx /= l
      ny /= l
      left.push([pts[i][0] + nx * pts[i][2], pts[i][1] + ny * pts[i][2]])
      right.push([pts[i][0] - nx * pts[i][2], pts[i][1] - ny * pts[i][2]])
    }
    ctx.beginPath()
    ctx.moveTo(left[0][0], left[0][1])
    for (const q of left) ctx.lineTo(q[0], q[1])
    const e = pts[N]
    ctx.arc(e[0], e[1], e[2], Math.atan2(left[N][1] - e[1], left[N][0] - e[0]),
      Math.atan2(right[N][1] - e[1], right[N][0] - e[0]))
    for (let i = N; i >= 0; i--) ctx.lineTo(right[i][0], right[i][1])
    ctx.closePath()
    ctx.fillStyle = C.fur
    ctx.fill()
  })
}

function bodyPath(ctx, r, hemSway) {
  const { bp } = r
  ctx.beginPath()
  const N = 96
  for (let i = 0; i <= N; i++) {
    const th = (i / N) * TAU
    let u = Math.cos(th)
    let v = Math.sin(th)
    u *= 1 - 0.12 * Math.max(0, -v) // narrower shoulders, round belly
    const w = clamp((v - 0.45) / 0.25)
    const k = 1 + 0.045 * Math.abs(Math.sin(th * 9)) * w // scalloped hem
    u *= k
    v *= k
    u += hemSway * Math.max(0, v - 0.3)
    const [x, y] = bp(u, v)
    if (i === 0) ctx.moveTo(x, y)
    else ctx.lineTo(x, y)
  }
  ctx.closePath()
}

function drawBody(ctx, r) {
  const { bp, sa, stride, recWob, p } = r
  const hemSway = 0.06 * sa * Math.sin(TAU * 2 * stride - 1.2) + 0.08 * recWob - 0.05 * (p.lean || 0)
  // fill with one soft radial light from the upper left
  bodyPath(ctx, r, hemSway)
  const L = bp(-0.45, -0.5)
  const g = ctx.createRadialGradient(L[0], L[1], 0.01, L[0], L[1], 0.3)
  g.addColorStop(0, '#fab4cb')
  g.addColorStop(0.55, C.sweater)
  g.addColorStop(1, '#e48dab')
  ctx.fillStyle = g
  ctx.fill()
  withT(ctx, () => {
    bodyPath(ctx, r, hemSway)
    ctx.clip()
    // rib lines that follow the body's roundness
    ctx.strokeStyle = C.rib
    ctx.lineWidth = 0.007
    ctx.lineCap = 'round'
    for (const u0 of [-0.56, -0.19, 0.19, 0.56]) {
      ctx.beginPath()
      for (let i = 0; i <= 12; i++) {
        const v = lerp(-0.5, 0.62, i / 12)
        const u = u0 * Math.sqrt(1 - v * v * 0.55) + hemSway * Math.max(0, v - 0.3)
        const [x, y] = bp(u, v)
        if (i === 0) ctx.moveTo(x, y)
        else ctx.lineTo(x, y)
      }
      ctx.stroke()
    }
    // hem band
    ctx.beginPath()
    for (let i = 0; i <= 16; i++) {
      const u = lerp(-1.3, 1.3, i / 16)
      const [x, y] = bp(u + hemSway * 0.4, 0.66 + 0.07 * (1 - u * u))
      if (i === 0) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
    }
    let q = bp(1.3, 1.6)
    ctx.lineTo(q[0], q[1])
    q = bp(-1.3, 1.6)
    ctx.lineTo(q[0], q[1])
    ctx.closePath()
    ctx.fillStyle = C.band
    ctx.fill()
    ctx.strokeStyle = C.rib
    ctx.lineWidth = 0.006
    for (let i = -3; i <= 3; i++) {
      const u = i * 0.26
      const v0 = 0.7 + 0.07 * (1 - u * u)
      const a = bp(u + hemSway * 0.4, v0 + 0.04)
      const b = bp(u + hemSway * 0.55, v0 + 0.2)
      ctx.beginPath()
      ctx.moveTo(a[0], a[1])
      ctx.lineTo(b[0], b[1])
      ctx.stroke()
    }
    // collar band (scalloped lower edge), mostly under the chin and bandana
    ctx.beginPath()
    let first = true
    for (let i = 0; i <= 24; i++) {
      const u = lerp(-1.1, 1.1, i / 24)
      const v = -0.58 + 0.12 * (1 - u * u) + 0.035 * Math.abs(Math.sin(i * Math.PI / 3))
      const [x, y] = bp(u, v)
      if (first) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
      first = false
    }
    q = bp(1.1, -1.4)
    ctx.lineTo(q[0], q[1])
    q = bp(-1.1, -1.4)
    ctx.lineTo(q[0], q[1])
    ctx.closePath()
    ctx.fillStyle = C.band
    ctx.fill()
    // warm rim from behind along the top of the sweater
    const top = bp(0, -1)
    const rg = ctx.createLinearGradient(0, top[1] - 0.01, 0, top[1] + 0.4 * 0.25)
    rg.addColorStop(0, `rgba(${C.rim}, 0.6)`)
    rg.addColorStop(1, `rgba(${C.rim}, 0)`)
    bodyPath(ctx, r, hemSway)
    ctx.strokeStyle = rg
    ctx.lineWidth = 0.024
    ctx.stroke()
  })
}

function drawSnowflakeMini(ctx, x, y, r, rot) {
  withT(ctx, () => {
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.strokeStyle = C.flake
    ctx.lineWidth = r * 0.32
    ctx.lineCap = 'round'
    ctx.beginPath()
    for (let i = 0; i < 3; i++) {
      const a = (i / 3) * Math.PI
      ctx.moveTo(Math.cos(a) * r, Math.sin(a) * r)
      ctx.lineTo(-Math.cos(a) * r, -Math.sin(a) * r)
    }
    ctx.stroke()
  })
}

function drawScarf(ctx, r) {
  const { M0, MhB, sl, d, hrB } = r
  // knot line hangs from the neck; it follows the head a little (at most 0.3 of a head tilt, so the point never
  // flips out like a flag)
  const nk = ap(chain(MhB), 0, 0.14)
  const inv = invert(M0)
  const k = ap(inv, nk.x, nk.y)
  const m = chain(T(k.x, k.y), R(hrB * 0.5 + sl * d * 0.25))
  inFrame(ctx, m, () => {
    // the knot's two little tips poke out on the viewer's left
    ctx.fillStyle = C.redShade
    ellipsePath(ctx, -0.12, -0.004, 0.026, 0.016, -0.5)
    ctx.fill()
    ctx.fillStyle = C.red
    ellipsePath(ctx, -0.135, 0.012, 0.022, 0.014, 0.6)
    ctx.fill()
    drawBandana(ctx, 0, -0.008, 0.26, 0.12, C.red, '', '#fff7ea', C.redShade)
    drawSnowflakeMini(ctx, -0.05, 0.022, 0.011, 0.2)
    drawSnowflakeMini(ctx, 0.045, 0.026, 0.01, 0.5)
    drawSnowflakeMini(ctx, -0.002, 0.07, 0.012, 0.1)
  })
}

function invert(m) {
  const det = m[0] * m[3] - m[1] * m[2]
  const a = m[3] / det
  const b = -m[1] / det
  const c = -m[2] / det
  const dd = m[0] / det
  return [a, b, c, dd, -(a * m[4] + c * m[5]), -(b * m[4] + dd * m[5])]
}

// ------------------------------------------------------------------------------------------------ head
function headPath(ctx, r) {
  const t = r.turn
  const near = 1 + 0.03 * Math.abs(t)
  const far = 1 - 0.06 * Math.abs(t)
  const pts = [
    [0, -0.155], [0.095, -0.138], [0.162, -0.088], [0.19, -0.015], [0.182, 0.055], [0.142, 0.112], [0.07, 0.15],
    [0, 0.157], [-0.07, 0.15], [-0.142, 0.112], [-0.182, 0.055], [-0.19, -0.015], [-0.162, -0.088], [-0.095, -0.138],
  ].map(([x, y]) => [x * (x * t > 0 ? far : near) + t * 0.012, y])
  blobPath(ctx, pts)
}

function earPath(ctx, L, bend) {
  const k = L / 0.155
  const b = bend
  blobPath(ctx, [
    [-0.058, 0.035], [-0.064, -0.03 * k], [-0.047 + b * 0.25, -0.085 * k], [-0.022 + b * 0.7, -0.136 * k],
    [b, -0.158 * k], [0.022 + b * 0.75, -0.142 * k], [0.054 + b * 0.3, -0.09 * k], [0.072, -0.03 * k],
    [0.062, 0.035], [0, 0.055],
  ])
}

function drawEar(ctx, r, side, o) {
  // o: { ang, L, bend, wx, fwd }; drawn in head-local space; side -1 = screen left (mirrored)
  const base = [side * 0.112 + r.turn * 0.03, -0.112]
  withT(ctx, () => {
    ctx.translate(base[0], base[1])
    ctx.rotate(side * o.ang)
    ctx.scale(side * o.wx, 1)
    const bend = o.bend * side
    earPath(ctx, o.L, bend)
    const g = ctx.createRadialGradient(-0.03, -o.L * 0.75, 0.005, -0.03, -o.L * 0.75, o.L * 1.1)
    g.addColorStop(0, '#80503a')
    g.addColorStop(1, '#623823')
    ctx.fillStyle = g
    ctx.fill()
    // inner ear, inset 25 percent, swinging toward the viewer when forward and hiding when back
    const inner = clamp(0.74 + 0.1 * o.fwd, 0.35, 0.85)
    const shrink = o.fwd < 0 ? 1 + 0.55 * o.fwd : 1
    withT(ctx, () => {
      const ax = -0.004
      const ay = -0.035
      ctx.translate(ax, ay)
      ctx.scale(inner * shrink, inner * (0.95 + 0.05 * shrink))
      ctx.translate(-ax, -ay)
      earPath(ctx, o.L, bend)
      ctx.fillStyle = C.ear
      ctx.fill()
      ctx.clip()
      ctx.fillStyle = C.earShade
      ellipsePath(ctx, -0.052, -0.01, 0.045, o.L * 0.62, 0.15)
      ctx.fill()
      ellipsePath(ctx, 0, 0.04, 0.08, 0.045)
      ctx.fill()
    })
    // rim from behind along the ear's outer edge
    withT(ctx, () => {
      earPath(ctx, o.L, bend)
      ctx.clip()
      const rg = ctx.createLinearGradient(0, -o.L - 0.01, 0, -o.L * 0.45)
      rg.addColorStop(0, `rgba(${C.rim}, 0.65)`)
      rg.addColorStop(1, `rgba(${C.rim}, 0)`)
      ctx.strokeStyle = rg
      ctx.lineWidth = 0.022
      earPath(ctx, o.L, bend)
      ctx.stroke()
    })
  })
}

// a fill for the lids that continues the head's own radial light (eye space = head space shifted and x-scaled)
function lidFill(ctx, o) {
  if (o.hx == null) return C.furMid
  const sx = o.sx || 1
  const cx = (-0.07 - o.hx) / sx
  const cy = -0.08 - o.hy
  const g = ctx.createRadialGradient(cx, cy, 0.01, cx, cy, 0.3)
  g.addColorStop(0, '#85543b')
  g.addColorStop(0.55, C.fur)
  g.addColorStop(1, '#5f3624')
  return g
}

// the house eye with real lids, so the smug half-blink and the sneeze squeeze read clearly
function drawPiperEye(ctx, x, y, rr, o) {
  const blink = clamp(o.blink || 0)
  const happy = clamp(o.happy || 0)
  const squeeze = clamp(o.squeeze || 0)
  const lx = (o.lookX || 0) * rr * 0.22 + (o.cross || 0) * rr * 0.34
  const ly = (o.lookY || 0) * rr * 0.18
  const rx = rr * 0.86
  const sp = o.sparkle == null ? 1.1 : o.sparkle
  // cheeks push up from below; past 0.6 they rise faster, so the open eye is nearly covered by the time the squint
  // arc fades in (no see-through ring on the way into or out of a happy squint)
  const lower = happy * 0.55 + 0.45 * clamp((happy - 0.6) / 0.34)
  const arcHappy = clamp((happy - 0.72) / 0.22)
  const closed = clamp((blink + lower * 0.9 - 0.9) / 0.1) // lids meet
  const shut = Math.max(closed, squeeze)
  withT(ctx, () => {
    ctx.translate(x, y)
    ctx.scale(o.sx || 1, 1)
    if (o.squint) {
      ctx.translate(0, rr * 0.5)
      ctx.scale(1 + 0.08 * o.squint, 1 - 0.55 * o.squint)
      ctx.translate(0, -rr * 0.5)
    }
    const openA = (1 - arcHappy) * (1 - shut)
    const cr = o.cross || 0
    const cA = Math.abs(cr)
    if (openA > 0.01) {
      withT(ctx, () => {
        const a0 = ctx.globalAlpha
        ctx.globalAlpha *= openA
        const ex = lx * 0.4 + cr * rr * 0.22
        const ey = ly * 0.4
        // cross-eyed: each oval tips so its inner corner dips toward the nose (cr > 0 is the left eye)
        const rot = cr * 0.24
        ellipsePath(ctx, ex, ey, rx, rr, rot)
        const g = ctx.createRadialGradient(lx, ey + rr * 0.45, rr * 0.1, lx, ey + rr * 0.2, rr * 1.15)
        g.addColorStop(0, C.eyeWarm)
        g.addColorStop(0.55, C.eye)
        g.addColorStop(1, C.eye)
        ctx.fillStyle = g
        ctx.fill()
        ctx.save()
        ellipsePath(ctx, ex, ey, rx * 1.02, rr * 1.02, rot)
        ctx.clip()
        ctx.fillStyle = C.white
        // highlights stay upper left and identical in both eyes; while she is cross-eyed they ignore the cross and
        // the downward look, and the big one shrinks, so the dark ovals (not white discs) carry the gag
        const lx0 = (o.lookX || 0) * rr * 0.22
        const hx = lerp(lx, lx0 * 0.3, cA)
        const hy = lerp(ly, -rr * 0.04, cA)
        const spB = lerp(sp, Math.min(sp, 1.1), cA) * lerp(0.3, 0.22, cA)
        const spS = lerp(sp, Math.min(sp, 1.1), cA) * 0.12
        ellipsePath(ctx, hx - rr * 0.3, hy - rr * 0.36, rr * spB, rr * spB)
        ctx.fill()
        ellipsePath(ctx, hx + rr * 0.32, hy + rr * 0.3, rr * spS, rr * spS)
        ctx.fill()
        // lids: fur-coloured, clipped to the eye, the upper one a gentle curve. They are drawn solid even while the
        // open eye fades into a squint arc, so no see-through ring of the eye shows under them
        ctx.globalAlpha = a0
        if (blink > 0.01) {
          const yl = ey - rr * 1.05 + rr * 2.1 * blink
          // lidCurve 0..1 rounds the lid's edge like the eyeball under it, so a passing blink reads soft, not the
          // flat, unimpressed lid of her smug look (0, the default)
          const lc = clamp(o.lidCurve || 0)
          const cy = yl + rr * (0.06 + 0.8 * lc)
          const ue = rr * 0.35 * lc
          ctx.beginPath()
          ctx.moveTo(-rx * 1.3, ey - rr * 1.3)
          ctx.lineTo(rx * 1.3, ey - rr * 1.3)
          const tl = (o.lidTilt || 0) * rr * 0.3 * -(o.side || 1)
          ctx.lineTo(rx * 1.3, yl - rr * 0.04 - tl * 1.3 - ue)
          ctx.quadraticCurveTo(0, cy, -rx * 1.3, yl - rr * 0.04 + tl * 1.3 - ue)
          ctx.closePath()
          ctx.fillStyle = lidFill(ctx, o)
          ctx.fill()
          ctx.strokeStyle = C.furShade
          ctx.lineWidth = rr * 0.12
          ctx.beginPath()
          const tl2 = (o.lidTilt || 0) * rr * 0.3 * -(o.side || 1)
          ctx.moveTo(-rx * 1.1, yl - rr * 0.02 + tl2 * 1.1 - ue * 0.85)
          ctx.quadraticCurveTo(0, cy, rx * 1.1, yl - rr * 0.02 - tl2 * 1.1 - ue * 0.85)
          ctx.stroke()
        }
        if (lower > 0.01) {
          const yb = ey + rr * 1.05 - rr * 2.1 * lower
          ctx.beginPath()
          ctx.moveTo(-rx * 1.3, ey + rr * 1.3)
          ctx.lineTo(rx * 1.3, ey + rr * 1.3)
          ctx.lineTo(rx * 1.3, yb + rr * 0.25)
          ctx.quadraticCurveTo(0, yb - rr * 0.35, -rx * 1.3, yb + rr * 0.25)
          ctx.closePath()
          ctx.fillStyle = lidFill(ctx, o)
          ctx.fill()
        }
        ctx.restore()
      })
    }
    ctx.strokeStyle = C.eye
    ctx.lineCap = 'round'
    ctx.lineJoin = 'round'
    ctx.lineWidth = rr * 0.28
    if (squeeze > 0.01) {
      // tight sneeze squeeze: > < pointing at the nose
      ctx.globalAlpha = squeeze
      const sd = o.side || 1 // -1 left eye: '>' points right
      ctx.beginPath()
      ctx.moveTo(sd * rx * 0.6, -rr * 0.5)
      ctx.lineTo(-sd * rx * 0.55, rr * 0.02)
      ctx.lineTo(sd * rx * 0.6, rr * 0.5)
      ctx.stroke()
      ctx.globalAlpha = 1
    }
    const closedA = closed * (1 - squeeze)
    if (arcHappy > 0.01 && closedA < 0.5) {
      ctx.globalAlpha = arcHappy * (1 - squeeze)
      ctx.beginPath()
      ctx.arc(0, rr * 0.35, rr * 0.72, Math.PI * 1.15, Math.PI * 1.85)
      ctx.stroke()
    } else if (closedA > 0.01) {
      ctx.globalAlpha = closedA
      ctx.beginPath()
      ctx.arc(0, -rr * 0.15, rr * 0.72, Math.PI * 0.15, Math.PI * 0.85)
      ctx.stroke()
    }
  })
}

function drawFlake(ctx, x, y, rad, sq = 1) {
  withT(ctx, () => {
    ctx.translate(x, y)
    ctx.scale(1 / Math.sqrt(sq), sq)
    ctx.rotate(0.12)
    ctx.lineCap = 'round'
    const arms = () => {
      ctx.beginPath()
      for (let i = 0; i < 6; i++) {
        const a = (i / 6) * TAU
        const c = Math.cos(a)
        const s = Math.sin(a)
        ctx.moveTo(0, 0)
        ctx.lineTo(c * rad, s * rad)
        const bx = c * rad * 0.55
        const by = s * rad * 0.55
        for (const sgn of [-1, 1]) {
          const a2 = a + sgn * 0.75
          ctx.moveTo(bx, by)
          ctx.lineTo(bx + Math.cos(a2) * rad * 0.35, by + Math.sin(a2) * rad * 0.35)
        }
      }
    }
    arms()
    ctx.strokeStyle = '#cfe2ff'
    ctx.lineWidth = rad * 0.3
    ctx.stroke()
    arms()
    ctx.strokeStyle = '#ffffff'
    ctx.lineWidth = rad * 0.16
    ctx.stroke()
    ctx.fillStyle = '#ffffff'
    ellipsePath(ctx, 0, 0, rad * 0.16, rad * 0.16)
    ctx.fill()
  })
  glow(ctx, x - rad * 0.3, y - rad * 0.3, rad * 1.6, '220, 236, 255', 0.55)
}

function drawHead(ctx, r) {
  const { p, sl, d, hb, choo, rec, recWob, turn, fy, stride, sa, sn } = r
  const at = Math.abs(turn)

  // ---- ears (behind the head)
  const earUp = clamp((p.earUp || 0) + 0.7 * hb + 0.4 * choo, -1, 1.4)
  const fwd = clamp((p.earFwd || 0) - 0.6 * sl, -1, 1)
  let spread = 0.384 - 0.12 * Math.max(0, earUp) + 0.55 * Math.max(0, -earUp) + 0.45 * choo + 0.04 * recWob
  let L = 0.155 * (1 + 0.07 * Math.max(0, earUp) - 0.05 * Math.max(0, -earUp) + 0.05 * choo)
  L *= 1 - 0.18 * Math.abs(fwd)
  const swing = (p.ear || 0) - d * 0.48 * sl
  const jig = 0.006 * sa * Math.sin(TAU * 2 * (p.stride || 0) - 1.4)
  const bendBase = -0.075 * (p.ear || 0) + jig + 0.014 * recWob + 0.01 * choo * 0
  const wx = 1 + 0.12 * Math.max(0, fwd)
  for (const side of [-1, 1]) {
    const farSide = side * turn > 0
    drawEar(ctx, r, side, {
      ang: spread + (side === -1 ? 0.03 : 0) + side * swing * 1 - (fwd > 0 ? 0.1 * fwd : 0),
      L: L * (side === -1 ? 1 : 0.985),
      bend: (bendBase * side + (side === -1 ? 0.002 : 0)) * side,
      wx: wx * (farSide ? 1 - 0.28 * at : 1),
      fwd,
    })
  }

  // ---- head mass
  headPath(ctx, r)
  const g = ctx.createRadialGradient(-0.07, -0.08, 0.01, -0.07, -0.08, 0.3)
  g.addColorStop(0, '#85543b')
  g.addColorStop(0.55, C.fur)
  g.addColorStop(1, '#5f3624')
  ctx.fillStyle = g
  ctx.fill()

  withT(ctx, () => {
    headPath(ctx, r)
    ctx.clip()
    // cream muzzle (two soft cheek lobes meeting under the nose) and the senior frosting on the chin
    const mx = fx(r, 0)
    withT(ctx, () => {
      ctx.translate(mx, fy)
      ctx.scale(1 - 0.12 * at, 1)
      ctx.fillStyle = C.cream
      blobPath(ctx, [
        [-0.03, 0.038], [0, 0.044], [0.03, 0.038], [0.068, 0.07], [0.088, 0.112], [0.056, 0.15], [0, 0.162],
        [-0.056, 0.15], [-0.088, 0.112], [-0.068, 0.07],
      ])
      ctx.fill()
      ctx.fillStyle = C.frost
      ellipsePath(ctx, 0, 0.152, 0.06, 0.03)
      ctx.fill()
    })
    // rim light along the crown
    const rg = ctx.createLinearGradient(0, -0.16, 0, -0.16 + 0.31 * 0.4)
    rg.addColorStop(0, `rgba(${C.rim}, 0.6)`)
    rg.addColorStop(1, `rgba(${C.rim}, 0)`)
    headPath(ctx, r)
    ctx.strokeStyle = rg
    ctx.lineWidth = 0.024
    ctx.stroke()
  })

  // ---- eyes and brows
  const cross = clamp(p.cross || 0)
  const blink = clamp(p.blink || 0)
  const happy = clamp(p.happy || 0)
  const smug = blink > 0.25 && blink < 0.9 ? happy : 0
  // eyes: '> <' while the choo is strong, then they open out of a squint (never a see-through fade)
  const squeeze = choo > 0.45 && sn < 0.85 ? 1 : 0
  const chooSquint = squeeze ? 0 : clamp(choo / 0.45) * 0.85
  const buildBlink = 0
  const ey = 0.015 + fy
  const lookY = (p.lookY || 0) * 1.6 + cross * 0.5 // a look up or down moves the highlights well clear (late only)
  for (const side of [-1, 1]) {
    const farSide = side * turn > 0
    drawPiperEye(ctx, fx(r, side * (0.0925 - 0.01 * cross)), ey + 0.004 * cross, 0.0525 * (1 - 0.06 * cross), {
      blink: Math.max(blink, buildBlink),
      happy,
      squint: Math.max(hb * 0.6, chooSquint),
      lidTilt: smug * 0.5,
      hx: fx(r, side * 0.0925),
      hy: ey,
      lookX: (p.lookX || 0) + Math.sign(turn) * Math.max(0, at - 0.5) * 1.6, // past 0.5 the highlights follow the turn
      lookY,
      cross: -side * cross,
      sparkle: p.sparkle == null ? 1.1 : p.sparkle,
      squeeze,
      side,
      lidCurve: p.lidCurve || 0,
      sx: farSide ? 1 - 0.3 * at : 1,
    })
  }
  const browUp = (p.brow || 0) + 0.9 * cross + 0.8 * hb - 0.6 * smug - 0.5 * choo
  const skew = p.browSkew || 0
  for (const side of [-1, 1]) {
    const up = browUp + side * skew
    const inward = Math.max(0, -up) * 0.012 + 0.0
    // close over the eye (STYLE: about 0.03 above it) so the brow acting reads with the eyes
    const bx = fx(r, side * (0.068 - inward))
    const by = -0.05 + fy - 0.012 * Math.min(up, 1.4)
    ctx.fillStyle = C.tan
    ellipsePath(ctx, bx, by, 0.0175, 0.0125, side * (-0.25 * Math.min(0, up) + 0.1 * Math.max(0, up)) * -1)
    ctx.fill()
  }

  // ---- cheeks
  for (const side of [-1, 1]) drawCheek(ctx, fx(r, side * 0.125), 0.07 + fy, 0.034, 0.25, C.cheek)

  // ---- nose, wrinkle, mouth, blep
  const nx = fx(r, 0)
  const ny = 0.08 + fy
  if (hb > 0.05) {
    ctx.strokeStyle = C.mouthLine
    ctx.globalAlpha = hb
    ctx.lineWidth = 0.006
    ctx.lineCap = 'round'
    for (const k of [0, 1]) {
      ctx.beginPath()
      ctx.moveTo(nx - 0.016, ny - 0.03 - k * 0.009)
      ctx.quadraticCurveTo(nx, ny - 0.036 - k * 0.009, nx + 0.016, ny - 0.03 - k * 0.009)
      ctx.stroke()
    }
    ctx.globalAlpha = 1
  }
  const nw = 1 + 0.08 * hb
  ctx.fillStyle = C.nose
  blobPath(ctx, [
    [nx - 0.03 * nw, ny - 0.011], [nx, ny - 0.017], [nx + 0.03 * nw, ny - 0.011], [nx + 0.025, ny + 0.007],
    [nx, ny + 0.02], [nx - 0.025, ny + 0.007],
  ])
  ctx.fill()
  ctx.fillStyle = C.noseShine
  ellipsePath(ctx, nx - 0.013, ny - 0.009, 0.006, 0.0032, -0.25)
  ctx.fill()

  let mouth = p.mouth || 'smile'
  let oSize = 1
  if (sn > 0 && sn < 0.55 && hb > 0.35) {
    mouth = 'o'
    oSize = 0.5 + 0.5 * hb
  } else if (choo > 0.3) {
    mouth = 'open'
  }
  const my = 0.106 + fy
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'
  ctx.strokeStyle = C.mouthLine
  ctx.lineWidth = 0.007
  const drawW = (wide) => {
    ctx.beginPath()
    ctx.moveTo(nx, ny + 0.018)
    ctx.lineTo(nx, my + 0.002)
    ctx.moveTo(nx - 0.05 * wide, my - 0.004 * wide)
    ctx.quadraticCurveTo(nx - 0.026 * wide, my + 0.03 * wide, nx, my + 0.002)
    ctx.quadraticCurveTo(nx + 0.026 * wide, my + 0.03 * wide, nx + 0.05 * wide, my - 0.004 * wide)
    ctx.stroke()
  }
  if (mouth === 'open') {
    const big = choo > 0.3 ? 0.8 : 1
    ctx.beginPath()
    ctx.moveTo(nx - 0.04 * big, my)
    ctx.quadraticCurveTo(nx, my + 0.008, nx + 0.04 * big, my)
    ctx.bezierCurveTo(nx + 0.04 * big, my + 0.045 * big, nx - 0.04 * big, my + 0.045 * big, nx - 0.04 * big, my)
    ctx.closePath()
    ctx.fillStyle = C.mouthIn
    ctx.fill()
    withT(ctx, () => {
      ctx.clip()
      ctx.fillStyle = C.tongue
      ellipsePath(ctx, nx + 0.004, my + 0.04 * big, 0.026 * big, 0.019 * big)
      ctx.fill()
    })
    ctx.beginPath()
    ctx.moveTo(nx, ny + 0.018)
    ctx.lineTo(nx, my + 0.004)
    ctx.moveTo(nx - 0.04 * big, my)
    ctx.quadraticCurveTo(nx - 0.05 * big, my - 0.002, nx - 0.054 * big, my - 0.01)
    ctx.moveTo(nx + 0.04 * big, my)
    ctx.quadraticCurveTo(nx + 0.05 * big, my - 0.002, nx + 0.054 * big, my - 0.01)
    ctx.stroke()
  } else if (mouth === 'o') {
    ctx.fillStyle = C.mouthIn
    ellipsePath(ctx, nx, my + 0.018, 0.015 * oSize, 0.018 * oSize)
    ctx.fill()
    ctx.beginPath()
    ctx.moveTo(nx, ny + 0.018)
    ctx.lineTo(nx, my + 0.0 - 0.002)
    ctx.stroke()
  } else {
    // blep first, so the lip line tucks over it
    const bl = Math.max(0, p.blep || 0)
    if (bl > 0.01) {
      const bw = 0.05 * Math.min(1.08, 0.55 + 0.45 * bl) // the top of the spec's size: still just a tip
      const bh = 0.028 * bl
      const bx = nx + 0.013
      const by = my + 0.01
      ctx.fillStyle = C.tongue
      ctx.beginPath()
      ctx.moveTo(bx - bw / 2, by - 0.006)
      ctx.lineTo(bx + bw / 2, by - 0.006)
      ctx.ellipse(bx, by - 0.006, bw / 2, bh + 0.006, 0, 0, Math.PI)
      ctx.closePath()
      ctx.fill()
      ctx.strokeStyle = C.tongueDark
      ctx.lineWidth = 0.005
      ctx.beginPath()
      ctx.moveTo(bx, by)
      ctx.lineTo(bx, by + bh * 0.55)
      ctx.stroke()
      ctx.strokeStyle = C.mouthLine
      ctx.lineWidth = 0.007
    }
    drawW(mouth === 'grin' ? 1.2 : 1)
  }

  // ---- the snowflake on her nose
  const sNose = clamp(p.snowNose || 0)
  if (sNose > 0.01) drawFlake(ctx, nx, ny - 0.03, 0.025 * Math.min(1, sNose * 1.2), 1 - 0.25 * Math.sin(Math.PI * sNose))

  // ---- "choo" motion lines
  if (choo > 0.05 && sn < 0.85) {
    ctx.strokeStyle = `rgba(242, 248, 255, ${0.6 * choo})`
    ctx.lineWidth = 0.01
    ctx.lineCap = 'round'
    for (const side of [-1, 1]) {
      for (const k of [0, 1]) {
        const rad = 0.215 + k * 0.035
        const a0 = side > 0 ? -0.1 + k * 0.12 : Math.PI + 0.1 - k * 0.12
        ctx.beginPath()
        ctx.arc(0, 0.02, rad, a0 - 0.2, a0 + 0.2)
        ctx.stroke()
      }
    }
  }
}

function drawSpray(ctx, r) {
  const amt = clamp(r.p.spray || 0)
  if (amt <= 0.01) return
  const { d } = r
  const ph = r.p.sprayPhase == null ? r.stride * 2 : r.p.sprayPhase
  const rnd = rng(41)
  for (let i = 0; i < 9; i++) {
    const off = rnd()
    const sp = 0.6 + rnd() * 0.6
    const ang = 0.35 + rnd() * 0.9
    const t = (ph + off) % 1
    const dist = 0.04 + 0.22 * t * sp
    const x = d * (0.2 + Math.cos(ang) * dist)
    const y = -Math.sin(ang) * dist * 0.9 + 0.25 * t * t * 0.4
    ctx.fillStyle = `rgba(242, 248, 255, ${0.8 * amt * (1 - t)})`
    ellipsePath(ctx, x, y, 0.009 * (1 - 0.4 * t), 0.009 * (1 - 0.4 * t))
    ctx.fill()
  }
}

// ------------------------------------------------------------------------------------------------ draw
export function drawPiper(ctx, pose) {
  const r = rig(pose)
  const { s, sl, d, M0, Mh } = r
  if (pose.shadow !== false) {
    const lift = 1 / (1 + (pose.bob || 0) * 6)
    contactShadow(ctx, pose.x + d * 0.03 * sl * s, pose.y, s * (0.17 + 0.16 * sl) * lift, s * 0.045 * lift, 0.35 * lift)
  }
  inFrame(ctx, M0, () => {
    drawTail(ctx, r)
    for (const side of [-1, 1]) drawLeg(ctx, r, side)
    drawBody(ctx, r)
    drawSpray(ctx, r)
  })
  const armsFront = sl > 0.55
  inFrame(ctx, M0, () => { for (const side of [-1, 1]) drawArm(ctx, r, side) })
  if (!armsFront) inFrame(ctx, M0, () => drawScarf(ctx, r))
  inFrame(ctx, Mh, () => drawHead(ctx, r))
  if (armsFront) inFrame(ctx, M0, () => { for (const side of [-1, 1]) drawArm(ctx, r, side, true) })
}

// ------------------------------------------------------------------------------------------------ sheet
const POSES = [
  ['neutral', {}],
  ['mid-push', { stride: 0.25, strideAmt: 1, dir: 0.6, lean: 0.08, tail: 1.2, ear: -0.12, headTilt: -0.06 }],
  ['glide', { dir: 0.5, strideAmt: 0, lean: 0.04, ear: -0.08, tail: -0.6, happy: 0.3 }],
  ['head tilt', { headTilt: 0.42, ear: -0.08, lookX: 0.2, tail: 0.5 }],
  ['blink', { blink: 1, tail: 2 }],
  ['happy squint', { happy: 1, mouth: 'open', tail: 1.4, earUp: 0.2 }],
  ['cheer', { arms: 'up', mouth: 'open', happy: 1, bob: 0.06, squash: 1.08, tail: 0.8, earUp: 0.3 }],
  ['ears forward', { earFwd: 1, lookY: 0.2, brow: 0.5, headTilt: 0.12 }],
  ['belly slide', { slide: 1, dir: 1, mouth: 'open', happy: 0.35, spray: 1, sprayPhase: 0.3, tail: 0.5 }],
  ['cross-eyed, snow nose', { cross: 1, snowNose: 1, earUp: 0.4 }],
  ['sneeze build-up', { sneeze: 0.5 }],
  ['the "choo"', { sneeze: 0.62, squash: 1 }],
  ['blep', { blep: 1, tail: 1 }],
  ['smug half-blink', { blink: 0.55, happy: 0.4, blep: 1, browSkew: 0.4 }],
]
// in-betweens, reachable with sheet arg 'poses:<name>|...' (not on the main sheet)
const EXTRA = [
  ['flop 0.35', { slide: 0.35, dir: 1, squash: 1.1, earUp: -0.3 }],
  ['flop 0.7', { slide: 0.7, dir: 1, mouth: 'open' }],
  ['recovery', { sneeze: 0.82 }],
  ['push left', { stride: 0.75, strideAmt: 1, dir: -0.7, lean: -0.08, tail: 2, ear: 0.12 }],
  ['slide left', { slide: 1, dir: -1, mouth: 'open', happy: 0.3 }],
]

export function sheet(ctx, W, H, arg) {
  ctx.fillStyle = '#1b3150'
  ctx.fillRect(0, 0, W, H)
  if (arg === 'anchors') {
    const s = (H * 0.6) / HEIGHT
    iceStrip(ctx, W, H * 0.93, H)
    const list = [{}, { slide: 1, dir: 1 }, { sneeze: 0.62 }, { headTilt: 0.42, turn: 0.3 }]
    list.forEach((pp, i) => {
      const pose = { x: (W / list.length) * (i + 0.5), y: H * 0.95, s, ...pp }
      drawPiper(ctx, pose)
      for (const [fn, col] of [[noseTip, '#00e5ff'], [chinPoint, '#ffe600'], [bladePoint, '#ff00d4']]) {
        const q = fn(pose)
        ctx.fillStyle = col
        ctx.beginPath()
        ctx.arc(q.x, q.y, 6, 0, TAU)
        ctx.fill()
      }
      const t0 = performance.now()
      for (let k = 0; k < 50; k++) drawPiper(ctx, { ...pose, x: -9999 })
      ctx.fillStyle = '#fff'
      ctx.font = '20px sans-serif'
      ctx.fillText(((performance.now() - t0) / 50).toFixed(2) + ' ms', pose.x - 30, 30)
    })
    return
  }
  if (arg === 'big') {
    const s = (H * 0.66) / HEIGHT
    iceStrip(ctx, W, H * 0.93, H)
    const which = POSES.find((p) => p[0] === 'neutral')[1]
    drawPiper(ctx, { x: W / 2, y: H * 0.95, s, ...which })
    return
  }
  if (arg && arg.startsWith('poses:')) {
    const names = arg.slice(6).split('|')
    const s = (H * 0.62) / HEIGHT
    iceStrip(ctx, W, H * 0.93, H)
    names.forEach((n, i) => {
      const pp = [...POSES, ...EXTRA].find((p) => p[0] === n) || POSES[0]
      drawPiper(ctx, { x: (W / names.length) * (i + 0.5), y: H * 0.95, s, ...pp[1] })
    })
    return
  }
  if (arg && arg.startsWith('pose:')) {
    const name = arg.slice(5)
    const s = (H * 0.66) / HEIGHT
    iceStrip(ctx, W, H * 0.93, H)
    const pp = POSES.find((p) => p[0] === name) || POSES[0]
    drawPiper(ctx, { x: W / 2, y: H * 0.95, s, ...pp[1] })
    return
  }
  if (arg === 'sil') {
    const off = document.createElement('canvas')
    off.width = W
    off.height = H
    const o = off.getContext('2d')
    const s = 120 / 0.70
    POSES.forEach(([, pp], i) => {
      const x = (W / 8) * ((i % 7) + 1)
      const y = i < 7 ? H * 0.4 : H * 0.85
      drawPiper(o, { x, y, s, shadow: false, ...pp })
    })
    o.globalCompositeOperation = 'source-in'
    o.fillStyle = '#000'
    o.fillRect(0, 0, W, H)
    ctx.fillStyle = '#d7e7f1'
    ctx.fillRect(0, 0, W, H)
    ctx.drawImage(off, 0, 0)
    return
  }
  const cols = 7
  const rows = 2
  const cw = W / cols
  const rh = H / rows
  const s = Math.min((rh * 0.68) / 0.72, (cw * 0.92) / 0.66)
  for (let i = 0; i < POSES.length; i++) {
    const [label, pp] = POSES[i]
    const c = i % cols
    const rr = Math.floor(i / cols)
    const x = cw * (c + 0.5)
    const y = rh * rr + rh * 0.8
    iceStrip(ctx, cw * c + 4, y - rh * 0.06, cw - 8, rh * 0.18)
    drawPiper(ctx, { x, y, s, ...pp })
    ctx.fillStyle = '#fff4d6'
    ctx.font = `600 ${Math.round(rh * 0.042)}px "Avenir Next", "Arial Rounded MT Bold", Helvetica, sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(label, x, rh * rr + rh * 0.95)
  }
}

function iceStrip(ctx, x, y, w, h) {
  if (h === undefined) {
    // (ctx, W, y0, H)
    const W = x
    const y0 = y
    const H = w
    const g = ctx.createLinearGradient(0, y0 - H * 0.1, 0, H)
    g.addColorStop(0, '#6f93b6')
    g.addColorStop(1, '#cfe0ee')
    ctx.fillStyle = g
    ctx.fillRect(0, y0 - H * 0.1, W, H)
    return
  }
  const g = ctx.createLinearGradient(0, y, 0, y + h)
  g.addColorStop(0, '#6f93b6')
  g.addColorStop(1, '#bcd3e6')
  ctx.fillStyle = g
  ctx.fillRect(x, y, w, h)
}
