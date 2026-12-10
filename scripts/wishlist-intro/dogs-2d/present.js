// The present: Andy's gift box, the hockey puck of the film. A pine-paper box with a lid, drawn as flat cartoon shapes
// in a small orthographic 3D (spin on the ice, tilt from dog's-eye level to straight down). The lid's art uses the
// wish-list page's own layout (red band along the far edge, two-loop bow in its middle, red-and-white twine running
// toward the viewer to the kraft tag), in the page's own texture coordinates (the 1920 x 1920 assets/top_<aspect>.png),
// so the final crossfade into that picture reads as one object and endPose lands on assets/end_<aspect>.png exactly.
import { TAU, clamp, lerp, smooth, withT, contactShadow, ease } from './lib/kit.js'

export const SIZE = 0.3 // box width and depth (world units)
const BOX_H = 0.19 // box height with its lid
const LID_H = 0.05 // the lid's lip
const INSET = 0.014 // the body sits this far inside the lid on every side
const TEX = 1920 // the lid's texture square (the top image's pixels)

const C = {
  top: '#143d2c',
  strip: '#274b37',
  front: '#1e4d38',
  side: '#0f3022',
  gold: '#c9a84a',
  rib: '#b4283a',
  ribLit: '#c93741',
  ribHi: '#e04a5c',
  ribDark: '#7d141d',
  knot: '#a51f2a',
  twineR: '#b4283a',
  twineW: '#fbf6ee',
  kraft: '#d5bb93',
  kraftBack: '#c9ad82',
  kraftEdge: '#c6a572',
  ink: '#2b1c10',
  rim: '255, 217, 160',
}

// The page's layout in texture pixels, measured from assets/top_<aspect>.png. k scales the bow (portrait = 1).
const LAYOUT = {
  portrait: {
    band: [64, 119.5], knot: [958.5, 95], k: 1,
    tag: { cx: 940.54, cy: 570.39, w: 795.42, h: 561.01, a: 0.08700, clip: 63, hole: [0.1, -212.2], ring: [28, 18.5] },
    tw: [23, 8, 4.2],
  },
  landscape: {
    band: [48, 86.5], knot: [960, 71], k: 0.705,
    tag: { cx: 946.54, cy: 370.17, w: 690.35, h: 367.43, a: 0.08750, clip: 33, hole: [0.5, -148.1], ring: [15, 10] },
    tw: [12.5, 6.5, 3],
  },
}

// The page's gold twinkles (x, y, kind: 2 big star, 1 small star, 0 dot), found in the top images.
const TW_SRC = {
  portrait: '63,45,0 65,45,0 67,45,0 1837,45,0 1839,45,0 1841,45,0 325,181,0 706,181,0 1716,181,0 247,182,2 706,182,0 784,182,2 1166,182,2 1639,182,2 92,209,1 475,209,1 556,209,1 1321,209,1 1484,209,1 1866,209,1 202,268,1 1212,268,1 1593,268,1 1044,280,1 0,289,0 1762,289,2 369,292,2 371,292,2 174,339,1 1566,339,1 56,341,1 438,341,1 1357,341,1 1448,341,1 1830,341,1 306,441,1 1698,441,1 65,447,2 1457,447,2 1839,447,2 447,450,2 449,450,2 451,450,2 170,472,0 1561,474,0 324,563,0 1716,563,0 247,564,2 1639,564,2 92,591,0 475,591,0 1484,591,0 1866,591,0 202,650,1 1593,650,1 370,672,2 371,672,2 369,673,2 370,673,2 371,673,2 1761,673,2 1762,673,2 1763,673,2 174,721,1 1566,721,1 56,723,0 438,723,0 1357,723,0 1448,723,0 1830,723,0 306,823,1 1698,823,1 65,828,2 1457,828,2 447,829,2 448,829,2 446,830,2 447,830,2 448,830,2 449,830,2 444,832,2 445,832,2 446,832,2 447,832,2 448,832,2 449,832,2 450,832,2 451,832,2 1344,832,2 1345,832,2 444,833,2 445,833,2 446,833,2 447,833,2 448,833,2 449,833,2 450,833,2 451,833,2 1345,833,2 1835,833,2 1836,833,2 1837,833,2 1838,833,2 1839,833,2 1840,833,2 1841,833,2 1842,833,2 1843,833,2 445,834,2 446,834,2 447,834,2 448,834,2 449,834,2 450,834,2 446,835,2 447,835,2 448,835,2 449,835,2 64,836,2 65,836,2 66,836,2 447,836,2 448,836,2 1456,836,2 1457,836,2 584,840,1 169,855,0 170,855,0 1561,855,0 1562,855,0 169,856,0 170,856,0 1561,856,0 1562,856,0 324,945,0 325,945,0 706,945,0 707,945,0 1088,945,0 1089,945,0 247,946,2 324,946,0 325,946,0 784,946,2 1166,946,2 1639,946,2 1716,946,0 1717,946,0 92,973,0 475,973,0 556,973,0 939,973,0 1321,973,0 1484,973,0 1866,973,0 202,1032,1 829,1032,1 1212,1032,1 1593,1032,1 370,1053,2 661,1053,2 1043,1053,2 1043,1057,2 1762,1057,2 174,1103,1 857,1103,1 1239,1103,1 1566,1103,1 56,1105,0 438,1105,0 593,1105,0 975,1105,0 1357,1105,0 1448,1105,0 1830,1105,0 306,1205,1 725,1205,1 1107,1205,1 1698,1205,1 63,1212,2 64,1212,2 65,1212,2 66,1212,2 67,1212,2 446,1212,2 447,1212,2 448,1212,2 449,1212,2 582,1212,2 583,1212,2 584,1212,2 585,1212,2 581,1213,2 582,1213,2 583,1213,2 584,1213,2 585,1213,2 586,1213,2 1346,1216,2 1347,1216,2 1348,1216,2 1349,1216,2 1350,1216,2 1455,1216,2 1456,1216,2 1457,1216,2 1458,1216,2 1459,1216,2 1837,1216,2 1838,1216,2 1839,1216,2 1840,1216,2 1841,1216,2 1842,1216,2 65,1219,2 966,1219,2 169,1237,0 170,1237,0 861,1237,0 862,1237,0 1243,1237,0 1244,1237,0 1561,1237,0 1562,1237,0 169,1238,0 170,1238,0 861,1238,0 862,1238,0 1243,1238,0 1244,1238,0 1561,1238,0 1562,1238,0 247,1328,2 324,1328,0 325,1328,0 706,1328,0 707,1328,0 784,1328,2 1088,1328,0 1089,1328,0 1166,1328,2 1639,1328,2 1716,1328,0 1717,1328,0 92,1356,0 475,1356,0 556,1356,0 939,1356,0 1321,1356,0 1484,1356,0 1866,1356,0 202,1414,1 829,1414,1 1212,1414,1 1593,1414,1 368,1437,2 369,1437,2 370,1437,2 371,1437,2 372,1437,2 659,1437,2 660,1437,2 661,1437,2 662,1437,2 663,1437,2 1042,1438,2 1043,1438,2 1044,1438,2 1761,1438,2 1762,1438,2 1763,1438,2 174,1485,1 857,1485,1 1239,1485,1 1566,1485,1 56,1487,0 438,1487,0 593,1487,0 975,1487,0 1357,1487,0 1448,1487,0 1830,1487,0 306,1587,1 725,1587,1 1107,1587,1 1698,1587,1 64,1593,2 65,1593,2 66,1593,2 965,1593,2 966,1593,2 967,1593,2 964,1595,2 965,1595,2 966,1595,2 967,1595,2 968,1595,2 1837,1595,2 1838,1595,2 1839,1595,2 1840,1595,2 1841,1595,2 962,1596,2 963,1596,2 964,1596,2 965,1596,2 966,1596,2 967,1596,2 968,1596,2 969,1596,2 970,1596,2 1345,1596,2 1346,1596,2 1347,1596,2 1348,1596,2 1349,1596,2 1350,1596,2 1351,1596,2 1352,1596,2 1453,1596,2 1454,1596,2 1455,1596,2 1456,1596,2 1457,1596,2 1458,1596,2 1459,1596,2 1460,1596,2 63,1598,2 64,1598,2 65,1598,2 66,1598,2 67,1598,2 68,1598,2 445,1598,2 446,1598,2 447,1598,2 448,1598,2 449,1598,2 450,1598,2 581,1598,2 582,1598,2 583,1598,2 584,1598,2 585,1598,2 586,1598,2 963,1598,2 964,1598,2 965,1598,2 966,1598,2 967,1598,2 968,1598,2 63,1599,2 64,1599,2 65,1599,2 66,1599,2 67,1599,2 64,1600,2 65,1600,2 66,1600,2 965,1600,2 966,1600,2 967,1600,2 65,1601,2 169,1619,0 170,1619,0 861,1619,0 862,1619,0 1243,1619,0 1244,1619,0 1561,1619,0 1562,1619,0 169,1620,0 170,1620,0 861,1620,0 862,1620,0 1243,1620,0 1244,1620,0 1561,1620,0 1562,1620,0 247,1710,2 784,1710,2 1166,1710,2 1639,1710,2 324,1711,0 325,1711,0 706,1711,0 707,1711,0 1088,1711,0 1089,1711,0 1716,1711,0 1717,1711,0 92,1738,0 475,1738,0 556,1738,0 939,1738,0 1321,1738,0 1484,1738,0 1866,1738,0 202,1797,1 829,1797,1 1212,1797,1 1593,1797,1 370,1818,2 1043,1818,2 369,1819,2 370,1819,2 371,1819,2 1042,1819,2 1043,1819,2 1044,1819,2 369,1820,2 370,1820,2 371,1820,2 660,1820,2 661,1820,2 662,1820,2 1042,1820,2 1043,1820,2 1044,1820,2 1761,1820,2 1762,1820,2 1763,1820,2 370,1821,2 174,1867,1 857,1867,1 1239,1867,1 1566,1867,1 56,1869,0 975,1869,0 56,1870,0 438,1870,0 593,1870,0 1357,1870,0 1448,1870,0 1830,1870,0',
  landscape: '59,29,0 132,29,0 333,29,0 535,29,0 611,29,0 736,29,1 809,29,0 1140,29,1 1212,29,0 1341,29,0 1416,29,0 1543,29,0 1744,29,0 1903,29,0 663,141,0 664,141,0 1269,141,0 777,152,1 19,153,1 172,153,1 374,153,1 575,153,1 1180,153,1 1382,153,1 1583,153,1 1785,153,1 1862,153,1 276,178,0 1082,178,0 1283,178,0 1284,178,0 1687,178,0 477,179,0 1485,179,0 59,237,2 132,237,2 333,237,2 535,237,2 1341,237,2 1543,237,2 1744,237,2 1903,237,2 237,297,1 439,297,1 1447,297,1 1648,297,1 19,355,1 172,355,1 374,355,1 575,355,1 1382,355,1 1583,355,1 1785,355,1 1862,355,1 275,380,0 276,380,0 477,380,0 1485,380,0 1687,380,0 59,439,2 60,439,2 131,439,2 132,439,2 333,439,2 535,439,2 1341,439,2 1543,439,2 1744,439,2 1903,439,2 237,499,1 439,499,1 1447,499,1 1648,499,1 19,556,1 172,556,1 374,556,1 575,556,1 1382,556,1 1583,556,1 1785,556,1 1862,556,1 777,558,1 880,581,0 275,582,0 477,582,0 679,582,0 1485,582,0 1687,582,0 1082,585,0 59,640,2 60,640,2 131,640,2 132,640,2 333,640,2 535,640,2 736,640,2 938,640,2 1139,640,2 1140,640,2 1341,640,2 1543,640,2 1744,640,2 1903,640,2 237,700,1 439,700,1 640,700,1 842,700,1 1043,700,1 1245,700,1 1447,700,1 1648,700,1 19,758,1 172,758,1 374,758,1 576,758,1 777,758,1 979,758,1 1180,758,1 1382,758,1 1584,758,1 1785,758,1 1862,758,1 275,783,0 477,783,0 679,783,0 880,783,0 1082,783,0 1283,783,0 1485,783,0 1687,783,0 60,842,2 131,842,2 333,842,2 535,842,2 736,842,2 938,842,2 1139,842,2 1341,842,2 1543,842,2 1744,842,2 1903,842,2 237,902,1 439,902,1 640,902,1 842,902,1 1043,902,1 1245,902,1 1447,902,1 1648,902,1 19,960,1 172,960,1 374,960,1 575,960,1 777,960,1 979,960,1 1180,960,1 1382,960,1 1583,960,1 1785,960,1 1862,960,1 275,985,0 276,985,0 477,985,0 679,985,0 880,985,0 1082,985,0 1283,985,0 1284,985,0 1485,985,0 1687,985,0 59,1044,2 60,1044,2 131,1044,2 132,1044,2 333,1044,2 535,1044,2 736,1044,2 938,1044,2 1139,1044,2 1140,1044,2 1341,1044,2 1543,1044,2 1744,1044,2 1903,1044,2 59,1115,2 60,1115,2 131,1115,2 132,1115,2 333,1115,2 535,1115,2 736,1115,2 938,1115,2 1139,1115,2 1140,1115,2 1341,1115,2 1543,1115,2 1744,1115,2 1903,1115,2 275,1174,0 276,1174,0 477,1174,0 679,1174,0 880,1174,0 1082,1174,0 1283,1174,0 1284,1174,0 1485,1174,0 1687,1174,0 19,1199,1 172,1199,1 374,1199,1 575,1199,1 777,1199,1 979,1199,1 1180,1199,1 1382,1199,1 1583,1199,1 1785,1199,1 1862,1199,1 237,1257,1 439,1257,1 640,1257,1 842,1257,1 1043,1257,1 1245,1257,1 1447,1257,1 1648,1257,1 60,1317,2 131,1317,2 333,1317,2 535,1317,2 736,1317,2 938,1317,2 1139,1317,2 1341,1317,2 1543,1317,2 1744,1317,2 1903,1317,2 275,1376,0 477,1376,0 679,1376,0 880,1376,0 1082,1376,0 1283,1376,0 1485,1376,0 1687,1376,0 19,1401,1 172,1401,1 374,1401,1 576,1401,1 777,1401,1 979,1401,1 1180,1401,1 1382,1401,1 1584,1401,1 1785,1401,1 1862,1401,1 237,1459,1 439,1459,1 640,1459,1 842,1459,1 1043,1459,1 1245,1459,1 1447,1459,1 1648,1459,1 59,1519,2 60,1519,2 131,1519,2 132,1519,2 333,1519,2 535,1519,2 736,1519,2 938,1519,2 1139,1519,2 1140,1519,2 1341,1519,2 1543,1519,2 1744,1519,2 1903,1519,2 275,1577,0 477,1577,0 679,1577,0 880,1577,0 1082,1577,0 1283,1577,0 1485,1577,0 1687,1577,0 19,1603,1 172,1603,1 374,1603,1 575,1603,1 777,1603,1 979,1603,1 1180,1603,1 1382,1603,1 1583,1603,1 1785,1603,1 1862,1603,1 237,1660,1 439,1660,1 640,1660,1 842,1660,1 1043,1660,1 1245,1660,1 1447,1660,1 1648,1660,1 59,1720,2 60,1720,2 131,1720,2 132,1720,2 333,1720,2 535,1720,2 736,1720,2 938,1720,2 1139,1720,2 1140,1720,2 1341,1720,2 1543,1720,2 1744,1720,2 1903,1720,2 275,1779,0 276,1779,0 477,1779,0 679,1779,0 880,1779,0 1082,1779,0 1283,1779,0 1284,1779,0 1485,1779,0 1687,1779,0 19,1804,1 172,1804,1 374,1804,1 575,1804,1 777,1804,1 979,1804,1 1180,1804,1 1382,1804,1 1583,1804,1 1785,1804,1 1862,1804,1 237,1862,1 439,1862,1 640,1862,1 842,1862,1 1043,1862,1 1044,1862,1 1245,1862,1 1447,1862,1 1648,1862,1 59,1919,1 60,1919,1 131,1919,1 132,1919,1 333,1919,1 535,1919,1 736,1919,1 938,1919,1 1140,1919,1 1341,1919,1 1543,1919,1 1744,1919,1 1903,1919,1',
}
const TW = {}
for (const a in TW_SRC) TW[a] = TW_SRC[a].split(' ').map((t) => t.split(',').map(Number))

const tops = {}
export async function preload() {
  const load = (src) =>
    new Promise((resolve, reject) => {
      const im = new Image()
      im.onload = () => resolve(im)
      im.onerror = () => reject(new Error(`could not load ${src}`))
      im.src = src
    })
  for (const a of ['portrait', 'landscape']) if (!tops[a]) tops[a] = await load(`assets/top_${a}.png`)
}

// ------------------------------------------------------------------------------------------------ helpers
const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16))
function mixHex(a, b, t) {
  const A = hex(a)
  const B = hex(b)
  return `rgb(${A.map((v, i) => Math.round(lerp(v, B[i], t))).join(',')})`
}

/** A closed polygon with every corner rounded (radius r, clamped to half of each edge). */
function roundPoly(ctx, pts, r) {
  const n = pts.length
  ctx.beginPath()
  const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
  const m0 = mid(pts[n - 1], pts[0])
  ctx.moveTo(m0[0], m0[1])
  for (let i = 0; i < n; i++) {
    const p = pts[i]
    const q = pts[(i + 1) % n]
    const e = Math.hypot(q[0] - p[0], q[1] - p[1])
    const e0 = Math.hypot(p[0] - pts[(i - 1 + n) % n][0], p[1] - pts[(i - 1 + n) % n][1])
    ctx.arcTo(p[0], p[1], q[0], q[1], Math.max(0, Math.min(r, e / 2 - 0.01, e0 / 2 - 0.01)))
  }
  ctx.closePath()
}

/** Convex hull (monotone chain) of screen points. */
function hull(pts) {
  const p = pts.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1])
  const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
  const lo = []
  for (const q of p) {
    while (lo.length >= 2 && cross(lo[lo.length - 2], lo[lo.length - 1], q) <= 0) lo.pop()
    lo.push(q)
  }
  const up = []
  for (let i = p.length - 1; i >= 0; i--) {
    const q = p[i]
    while (up.length >= 2 && cross(up[up.length - 2], up[up.length - 1], q) <= 0) up.pop()
    up.push(q)
  }
  return lo.slice(0, -1).concat(up.slice(0, -1))
}

/** A 4-point twinkle of radius R at (x, y), with soft concave sides. */
function twinklePath(ctx, x, y, R) {
  const k = R * 0.16
  ctx.moveTo(x, y - R)
  ctx.quadraticCurveTo(x + k, y - k, x + R, y)
  ctx.quadraticCurveTo(x + k, y + k, x, y + R)
  ctx.quadraticCurveTo(x - k, y + k, x - R, y)
  ctx.quadraticCurveTo(x - k, y - k, x, y - R)
  ctx.closePath()
}

// ------------------------------------------------------------------------------------------------ projection
/** How tall the box's vertical faces draw at a tilt, as a fraction of their height. Up to dog's-eye level (0.3) it
 *  is the true cos of the elevation; past it the faces foreshorten faster, (1 - tilt) squared, so the look-down reads
 *  as the camera tipping onto the lid rather than the box growing into a tower. The timeline uses it to place the
 *  lid's centre. */
export function heightK(tilt) {
  const t = clamp(tilt, 0, 1)
  if (t <= 0.3) return Math.sqrt(Math.max(0, 1 - t * t))
  return Math.sqrt(1 - 0.09) * ((1 - t) / 0.7) ** 2
}
/** The box's little orthographic camera: world (u right, v away, h up) about the box's centre on the ice, turned by
 *  spin, seen from an elevation whose sine is tilt, squashed about the ice point. */
function makeProj(p) {
  const s = p.s
  const tilt = clamp(p.tilt ?? 0.3, 0, 1)
  const cosE = heightK(tilt)
  const spin = p.spin || 0
  const cs = Math.cos(spin)
  const sn = Math.sin(spin)
  const sq = p.squash ?? 1
  const sx = s / Math.sqrt(sq)
  const sy = s * sq
  const pt = (u, v, h) => [p.x + sx * (u * cs - v * sn), p.y - sy * (h * cosE + (u * sn + v * cs) * tilt)]
  const vec = (u, v, h) => [sx * (u * cs - v * sn), -sy * (h * cosE + (u * sn + v * cs) * tilt)]
  return { pt, vec, tilt, cosE, cs, sn }
}

/** Set ctx to draw the plane h = h0 in texture pixels (0, 0 = the lid's far left corner, y toward the viewer). */
function texMatrix(pr, h0) {
  const o = pr.pt(-SIZE / 2, SIZE / 2, h0)
  const ex = pr.vec(SIZE / TEX, 0, 0)
  const ey = pr.vec(0, -SIZE / TEX, 0)
  return [ex[0], ex[1], ey[0], ey[1], o[0], o[1]]
}

function snapMatrix(m) {
  // straight down at the page's own scale: snap to whole pixels so the end frame is the page's pixels exactly
  if (Math.abs(m[0] - 1) < 1e-6 && Math.abs(m[3] - 1) < 1e-6 && Math.abs(m[1]) < 1e-9 && Math.abs(m[2]) < 1e-9) {
    return [1, 0, 0, 1, Math.round(m[4]), Math.round(m[5])]
  }
  return m
}

// ------------------------------------------------------------------------------------------------ the box
// side faces: normal (nu, nv); a face is drawn as the quad over its edge between heights h0 and h1
function sideFaces(half) {
  return [
    { n: [0, -1], a: [-half, -half], b: [half, -half] }, // front
    { n: [1, 0], a: [half, -half], b: [half, half] }, // right
    { n: [0, 1], a: [half, half], b: [-half, half] }, // back
    { n: [-1, 0], a: [-half, half], b: [-half, -half] }, // left
  ]
}

function faceColor(pr, n) {
  // key light from the upper left: faces turned left stay pine, faces turned right sink into the cool shade
  const nx = n[0] * pr.cs - n[1] * pr.sn
  return mixHex(C.front, C.side, smooth(-0.35, 0.85, nx))
}

function visible(pr, n) {
  return n[0] * pr.sn + n[1] * pr.cs < -1e-4
}

/** Gold twinkles on a side face, in face coordinates (along the edge 0..len, up 0..ht), world units. */
function faceTwinkles(ctx, len, ht, seed, k = 0, L = LAYOUT.portrait) {
  // k 0..1: from the readable dog's-eye size to the lid art's own size (as the lid's twinkles fade in), so in flight
  // the front and the lid look like one paper
  ctx.fillStyle = C.gold
  ctx.globalAlpha *= 0.45
  ctx.beginPath()
  const step = 0.062
  const rStar = lerp(0.0105, (L.tw[0] * SIZE) / TEX, k)
  const rDot = lerp(0.0032, (L.tw[2] * SIZE) / TEX * 1.4, k)
  let row = 0
  for (let h = step * 0.55; h < ht - 0.008; h += step * 0.62, row++) {
    for (let u = (row % 2 ? step * 0.5 : step * 0.12) + ((seed * 0.013) % step); u < len - 0.01; u += step) {
      if ((row + Math.round(u / step)) % 2) twinklePath(ctx, u, h, rStar)
      else {
        ctx.moveTo(u + rDot, h)
        ctx.arc(u, h, rDot, 0, TAU)
      }
    }
  }
  ctx.fill()
}

/** Draw the visible side faces of a block (half-size half, heights h0..h1). hm = -1 draws its reflection. */
function drawBlock(ctx, pr, L, half, h0, h1, opts) {
  const { lip, hm = 1, bandW, twK = 0 } = opts
  const faces = sideFaces(half).filter((fc) => visible(pr, fc.n))
  const bv = (0.5 - (L.band[0] + L.band[1]) / 2 / TEX) * SIZE
  for (const fc of faces) {
    const len = Math.hypot(fc.b[0] - fc.a[0], fc.b[1] - fc.a[1])
    const du = [(fc.b[0] - fc.a[0]) / len, (fc.b[1] - fc.a[1]) / len]
    const o = pr.pt(fc.a[0], fc.a[1], h0 * hm)
    const ea = pr.vec(du[0], du[1], 0)
    const eh = pr.vec(0, 0, hm)
    withT(ctx, () => {
      ctx.transform(ea[0], ea[1], eh[0], eh[1], o[0], o[1])
      const ht = h1 - h0
      ctx.fillStyle = faceColor(pr, fc.n)
      ctx.fillRect(-0.002, -0.002, len + 0.004, ht + 0.004)
      if (!lip) faceTwinkles(ctx, len, ht * 0.86, fc.n[0] * 3 + fc.n[1] * 7 + 11, twK, L)
      // the band wraps down the left and right faces near the back
      if (fc.n[0] !== 0) {
        const along = fc.n[0] > 0 ? bv + half : half - bv
        withT(ctx, () => {
          ctx.fillStyle = C.rib
          ctx.fillRect(along - bandW / 2, -0.002, bandW, ht + 0.004)
          ctx.fillStyle = fc.n[0] < 0 ? C.ribLit : C.ribDark
          ctx.globalAlpha *= 0.8
          ctx.fillRect(along - bandW / 2, -0.002, bandW * 0.3, ht + 0.004)
        })
      }
      if (lip) {
        // the lid's lip throws a soft shade band onto nothing (it's the lid itself): a lighter top edge catches the key
        ctx.fillStyle = 'rgba(160, 210, 190, 0.10)'
        ctx.fillRect(0, ht - 0.008, len, 0.008)
      } else {
        // the lid's shadow on the body, just under the lip
        ctx.fillStyle = 'rgba(6, 26, 20, 0.45)'
        ctx.fillRect(-0.002, ht - 0.018, len + 0.004, 0.018)
      }
    })
  }
}

function blockHull(pr, half, h0, h1, hm = 1) {
  const pts = []
  for (const [u, v] of [[-half, -half], [half, -half], [half, half], [-half, half]]) {
    pts.push(pr.pt(u, v, h0 * hm), pr.pt(u, v, h1 * hm))
  }
  return hull(pts)
}

// ------------------------------------------------------------------------------------------------ lid art
function drawPaper(ctx, L, aspect, cornerR, twA) {
  withT(ctx, () => {
    ctx.beginPath()
    ctx.roundRect(0, 0, TEX, TEX, Math.min(200, cornerR))
    ctx.clip()
    ctx.fillStyle = C.top
    ctx.fillRect(0, 0, TEX, TEX)
    // the page's paper is a touch lighter toward the far edge
    const g = ctx.createLinearGradient(0, L.band[1], 0, L.band[1] + 520 * L.k)
    g.addColorStop(0, 'rgba(36, 80, 60, 0.55)')
    g.addColorStop(1, 'rgba(36, 80, 60, 0)')
    ctx.fillStyle = g
    ctx.fillRect(0, L.band[1], TEX, 520 * L.k)
    ctx.fillStyle = C.strip
    ctx.fillRect(0, 0, TEX, L.band[0] + 2)
    // gold twinkles and dots, where the page has them
    if (twA <= 0.01) return
    ctx.fillStyle = C.gold
    ctx.globalAlpha *= 0.42 * twA
    ctx.beginPath()
    for (const [x, y, kind] of TW[aspect]) {
      const R = L.tw[2 - kind]
      if (kind === 0) {
        ctx.moveTo(x + R, y)
        ctx.arc(x, y, R, 0, TAU)
      } else twinklePath(ctx, x, y, R)
    }
    ctx.fill()
  })
}

function drawBand(ctx, L, bandScale) {
  const c = (L.band[0] + L.band[1]) / 2
  const hw = ((L.band[1] - L.band[0]) / 2) * bandScale
  const y0 = c - hw
  const H = hw * 2
  // its soft shade on the paper toward the viewer
  const sg = ctx.createLinearGradient(0, y0 + H, 0, y0 + H * 1.6)
  sg.addColorStop(0, 'rgba(6, 26, 20, 0.4)')
  sg.addColorStop(1, 'rgba(6, 26, 20, 0)')
  ctx.fillStyle = sg
  ctx.fillRect(-20, y0 + H, TEX + 40, H * 0.6)
  ctx.fillStyle = C.rib
  ctx.fillRect(-20, y0, TEX + 40, H)
  ctx.fillStyle = C.ribLit
  ctx.fillRect(-20, y0 + H * 0.12, TEX + 40, H * 0.38)
  ctx.fillStyle = C.ribHi
  ctx.globalAlpha *= 0.7
  ctx.fillRect(-20, y0 + H * 0.3, TEX + 40, H * 0.09)
  ctx.globalAlpha = 1
  ctx.fillStyle = C.ribDark
  ctx.fillRect(-20, y0 + H * 0.82, TEX + 40, H * 0.18)
}

// bow geometry in portrait texture px about the knot's centre (scaled by L.k * bow scale)
const LOOP = [[-12, -10], [-48, -46], [-96, -63], [-128, -52], [-138, -24], [-126, 8], [-92, 24], [-48, 22], [-16, 12]]
const TAIL_L = [[-14, 6], [6, 10], [-30, 144], [-41, 124], [-63, 136]]

function drawTails(ctx, sc, wind, t) {
  for (const side of [-1, 1]) {
    withT(ctx, () => {
      ctx.scale(sc, sc)
      const sway = wind * (0.05 * Math.sin(t * 0.9 + side) + 0.03 * Math.sin(t * 2.3 + side * 2))
      ctx.rotate(side * 0.02 + sway)
      ctx.scale(side * -1, 1)
      const pts = TAIL_L
      ctx.beginPath()
      ctx.moveTo(pts[0][0], pts[0][1])
      ctx.lineTo(pts[1][0], pts[1][1])
      ctx.quadraticCurveTo(-8, 80, pts[2][0], pts[2][1])
      ctx.lineTo(pts[3][0], pts[3][1])
      ctx.lineTo(pts[4][0], pts[4][1])
      ctx.quadraticCurveTo(-34, 70, pts[0][0], pts[0][1])
      ctx.closePath()
      ctx.fillStyle = side < 0 ? C.rib : C.ribDark
      ctx.lineJoin = 'round'
      ctx.lineWidth = 3
      ctx.strokeStyle = ctx.fillStyle
      ctx.fill()
      ctx.stroke()
      // a satin crease down the tail
      ctx.strokeStyle = side < 0 ? C.ribLit : C.rib
      ctx.lineWidth = 5
      ctx.lineCap = 'round'
      ctx.beginPath()
      ctx.moveTo(-6, 22)
      ctx.quadraticCurveTo(-18, 80, -38, 128)
      ctx.stroke()
    })
  }
}

function drawLoops(ctx, sc, wind, t, rimA) {
  for (const side of [-1, 1]) {
    withT(ctx, () => {
      ctx.scale(sc, sc)
      ctx.rotate(side * wind * 0.04 * Math.sin(t * 3.1 + side * 1.7))
      // LOOP is drawn for the left loop (x < 0); scale(-side) mirrors it for the right one
      ctx.scale(-side, 1)
      ctx.beginPath()
      const n = LOOP.length
      ctx.moveTo(LOOP[0][0], LOOP[0][1])
      for (let i = 0; i < n; i++) {
        const p0 = LOOP[(i - 1 + n) % n]
        const p1 = LOOP[i]
        const p2 = LOOP[(i + 1) % n]
        const p3 = LOOP[(i + 2) % n]
        ctx.bezierCurveTo(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6, p2[0] - (p3[0] - p1[0]) / 6,
          p2[1] - (p3[1] - p1[1]) / 6, p2[0], p2[1])
      }
      ctx.closePath()
      const g = ctx.createRadialGradient(-100, -50, 4, -80, -20, 90)
      g.addColorStop(0, C.ribHi)
      g.addColorStop(0.45, C.ribLit)
      g.addColorStop(1, C.rib)
      ctx.fillStyle = g
      ctx.fill()
      withT(ctx, () => {
        ctx.clip()
        if (rimA > 0) {
          const rg = ctx.createLinearGradient(0, -64, 0, -20)
          rg.addColorStop(0, `rgba(${C.rim}, ${0.65 * rimA})`)
          rg.addColorStop(1, `rgba(${C.rim}, 0)`)
          ctx.strokeStyle = rg
          ctx.lineWidth = 12
          ctx.stroke()
        }
        // the loop's opening, in shade
        ctx.fillStyle = C.ribDark
        ctx.globalAlpha = 0.75
        ctx.beginPath()
        ctx.ellipse(-66, -4, 44, 15, -0.12, 0, TAU)
        ctx.fill()
      })
      // a satin highlight along the top
      ctx.strokeStyle = 'rgba(255, 190, 196, 0.55)'
      ctx.lineCap = 'round'
      ctx.lineWidth = 4
      ctx.beginPath()
      ctx.moveTo(-118, -46)
      ctx.quadraticCurveTo(-80, -62, -42, -38)
      ctx.stroke()
    })
  }
  // the knot
  withT(ctx, () => {
    ctx.scale(sc, sc)
    ctx.beginPath()
    ctx.ellipse(0, 1, 21, 22, 0, 0, TAU)
    ctx.fillStyle = C.knot
    ctx.fill()
    ctx.fillStyle = C.ribLit
    ctx.beginPath()
    ctx.ellipse(-2, -6, 14, 11, 0, 0, TAU)
    ctx.fill()
    ctx.strokeStyle = 'rgba(255, 190, 196, 0.6)'
    ctx.lineWidth = 3.5
    ctx.lineCap = 'round'
    ctx.beginPath()
    ctx.arc(0, 4, 15, Math.PI * 1.2, Math.PI * 1.75)
    ctx.stroke()
  })
}

function tagPoly(T, inset = 0) {
  const w = T.w / 2 - inset
  const h = T.h / 2 - inset
  const c = T.clip
  return [[-w + c, -h], [w - c, -h], [w, -h + c], [w, h], [-w, h], [-w, -h + c]]
}

function drawTwine(ctx, L, from, to, lw) {
  ctx.lineCap = 'round'
  for (const off of [-5.5, 5.5]) {
    const a = [from[0] + off * L.k, from[1]]
    const b = [to[0] + off * 0.25 * L.k, to[1]]
    ctx.beginPath()
    ctx.moveTo(a[0], a[1])
    ctx.lineTo(b[0], b[1])
    ctx.lineWidth = lw
    ctx.strokeStyle = C.twineW
    ctx.setLineDash([])
    ctx.stroke()
    ctx.strokeStyle = C.twineR
    ctx.setLineDash([lw * 0.9, lw * 0.9])
    ctx.lineDashOffset = off > 0 ? lw * 0.9 : 0
    ctx.lineCap = 'butt'
    ctx.stroke()
    ctx.setLineDash([])
    ctx.lineCap = 'round'
  }
}

/** The tag, in texture space. flip 0 = face down (plain kraft back), 1 = face up (the page's own tag face). */
function drawTag(ctx, L, flip, img, screenK) {
  const T = L.tag
  const c = Math.cos(Math.PI * clamp(flip))
  const lift = Math.sin(Math.PI * clamp(flip))
  const sx = Math.max(0.002, Math.abs(c))
  const ls = 1 + 0.07 * lift
  withT(ctx, () => {
    // its shadow on the lid (lifts and softens as the tag rises)
    withT(ctx, () => {
      ctx.translate(T.cx, T.cy)
      ctx.rotate(T.a)
      ctx.scale(sx * ls, ls)
      ctx.shadowColor = `rgba(4, 18, 12, ${0.55 - 0.2 * lift})`
      ctx.shadowBlur = (22 + 40 * lift) * screenK
      ctx.shadowOffsetX = 6 * screenK
      ctx.shadowOffsetY = (16 + 50 * lift) * screenK
      roundPoly(ctx, tagPoly(T, 2), 4)
      ctx.fillStyle = c >= 0 ? C.kraftBack : C.kraft
      ctx.fill()
    })
    ctx.translate(T.cx, T.cy)
    ctx.rotate(T.a)
    ctx.scale(sx * ls, ls)
    const hole = T.hole
    if (c >= 0) {
      // the plain back
      roundPoly(ctx, tagPoly(T), 4)
      ctx.fillStyle = C.kraftBack
      ctx.fill()
      roundPoly(ctx, tagPoly(T, T.h * 0.035), 4)
      ctx.strokeStyle = C.kraftEdge
      ctx.globalAlpha = 0.5
      ctx.lineWidth = T.h * 0.008
      ctx.stroke()
      ctx.globalAlpha = 1
      ctx.beginPath()
      ctx.arc(-hole[0], hole[1], T.ring[0], 0, TAU)
      ctx.fillStyle = C.kraftEdge
      ctx.fill()
      ctx.beginPath()
      ctx.arc(-hole[0], hole[1], T.ring[1], 0, TAU)
      ctx.fillStyle = '#0f2c20'
      ctx.fill()
      ctx.strokeStyle = C.twineR
      ctx.lineWidth = T.ring[1] * 0.55
      ctx.lineCap = 'round'
      ctx.beginPath()
      ctx.moveTo(-hole[0], hole[1] - T.ring[1] * 0.9)
      ctx.lineTo(-hole[0], hole[1] + T.ring[1] * 0.4)
      ctx.stroke()
    } else {
      roundPoly(ctx, tagPoly(T), 4)
      ctx.fillStyle = C.kraft
      ctx.fill()
      if (img) {
        roundPoly(ctx, tagPoly(T, 1.5), 4)
        ctx.clip()
        ctx.rotate(-T.a)
        ctx.translate(-T.cx, -T.cy)
        const m = 8
        const bw = T.w * Math.cos(T.a) + T.h * Math.sin(T.a)
        const bh = T.h * Math.cos(T.a) + T.w * Math.sin(T.a)
        const x0 = Math.floor(T.cx - bw / 2 - m)
        const y0 = Math.floor(T.cy - bh / 2 - m)
        const w0 = Math.ceil(bw + 2 * m)
        const h0 = Math.ceil(bh + 2 * m)
        ctx.drawImage(img, x0, y0, w0, h0, x0, y0, w0, h0)
      } else {
        ctx.fillStyle = C.ink
        ctx.textAlign = 'center'
        ctx.textBaseline = 'middle'
        ctx.font = `600 ${Math.round(T.h * 0.16)}px "Hoefler Text", "Iowan Old Style", Georgia, serif`
        ctx.fillText('Andy’s', 0, -T.h * 0.12)
        ctx.fillText('Christmas list', 0, T.h * 0.05)
      }
    }
  })
}

// ------------------------------------------------------------------------------------------------ draw
export function drawPresent(ctx, p) {
  const aspect = p.aspect === 'landscape' ? 'landscape' : 'portrait'
  const L = LAYOUT[aspect]
  const img = p.topImage || tops[aspect] || null
  const pr = makeProj(p)
  const blend = clamp(p.endBlend || 0)
  const flip = clamp(p.tagFlip || 0)
  const wind = p.wind || 0
  const t = (p.t || 0) / 30 * TAU
  // the bow and band are drawn bigger at dog's-eye level (a cute crown) and shrink to the page's size looking down
  const grow = (1 - smooth(0.45, 0.92, pr.tilt)) * (1 - blend)
  const bowScale = lerp(1, 4.4 / L.k, grow)
  const bandScale = lerp(1, 2.6 / Math.sqrt(L.k), grow)
  const ground = (1 - smooth(0.45, 0.85, pr.tilt)) * (p.ground ?? 1)
  const rimA = 1 - smooth(0.5, 0.9, pr.tilt)
  const half = SIZE / 2
  const bandW = ((L.band[1] - L.band[0]) / TEX) * SIZE * bandScale
  const R = 0.022 * p.s // silhouette corner radius in px

  // the lid's matrix, and how far its twinkles have faded in (the faces' twinkles follow the same rule)
  const m = snapMatrix(texMatrix(pr, BOX_H))
  const twK = smooth(1.2, 3, L.tw[0] * Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2])))

  withT(ctx, () => {
    // contact shadow and reflection on the ice
    if (ground > 0.001) {
      contactShadow(ctx, p.x, p.y + SIZE * 0.12 * p.s * pr.tilt, SIZE * 0.75 * p.s, SIZE * 0.75 * p.s * Math.max(0.22, pr.tilt),
        0.35 * ground)
      drawReflection(ctx, pr, L, half, bandW, 0.22 * ground, R)
    }
    if (pr.cosE > 1e-4) {
      // the body
      const bh = blockHull(pr, half - INSET, 0, BOX_H - LID_H)
      withT(ctx, () => {
        roundPoly(ctx, bh, R)
        ctx.fillStyle = C.side
        ctx.fill()
        ctx.clip()
        drawBlock(ctx, pr, L, half - INSET, 0, BOX_H - LID_H, { bandW, twK })
      })
      // the lid's lip
      const lh = blockHull(pr, half, BOX_H - LID_H, BOX_H)
      withT(ctx, () => {
        roundPoly(ctx, lh, R * 0.8)
        ctx.fillStyle = C.side
        ctx.fill()
        ctx.clip()
        drawBlock(ctx, pr, L, half, BOX_H - LID_H, BOX_H, { lip: true, bandW })
      })
    }
    // the lid's top face, in the page's texture coordinates
    const screenK = Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2]) / Math.max(0.05, pr.tilt))
    const knot = L.knot
    if (blend < 1) {
      withT(ctx, () => {
        ctx.transform(...m)
        const cornerR = (R / Math.max(1e-6, p.s * SIZE / TEX)) * 0.8 * (1 - blend)
        // the page's twinkles fade in once they are big enough on screen to read as twinkles, not noise
        const twA = smooth(1.2, 3, L.tw[0] * Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2])))
        drawPaper(ctx, L, aspect, cornerR, twA)
        // warm rim along the far edge (from the string lights behind)
        if (rimA > 0) {
          const rh = (0.016 * TEX) / SIZE / Math.max(0.25, pr.tilt)
          const rg = ctx.createLinearGradient(0, 0, 0, rh)
          rg.addColorStop(0, `rgba(${C.rim}, ${0.55 * rimA})`)
          rg.addColorStop(1, `rgba(${C.rim}, 0)`)
          ctx.fillStyle = rg
          ctx.fillRect(0, 0, TEX, rh)
        }
        drawBand(ctx, L, bandScale)
        // twine, under the tag, from the knot to the tag's hole
        const T = L.tag
        const c = Math.cos(Math.PI * flip)
        const ls = 1 + 0.07 * Math.sin(Math.PI * flip)
        const hx = (c >= 0 ? -T.hole[0] : T.hole[0]) * Math.abs(c) * ls
        const hy = T.hole[1] * ls
        const hole = [T.cx + hx * Math.cos(T.a) - hy * Math.sin(T.a), T.cy + hx * Math.sin(T.a) + hy * Math.cos(T.a)]
        drawTwine(ctx, L, [knot[0], knot[1] + 14 * L.k], hole, 7.5 * L.k)
        drawTag(ctx, L, flip, img, screenK)
        // the ribbon tails lie on the lid
        withT(ctx, () => {
          ctx.translate(knot[0], knot[1])
          drawTails(ctx, L.k * lerp(1, 2.6 / L.k, grow), wind, t)
        })
      })
      // the loops and knot stand up in their own plane: upright-ish from the ice, lying flat seen from above
      withT(ctx, () => {
        const e = Math.asin(pr.tilt)
        const beta = lerp(0.22, Math.PI / 2, clamp((e - 0.3) / (Math.PI / 2 - 0.3)))
        const K = [m[0] * knot[0] + m[2] * knot[1] + m[4], m[1] * knot[0] + m[3] * knot[1] + m[5]]
        const up = pr.vec(0, 0, SIZE / TEX) // screen vector of one texture px straight up
        const by = [-Math.cos(beta) * up[0] + Math.sin(beta) * m[2], -Math.cos(beta) * up[1] + Math.sin(beta) * m[3]]
        ctx.transform(m[0], m[1], by[0], by[1], K[0], K[1])
        drawLoops(ctx, L.k * bowScale, wind, t, rimA)
      })
    }
    // the crossfade into the page's own lid
    if (blend > 0 && img) {
      withT(ctx, () => {
        ctx.transform(...m)
        ctx.globalAlpha *= blend
        ctx.drawImage(img, 0, 0)
      })
    }
  })
}

/** The box mirrored in the ice (its side faces at negative heights), fading out over half its height. */
let rc = null
function drawReflection(ctx, pr, L, half, bandW, alpha, R) {
  if (alpha <= 0.002) return
  const hb = blockHull(pr, half, 0, BOX_H, -1)
  const xs = hb.map((q) => q[0])
  const ys = hb.map((q) => q[1])
  const x0 = Math.floor(Math.min(...xs)) - 2
  const y0 = Math.floor(Math.min(...ys)) - 2
  const w = Math.ceil(Math.max(...xs)) - x0 + 4
  const h = Math.ceil(Math.max(...ys)) - y0 + 4
  if (w < 2 || h < 2 || w > 4096 || h > 4096) return
  if (!rc) rc = document.createElement('canvas')
  if (rc.width < w || rc.height < h) {
    rc.width = Math.max(rc.width, w)
    rc.height = Math.max(rc.height, h)
  }
  const r = rc.getContext('2d')
  r.setTransform(1, 0, 0, 1, 0, 0)
  r.clearRect(0, 0, w, h)
  r.translate(-x0, -y0)
  withT(r, () => {
    roundPoly(r, blockHull(pr, half - INSET, 0, BOX_H - LID_H, -1), R)
    r.fillStyle = C.side
    r.fill()
    r.clip()
    drawBlock(r, pr, L, half - INSET, 0, BOX_H - LID_H, { hm: -1, bandW })
  })
  withT(r, () => {
    roundPoly(r, blockHull(pr, half, BOX_H - LID_H, BOX_H, -1), R * 0.8)
    r.fillStyle = C.side
    r.fill()
    r.clip()
    drawBlock(r, pr, L, half, BOX_H - LID_H, BOX_H, { lip: true, hm: -1, bandW })
  })
  // fade to nothing over half the box's height below its base
  const base = pr.pt(0, -half, 0)[1]
  const g = r.createLinearGradient(0, base, 0, base + BOX_H * pr.cosE * p_s(pr) * 0.5 + 1)
  g.addColorStop(0, 'rgba(0,0,0,1)')
  g.addColorStop(1, 'rgba(0,0,0,0)')
  r.globalCompositeOperation = 'destination-in'
  r.fillStyle = g
  r.fillRect(x0, y0, w, h)
  r.globalCompositeOperation = 'source-over'
  withT(ctx, () => {
    ctx.globalAlpha *= alpha
    ctx.drawImage(rc, 0, 0, w, h, x0, y0, w, h)
  })
}
const p_s = (pr) => Math.abs(pr.vec(0, 0, 1)[1]) / Math.max(1e-6, pr.cosE)

/** The pose at which the lid's frame rectangle (assets/top_frames.json) fills the W x H screen, seen straight down.
 *  The texture is drawn at one screen pixel per texture pixel, so the frame is the page's pixels exactly. */
export function endPose(W, H, aspect) {
  const fr = aspect === 'landscape' ? [0, 0, 1920, 1080] : [420, 0, 1080, 1920]
  const sc = W / fr[2]
  return { x: (TEX / 2 - fr[0]) * sc, y: (TEX / 2 - fr[1]) * sc, s: (TEX / SIZE) * sc, tilt: 1, spin: 0, squash: 1,
    tagFlip: 1, aspect }
}

// ------------------------------------------------------------------------------------------------ sheet
export function sheet(ctx, W, H, arg) {
  if (arg && (arg.startsWith('endtest') || arg.startsWith('cartoon'))) {
    // endtest-<aspect>: the last frame (must equal assets/end_<aspect>.png); cartoon-<aspect>: the same pose, all
    // cartoon (endBlend 0), to check that the drawn lid lines up with the page's
    const aspect = arg.endsWith('landscape') ? 'landscape' : 'portrait'
    ctx.setTransform(1, 0, 0, 1, 0, 0)
    ctx.fillStyle = '#000'
    ctx.fillRect(0, 0, W, H)
    const blend = arg.startsWith('endtest') ? 1 : 0
    drawPresent(ctx, { ...endPose(W, H, aspect), endBlend: blend, topImage: tops[aspect] })
    return
  }
  if (arg === 'perf') {
    // times drawPresent at dog's-eye level, mid-flight and at the end; results go to the console
    const cases = [
      ['dog level', { x: W / 2, y: H * 0.6, s: 380, tilt: 0.3, spin: 0.4 }],
      ['mid flight', { x: W / 2, y: H * 0.5, s: 3000, tilt: 0.8, tagFlip: 0.7, wind: 0.5, t: 270 }],
      ['crossfade', { ...endPose(W, H, 'portrait'), tilt: 0.97, endBlend: 0.5, tagFlip: 1 }],
      ['end', { ...endPose(W, H, 'portrait'), endBlend: 1 }],
    ]
    for (const [name, q] of cases) {
      const n = 20
      const t0 = performance.now()
      for (let i = 0; i < n; i++) drawPresent(ctx, { aspect: 'portrait', ...q })
      console.warn(`perf ${name}: ${((performance.now() - t0) / n).toFixed(2)} ms`)
    }
    return
  }
  if (arg && arg.startsWith('flight')) {
    // the approach, frames 264 to 285, as a strip of stills (arg: flight-portrait)
    const aspect = arg.endsWith('landscape') ? 'landscape' : 'portrait'
    const frames = [264, 268, 271, 274, 276, 278, 280, 282, 285]
    const cw = W / frames.length
    frames.forEach((f, i) => {
      withT(ctx, () => {
        ctx.beginPath()
        ctx.rect(i * cw, 0, cw - 4, H)
        ctx.clip()
        ctx.translate(i * cw, 0)
        const sw = cw - 4
        const fw = aspect === 'portrait' ? 1080 : 1920
        const fh = aspect === 'portrait' ? 1920 : 1080
        const k = sw / fw
        ctx.scale(k, k)
        ctx.fillStyle = '#1b3150'
        ctx.fillRect(0, 0, fw, fh)
        const tt = ease.inOut(clamp((f - 266) / 18))
        const e = endPose(fw, fh, aspect)
        const u = clamp((f - 264) / 21)
        const s0 = fh * 0.33
        const s = s0 * Math.pow(e.s / s0, ease.inOut(u))
        ctx.fillStyle = '#fff'
        drawPresent(ctx, {
          aspect, x: lerp(fw / 2, e.x, tt), y: lerp(fh * 0.66, e.y, tt), s, tilt: lerp(0.3, 1, tt),
          tagFlip: ease.inOut(clamp((f - 271) / 10)), endBlend: clamp((f - 277) / 8), wind: 1 - tt, t: f,
        })
      })
    })
    return
  }
  // the main sheet: spins and tilts at dog's-eye level, the flip, the squash
  const aspect = 'portrait'
  const s = Math.min(W / 2.3, H / 1.3)
  const cell = W / 5
  const label = (txt, x, y) => {
    ctx.fillStyle = 'rgba(255,255,255,0.85)'
    ctx.font = `600 ${Math.round(H * 0.022)}px -apple-system, Helvetica, sans-serif`
    ctx.textAlign = 'center'
    ctx.fillText(txt, x, y)
  }
  const row1 = [
    ['spin 0, tilt 0.3', { spin: 0, tilt: 0.3 }],
    ['spin 0.5', { spin: 0.5, tilt: 0.3 }],
    ['spin -0.7', { spin: -0.7, tilt: 0.3 }],
    ['tilt 0.55', { spin: 0.2, tilt: 0.55 }],
    ['squash 0.92', { spin: 0, tilt: 0.3, squash: 0.92 }],
  ]
  row1.forEach(([name, q], i) => {
    const x = cell * (i + 0.5)
    const y = H * 0.4
    drawPresent(ctx, { aspect, x, y, s, ...q })
    label(name, x, H * 0.05)
  })
  const row2 = [
    ['tilt 0.8, face down', { tilt: 0.8, tagFlip: 0 }],
    ['flip 0.35', { tilt: 0.85, tagFlip: 0.35 }],
    ['flip 0.65', { tilt: 0.9, tagFlip: 0.65 }],
    ['flip 1', { tilt: 0.95, tagFlip: 1 }],
    ['top, endBlend 0.5', { tilt: 1, tagFlip: 1, endBlend: 0.5 }],
  ]
  row2.forEach(([name, q], i) => {
    const x = cell * (i + 0.5)
    const y = H * 0.9
    drawPresent(ctx, { aspect, x, y, s: s * 0.95, ...q })
    label(name, x, H * 0.53)
  })
}
