// The choreography and the camera for "Special delivery" (2D). drawFrame composes one frame from its number alone:
// the camera, every dog's pose, the present's path, the hero snowflake and the small effects are all pure functions
// of the frame, so frames can render in any order. STYLE.md section 5 is the storyboard; section 4 the motion rules.
import { TAU, clamp, ease, glow, invLerp, keys, lerp, project, rng, withT, wobble } from './lib/kit.js'
import * as Nala from './dogs/nala.js'
import * as Oliver from './dogs/oliver.js'
import * as Piper from './dogs/piper.js'
import * as Present from './present.js'
import * as World from './world.js'

// ------------------------------------------------------------------------------------------------ set marks
const SIZE = Present.SIZE || 0.3
const BOX_H = 0.19 // the box's height with its lid (present.js)
const GAP = SIZE * 0.56 // present centre to blade, world units
const LANE = 2.2 // spaniels' skating lane (z)
const PIPER_Z = 1.85
const GIFT_Z = 1.6
const GIFT_X = 2.75 // the present in the line-up: at Piper's left paw, toward Nala, in front
const PIPER_X = 3.1 // Piper in the line-up, right of the present so her sweater and skates show
const NALA_X = 2.34 // Nala in the line-up (her blade reaches the present for the send-off)
const OLIVER_X = 3.48 // Oliver in the line-up
const LINE_C = 2.92 // the line-up's centre for the camera
const N_SPOT = -1.55 // Nala's pass-one spot
const O_SPOT = 0.4 // Oliver's stop
const P_SPOT = 1.5 // Piper's stop
const SLIDE_A = 1.78 // where Piper's launch starts, after the two-stroke scramble
const GIFT_STOP = 2.62 // where the too-hard pass stops
const P_REACH = 0.38 // Piper's x to the present's centre when her leading paw first touches its near edge
const P_HUG = 0.29 // Piper's x to the present's centre once her chin is on it (paws hugging its corner)
const GIFT_Z1 = 1.42
const CAM_Z = -3 // the depth the set was laid out for (world.js nominalView)
const CAM_Y = 0.55
const SLOW0 = 268 // slow motion starts here: fs = 268 + 0.3 (f - 268)
const END = 285
// the close-up's fixed point: midway between the spaniels' eyes, so both stay 80 px or more inside the frame
const ZOOM_X = (NALA_X + OLIVER_X) / 2 - 0.1

// ------------------------------------------------------------------------------------------------ small helpers
const seg = (t, a, b, e = ease.inOut) => e(invLerp(a, b, t))
const bump = (t, a, b) => (t > a && t < b ? Math.sin((Math.PI * (t - a)) / (b - a)) : 0)
const sineIO = (t) => 0.5 - 0.5 * Math.cos(Math.PI * clamp(t))
const slowClock = (f) => (f <= SLOW0 ? f : SLOW0 + 0.3 * (f - SLOW0))

/** Blink value at t for a blink starting at f0: regular 2-1-5, quick 2-0-4, slow 4-5-6 (close, closed, open). */
function blinkV(t, f0, kind = 'r') {
  const [c, h, o] = kind === 'q' ? [2, 0, 4] : kind === 's' ? [4, 5, 6] : [2, 1, 5]
  const d = t - f0
  if (d <= 0 || d >= c + h + o) return 0
  if (d < c) return ease.in(d / c)
  if (d < c + h) return 1
  return 1 - ease.out((d - c - h) / o)
}
const blinks = (t, list) => list.reduce((b, [f0, k, depth = 1]) => Math.max(b, blinkV(t, f0, k) * depth), 0)
/** Eye darts for moving holds: [frame, dx]: 3 frames out, a short hold, 4 frames back. */
const darts = (t, list) => list.reduce((a, [f0, dx]) => a + dx * (seg(t, f0, f0 + 3, ease.out) - seg(t, f0 + 14, f0 + 18)), 0)
const breath = (t, period, off) => 1 + 0.0085 * (1 + Math.sin((TAU * (t + off)) / period))
const ramp = (u, t0) => 0.15 + 0.85 * ease.inOut(invLerp(t0, t0 + 5, u))
const pushShape = (t, list) => list.reduce((a, [p0, p1]) => a + bump(t, p0, p1), 0)
const strideOf = (t, list) => list.reduce((a, [p0, p1]) => a + 0.5 * invLerp(p0, p1, t), 0)
const amtOf = (t, list) => clamp(list.reduce((a, [p0, p1]) => a + seg(t, p0 - 1, p0 + 2) - seg(t, p1 - 1, p1 + 4), 0))
/** A slow weight shift for moving holds: a sine of amp over period frames, faded in and out over [a, b]. */
const shift = (t, a, b, amp, period, off = 0) => amp * Math.sin((TAU * (t - a + off)) / period) * seg(t, a, a + 8) * (1 - seg(t, b - 8, b))

// From frame 134 on (the arrival beside Piper to the send-off) the looks are driven by attention, never the lens:
// each key is [frame, turn, lookX, lookY]. The head turn reads the look (three-quarter turns of 0.45 to 0.8 toward the
// subject), and the eyes lead the head by 2.5 frames (STYLE 4, Eyes). The first key is the pose the earlier
// choreography arrives with on frame 134, so the hand-over is seamless.
const LATE = 134
/** The upper lids lower as a spaniel looks down (lookY past 0.25): on these solid eyes that is what reads as looking
 *  down at something, rather than out at the viewer. */
const downLid = (lookY, k = 0.4) => k * clamp((lookY - 0.25) / 0.45)
/** A small head roll toward what a dog looks down at (turn gives the side), so the face points where it looks. */
const pitch = (turn, lookY) => 0.07 * Math.sign(turn) * clamp(Math.abs(turn) / 0.5) * clamp(lookY / 0.6)
function attend(list, t, lead = 2.5) {
  const sh = (i) => (list[i][0] - (i === 0 ? 0 : lead))
  return {
    turn: keys(list.map(([f, v]) => [f, v]), t),
    lookX: keys(list.map((k, i) => [sh(i), k[2]]), t),
    lookY: keys(list.map((k, i) => [sh(i), k[3]]), t),
  }
}

/** 0..1 progress of a move over [t0, t1] whose speed follows v(t) >= 0 (a fixed midpoint grid, so it is smooth and
 *  identical for every caller). */
function progress(t, t0, t1, v, steps = 40) {
  if (t <= t0) return 0
  if (t >= t1) return 1
  const h = (t1 - t0) / steps
  let tot = 0
  let part = 0
  for (let i = 0; i < steps; i++) {
    const a = t0 + i * h
    const vv = v(a + h / 2) * h
    tot += vv
    if (a + h <= t) part += vv
    else if (a < t) part += v((a + t) / 2) * (t - a)
  }
  return part / tot
}

/** Integrated wag phase: rate(t) in radians per frame, summed from frame 1. */
function wagPhase(t, rate) {
  let p = 0
  const n = Math.floor(t)
  for (let k = 1; k <= n; k++) p += rate(k)
  return p + (t - n) * rate(n + 1)
}
const WAG = { calm: TAU / 24, happy: TAU / 11, excited: TAU / 7 }

/** A damped spring re-simulated over the last 80 frames: x'' = k (target - x) - c x'. */
function spring(drive, t, hz, damp) {
  const w = TAU * hz
  const k = w * w
  const c = 2 * damp * w
  const t0 = Math.max(1, Math.floor(t) - 80)
  let x = drive(t0)
  let v = 0
  let prev = x
  const sub = 3
  for (let fr = t0; fr < t; fr++) {
    const h = Math.min(1, t - fr)
    const next = drive(fr + h)
    for (let j = 1; j <= sub; j++) {
      const tg = lerp(prev, next, j / sub)
      v += (k * (tg - x) - c * v) * (h / 30 / sub)
      x += v * (h / 30 / sub)
    }
    prev = next
  }
  return x
}

// ------------------------------------------------------------------------------------------------ anchor offsets
// World-unit offsets of the modules' anchor points, measured once with s = 1 at the origin.
const off = (fn, pose) => {
  const p = fn({ x: 0, y: 0, s: 1, ...pose })
  return { x: p.x, y: p.y }
}

// ================================================================================================ NALA
const N_PUSH = [[18, 26], [26, 34], [34, 42], [120, 128], [128, 136]]
const N_TAPS = [32, 44]
function nalaXZ(t) {
  if (t < 100) {
    const p = progress(t, 16, 56, (u) => ramp(u, 16) * Math.pow(1 - invLerp(16, 56, u), 1.15) * (0.5 + 0.7 * pushShape(u, N_PUSH)) + 0.002)
    return { x: lerp(-4.6, N_SPOT, p), z: LANE }
  }
  if (t < 250) {
    const p = progress(t, 118, 156, (u) => ramp(u, 118) * Math.pow(1 - invLerp(118, 156, u), 1.1) * (0.45 + 0.75 * pushShape(u, N_PUSH)) + 0.002)
    return { x: lerp(N_SPOT, NALA_X, p), z: LANE }
  }
  const e = seg(t, 252, 258)
  return { x: lerp(NALA_X, NALA_X + 0.07, e), z: lerp(LANE, 2.1, e) }
}
// Nala's attention from frame 134: Piper and the present on the arrival, a warm squint back at Piper, the flake (up
// and to her right) all the way down to Piper's nose, Piper through the sneeze, then the present for the send-off.
const N_LOOK = [
  [134, 0.157, 0.6, 0], [142, 0.72, 0.55, 0.45], [156, 0.74, 0.5, 0.5], [162, 0.74, 0.45, 0.65], [168, 0.74, 0.5, 0.45],
  [184, 0.72, 0.5, 0.42], [189, 0.45, 0.3, -0.65], [196, 0.4, 0.35, -0.75], [202, 0.5, 0.4, -0.15],
  [208, 0.74, 0.5, 0.45], [229, 0.8, 0.55, 0.5], [234, 0.64, 0.45, 0.35], [242, 0.68, 0.4, 0.35], [250, 0.72, 0.5, 0.6],
  [256, 0.64, 0.4, 0.88], [264, 0.58, 0.35, 0.88], [268, 0.45, 0.35, 0.62], [271, 0.22, 0.2, 0.35], [274, 0.15, 0.1, 0.25],
]
function nalaBase(t) {
  const late = t >= LATE
  const { x, z } = nalaXZ(t)
  const vx = (nalaXZ(t + 0.5).x - nalaXZ(t - 0.5).x) * 30
  const dir = clamp(vx / 1.6, -1, 1) * (1 - seg(t, 150, 156))
  const amt = amtOf(t, N_PUSH)
  const stride = strideOf(t, N_PUSH)
  const push = pushShape(t, N_PUSH)
  let lean = dir * 0.02 + 0.06 * amt * Math.sin(TAU * stride)
  lean -= 0.12 * (seg(t, 150, 156) - seg(t, 157, 166, ease.outBack)) // snowplow: lean back
  // pass one wobble: two clear swings at 2 Hz with her paws out, then the relieved blink on 74
  lean += keys([[59, 0], [62, 0.13, ease.out], [65.5, -0.13], [69.5, 0.1], [73, -0.05], [77, 0, ease.outBack]], t)
  lean += -0.05 * seg(t, 50, 56) + 0.05 * seg(t, 56, 58, ease.out) - 0.05 * seg(t, 58, 64) // pass weight shift
  // she leans in toward Piper as the flake lands and further as the sneeze builds, flinches back on the "choo"
  // (anticipation, then the take), and comes upright again laughing
  lean += 0.05 * seg(t, 206, 214) + 0.06 * seg(t, 214, 230) - 0.17 * seg(t, 232, 235, ease.out) + 0.06 * seg(t, 237, 247)
  lean += shift(t, 166, 206, 0.018, 64) + 0.025 * Math.sin((TAU * (t - 239)) / 12) * bump(t, 239, 251) // weight shift; laugh
  lean += 0.08 * (seg(t, 254, 259) - seg(t, 266, 274)) // the send-off: lean in over the present
  let stickAngle = 0
  for (const tp of N_TAPS) stickAngle += keys([[tp - 4, 0], [tp - 1, -0.16], [tp + 1, 0.1, ease.out], [tp + 5, 0]], t)
  stickAngle += keys([[50, 0], [56, -0.45], [58, 0.35, ease.out], [68, 0.06, ease.out], [80, 0]], t)
  stickAngle += keys([[254, 0], [255.5, -0.1], [256.5, 0.03, ease.out], [258, -0.08], [259, 0.03, ease.out]], t)
  stickAngle += keys([[259, 0], [264, -0.42], [266, 0.26, ease.out], [276, 0.05, ease.out]], t)
  // head tilts on her own side (+): a warm one back at Piper, the curious one up at the flake, in toward Piper for the
  // sneeze, a pull back on the flinch and while she laughs, a happy one for the goodbye
  const tilt = keys([[164, 0], [167, -0.03], [177, 0.14, ease.outBack], [184, 0.12], [188, 0.07], [198, 0.3, ease.outBack],
    [204, 0.27], [212, 0.12], [229, 0.17], [233.5, -0.06, ease.out], [241, -0.1], [250, -0.03], [262, 0], [266, 0],
    [271, 0.16, ease.outBack], [276, 0.18]], t)
  const att = attend(N_LOOK, t)
  const headTilt = -0.5 * lean + tilt + 0.12 * (seg(t, 254, 259) - seg(t, 266, 272)) - 0.05 * seg(t, 50, 56) * (1 - seg(t, 57, 62))
    + (late ? pitch(att.turn, att.lookY) : 0)
  const turn = late ? att.turn : keys([[30, 0.1], [50, 0.3], [74, 0.3], [84, 0.15], [118, 0.2], [140, 0.15]], t)
  const happy = Math.max(
    0.3 * (seg(t, 50, 54) - seg(t, 57, 60)),
    0.35 * (seg(t, 76, 82) - seg(t, 96, 104)),
    0.48 * (seg(t, 168, 173) - seg(t, 179, 185)), // a warm squint back at Piper's proud look
    late ? 0.3 * clamp((att.lookY - 0.3) / 0.3) * (1 - seg(t, 266, 268)) : 0, // soft, fond eyes on a look down
    seg(t, 235, 238, ease.out) - seg(t, 249, 254), // the laugh (straight out of the flinch blink)
    seg(t, 266, 270, ease.outBack), // the putt's follow-through into the goodbye
  )
  const lookX = (late ? att.lookX : keys([[30, 0.4], [56, 0.6], [74, 0.5], [90, 0.8], [134, 0.6]], t))
    + darts(t, [[110, -0.3], [216, 0.12]])
  const lookY = late ? att.lookY : 0
  const earUp = 0.5 * (seg(t, 60, 63) - seg(t, 72, 80)) + 0.3 * (seg(t, 186, 190, ease.outBack) - seg(t, 204, 212))
    + 0.12 * (seg(t, 214, 226) - seg(t, 232, 234)) + 0.55 * (seg(t, 232, 234.5, ease.out) - seg(t, 237, 248))
    + 0.15 * (seg(t, 239, 243) - seg(t, 250, 256)) + 0.3 * seg(t, 266, 271)
  // brows: up with curiosity at the flake and as the sneeze builds (from 134 on; before that the module's default)
  const lateBrow = 0.55 * (seg(t, 186, 190) - seg(t, 202, 208)) + 0.45 * (seg(t, 214, 222) - seg(t, 231, 234)) + 0.4 * earUp
  const brow = t > 60 && t < 72 ? 0.8 : late ? lateBrow : undefined
  const bob = 0.02 * bump(t, 156, 161) + 0.008 * bump(t, 161, 165) + 0.024 * bump(t, 239, 245) + 0.016 * bump(t, 246, 251)
    + 0.02 * bump(t, 268, 272) + 0.008 * bump(t, 272, 275)
  const squash = breath(t, 52, 0) * (1 - 0.02 * push) * (1 - 0.09 * bump(t, 155, 158)) * (1 - 0.04 * bump(t, 259, 265))
    * (1 - 0.05 * bump(t, 232, 236)) * (1 + 0.025 * bump(t, 239, 245) - 0.04 * bump(t, 244.5, 247.5) + 0.02 * bump(t, 246, 251))
  const blinkList = [[22, 'r'], [74, 'r'], [112, 'r'], [137, 'r'], [158, 'r'], [187, 'r'], [211, 'r'], [231.5, 'r'], [256.5, 'r']]
  const blink = Math.max(blinks(t, blinkList), late ? downLid(lookY, 0.36) : 0)
  const tongueFlap = 0.4 * bump(t, 56, 64) + 0.5 * bump(t, 156, 164) + 0.4 * bump(t, 266, 276) + 0.3 * bump(t, 233, 240)
    + 0.35 * bump(t, 240, 245) + 0.25 * bump(t, 246, 251)
  const excite = keys([[120, 0], [134, 1], [164, 1], [172, 0.6], [186, 0.4], [230, 0.3], [238, 1], [252, 0.8], [258, 0.5], [266, 1]], t)
  const mouth = t > 61 && t < 70 ? 'o' : (t > 237 && t < 251) || t > 264 ? 'open' : 'smile'
  return {
    wx: x, wz: z, vx, dir, lean, stride, strideAmt: amt, stickAngle, stickSide: 1, headTilt, turn, happy, lookX, lookY,
    earUp, bob, squash, blink, tongueFlap, excite, arms: 'stick', armsOut: seg(t, 59, 62) - seg(t, 71, 75), mouth, brow,
    // the goodbye: her free paw waves while the stick stays in the other (slow motion, so a slow wave)
    armsWave: seg(t, 266.5, 270), wave: TAU * (t - 266) / 4.2,
  }
}

// ================================================================================================ OLIVER
function oliverXZ(t) {
  if (t < 110) {
    const p = progress(t, 18, 55, (u) => ramp(u, 18) * Math.pow(1 - invLerp(18, 55, u), 1.5) * (1 + 0.9 * bump(u, 22, 29)) + 0.002)
    return { x: lerp(4.6, O_SPOT, p), z: LANE + 0.24 * Math.sin(TAU * p) * (1 - p) }
  }
  // the carve round behind Piper to her right: a cubic Bezier
  const p = progress(t, 118, 151, (u) => ramp(u, 118) * Math.pow(1 - invLerp(118, 151, u), 1.2) * (1 + 0.9 * bump(u, 120, 127)) + 0.002)
  const B = (a, b, c, d) => (1 - p) ** 3 * a + 3 * (1 - p) ** 2 * p * b + 3 * (1 - p) * p * p * c + p ** 3 * d
  return { x: B(O_SPOT, 1.9, OLIVER_X, OLIVER_X), z: B(LANE, 2.95, 2.95, LANE) }
}
// Oliver's attention from frame 134: Piper (to his left) as he carves in, the pat, a grin back at her, the flake (up
// and to his left), Piper through the sneeze, Nala lining up the present, then the present on its way.
const O_LOOK = [
  [134, 0.027, 0.56, 0], [141, -0.72, -0.55, 0.35], [150, -0.76, -0.6, 0.4], [162, -0.76, -0.5, 0.62],
  [168, -0.78, -0.55, 0.5], [176, -0.78, -0.55, 0.45], [181, -0.78, -0.6, 0.45], [188, -0.72, -0.6, 0.45],
  [192, -0.5, -0.3, -0.65], [199, -0.46, -0.35, -0.75], [204, -0.55, -0.45, -0.15], [210, -0.76, -0.55, 0.45],
  [229, -0.8, -0.6, 0.5], [238, -0.72, -0.5, 0.35], [246, -0.7, -0.45, 0.35], [252, -0.74, -0.5, 0.45],
  [258, -0.8, -0.65, 0.55], [266, -0.8, -0.65, 0.55], [270, -0.38, -0.3, 0.35], [274, -0.25, -0.2, 0.25],
]
function oliverBase(t) {
  const late = t >= LATE
  const { x, z } = oliverXZ(t)
  const a = oliverXZ(t - 0.5)
  const b = oliverXZ(t + 0.5)
  const vx = (b.x - a.x) * 30
  const vz = (b.z - a.z) * 30
  const dir = clamp(vx / 2.2, -1, 1)
  const push = bump(t, 22, 29) + bump(t, 120, 127)
  const amt = clamp(seg(t, 21, 23) - seg(t, 28, 32) + seg(t, 119, 121) - seg(t, 126, 130))
  const stride = 0.5 * invLerp(22, 29, t) + 0.5 * invLerp(120, 127, t)
  let lean = 0
  lean += keys([[29, -0.15], [44, 0.12], [55, 0.12], [62, 0]], t) * seg(t, 26, 30) // S-carve, ending leaned back
  lean += keys([[127, 0.12], [140, 0.1], [146, -0.04], [150, 0.06], [158, 0]], t) * seg(t, 124, 128) // carve round
  lean += wobble(t, 54, 0.05, 2.2, 6) + wobble(t, 150, 0.05, 2.2, 6)
  lean += -0.1 * seg(t, 77, 84) + 0.18 * seg(t, 84, 86, ease.out) - 0.08 * seg(t, 86, 96) // coil and slap
  // lean in toward Piper (to his left) as the flake lands and the sneeze builds, flinch back on the "choo", upright
  // again laughing
  lean += -0.05 * seg(t, 208, 216) - 0.06 * seg(t, 216, 230) + 0.17 * seg(t, 233, 236, ease.out) - 0.06 * seg(t, 238, 248)
  lean += shift(t, 160, 208, 0.016, 58, 20) - 0.022 * Math.sin((TAU * (t - 241)) / 12) * bump(t, 241, 254)
  lean += -0.04 * (seg(t, 156, 164) - seg(t, 184, 190)) // leaning in a little toward Piper through the pat and her proud look
  let stickAngle = 0
  for (const tp of [48, 52]) stickAngle += keys([[tp - 3, 0], [tp - 1, -0.22], [tp + 0.5, 0.05, ease.out], [tp + 3, 0]], t)
  stickAngle += keys([[70, 0], [72, 0.14, ease.out], [75, 0]], t) // cushion
  stickAngle += keys([[78, 0], [84, -0.8], [86, 0.6, ease.out], [96, 0.1, ease.out], [106, 0]], t)
  // the blade stays on his left (away from Piper) through the slap, so the swing sweeps right through the present;
  // it changes hands during the carve round to the line-up
  const stickSide = lerp(-1, 1, seg(t, 124, 140))
  // head tilts on his own side (-): toward Piper with the grin, the curious one up at the flake, in toward Piper for
  // the sneeze, back on the flinch and the laugh, a happy one for the goodbye
  const tilt = keys([[176, 0], [186, -0.14, ease.outBack], [189, -0.13], [193, -0.08], [204, -0.33, ease.outBack],
    [209, -0.3], [216, -0.14], [229, -0.18], [235.5, 0.06, ease.out], [243, 0.1], [252, 0.03], [258, -0.08],
    [266, -0.05], [271, -0.2, ease.outBack], [276, -0.2]], t)
  const oops = seg(t, 88, 92, ease.outBack) - seg(t, 100, 106)
  const att = attend(O_LOOK, t)
  const headTilt = -0.5 * lean + tilt - 0.08 * seg(t, 77, 84) * (1 - seg(t, 84, 88)) - 0.12 * (seg(t, 100, 104) - seg(t, 112, 120))
    + (late ? pitch(att.turn, att.lookY) : 0)
  const turn = late ? att.turn : keys([[36, -0.1], [48, -0.3], [72, -0.3], [74.5, -0.3], [79, 0.3, ease.outBack], [100, 0.3], [120, 0.15], [140, 0]], t)
  const lookX = (late ? att.lookX : keys([[40, -0.5], [70, -0.5], [72, 0.7, ease.out], [88, 0.7], [92, 0.9], [118, 0.6], [140, 0.2]], t))
    + darts(t, [[60, 0.3], [128, 0.3], [220, -0.15]])
  const lookY = late ? att.lookY : 0
  // happy is either off or a real squint (0.9 or more): partial values read as ghostly eyes on his black fur
  const happy = Math.max(0.95 * (seg(t, 70, 73) - seg(t, 77, 80)), 0.95 * (seg(t, 100, 104) - seg(t, 112, 118)),
    0.95 * (seg(t, 173, 176) - seg(t, 188, 191)), // a grin back at Piper
    0.95 * seg(t, 235.5, 238)) // the laugh, cheering Nala's putt on, and the goodbye
  const earUp = 0.9 * oops + 0.25 * (seg(t, 190, 194, ease.outBack) - seg(t, 206, 214)) + 0.12 * (seg(t, 216, 226) - seg(t, 233, 235))
    + 0.5 * (seg(t, 233, 235.5, ease.out) - seg(t, 238, 248)) + 0.15 * (seg(t, 241, 245) - seg(t, 252, 258)) + 0.3 * seg(t, 266, 271)
  const sink = 0.8 * oops + 0.32 * (seg(t, 233, 235.5, ease.out) - seg(t, 238, 246))
  const bob = 0.02 * bump(t, 54, 58) + 0.008 * bump(t, 58, 62) + 0.02 * bump(t, 150, 155) + 0.008 * bump(t, 155, 159)
    + 0.01 * bump(t, 179, 184) + 0.022 * bump(t, 241, 247) + 0.014 * bump(t, 248, 253) + 0.025 * bump(t, 267, 271) + 0.01 * bump(t, 271, 274)
  const squash = breath(t, 46, 17) * (1 - 0.1 * seg(t, 77, 84) * (1 - seg(t, 84, 86))) * (1 - 0.08 * bump(t, 53, 56)) * (1 - 0.08 * bump(t, 149, 152)) * (1 - 0.06 * oops)
    * (1 - 0.06 * bump(t, 233, 237)) * (1 + 0.025 * bump(t, 241, 247) - 0.04 * bump(t, 246.5, 249.5))
  const blinkList = [[46, 'r'], [79, 'r'], [126, 'r'], [139, 'r'], [152, 'r'], [164.5, 'r'], [190, 'r'], [218, 'r'], [232, 'r']]
  const blink = Math.max(blinks(t, blinkList), late ? downLid(lookY, 0.42) : 0)
  const mouth = t > 72 && t < 88 ? 'grin' : t > 88 && t < 101 ? 'o' : t > 173 && t < 190 ? 'grin' : t > 224 && t < 233 ? 'o'
    : t > 237 && t < 254 ? 'open' : t > 266 ? 'open' : t > 254 ? 'grin' : 'smile'
  const excite = keys([[122, 0], [136, 1], [164, 1], [174, 0.6], [186, 0.4], [230, 0.3], [240, 1], [254, 0.7], [262, 0.5], [267, 1]], t)
  return {
    wx: x, wz: z, vx, vz, dir, lean, stride, strideAmt: amt, push, stickAngle, stickSide, headTilt, turn, happy, lookX, lookY,
    earUp, sink, bob, squash, blink, mouth, excite,
    curl: wobble(t, 54, 1, 2.2, 6) + wobble(t, 150, 1, 2.2, 6) + wobble(t, 234, 0.6, 2.2, 6) + wobble(t, 241, 0.4, 2.2, 6),
    // the goodbye: his free paw comes up and waves while the lower paw keeps the stick
    armUp: seg(t, 267, 270.5), wave: TAU * (t - 266) / 3.8 + 1,
  }
}

// ================================================================================================ PIPER
let CHIN = { x: 0.16, y: -0.05 } // world offset of chinPoint in the slide (measured in preload)
const P_SCR = [[96, 102], [100, 106]]
const P_XE = GIFT_X - P_HUG // Piper's x at the bump-stop on frame 134 (the present at GIFT_X under her chin)
function piperXZ(t) {
  const zTrap = GIFT_Z - 0.05
  if (t < 96) {
    const p = progress(t, 30, 58, (u) => ramp(u, 30) * Math.pow(1 - invLerp(30, 58, u), 0.9) * (0.6 + 0.5 * Math.abs(Math.sin((Math.PI * (u - 30)) / 18))) + 0.002)
    return { x: lerp(4.4, P_SPOT, p), z: PIPER_Z }
  }
  if (t < 111) {
    const p = progress(t, 96, 111, (u) => (0.25 + pushShape(u, P_SCR)) * (1 - 0.8 * invLerp(106, 111, u)))
    return { x: lerp(P_SPOT, SLIDE_A, p), z: lerp(PIPER_Z, 1.72, seg(t, 96, 111)) }
  }
  if (t < 146) {
    // launch and belly slide on ease.out: the chin settles on the present on frame 124 and the two bump-stop on 134
    const u = invLerp(111, 134, t)
    return { x: SLIDE_A + (P_XE - SLIDE_A) * (1 - Math.pow(1 - u, 2.2)), z: lerp(1.72, zTrap, seg(t, 111, 124, ease.out)) }
  }
  // she gets up: her z stays in front of the present until her paws have left it, then she steps back beside it
  const e = seg(t, 146, 158)
  const recoil = 0.15 * seg(t, 234, 242, ease.out)
  return { x: lerp(P_XE, PIPER_X, e), z: lerp(zTrap, PIPER_Z, seg(t, 152, 160)) + recoil }
}
// Piper's attention from frame 134 (turn here is the head turn she shows; in the slide the module adds 0.3 of its
// own, which piperBase takes back out): a smug look up at Oliver as he arrives, the pat, a proud look up at Nala and
// then at Oliver, the flake (up and a little to her left) down to her nose, a glance at laughing Nala, the blep to
// the camera (the one warm camera look), Nala's putt, then the present on its way.
const P_LOOK = [
  [134, 0.5, 0.2, 0], [139, 0.5, 0.55, -0.3], [150, 0.5, 0.55, -0.3], [156, -0.3, -0.45, 0.6], [158, -0.35, -0.5, 0.6],
  [161, -0.4, -0.5, 0.65], [165, -0.4, -0.5, 0.6], [170, -0.55, -0.6, -0.5], [178, -0.55, -0.6, -0.5],
  [183, 0.5, 0.6, -0.5], [190, 0.5, 0.6, -0.5], [195, -0.15, -0.3, -0.85], [200, -0.1, -0.2, -0.6], [206, 0, 0, -0.2],
  [208.5, 0, 0, 0.3], [230, 0, 0, 0.3], [234, 0, 0, 0], [238, -0.6, -0.6, -0.4], [244, -0.55, -0.55, -0.35],
  [249, 0.04, 0.05, 0], [258, 0.04, 0.05, 0], [262, -0.55, -0.55, 0.55], [267, -0.5, -0.45, 0.5], [270, -0.32, -0.3, 0.45], [274, -0.2, -0.2, 0.3],
]
function piperBase(t) {
  const late = t >= LATE
  const { x, z } = piperXZ(t)
  const vx = (piperXZ(t + 0.5).x - piperXZ(t - 0.5).x) * 30
  const slide = seg(t, 113, 117, ease.in) * (1 - seg(t, 146, 156))
  let dir = clamp(vx / 1.4, -1, 1)
  if (t > 92 && t < 158) dir = Math.max(dir, slide)
  dir *= 1 - seg(t, 56, 60) + seg(t, 92, 96)
  const swz = t < 96 ? (t - 30) / 36 : 0
  const scr = t >= 96 && t < 108 ? (t - 96) / 12 : 0
  const stride = Math.max(0, swz) + scr
  const strideAmt = clamp(seg(t, 30, 33) - seg(t, 52, 57) + seg(t, 95, 97) - seg(t, 104, 107))
  let lean = 0.1 * strideAmt * Math.sin(TAU * stride * 2) * (t < 96 ? 1 : 0.4)
  lean += t > 154 && t < 162 ? 0.12 * Math.sin((TAU * (t - 154)) / 3) * bump(t, 154, 161) : 0 // the shake
  lean += 0.05 * wobble(t, 61, 1, 3.5, 11)
  lean += shift(t, 166, 204, 0.02, 40, 10) + shift(t, 248, 266, 0.015, 20) // moving holds: a little sway
  const crouch = bump(t, 106, 114) * (t < 111 ? 1 : 0)
  let squash = breath(t, 41, 31)
  squash *= 1 - 0.12 * bump(t, 56, 59) - 0.1 * bump(t, 61, 64) + 0.04 * bump(t, 64, 68) // hop-stop
  squash *= t < 111 ? 1 - 0.18 * seg(t, 106, 111) : t < 113 ? lerp(0.82, 1.15, seg(t, 111, 113, ease.out)) : lerp(1.15, 1, seg(t, 113, 117))
  squash *= 1 - 0.15 * bump(t, 133.5, 137.5) + 0.04 * bump(t, 137, 143)
  squash *= 1 + 0.03 * Math.sin((TAU * (t - 154)) / 3) * bump(t, 154, 161)
  squash *= 1 - 0.06 * bump(t, 265.5, 268) // the goodbye hop's crouch
  const bob = 0.05 * bump(t, 58, 61.5) + 0.05 * bump(t, 111, 115) + 0.006 * bump(t, 160, 163) + 0.008 * bump(t, 170, 174)
    + 0.03 * bump(t, 268, 272) + 0.01 * bump(t, 272, 274.5)
  // her tilt (+, the biggest of the three) goes up at the flake; a small one at Nala, a soft one with the blep, a happy
  // one for the goodbye. Her head comes back level to meet the flake (200 to 206).
  const tilt = keys([[164, 0], [170, 0.1, ease.outBack], [178, 0.08], [183, 0], [190, 0], [193, -0.05], [200, 0.33, ease.outBack],
    [202, 0.31], [207, 0], [236, 0], [241, -0.1, ease.outBack], [245, -0.08], [248, -0.02], [254, 0.2, ease.outBack], [258, 0.18],
    [263, 0.04], [270, 0.16, ease.outBack], [276, 0.16]], t)
  const headTilt = -0.4 * lean + tilt
  // the turn she shows: before frame 134 the slide's own 0.3 is clamped at 0.5 as it always was
  const tOld = keys([[30, -0.15], [58, -0.2], [64, -0.3], [76, -0.2], [86, -0.15], [92, -0.3], [96, 0.4, ease.outBack], [146, 0.3]], t)
  const sd = slide * (dir < 0 ? -1 : 1) * 0.3
  const att = attend(P_LOOK, t)
  const turn = late ? att.turn - sd : clamp(tOld + sd, -0.5, 0.5) - sd
  const lookX = (late ? att.lookX : keys([[30, -0.4], [60, -0.6], [72, -0.6], [80, -0.4], [88, -0.2], [91, 0.6, ease.out], [96, 0.8], [124, 0.5], [134, 0.2]], t))
    + darts(t, [[66, 0.3]])
  const lookY = late ? att.lookY * (1 - seg(t, 230, 234) * (1 - seg(t, 235, 239))) : 0
  const snowNose = seg(t, 206, 208, ease.out) * (1 - seg(t, 232.5, 233.5))
  const cross = seg(t, 208, 214) * (1 - seg(t, 231, 233))
  const sneeze = keys([[212, 0], [218, 0.28, ease.out], [220, 0.28], [222, 0.22], [229, 0.55], [232, 0.55], [234, 0.7, ease.out], [244, 1, ease.out]], t) * (t < 246 ? 1 : 0)
  // the blep pops out and holds; one mlem (in 3, hold 4, out 3) once it has landed
  const blep = seg(t, 248, 252, ease.outBack) - 0.75 * (seg(t, 256, 259) - seg(t, 263, 266, ease.outBack))
  const earUp = 0.4 * (seg(t, 60, 64) - seg(t, 100, 106)) + 0.25 * bump(t, 88, 96) - 0.3 * bump(t, 105, 112)
    + 0.3 * (seg(t, 193, 197, ease.outBack) - seg(t, 204, 208)) + 0.4 * seg(t, 208, 218) * (1 - seg(t, 232, 240))
    + 0.15 * (seg(t, 246, 252) - seg(t, 262, 266)) + 0.25 * seg(t, 266, 270)
  const earFwd = 0.6 * bump(t, 134, 146) + 0.6 * bump(t, 58, 66) + 0.4 * (seg(t, 200, 206) - seg(t, 214, 220)) + 0.3 * bump(t, 168, 180)
    - 0.25 * bump(t, 194, 206) // ears fan away from Oliver during the flake tilt
  const blink = Math.max(blinks(t, [[64, 'r'], [118, 'q']]),
    0.55 * (seg(t, 138, 142) - seg(t, 148, 151, ease.out)), // smug half-blink (up at Oliver as he arrives)
    seg(t, 151, 153.5, ease.in) - seg(t, 159.5, 162, ease.out)) // eyes squeezed shut through the shake
  const happy = Math.max(0.4 * (seg(t, 142, 146) - seg(t, 152, 158)), 0.35 * seg(t, 117, 120) * (1 - seg(t, 134, 140)),
    // proud looks up at Nala, then Oliver, with a happy squint as she turns from one to the other
    t > 168 && t < 193 ? keys([[170, 0], [173, 0.45], [176.5, 0.45], [179.5, 1, ease.out], [181, 1], [184, 0.45], [189, 0.45], [191.5, 0]], t) : 0,
    // a sheepish smile up at laughing Nala, a happy squint as she turns to the lens, soft eyes with the blep, a happy
    // squint with the mlem, then eyes open on the present
    t > 236 && t < 263 ? keys([[238, 0], [241, 0.4], [243, 0.4], [246, 1, ease.out], [248, 1], [251, 0.45], [254, 0.45],
      [256.5, 1, ease.out], [259, 1], [261.5, 0]], t) : 0,
    seg(t, 266, 269, ease.outBack)) // the goodbye squint
  const brow = 0.8 * (seg(t, 88, 91) - seg(t, 96, 100)) + 0.7 * (seg(t, 208, 211) - seg(t, 214, 218))
    + 0.45 * (seg(t, 193, 196) - seg(t, 204, 208)) + 0.25 * (seg(t, 246, 250) - seg(t, 258, 262)) + 0.3 * (seg(t, 260, 264) - seg(t, 267, 270))
  const browSkew = 0.4 * (seg(t, 140, 144) - seg(t, 154, 160))
  const arms = t > 87 && t < 95 ? 'forward' : t > 159 && t < 165 ? 'forward' : (t > 55 && t < 63) || (t > 153 && t < 161) ? 'out' : 'down'
  const mouth = slide > 0.5 && t < 135 ? 'open' : t > 89 && t < 95 ? 'o' : 'smile'
  const excite = keys([[56, 0.6], [70, 0.4], [124, 0.6], [136, 1], [160, 1], [176, 0.6], [186, 0.45], [234, 0.4], [244, 0.7], [252, 0.9], [262, 0.6], [267, 1]], t)
  return {
    wx: x, wz: z, vx, dir, lean, stride, strideAmt, slide, headTilt, turn, lookX, lookY, snowNose, cross, sneeze, blep,
    earUp, earFwd, blink, happy, brow, browSkew, arms, mouth, bob, squash, excite,
    lidCurve: t > 156 ? 1 : 0, // soft round lids once the smug look is over (she has her eyes shut at 156)
    tremble: t >= 229 && t < 232 ? 1 : 0, spray: slide > 0.6 && t < 134 ? 1 - seg(t, 126, 134) : 0,
    sprayPhase: t * 0.15, crouch,
  }
}

// ------------------------------------------------------------------------------------------------ the hero snowflake
const FLAKE0 = 184
const FLAKE1 = 206

// ------------------------------------------------------------------------------------------------ full poses
const DOGS = {
  nala: { mod: Nala, base: nalaBase, ear: [2.5, 0.45], wag: 1, breathe: 0 },
  oliver: { mod: Oliver, base: oliverBase, ear: [2.2, 0.45], wag: 1, breathe: 0 },
  piper: { mod: Piper, base: piperBase, ear: [5, 0.6], wag: 1.3, breathe: 0 },
}

let memo = new Map()
function base(name, t) {
  const k = name + t
  let b = memo.get(k)
  if (!b) {
    b = DOGS[name].base(t)
    memo.set(k, b)
  }
  return b
}

/** A dog's pose fields (no screen placement) at dog time t: base choreography plus springs and the wag. */
function fields(name, t) {
  const k = 'F' + name + t
  if (memo.has(k)) return memo.get(k)
  const d = DOGS[name]
  const b = base(name, t)
  // ears trail the body's travel and hang against the head tilt, on the dog's own spring
  const drive = (u) => {
    const q = base(name, u)
    return clamp(-0.12 * q.vx - 0.45 * q.headTilt - 0.6 * q.lean, -0.7, 0.7)
  }
  const ear = spring(drive, t, d.ear[0], d.ear[1])
  const rate = (u) => {
    const e = base(name, Math.min(u, t)).excite || 0
    return d.wag * (e < 0.5 ? lerp(WAG.calm, WAG.happy, e * 2) : lerp(WAG.happy, WAG.excited, (e - 0.5) * 2))
  }
  const tail = wagPhase(t, rate)
  const f = { ...b, ear: ear + earFlick(name, t), tail, f: t }
  memo.set(k, f)
  return f
}
function earFlick(name, t) {
  if (name === 'nala') return wobble(t, 233, 0.18, 2.5, 7) + wobble(t, 156, 0.12, 2.5, 7)
  if (name === 'oliver') return wobble(t, 236, -0.18, 2.2, 6) + wobble(t, 150, 0.12, 2.2, 6)
  return wobble(t, 134, -0.3, 5, 19) + wobble(t, 233, 0.25, 5, 19) + (t > 154 && t < 163 ? 0.3 * Math.sin((TAU * (t - 154)) / 3) * bump(t, 154, 162) : 0)
}

/** Screen pose: fields plus the projection through `view`, and a sparkle that keeps small eyes bright. */
function screenPose(name, t, view) {
  const fl = fields(name, t)
  const p = project(view, fl.wx, 0, fl.wz)
  const hPx = (name === 'piper' ? 0.58 : 1) * p.s
  const base = name === 'piper' ? 1.1 : 1
  const small = clamp(invLerp(340, 240, hPx)) * 0.35
  return { ...fl, x: p.sx, y: p.sy, s: p.s, sparkle: base + small }
}

// ================================================================================================ the present
const BLADE = { nala: null, oliverL: null, oliverR: null }
function measure() {
  BLADE.nala = off(Nala.bladePoint, { stickSide: 1 })
  BLADE.oliverL = off(Oliver.bladePoint, { stickSide: -1 })
  BLADE.oliverR = off(Oliver.bladePoint, { stickSide: 1 })
  const c = off(Piper.chinPoint, { slide: 1, dir: 1 })
  CHIN = { x: c.x, y: c.y }
}
measure()

const hit = (t, f0, amt = 0.08) => 1 - amt * (t >= f0 && t < f0 + 2 ? 1 : 0) + (amt * 0.75) * bump(t, f0 + 1.5, f0 + 6)
/** The present steered ahead of Nala's blade. Each tap adds a lasting step (a puck never slides back on its own);
 *  her glide closes the gap again, so it is about one GAP ahead of the blade at the release. */
function nalaCarry(t) {
  const n = base('nala', t)
  const blade = n.wx + BLADE.nala.x + GAP
  let x = blade
  for (const tp of N_TAPS) {
    const kick = 0.16 * seg(t, tp, tp + 4, ease.out)
    // the step it gained, less what her glide has made up since the tap
    const caught = Math.max(0, blade - (base('nala', tp).wx + BLADE.nala.x + GAP))
    x = Math.max(x, blade + Math.max(0, kick - caught))
  }
  return { x, z: n.wz - 0.08 }
}
function oliverRest(t, side) {
  const o = base('oliver', t)
  const b = side < 0 ? BLADE.oliverL : BLADE.oliverR
  return { x: o.wx + b.x + side * GAP, z: o.wz - 0.08 }
}
/** The present parked on the right of Oliver's left-hand blade, where the slap's sweep meets it. */
const SLAP_GAP = 0.2
const SLAP_T = 84.7 // the frame the sweeping blade reaches the present (stickAngle crosses 0)
function oliverSlapRest(t) {
  const o = base('oliver', t)
  return { x: o.wx + BLADE.oliverL.x + SLAP_GAP, z: o.wz - 0.08 }
}
/** Where Piper's slide pushes the present: from the touch of her leading paw on its near edge, settling to the hug
 *  under her chin by frame 124 (a running maximum, so it never slides back toward her). */
function piperPush(t) {
  let best = -Infinity
  for (let u = 116; u <= t + 1e-6; u += 0.25) {
    const px = piperXZ(u).x + P_REACH - (P_REACH - P_HUG) * seg(u, 119, 124)
    if (px > best) best = px
  }
  return best
}
/** The present's world state at frame t (up to the putt). */
function giftW(t) {
  let x, z
  let spin
  let squash = 1
  const S0 = -2.25 // so that after +0.5 and +1.5 of spin it sits 0.25 off square
  if (t < 57) {
    ({ x, z } = nalaCarry(t))
    spin = S0 + 0.08 * Math.sin(t * 0.3)
    for (const tp of N_TAPS) squash *= hit(t, tp, 0.05)
  } else if (t < 70) {
    const A = nalaCarry(57)
    const B = oliverRest(70, -1)
    const u = seg(t, 57, 70, ease.out)
    x = lerp(A.x, B.x, u)
    z = lerp(A.z, B.z, u)
    spin = S0 + 0.08 * Math.sin(57 * 0.3) + 0.5 * u
    squash = hit(t, 57)
  } else if (t < SLAP_T) {
    // he draws it across his blade to its right-hand side, ready for the slap
    const L = oliverRest(t, -1)
    const R = oliverSlapRest(t)
    const u = seg(t, 71, 79)
    x = lerp(L.x, R.x, u) - 0.05 * bump(t, 70, 75)
    z = lerp(L.z, R.z, u) - 0.08 * Math.sin(Math.PI * u)
    spin = S0 + 0.08 * Math.sin(57 * 0.3) + 0.5 + 0.1 * u
    squash = hit(t, 70, 0.05)
  } else if (t < 116) {
    const A = oliverSlapRest(SLAP_T)
    const xB = GIFT_STOP
    const u = invLerp(SLAP_T, 116, t)
    const u91 = invLerp(SLAP_T, 116, 91)
    const r = clamp((P_SPOT - A.x) / (xB - A.x), 0.05, 0.9)
    const k = Math.log(1 - r) / Math.log(1 - u91)
    x = A.x + (xB - A.x) * (1 - Math.pow(1 - u, k))
    z = lerp(A.z, GIFT_Z, seg(t, SLAP_T, 91, ease.out)) // in front of Piper's paws as it slides past
    spin = S0 + 0.08 * Math.sin(57 * 0.3) + 0.6 + 1.5 * (1 - Math.pow(1 - u, 2.2))
    squash = hit(t, Math.floor(SLAP_T) + 1, 0.08)
  } else {
    // at rest, then pushed by Piper's paws and trapped under her chin to the line-up spot; squared up by the pat
    // and Nala's taps
    x = t < 134 ? Math.max(GIFT_STOP, piperPush(t)) : GIFT_X
    z = lerp(GIFT_Z, GIFT_Z1, seg(t, 158, 165, ease.out))
    const s1 = S0 + 0.08 * Math.sin(57 * 0.3) + 2.1
    spin = s1 + (-0.15 - s1 + TAU) * seg(t, 160, 164, ease.outBack) + 0.0
    spin = keys([[124, s1], [160, s1], [164, -0.12, ease.outBack], [256, -0.12], [257, -0.05, ease.out], [259, -0.05], [260, 0, ease.out]], t)
    squash = hit(t, 124) * hit(t, 134, 0.05) * hit(t, 162, 0.05) * hit(t, 256, 0.04) * hit(t, 259, 0.04)
  }
  return { x, z, spin, squash }
}

// ================================================================================================ camera
function baseView(f, env) {
  const { W, H } = env
  const portrait = env.aspect !== 'landscape'
  const dl = LANE - CAM_Z
  // landscape: all three dogs inside the centre 1080 px for both passes, the line-up inside the centre 1000 px
  const sL = portrait
    ? keys([[1, 380], [30, 380], [70, 405], [92, 430], [136, 430], [166, 490]], f)
    : keys([[1, 320], [30, 296], [60, 282], [136, 282], [166, 470]], f)
  // portrait: the line-up sits lower, nearer the middle of the frame
  const sk = portrait ? keys([[1, 0.59], [136, 0.59], [166, 0.635]], f) : keys([[1, 0.69], [92, 0.68], [136, 0.68], [166, 0.75]], f)
  // a slow truck right in the opening (both framings), then after the action to the line-up
  const camX = portrait
    ? -0.82 + 0.25 * seg(f, 1, 46, ease.out) + 1.52 * seg(f, 69, 87) + (LINE_C - 0.95) * seg(f, 84, 126)
    : -0.3 + 0.21 * seg(f, 1, 60, ease.out) + (LINE_C + 0.09) * seg(f, 86, 140)
  const F = sL * (dl)
  return { W, H, camX, camY: CAM_Y, camZ: CAM_Z, F, horizonY: sk * H - CAM_Y * sL }
}
/** Scale the view by k about a world point, keeping that point fixed on screen. */
function zoomAbout(v, k, wx, wy, wz) {
  if (Math.abs(k - 1) < 1e-6) return v
  const p = project(v, wx, wy, wz)
  const F = v.F * k
  const s = F / (wz - v.camZ)
  return { ...v, F, camX: wx - (p.sx - v.W / 2) / s, horizonY: p.sy + (wy - v.camY) * s }
}
function viewAt(f, env) {
  let v = baseView(f, env)
  const portrait = env.aspect !== 'landscape'
  // a gentle ease in for the flake and the sneeze (the zoom's fixed point drifts to the group's centre, just left of
  // Piper's head, so she sits at the centre of interest with both spaniels' faces well inside the frame), then a slow
  // creep in on the present for the send-off; frame 264 matches the flight's start
  const k = portrait
    ? keys([[188, 1], [212, 1.12], [248, 1.12], [264, 1.17]], f)
    : keys([[188, 1], [212, 1.08], [248, 1.08], [264, 1.1]], f)
  const onPiper = seg(f, 188, 212) * (1 - seg(f, 246, 264))
  v = zoomAbout(v, k, lerp(ZOOM_X, LINE_C, onPiper), lerp(0.42, 0.34, onPiper), PIPER_Z)
  // the look down: starts a touch before the present's tilt and rises far enough that the dogs leave by frame 282
  const look = seg(f, 263, 283)
  if (look > 0) v = { ...v, horizonY: v.horizonY - 0.55 * env.H * look }
  return v
}

// ================================================================================================ effects
const SNOW = '242, 248, 255'
function dot(ctx, x, y, r, a) {
  if (a <= 0.004 || r <= 0.2) return
  ctx.fillStyle = `rgba(${SNOW}, ${a})`
  ctx.beginPath()
  ctx.arc(x, y, r, 0, TAU)
  ctx.fill()
}

/** Ice sprays: { f0, x, z, dir (x), dz, n, seed, amt }. Bits fly from the blades along the travel, arc and fade. */
const SPRAYS = [
  { f0: 51, who: 'oliver', dir: -1, dz: 0, n: 12, seed: 1, amt: 1 },
  { f0: 60, who: 'piper', dir: -0.4, dz: 0, n: 8, seed: 2, amt: 0.6 },
  { f0: 133, who: 'piper', dir: 1, dz: -0.2, n: 12, seed: 3, amt: 0.9 },
  { f0: 147, who: 'oliver', dir: 0.3, dz: -1, n: 13, seed: 4, amt: 1 },
  { f0: 152, who: 'nala', dir: 1, dz: 0, n: 13, seed: 5, amt: 1 },
]
function drawSprays(ctx, f, view, tOf) {
  for (const sp of SPRAYS) {
    if (f < sp.f0 || f > sp.f0 + 16) continue
    const b = base(sp.who, sp.f0)
    const r = rng(sp.seed * 977)
    for (let i = 0; i < sp.n; i++) {
      const delay = r() * 3
      const life = 10 + r() * 3
      const age = (f - sp.f0 - delay) / 30
      const sz = 0.012 + r() * 0.016
      const sp1 = 0.7 + r() * 1.1
      const ang = (r() - 0.5) * 1.3
      const vy = 0.6 + r() * 0.9
      const side = (r() - 0.5) * 0.16
      if (age < 0 || age * 30 > life) continue
      const vx = sp.dir * sp1 * Math.cos(ang) + (1 - Math.abs(sp.dir)) * Math.sin(ang) * 0.8
      const vz = sp.dz * sp1 * 0.6 + Math.sin(ang) * 0.4
      const x = b.wx + sp.dir * 0.1 + side + vx * age
      const z = b.wz - 0.05 + vz * age
      const y = Math.max(0, 0.03 + vy * age - 4.5 * age * age)
      const p = project(view, x, y, z)
      const fade = 1 - (age * 30) / life
      dot(ctx, p.sx, p.sy, sz * p.s, 0.85 * fade * sp.amt)
    }
  }
}

/** Thin white skate trails from the last 24 frames of each skate's path. */
function drawTrails(ctx, f, view) {
  withT(ctx, () => {
    ctx.lineCap = 'round'
    for (const name of ['nala', 'oliver', 'piper']) {
      const foot = name === 'piper' ? 0.045 : 0.07
      const pts = []
      for (let k = 0; k <= 24; k++) {
        const t = f - k
        if (t < 1) break
        const b = base(name, t)
        pts.push(b)
      }
      if (pts.length < 3) continue
      const dist = Math.hypot(pts[0].wx - pts[pts.length - 1].wx, pts[0].wz - pts[pts.length - 1].wz)
      if (dist < 0.08) continue
      const sides = name === 'piper' && pts[0].slide > 0.3 ? [0] : [-1, 1]
      for (const sd of sides) {
        for (let k = 0; k < pts.length - 1; k++) {
          const a = pts[k]
          const c = pts[k + 1]
          const swz = (q) => (name === 'piper' ? 0.04 * Math.abs(Math.sin(TAU * q.stride * 2)) * q.strideAmt : 0)
          const pa = project(view, a.wx + sd * (foot + swz(a)), 0, a.wz)
          const pc = project(view, c.wx + sd * (foot + swz(c)), 0, c.wz)
          const al = 0.45 * (1 - k / 24)
          ctx.strokeStyle = `rgba(${SNOW}, ${al})`
          ctx.lineWidth = Math.max(1.2, (sd === 0 ? 0.05 : 0.008) * pa.s)
          ctx.beginPath()
          ctx.moveTo(pa.sx, pa.sy)
          ctx.lineTo(pc.sx, pc.sy)
          ctx.stroke()
        }
      }
    }
  })
}

/** Motion lines: 2 or 3 short curved strokes behind something fast, fading 0.5 -> 0. */
function motionLines(ctx, x, y, s, dirX, alpha, n = 3, len = 0.22, spread = 0.07) {
  if (alpha <= 0.01) return
  withT(ctx, () => {
    ctx.lineCap = 'round'
    ctx.strokeStyle = `rgba(${SNOW}, ${alpha})`
    ctx.lineWidth = Math.max(2, 0.01 * s)
    for (let i = 0; i < n; i++) {
      const oy = (i - (n - 1) / 2) * spread * s
      const l = len * s * (i === 1 ? 1 : 0.75)
      ctx.beginPath()
      ctx.moveTo(x - dirX * 0.04 * s, y + oy)
      ctx.quadraticCurveTo(x - dirX * (0.04 * s + l * 0.5), y + oy - 0.015 * s, x - dirX * (0.04 * s + l), y + oy + 0.01 * s)
      ctx.stroke()
    }
  })
}

/** A 4-point glint (sparkles, the flake's flash, the tag flip). */
function glint(ctx, x, y, r, a, rgb = '255, 250, 235') {
  if (a <= 0.01 || r < 0.5) return
  glow(ctx, x, y, r * 2.2, rgb, a * 0.8)
  withT(ctx, () => {
    ctx.fillStyle = `rgba(255, 255, 255, ${a})`
    ctx.beginPath()
    for (let i = 0; i < 8; i++) {
      const ang = (i * Math.PI) / 4
      const rr = i % 2 === 0 ? r : r * 0.18
      ctx.lineTo(x + Math.cos(ang) * rr, y + Math.sin(ang) * rr)
    }
    ctx.closePath()
    ctx.fill()
  })
}

/** The hero snowflake: six arms with a V-branch each, rounded ends, white with a pale blue edge and a soft glow. */
function drawFlake(ctx, x, y, size, rot, alpha, f) {
  if (alpha <= 0.01) return
  const R = size / 2
  glow(ctx, x, y, R * 3, '220, 236, 255', 0.55 * alpha)
  withT(ctx, () => {
    ctx.globalAlpha *= alpha
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.lineCap = 'round'
    ctx.lineJoin = 'round'
    const arms = () => {
      ctx.beginPath()
      for (let i = 0; i < 6; i++) {
        const a = (i * TAU) / 6
        const c = Math.cos(a)
        const s = Math.sin(a)
        ctx.moveTo(0, 0)
        ctx.lineTo(c * R, s * R)
        for (const b of [-1, 1]) {
          const bx = c * R * 0.55
          const by = s * R * 0.55
          const ba = a + b * 0.75
          ctx.moveTo(bx, by)
          ctx.lineTo(bx + Math.cos(ba) * R * 0.32, by + Math.sin(ba) * R * 0.32)
        }
      }
    }
    arms()
    ctx.strokeStyle = '#cfe2ff'
    ctx.lineWidth = R * 0.3
    ctx.stroke()
    arms()
    ctx.strokeStyle = '#ffffff'
    ctx.lineWidth = R * 0.17
    ctx.stroke()
    ctx.fillStyle = '#ffffff'
    ctx.beginPath()
    ctx.arc(0, 0, R * 0.2, 0, TAU)
    ctx.fill()
  })
  const ph = (f - FLAKE0) % 12
  if (ph < 4) glint(ctx, x + R * 0.35, y - R * 0.35, R * 1.1 * Math.sin((Math.PI * ph) / 4), alpha * 0.9)
}

/** The flake's screen position while it falls: two lazy S-swings, landing exactly on Piper's nose on frame 206. */
function flakeAt(f, env) {
  const v0 = viewAt(FLAKE0, env)
  const p0 = screenPose('piper', FLAKE0, v0)
  const n0 = Piper.noseTip(p0)
  const v = viewAt(f, env)
  const p = screenPose('piper', f, v)
  const n = Piper.noseTip(p)
  const dy0 = (env.H * 0.05 - n0.y) / p0.s
  const dx0 = -0.22
  const u = invLerp(FLAKE0, FLAKE1, f)
  const e = 0.8 * u + 0.2 * ease.inOut(u)
  const swing = 0.16 * Math.sin(TAU * 1.0 * u) * Math.pow(1 - u, 0.7)
  const x = n.x + (dx0 * (1 - ease.inOut(u)) + swing) * p.s
  const y = n.y + dy0 * (1 - e) * p.s
  return { x, y, s: p.s, rot: 0.3 + 1.1 * u + 0.25 * Math.sin(TAU * u) }
}

// ================================================================================================ reflections & layers
let scratchA = null
let scratchB = null
function scratch(which, W, H) {
  let c = which === 'a' ? scratchA : scratchB
  if (!c || c.width !== W || c.height !== H) {
    c = typeof OffscreenCanvas !== 'undefined' ? new OffscreenCanvas(W, H) : Object.assign(document.createElement('canvas'), { width: W, height: H })
    if (which === 'a') scratchA = c
    else scratchB = c
  }
  return c
}
/** A dog's reflection: the drawing flipped about its skate line at 22 percent, fading over half its height. */
function reflect(ctx, env, pose, h, draw, alpha = 1) {
  const { W, H } = env
  const k = 0.5 // drawn at half resolution: cheaper, and softer, as a reflection on ice should be
  const y0 = pose.y
  const bx = Math.max(0, Math.floor(pose.x - h * 0.9))
  const bw = Math.min(W, Math.ceil(pose.x + h * 0.9)) - bx
  const by = Math.max(0, Math.floor(y0))
  const bh = Math.min(H, Math.ceil(y0 + h * 0.55)) - by
  if (bw <= 0 || bh <= 0) return
  const oc = scratch('a', Math.ceil(W * k), Math.ceil(H * k))
  const o = oc.getContext('2d')
  const sw = Math.ceil(bw * k)
  const sh = Math.ceil(bh * k)
  o.setTransform(1, 0, 0, 1, 0, 0)
  o.globalAlpha = 1
  o.globalCompositeOperation = 'source-over'
  o.clearRect(0, 0, sw + 2, sh + 2)
  o.save()
  o.beginPath()
  o.rect(0, 0, sw, sh)
  o.clip()
  o.setTransform(k, 0, 0, -k, -bx * k, (2 * y0 - by) * k)
  draw(o, { ...pose, shadow: false })
  o.restore()
  o.save()
  o.globalCompositeOperation = 'destination-in'
  const g = o.createLinearGradient(0, (y0 - by) * k, 0, (y0 - by + h * 0.5) * k)
  g.addColorStop(0, 'rgba(0,0,0,1)')
  g.addColorStop(1, 'rgba(0,0,0,0)')
  o.fillStyle = g
  o.fillRect(0, 0, sw, sh)
  o.restore()
  withT(ctx, () => {
    ctx.globalAlpha = 0.25 * alpha
    ctx.drawImage(oc, 0, 0, sw, sh, bx, by, sw / k, sh / k)
  })
}
/** Draw fn into a scratch layer and composite it at alpha (for the foreground snow's fade-out). */
function layer(ctx, env, alpha, fn) {
  if (alpha >= 0.999) return fn(ctx)
  if (alpha <= 0.001) return
  const oc = scratch('b', env.W, env.H)
  const o = oc.getContext('2d')
  o.setTransform(1, 0, 0, 1, 0, 0)
  o.globalAlpha = 1
  o.globalCompositeOperation = 'source-over'
  o.clearRect(0, 0, env.W, env.H)
  fn(o)
  withT(ctx, () => {
    ctx.globalAlpha = alpha
    ctx.drawImage(oc, 0, 0)
  })
}

// ================================================================================================ the frame
export async function preload(assets, aspect) {
  assets.top = await assets.loadImage(`assets/top_${aspect}.png`)
  if (Present.preload) await Present.preload(assets, aspect)
  measure()
}

const DRAW = { nala: Nala.drawNala, oliver: Oliver.drawOliver, piper: Piper.drawPiper }

/** The present's draw pose for frame f (screen). */
function giftPose(f, env, view) {
  const common = { aspect: env.aspect, topImage: env.assets.top, t: slowClock(f) }
  if (f <= 264) {
    const g = giftW(f)
    const p = project(view, g.x, 0, g.z)
    return { ...common, x: p.sx, y: p.sy, s: p.s, spin: g.spin, tilt: 0.3, tagFlip: 0, squash: g.squash, endBlend: 0, z: g.z, wind: 0.15 }
  }
  const ep = Present.endPose(env.W, env.H, env.aspect)
  if (f >= END) return { ...common, ...ep, tilt: 1, spin: 0, squash: 1, tagFlip: 1, endBlend: 1, z: -9 }
  const v0 = viewAt(264, env)
  const g0 = giftW(264)
  const p0 = project(v0, g0.x, 0, g0.z)
  const u = invLerp(264, END, f)
  const e = 0.4 * ease.outCubic(u) + 0.6 * sineIO(u)
  // the path is the lid's centre (the box's top, BOX_H above the ice point), so the lid glides straight into place
  const tilt = lerp(0.3, 1, ease.inOut(invLerp(266, END, f)))
  const hk = Present.heightK || ((tl) => Math.sqrt(Math.max(0, 1 - tl * tl)))
  const lidUp = (s, tl) => BOX_H * s * hk(tl)
  const s = p0.s * Math.pow(ep.s / p0.s, e)
  return {
    ...common,
    x: lerp(p0.sx, ep.x, e),
    y: lerp(p0.sy - lidUp(p0.s, 0.3), ep.y, e) + lidUp(s, tilt),
    s,
    spin: 0,
    tilt,
    tagFlip: ease.inOut(invLerp(271, 281, f)),
    squash: hit(f, 265, 0.06),
    endBlend: ease.inOut(invLerp(277, END, f)),
    wind: 0.6 * seg(f, 265, 270) * (1 - seg(f, 278, 285)),
    z: -9,
  }
}

export function drawFrame(ctx, f, env) {
  const { W, H } = env
  if (f > END) {
    ctx.drawImage(env.assets.end, 0, 0, W, H)
    return
  }
  memo = new Map()
  const view = viewAt(f, env)
  const tf = slowClock(f)
  const fw = slowClock(f) // the world's clock (snow hangs in the slow motion)

  World.drawBackground(ctx, fw, view, env)
  drawTrails(ctx, f, view)

  // poses
  const poses = {}
  for (const name of ['nala', 'oliver', 'piper']) poses[name] = screenPose(name, tf, view)
  const gift = giftPose(f, env, view)

  // a warm light pool on the ice under the line-up (the string lights' glow gathered round the group)
  const poolA = 0.2 * seg(f, 132, 160) * (1 - seg(f, 268, 280))
  if (poolA > 0.002) {
    const pc = project(view, LINE_C, 0, 1.95)
    const rx = (env.aspect === 'landscape' ? 1.3 : 1.6) * pc.s
    withT(ctx, () => {
      ctx.globalCompositeOperation = 'lighter'
      ctx.translate(pc.sx, pc.sy + 0.05 * pc.s)
      ctx.scale(1, 0.42)
      const g = ctx.createRadialGradient(0, 0, 0, 0, 0, rx)
      g.addColorStop(0, `rgba(255, 217, 160, ${poolA})`)
      g.addColorStop(0.5, `rgba(255, 217, 160, ${poolA * 0.5})`)
      g.addColorStop(1, 'rgba(255, 217, 160, 0)')
      ctx.fillStyle = g
      ctx.beginPath()
      ctx.arc(0, 0, rx, 0, TAU)
      ctx.fill()
    })
  }

  // reflections on the ice, behind everything that stands on it
  for (const name of ['oliver', 'nala', 'piper']) {
    const p = poses[name]
    const h = (name === 'piper' ? 0.7 : 1.05) * p.s
    if (p.x < -h || p.x > W + h || p.y > H + 4 || p.y < -h) continue
    reflect(ctx, env, p, h, DRAW[name], 1 - seg(f, 276, 280.5))
  }

  // farther first; the flying present is always in front
  const items = []
  // the look down: the dogs' layer squashes a little about their skate line, so the scene seems to tip away
  const tip = 1 - 0.1 * seg(f, 266, 280)
  // and they fade out ahead of the page's own dissolve, so no ghost of them shows through it
  const dogA = 1 - seg(f, 276, 280.5)
  for (const name of ['nala', 'oliver', 'piper']) {
    const p = poses[name]
    const h = 1.2 * p.s
    if (p.x < -h || p.x > W + h || p.y < -0.2 * h || dogA <= 0.001) continue
    const draw = tip < 0.999
      ? () => layer(ctx, env, dogA, (c) => withT(c, () => {
        c.translate(0, p.y)
        c.scale(1, tip)
        c.translate(0, -p.y)
        DRAW[name](c, p)
      }))
      : () => DRAW[name](ctx, p)
    items.push({ z: p.wz, draw })
  }
  items.push({
    z: gift.z,
    draw: () => {
      // the last frames: the scene around the arriving lid dissolves into the page itself, so no strip of ice or
      // dogs is left at the edges before the cut on frame 285
      const pg = seg(f, 278, 284)
      if (pg > 0.001) {
        withT(ctx, () => {
          ctx.globalAlpha = pg
          ctx.drawImage(env.assets.end, 0, 0, W, H)
        })
      }
      Present.drawPresent(ctx, gift)
    },
  })
  items.sort((a, b) => b.z - a.z)
  for (const it of items) it.draw()

  // ice sprays: never across the present's face (they fly from the blades, beside or behind it)
  withT(ctx, () => {
    if (f <= 264) {
      ctx.beginPath()
      ctx.rect(0, 0, W, H)
      ctx.rect(gift.x - 0.17 * gift.s, gift.y - 0.3 * gift.s, 0.34 * gift.s, 0.33 * gift.s)
      ctx.clip('evenodd')
    }
    drawSprays(ctx, f, view)
  })
  drawEffects(ctx, f, env, view, poses, gift)

  const fgA = 1 - seg(f, 276, 283)
  layer(ctx, env, fgA, (c) => World.drawForeground(c, fw, view, env))
}

function drawEffects(ctx, f, env, view, poses, gift) {
  // the too-hard pass: three motion lines behind the present for its first 6 frames
  // (they start behind the box's trailing edge, never across its face)
  if (f >= 85 && f < 92) motionLines(ctx, gift.x - (SIZE / 2 + 0.03) * gift.s + 0.04 * gift.s, gift.y - 0.08 * gift.s, gift.s, 1, 0.5 * (1 - invLerp(85, 91, f)))
  // Piper's scramble: lines at her feet
  if (f >= 96 && f < 108) {
    const p = poses.piper
    for (const t0 of [96, 102]) {
      const a = 0.5 * (1 - invLerp(t0, t0 + 6, f)) * (f >= t0 ? 1 : 0)
      motionLines(ctx, p.x - 0.08 * p.s, p.y - 0.04 * p.s, p.s, 1, a, 2, 0.14, 0.05)
    }
  }
  // the hero snowflake, falling
  if (f >= FLAKE0 && f <= FLAKE1 + 1) {
    const fl = flakeAt(Math.min(f, FLAKE1), env)
    const a = seg(f, FLAKE0, FLAKE0 + 4, ease.out) * (1 - seg(f, FLAKE1, FLAKE1 + 2))
    // it shrinks to the size Piper draws on her nose (0.05 across) before the hand-off, so it never pops smaller
    drawFlake(ctx, fl.x, fl.y, lerp(0.07, 0.05, seg(f, 196, 205)) * fl.s, fl.rot, a, f)
  }
  if (f >= FLAKE1 && f < FLAKE1 + 6) {
    const n = Piper.noseTip(poses.piper)
    glint(ctx, n.x + 0.01 * poses.piper.s, n.y - 0.03 * poses.piper.s, 0.05 * poses.piper.s * bump(f, FLAKE1, FLAKE1 + 6), 0.9)
  }
  // the "choo": a little white puff, sparkly bits and motion lines
  if (f >= 232 && f < 248) {
    const pv = screenPose('piper', 233, viewAt(233, env))
    const n = Piper.noseTip(pv)
    const s = pv.s
    const age = f - 233
    if (age >= 0) {
      const r = rng(733)
      for (let i = 0; i < 5; i++) {
        const ang = -Math.PI / 2 + (r() - 0.5) * 2.4
        const d = (0.03 + 0.07 * ease.out(clamp(age / 10))) * (0.7 + r() * 0.6)
        // a small, quick puff (it must not hide her muzzle)
        const rad = 0.6 * (0.025 + 0.02 * r()) * (0.7 + 0.6 * ease.out(clamp(age / 6)))
        const a = 0.7 * (1 - clamp(age / 7))
        withT(ctx, () => {
          ctx.fillStyle = `rgba(255, 255, 255, ${a})`
          ctx.beginPath()
          ctx.arc(n.x + Math.cos(ang) * d * s, n.y + 0.02 * s + Math.sin(ang) * d * s * 0.6, rad * s, 0, TAU)
          ctx.fill()
        })
      }
      for (let i = 0; i < 7; i++) {
        const ang = (i / 7) * TAU + r() * 0.5
        const sp = 0.12 + r() * 0.1
        const t = age / 30
        const x = n.x + Math.cos(ang) * sp * t * 30 * 0.33 * s * ease.out(clamp(age / 14))
        const y = n.y + Math.sin(ang) * sp * t * 30 * 0.33 * s * ease.out(clamp(age / 14)) + 0.25 * t * t * s
        const a = 1 - clamp(age / 14)
        glint(ctx, x, y, (0.016 + 0.01 * Math.sin(age * 1.3 + i)) * s, a, '220, 236, 255')
      }
      if (age < 5) {
        const a = 0.5 * (1 - age / 5)
        motionLines(ctx, n.x - 0.12 * s, n.y - 0.05 * s, s, -1, a, 2, 0.08, 0.06)
        motionLines(ctx, n.x + 0.12 * s, n.y - 0.05 * s, s, 1, a, 2, 0.08, 0.06)
      }
    }
  }
  // the tag flip: a sparkle as the tag turns face up (the tag's page position, carried through the lid's projection)
  if (f >= 274 && f < 283) {
    const ep = Present.endPose(env.W, env.H, env.aspect)
    const tag = env.aspect === 'landscape' ? [1180, 190] : [880, 300] // the tag's upper right corner on the page
    const k = gift.s / ep.s
    const lift = 0.19 * gift.s * (Present.heightK ? Present.heightK(gift.tilt) : Math.sqrt(Math.max(0, 1 - gift.tilt * gift.tilt)))
    const x = gift.x + (tag[0] - ep.x) * k
    const y = gift.y - lift + (tag[1] - ep.y) * k * gift.tilt
    const a = bump(f, 274, 283)
    glint(ctx, x, y, 0.035 * Math.min(env.W, env.H) * a, a)
  }
}
