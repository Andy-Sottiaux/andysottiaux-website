"""piper.py -- a near-photoreal head for Piper, Andy's senior chocolate-and-white chihuahua (the goalie).

build_head(tag, M, neck, bh) builds the head under the film's neck empty and returns the HEAD INTERFACE dict.
Everything is made by code:
  * the skull, muzzle, jaw, throat and eye sockets are one signed-distance sculpt, polygonised with surface nets and
    projected back onto the exact surface; the coat colour is painted per vertex from the same zone list the fur uses
  * the nose is a finer sculpt of its own (nostrils, philtrum, cobblestone leather)
  * each eye is layered: eyeball with a recessed amber iris and a hazy senior pupil, a clear cornea, a pink lower rim,
    a tear line, a pink inner corner, and an upper lid that slides out of a pocket under the brow skin
  * the ears are cupped shells (outer coat + peach inner skin) on their own pivots
  * whiskers are real curves; the coat is fur_kit hair (about 300k strands: skull 230k, ear backs, inner-ear
    furnishings, lid bands) rooted in the painted colour, density and length attributes (piper_col/_dens/_len)
Integration: the film must call fur_kit.setup_render(scene) after bh.setup_render() and the lights (the kit's light
twins also give her corneas, nose and whiskers their key-light highlights), and drive the ears with small offsets from
(0, 0, 0) instead of the cartoon head's absolute CHI_EAR_OUT pose. The head builds in about 10 s (numpy sculpt).
Head-local frame: origin at the skull centre, -Y is where the face points, +Z up, +X is her left.
Lid angle a (lid.rotation_euler.x): -1.40 .. -1.08 open (the brow skin itself gives her hooded look), a grumpy slit
at -0.12, a narrower contented slit at 0.0, shut at +1.25.
Ear pivots: (0, 0, 0) is her natural rest (tall pointed ears standing up and out, about 38 deg from vertical, leaning
back a little). +x tips the ears forward; +y spreads the +X ear further out and down (-y for the -X ear); z turns the
opening.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HEAD_LOC = (0.0, -0.010, 0.120)        # head object offset from the neck empty (the film's attach point)
MDY, MDZ = 0.0095, 0.0080               # muzzle offset (nose, lips, chin, whisker pads) from the first sculpt
                                        # (r7: 5 mm shorter, for her short apple-headed muzzle)
NS = 1.12                               # nose scale about its centre (r7: bigger, rounder nose, as in IMG_0716)


def mz(x, y, z, k=1.0):
    return (x, y + MDY * k, z + MDZ * k)

# ---- eyes
R_E = 0.0185                                       # eyeball radius: big, round, prominent chihuahua eyes
EYE_K = R_E / 0.0170                               # (sizes first tuned for a 17 mm eye)
EYE_C = (0.0525, -0.0845, 0.0100)                  # +X eye centre; the -X eye mirrors it
EYE_F = (0.33, -0.93, 0.13)                        # +X eye's forward axis
U0, L0 = math.radians(46.0), math.radians(46.0)    # skin opening above / below the eye axis (r8, the cute pass
                                                   # for Special delivery: round, wide-open eyes; was 36 / 40, a
                                                   # hooded senior look that read as sleepy and sad close up)
BETA_C = math.radians(60.0)                        # the corners (canthi), measured from the eye's vertical plane
TILT = math.radians(10.0)                           # outer corner a little higher than the inner one
MOUND = 0.0021                                     # skin cover over the eyeball before the opening is cut
LID_DELTA = math.radians(16.0)                     # lid edge, lid space: upper border - U0 - LID_DELTA
LID_RI, LID_RO = R_E + 0.00045, R_E + 0.00105      # lid shell radii (the cornea stays inside R_E + 0.00035)
LID_SPAN = math.radians(170.0)
LID_REST = -1.27                                   # open: the lid edge parked ~10 deg above the opening (r8; was -1.08)
TH_I, TH_P = math.radians(57.0), math.radians(33.0)   # iris and pupil angular radii on the eyeball (r8: the dark iris
                                                      # fills the opening, so no white shows; was 46 / 22)

# ---- ears: tall pointed triangles standing up and out (photos: tips ~1.3-1.5 inter-eye above the eye line)
EAR_L, EAR_W = 0.136, 0.094                       # broad-based, straight-edged triangles
EAR_ROOT = (0.070, -0.004, 0.062)                  # +X ear root target, projected onto the dome
EAR_SPREAD, EAR_TILT, EAR_TURN = math.radians(40.0), math.radians(9.0), math.radians(-15.0)


def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = (lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return (f(c[0]), f(c[1]), f(c[2]), 1.0)


CHOC = srgb('#3f2923')          # cool dark chocolate (photos: hue 10-16 deg, nearly black-brown in dim light)
CHOC_EAR = srgb('#432b22')
BROW = srgb('#dac6a8')          # tan-cream pips (r7: softer and lower in contrast than the old cream crescents)
CHEEK = srgb('#cdae8c')         # tan dot below and behind the outer eye corner
MUZZLE = srgb('#e9e3db')
WHITE = srgb('#efe9e0')
RUST_NOSE = srgb('#73503f')     # the bridge turns rosy-rust just above the nose
GRAYMASK = srgb('#5a4034')      # a faint lift round the eyes; the senior frosting itself is white ticking (fur specks)
TICK_WHITE = srgb('#e6ded2')
TICK_BROWN = srgb('#5a3a2c')
LIP = srgb('#b09c94')
LIP_DARK = srgb('#6e5a54')
MARGIN_UP = srgb('#33221b')
MARGIN_LO = srgb('#a8665e')


# ================================================================================================ SDF toolkit
def _v(a):
    return np.asarray(a, dtype=np.float32)


def sd_sphere(P, c, r):
    q = P - _v(c)
    return np.sqrt(np.einsum('ij,ij->i', q, q)) - r


def sd_ell(P, c, r):
    r = _v(r)
    q = (P - _v(c)) / r
    k0 = np.sqrt(np.einsum('ij,ij->i', q, q))
    q2 = q / r
    k1 = np.sqrt(np.einsum('ij,ij->i', q2, q2))
    return np.where(k1 > 1e-6, k0 * (k0 - 1.0) / np.maximum(k1, 1e-6), -float(r.min()))


def sd_rcone(P, a, b, r1, r2, scale=None):
    """Inigo Quilez's round cone from a (radius r1) to b (radius r2); scale squashes it around a (approximate)."""
    a, b = _v(a), _v(b)
    f = 1.0
    if scale is not None:
        s = _v(scale)
        P = a + (P - a) / s
        b = a + (b - a) / s
        f = float(min(scale))
    ba = b - a
    l2 = float(ba @ ba)
    rr = r1 - r2
    a2 = l2 - rr * rr
    il2 = 1.0 / l2
    pa = P - a
    y = pa @ ba
    z = y - l2
    xv = pa * l2 - np.outer(y, ba)
    x2 = np.einsum('ij,ij->i', xv, xv)
    y2 = y * y * l2
    z2 = z * z * l2
    k = math.copysign(1.0, rr) * rr * rr * x2
    d1 = np.sqrt(x2 + z2) * il2 - r2
    d2 = np.sqrt(x2 + y2) * il2 - r1
    d3 = (np.sqrt(np.maximum(x2 * a2 * il2, 0.0)) + y * rr) * il2 - r1
    return np.where(np.sign(z) * a2 * z2 > k, d1, np.where(np.sign(y) * a2 * y2 < k, d2, d3)) * f


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def sd_path(P, pts, r0, r1):
    """Union of round cones along a polyline, radius tapering r0 -> r1."""
    n = len(pts) - 1
    d = None
    for i in range(n):
        ra = r0 + (r1 - r0) * i / n
        rb = r0 + (r1 - r0) * (i + 1) / n
        di = sd_rcone(P, pts[i], pts[i + 1], ra, rb)
        d = di if d is None else np.minimum(d, di)
    return d


def grad(fn, V, eps=2e-4):
    g = np.empty_like(V)
    for i in range(3):
        e = np.zeros(3, np.float32)
        e[i] = eps
        g[:, i] = (fn(V + e) - fn(V - e)) / (2 * eps)
    return g


def project(fn, V, iters=3):
    V = np.asarray(V, np.float32).copy()
    for _ in range(iters):
        f = fn(V)
        g = grad(fn, V)
        V -= (f / np.maximum(np.einsum('ij,ij->i', g, g), 1e-8))[:, None] * g
    return V


def _upsample2(F):
    nx, ny, nz = F.shape
    G = np.empty((2 * nx - 1, 2 * ny - 1, 2 * nz - 1), np.float32)
    G[0::2, 0::2, 0::2] = F
    G[1::2, 0::2, 0::2] = 0.5 * (F[:-1] + F[1:])
    G[:, 1::2, 0::2] = 0.5 * (G[:, 0:-1:2, 0::2] + G[:, 2::2, 0::2])
    G[:, :, 1::2] = 0.5 * (G[:, :, 0:-1:2] + G[:, :, 2::2])
    return G


def eval_grid(fn, lo, hi, h, levels=2):
    """SDF samples on a grid of spacing h; exact near the surface, coarse-interpolated far from it."""
    step = 2 ** levels
    lo = np.asarray(lo, np.float64)
    nc = [int(math.ceil((hi[i] - lo[i]) / (h * step))) + 1 for i in range(3)]
    hc = h * step
    axes = [lo[i] + hc * np.arange(nc[i]) for i in range(3)]
    P = np.stack(np.meshgrid(*axes, indexing='ij'), -1).reshape(-1, 3).astype(np.float32)
    F = fn(P).astype(np.float32).reshape(nc)
    hh = hc
    for _ in range(levels):
        hh *= 0.5
        F = _upsample2(F)
        band = 1.3 * math.sqrt(3.0) * 2.0 * hh
        idx = np.nonzero(np.abs(F) < band)
        P = (lo + hh * np.stack(idx, 1)).astype(np.float32)
        F[idx] = fn(P)
    return F, lo, hh


def surface_nets(F, lo, h):
    """Quad mesh of the zero level of F (negative inside). Returns verts (N,3), quads (M,4)."""
    inside = F < 0
    c = [inside[dx:dx + inside.shape[0] - 1, dy:dy + inside.shape[1] - 1, dz:dz + inside.shape[2] - 1]
         for dz in (0, 1) for dy in (0, 1) for dx in (0, 1)]
    any_in = c[0].copy()
    all_in = c[0].copy()
    for a in c[1:]:
        any_in |= a
        all_in &= a
    active = any_in & ~all_in
    ai, aj, ak = np.nonzero(active)
    n = len(ai)
    idx = np.full(active.shape, -1, np.int64)
    idx[ai, aj, ak] = np.arange(n)
    corners = np.array([[dx, dy, dz] for dz in (0, 1) for dy in (0, 1) for dx in (0, 1)], np.float32)
    vals = np.stack([F[ai + int(o[0]), aj + int(o[1]), ak + int(o[2])] for o in corners], 1)
    edges = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
    acc = np.zeros((n, 3), np.float32)
    cnt = np.zeros(n, np.float32)
    for a, b in edges:
        va, vb = vals[:, a], vals[:, b]
        m = (va < 0) != (vb < 0)
        t = np.where(m, va / np.where(m, va - vb, 1.0), 0.0)
        p = corners[a] + (corners[b] - corners[a]) * t[:, None]
        acc[m] += p[m]
        cnt[m] += 1
    verts = lo + h * (np.stack([ai, aj, ak], 1) + acc / np.maximum(cnt, 1)[:, None])
    quads = []
    # x edges
    e = inside[:-1, 1:-1, 1:-1] != inside[1:, 1:-1, 1:-1]
    i, j, k = np.nonzero(e)
    j, k = j + 1, k + 1
    q = np.stack([idx[i, j - 1, k - 1], idx[i, j, k - 1], idx[i, j, k], idx[i, j - 1, k]], 1)
    flip = ~inside[i, j, k]
    q[flip] = q[flip][:, ::-1]
    quads.append(q)
    # y edges
    e = inside[1:-1, :-1, 1:-1] != inside[1:-1, 1:, 1:-1]
    i, j, k = np.nonzero(e)
    i, k = i + 1, k + 1
    q = np.stack([idx[i - 1, j, k - 1], idx[i - 1, j, k], idx[i, j, k], idx[i, j, k - 1]], 1)
    flip = ~inside[i, j, k]
    q[flip] = q[flip][:, ::-1]
    quads.append(q)
    # z edges
    e = inside[1:-1, 1:-1, :-1] != inside[1:-1, 1:-1, 1:]
    i, j, k = np.nonzero(e)
    i, j = i + 1, j + 1
    q = np.stack([idx[i - 1, j - 1, k], idx[i, j - 1, k], idx[i, j, k], idx[i - 1, j, k]], 1)
    flip = ~inside[i, j, k]
    q[flip] = q[flip][:, ::-1]
    quads.append(q)
    return verts.astype(np.float32), np.concatenate(quads)


def relax(V, Q, lam=0.5):
    E = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]]])
    S = np.zeros_like(V)
    C = np.zeros(len(V), np.float32)
    np.add.at(S, E[:, 0], V[E[:, 1]])
    np.add.at(S, E[:, 1], V[E[:, 0]])
    np.add.at(C, E[:, 0], 1)
    np.add.at(C, E[:, 1], 1)
    return V + lam * (S / np.maximum(C, 1)[:, None] - V)


def sdf_mesh(name, fn, lo, hi, h, smooth_iters=2):
    F, lo0, hh = eval_grid(fn, lo, hi, h)
    V, Q = surface_nets(F, lo0, hh)
    V = project(fn, V, 2)
    for _ in range(smooth_iters):
        V = relax(V, Q, 0.45)
        V = project(fn, V, 2)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], Q.tolist())
    me.validate()
    me.update()
    return me, V


# ================================================================================================ zones
def eval_zones(P, base, zones):
    """Same blend as fur_kit's colour zones: smoothstep ellipsoid masks, applied in order (linear RGB)."""
    col = np.tile(np.asarray(base[:3], np.float32), (len(P), 1))
    for z in zones:
        if 'col' not in z:
            continue
        d = np.linalg.norm((P - _v(z['c'])) / _v(z['r']), axis=1)
        s = z.get('soft', 0.3)
        t = np.clip((d - (1 - s)) / (2 * s), 0.0, 1.0)
        m = 1.0 - t * t * (3 - 2 * t)
        col += (np.asarray(z['col'][:3], np.float32) - col) * m[:, None]
    return col


def set_colors(me, name, rgb):
    a = me.color_attributes.new(name=name, type='FLOAT_COLOR', domain='POINT')
    rgba = np.ones((len(rgb), 4), np.float32)
    rgba[:, :3] = rgb
    a.data.foreach_set('color', rgba.ravel())


def set_vectors(me, name, vec):
    a = me.attributes.new(name, 'FLOAT_VECTOR', 'POINT')
    a.data.foreach_set('vector', np.asarray(vec, np.float32).ravel())


# ================================================================================================ geometry: eyes
def eye_frame(sx):
    c = Vector((EYE_C[0] * sx, EYE_C[1], EYE_C[2]))
    f = Vector((EYE_F[0] * sx, EYE_F[1], EYE_F[2])).normalized()
    q = f.to_track_quat('-Y', 'Z')
    return c, q


def eye_np(sx):
    c, q = eye_frame(sx)
    R = np.array(q.to_matrix(), np.float32)        # columns: the eye's local axes in head space
    return np.array(c, np.float32), R


def eye_angles(P, c, R):
    L = (P - c) @ R
    rho = np.sqrt(np.einsum('ij,ij->i', L, L)) + 1e-9
    d = L / rho[:, None]
    beta = np.arcsin(np.clip(d[:, 0], -1, 1))
    alpha = np.arctan2(d[:, 2], -d[:, 1])
    return rho, beta, alpha


def borders(beta, sx):
    t = np.clip(beta / BETA_C, -1.0, 1.0)
    s = np.sqrt(np.clip(1.0 - t * t, 0.0, 1.0))
    tilt = TILT * t * sx
    return U0 * s + tilt, -L0 * s + tilt


def sph(beta, alpha, rho):
    """Eye-local point from (beta, alpha, rho): beta toward +X, alpha from -Y toward +Z."""
    cb = np.cos(beta)
    return np.stack([np.sin(beta) * rho, -cb * np.cos(alpha) * rho, cb * np.sin(alpha) * rho], -1)


# ================================================================================================ the sculpt
class Sculpt:
    """Piper's head as a signed distance function (head-local metres)."""

    def __init__(self):
        self.eyes = [eye_np(1), eye_np(-1)]
        self.crease = None
        self.grooves = []
        # grooves are laid on the additive surface, so build them now
        # the mouth line: nearly level (no frowning 'W'), on the narrower muzzle
        crease_ctrl = [mz(0.000, -0.1585, -0.0950), mz(0.0085, -0.1550, -0.0956), mz(0.017, -0.1465, -0.0964),
                       mz(0.0255, -0.1330, -0.0970, 0.8), mz(0.0315, -0.1180, -0.0975, 0.6),
                       mz(0.0365, -0.1050, -0.0980, 0.4), mz(0.0390, -0.0960, -0.0985, 0.3)]
        right = [(-x, y, z) for x, y, z in crease_ctrl[::-1]]
        ctrl = np.array(right[:-1] + crease_ctrl, np.float32)
        on = project(self.additive, ctrl, 4)
        nrm = grad(self.additive, on)
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
        self.crease_surface = on
        self.crease = on - nrm * 0.0009
        fur = np.array([(0, -0.106, 0.012), (0, -0.096, 0.040), (0, -0.082, 0.062)], np.float32)
        on = project(self.additive, fur, 4)
        nrm = grad(self.additive, on)
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
        ph = np.array([mz(0, -0.1705, -0.0710), mz(0, -0.1655, -0.0840), mz(0, -0.1600, -0.0935)], np.float32)
        on = project(self.additive, ph, 4)
        nrm = grad(self.additive, on)
        nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
        self.grooves.append((on - nrm * 0.0007, 0.0010, 0.0008, 0.0014))

    # ---- big forms: an apple dome, widest at the eyes, tapering to a narrow fox-like muzzle and a small chin
    def additive(self, P):
        d = sd_ell(P, (0, -0.008, 0.014), (0.082, 0.076, 0.082))                 # cranium: high, round apple dome
        d = smin(d, sd_ell(P, (0, 0.016, 0.012), (0.058, 0.046, 0.054)), 0.02)    # occiput, short
        d = smin(d, sd_ell(P, (0, -0.050, -0.006), (0.080, 0.060, 0.050)), 0.022) # face block: orbits, cheekbones
        d = smin(d, sd_ell(P, (0, -0.066, 0.034), (0.056, 0.042, 0.044)), 0.030)  # forehead: a steep stop
        for sx in (1, -1):
            d = smin(d, sd_ell(P, (0.060 * sx, -0.042, -0.004), (0.028, 0.040, 0.026)), 0.020)   # cheekbones (zygoma)
            d = smin(d, sd_ell(P, (0.039 * sx, -0.056, -0.053), (0.030, 0.046, 0.035)), 0.024)   # jowls, fuller (r7)
            d = smin(d, sd_ell(P, (0.038 * sx, -0.100, -0.046), (0.018, 0.024, 0.018)), 0.016)   # apple cheeks (r7)
            d = smin(d, sd_ell(P, (0.038 * sx, -0.004, -0.064), (0.029, 0.040, 0.034)), 0.020)   # jaw angle
            c, R = eye_np(sx)
            d = smin(d, sd_sphere(P, c, R_E + MOUND), 0.010)                                     # eye mound
            bc = c + np.array([-0.003 * sx, -0.004, 0.019 * EYE_K], np.float32)
            d = smin(d, sd_ell(P, bc, (0.024, 0.013, 0.0095)), 0.010)                            # brow
        d = smin(d, sd_rcone(P, (0, -0.098, -0.028), mz(0, -0.148, -0.060), 0.040, 0.029, (1.12, 1.0, 0.95)), 0.026)
        for sx in (1, -1):                   # upper lip pads (r7: wider and rounder, a broad muzzle tip)
            d = smin(d, sd_ell(P, mz(0.0185 * sx, -0.143, -0.076), (0.0215, 0.0225, 0.018)), 0.013)
        d = smin(d, sd_rcone(P, (0, -0.030, -0.076), mz(0, -0.122, -0.088, 0.7), 0.033, 0.018, (1.10, 1.0, 1.0)), 0.016)
        d = smin(d, sd_ell(P, mz(0, -0.121, -0.092, 0.7), (0.013, 0.011, 0.010)), 0.008)                # chin, small
        d = smin(d, sd_rcone(P, (0, -0.004, -0.052), (0, 0.006, -0.180), 0.050, 0.060), 0.030)   # neck
        return d

    def base(self, P):
        d = self.additive(P)
        for pts, r0, r1, k in self.grooves:
            d = smax(d, -sd_path(P, pts, r0, r1), k)
        d = smax(d, -sd_path(P, self.crease, 0.0010, 0.0010), 0.0016)
        return d

    def __call__(self, P):
        d0 = self.base(P)
        d = d0
        for (c, R), sx in zip(self.eyes, (1, -1)):
            rho, beta, alpha = eye_angles(P, c, R)
            near = rho < R_E + 0.012
            if not near.any():
                continue
            U, Lw = borders(beta, sx)
            ang = np.maximum(np.maximum(np.abs(beta) - BETA_C, alpha - U), Lw - alpha)
            carve = np.maximum(np.maximum(ang * rho, R_E * 0.7 - rho), rho - (R_E + 0.006))
            d = np.where(near, smax(d, -carve, 0.0010), d)
            d = np.maximum(d, (R_E + 0.0002) - rho)                       # the eyeball's room
            a2 = np.where(alpha < -math.pi / 2, alpha + 2 * math.pi, alpha)
            angp = np.maximum(np.maximum(U - 0.06 - a2, a2 - 4.0), np.abs(beta) - (BETA_C + 0.12))
            shell = np.maximum(rho - (R_E + 0.0013), (R_E + 0.00025) - rho)
            pocket = np.maximum(np.maximum(angp * rho, shell), d0 + 0.0006)
            d = np.maximum(d, -pocket)                                   # the lid's pocket under the brow skin
        return d


# ================================================================================================ colour zones
def _on_surface(sc, pts):
    pts = np.asarray(pts, np.float32)
    return pts if sc is None else project(sc.base, pts, 4)


BROW_R = (0.0060, 0.0065, 0.0041)


def brow_points(sc, sx):
    """Brow pips (r7): a small soft oval above the inner half of each eye, a little clear of the lid, its inner end a
    touch higher (soft, never a frowning V) (IMG_0716, IMG_0718, IMG_3182), instead of long crescents round the lid."""
    c, _ = eye_frame(sx)
    return _on_surface(sc, [(c.x + dx * sx, c.y - 0.020, c.z + dz) for dx, dz in
                            ((-0.0090, 0.0205), (-0.0025, 0.0193))])


def head_zones(sc=None):
    Z = []
    Z.append(dict(c=(0, -0.030, -0.190), r=(0.048, 0.075, 0.080), soft=0.30, col=WHITE))     # throat and chest
    Z.append(dict(c=(0, -0.098, -0.110), r=(0.036, 0.056, 0.026), soft=0.35, col=WHITE))     # under the jaw
    for sx in (1, -1):
        c, _ = eye_frame(sx)
        Z.append(dict(c=(c.x * 0.9, c.y - 0.010, c.z - 0.016), r=(0.026, 0.024, 0.022), soft=0.5,
                      col=GRAYMASK))                                                         # faint lift round the eye
    # white muzzle: up the muzzle sides to ~0.36 inter-eye below the inner eyes (either side of the chocolate bridge,
    # which bridge_stripe() lays over it), back along the lips to the jaw; the cheeks under the outer eyes stay
    # chocolate. A fairly crisp edge, as in the photos.
    Z.append(dict(c=(0, -0.136, -0.068), r=(0.060, 0.068, 0.050), soft=0.35, col=MUZZLE))
    Z.append(dict(c=(0, -0.096, 0.036), r=(0.0045, 0.012, 0.022), soft=0.6, col=srgb('#2e1c16')))  # furrow
    for sx in (1, -1):
        for q in brow_points(sc, sx):
            Z.append(dict(c=tuple(float(v) for v in q), r=BROW_R, soft=0.7, col=BROW))
        c, _ = eye_frame(sx)
        q = _on_surface(sc, [(0.072 * sx, -0.066, -0.030)])[0]                                # tan cheek dot
        Z.append(dict(c=tuple(float(v) for v in q), r=(0.008, 0.009, 0.012), soft=0.5, col=CHEEK))
    Z.append(dict(c=mz(0, -0.128, -0.100, 0.7), r=(0.020, 0.018, 0.013), soft=0.35, col=WHITE))  # chin
    return Z


def _sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def bridge_stripe(V, col):
    """The forehead's chocolate runs on down the bridge as one continuous band, ~0.4 inter-eye wide at the stop and
    narrowing toward the nose, turning rosy-rust over the last third (a mask on the lateral distance from the
    midline, so it never breaks into bars on the sloping bridge)."""
    x, y, z = V[:, 0], V[:, 1], V[:, 2]
    t = np.clip((0.022 - z) / (0.022 - (-0.034)), 0.0, 1.0)        # 0 at the stop .. 1 at the top of the nose
    hw = 0.021 - 0.006 * t
    m = 1.0 - _sstep(0.70 * hw, 1.30 * hw, np.abs(x))
    m *= _sstep(-0.092, -0.106, y)                                  # only down the front of the face
    m *= 1.0 - _sstep(-0.034, -0.046, z)                            # ends at the nose leather
    c = np.asarray(CHOC[:3], np.float32)[None] * (1 - _sstep(0.55, 1.0, t))[:, None] + \
        np.asarray(RUST_NOSE[:3], np.float32)[None] * _sstep(0.55, 1.0, t)[:, None]
    return col + (c - col) * m[:, None]


def head_colors(V, sc):
    col = eval_zones(V, CHOC, head_zones(sc))
    col = bridge_stripe(V, col)
    # lips: pigment along the mouth line
    d = sd_path(V, sc.crease_surface, 0.0, 0.0)
    m1 = np.clip(1.0 - (d - 0.0018) / 0.0030, 0, 1)[:, None]
    col += (np.asarray(LIP[:3]) - col) * m1
    m2 = np.clip(1.0 - (d - 0.0006) / 0.0014, 0, 1)[:, None]
    col += (np.asarray(LIP_DARK[:3]) - col) * m2
    # lid margins: dark above, pink below, on the walls of the eye opening
    for (c, R), sx in zip(sc.eyes, (1, -1)):
        rho, beta, alpha = eye_angles(V, c, R)
        m = np.clip(1.0 - (rho - (R_E + 0.0019)) / 0.0012, 0, 1)
        lower = np.clip(-alpha / 0.25, 0, 1)
        mc = np.asarray(MARGIN_UP[:3]) * (1 - lower)[:, None] + np.asarray(MARGIN_LO[:3]) * lower[:, None]
        col += (mc - col) * m[:, None]
    return col


def comb_dirs(V, N):
    """Hair flow: away from the nose, down on the throat; projected onto the surface."""
    tip = np.array(mz(0, -0.200, -0.060), np.float32)
    d = V - tip
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    down = np.clip((-0.085 - V[:, 2]) / 0.05, 0, 1)[:, None]
    d = d * (1 - down) + np.array([0, 0.25, -1.0], np.float32) * down
    d -= N * np.einsum('ij,ij->i', d, N)[:, None]
    return d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)


# ================================================================================================ materials
def _node(nt, kind, **inputs):
    n = nt.nodes.new(kind)
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def _maprange(nt, x, a, b, lo=0.0, hi=1.0, smooth=True):
    mr = nt.nodes.new('ShaderNodeMapRange')
    if smooth:
        mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs['From Min'].default_value = a
    mr.inputs['From Max'].default_value = b
    mr.inputs['To Min'].default_value = lo
    mr.inputs['To Max'].default_value = hi
    nt.links.new(x, mr.inputs['Value'])
    return mr.outputs['Result']


def mat_skin(bh, name, rough=0.46, aniso=0.5, sheen=0.55, sss=0.05, attr='piper_col', grain=900.0, darken=1.0):
    m, nt, out = bh.new_material(name)
    p = bh.principled(nt, {'Roughness': rough, 'Sheen Weight': sheen, 'Sheen Roughness': 0.35,
                           'Subsurface Weight': sss, 'Subsurface Radius': (1.0, 0.45, 0.3), 'Subsurface Scale': 0.004,
                           'Specular IOR Level': 0.42, 'Anisotropic': aniso})
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = attr
    col = at.outputs['Color']
    if darken != 1.0:
        col = bh.mix_color(nt, 1.0, col, (darken, darken, darken, 1.0))
        col.node.blend_type = 'MULTIPLY'
    nt.links.new(col, p.inputs['Base Color'])
    if aniso > 0:
        tg = nt.nodes.new('ShaderNodeAttribute')
        tg.attribute_name = 'piper_tan'
        vt = nt.nodes.new('ShaderNodeVectorTransform')
        vt.vector_type = 'VECTOR'
        vt.convert_from = 'OBJECT'
        vt.convert_to = 'WORLD'
        nt.links.new(tg.outputs['Vector'], vt.inputs['Vector'])
        nt.links.new(vt.outputs['Vector'], p.inputs['Tangent'])
    nz = bh.noise_node(nt, grain, 2.0)
    bp = bh.bump_from(nt, nz.outputs['Fac'], 0.10, 0.0006)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_iris(bh, name, haze_col='#4a5262', haze_r=1.0):
    """Eyeball: muted amber-brown iris with radial fibres, dark limbal ring, a hazy senior pupil (object -Y = forward).
    haze_col / haze_r: the cloudy lens's colour at the pupil centre and its size (her left eye is the cloudy one)."""
    m, nt, out = bh.new_material(name)
    p = bh.principled(nt, {'Roughness': 0.38, 'Specular IOR Level': 0.25, 'Coat Weight': 0.0})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nrm = nt.nodes.new('ShaderNodeVectorMath')
    nrm.operation = 'NORMALIZE'
    nt.links.new(tc.outputs['Object'], nrm.inputs[0])
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(nrm.outputs['Vector'], sep.inputs['Vector'])
    front = bh.math_node(nt, 'MULTIPLY', sep.outputs['Y'], -1.0)
    theta = bh.math_node(nt, 'ARCCOSINE', front)
    az = bh.math_node(nt, 'ARCTAN2', sep.outputs['X'], sep.outputs['Z'])
    r = bh.math_node(nt, 'DIVIDE', theta, TH_I)                 # 0 at the centre, 1 at the limbus
    comb = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(bh.math_node(nt, 'MULTIPLY', az, 9.0), comb.inputs['X'])
    nt.links.new(bh.math_node(nt, 'MULTIPLY', r, 1.6), comb.inputs['Y'])
    fib = nt.nodes.new('ShaderNodeTexNoise')
    fib.inputs['Scale'].default_value = 2.2
    fib.inputs['Detail'].default_value = 6.0
    fib.inputs['Roughness'].default_value = 0.62
    nt.links.new(comb.outputs['Vector'], fib.inputs['Vector'])
    blot = nt.nodes.new('ShaderNodeTexNoise')
    blot.inputs['Scale'].default_value = 140.0
    blot.inputs['Detail'].default_value = 3.0
    nt.links.new(tc.outputs['Object'], blot.inputs['Vector'])
    # amber-brown, not red, under the warm lights (r7: a little darker and browner; r8: darker again, so the big iris
    # reads as a glossy dark eye with a warm ring)
    deep, mid, gold = srgb('#2c1d13'), srgb('#46301f'), srgb('#6a5032')
    col = bh.mix_color(nt, _maprange(nt, fib.outputs['Fac'], 0.35, 0.68), deep, mid)
    col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', _maprange(nt, r, 0.75, 0.40), 0.8), col, gold)
    col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', _maprange(nt, blot.outputs['Fac'], 0.55, 0.75), 0.35), col,
                       srgb('#977650'))
    col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', _maprange(nt, r, 0.82, 0.98), 0.75), col, srgb('#2e1a10'))
    col = bh.mix_color(nt, _maprange(nt, r, 0.99, 1.04), col, srgb('#24160f'))              # sclera: dark (r8)
    pr = TH_P / TH_I
    haze = bh.mix_color(nt, _maprange(nt, r, pr * 0.95 * haze_r, 0.0), srgb('#121418'), srgb(haze_col))
    col = bh.mix_color(nt, _maprange(nt, r, pr + 0.02, pr - 0.03), col, haze)               # pupil
    nt.links.new(col, p.inputs['Base Color'])
    bp = bh.bump_from(nt, fib.outputs['Fac'], 0.25, 0.0003)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_cornea(bh, name, catch=2.4, ldir=(0.25, -1.0, 0.75)):
    """Clear cornea: Fresnel reflections over a transparent layer, plus a soft virtual catchlight in the
    direction the film's key light comes from (the key is hidden from reflections)."""
    m, nt, out = bh.new_material(name)
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    gl = nt.nodes.new('ShaderNodeBsdfGlossy')
    gl.inputs['Roughness'].default_value = 0.015
    fr = nt.nodes.new('ShaderNodeFresnel')
    fr.inputs['IOR'].default_value = 1.376
    mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(fr.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(gl.outputs[0], mx.inputs[2])
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    ni = nt.nodes.new('ShaderNodeVectorMath')
    ni.operation = 'DOT_PRODUCT'
    nt.links.new(geo.outputs['Normal'], ni.inputs[0])
    nt.links.new(geo.outputs['Incoming'], ni.inputs[1])
    sc = nt.nodes.new('ShaderNodeVectorMath')
    sc.operation = 'SCALE'
    nt.links.new(geo.outputs['Normal'], sc.inputs[0])
    nt.links.new(bh.math_node(nt, 'MULTIPLY', ni.outputs['Value'], 2.0), sc.inputs['Scale'])
    rf = nt.nodes.new('ShaderNodeVectorMath')
    rf.operation = 'SUBTRACT'
    nt.links.new(sc.outputs['Vector'], rf.inputs[0])
    nt.links.new(geo.outputs['Incoming'], rf.inputs[1])
    dl = nt.nodes.new('ShaderNodeVectorMath')
    dl.operation = 'DOT_PRODUCT'
    nt.links.new(rf.outputs['Vector'], dl.inputs[0])
    dl.inputs[1].default_value = tuple(Vector(ldir).normalized())
    mask = _maprange(nt, dl.outputs['Value'], math.cos(math.radians(10)), math.cos(math.radians(4)))
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (1.0, 0.9, 0.8, 1.0)
    nt.links.new(bh.math_node(nt, 'MULTIPLY', mask, catch), em.inputs['Strength'])
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(mx.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs['Surface'])
    return m


def mat_nose(bh, name):
    m, nt, out = bh.new_material(name)
    p = bh.principled(nt, {'Roughness': 0.52, 'Coat Weight': 0.18, 'Coat Roughness': 0.32,
                           'Subsurface Weight': 0.08, 'Subsurface Radius': (1.0, 0.5, 0.4), 'Subsurface Scale': 0.002,
                           'Specular IOR Level': 0.45})
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = 'piper_col'
    tc = nt.nodes.new('ShaderNodeTexCoord')
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.inputs['Scale'].default_value = 1100.0
    vor.inputs['Randomness'].default_value = 0.9
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    h = bh.math_node(nt, 'POWER', vor.outputs['Distance'], 0.6)
    grout = _maprange(nt, vor.outputs['Distance'], 0.32, 0.55)
    col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', grout, 0.35), at.outputs['Color'], srgb('#5e4a45'))
    nt.links.new(col, p.inputs['Base Color'])
    bp = bh.bump_from(nt, bh.math_node(nt, 'MULTIPLY', h, -1.0), 0.55, 0.0005)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_simple(bh, name, color, rough=0.4, coat=0.0, sss=0.0, sss_r=(1.0, 0.4, 0.3), trans=0.0, ior=1.45):
    return bh.simple_mat(name, {'Base Color': color, 'Roughness': rough, 'Coat Weight': coat, 'Coat Roughness': 0.1,
                                'Subsurface Weight': sss, 'Subsurface Radius': sss_r, 'Subsurface Scale': 0.003,
                                'Transmission Weight': trans, 'IOR': ior})


def mat_whisker(bh, name):
    m, nt, out = bh.new_material(name)
    hb = nt.nodes.new('ShaderNodeBsdfHairPrincipled')
    try:
        hb.model = 'CHIANG'
    except Exception:
        pass
    hb.parametrization = 'COLOR'
    hb.inputs['Color'].default_value = srgb('#d4cec5')
    hb.inputs['Roughness'].default_value = 0.16
    hb.inputs['Radial Roughness'].default_value = 0.3
    hb.inputs['Coat'].default_value = 0.2
    nt.links.new(hb.outputs[0], out.inputs['Surface'])
    return m


# ================================================================================================ mesh helpers
def mesh_from(name, V, F):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F])
    me.validate()
    me.update()
    return me


def grid_faces(nr, nc, offset=0, wrap=False):
    F = []
    for i in range(nr - 1):
        for j in range(nc - (0 if wrap else 1)):
            j2 = (j + 1) % nc
            F.append((offset + i * nc + j, offset + i * nc + j2, offset + (i + 1) * nc + j2, offset + (i + 1) * nc + j))
    return F


def tube(name, pts, radius, mat, parent, sides=10, taper=0.0):
    """A smooth tube along a polyline (parallel-transport frames), rounded at both ends by tapering."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    V, F = [], []
    t_prev = (pts[1] - pts[0]).normalized()
    nrm = t_prev.orthogonal().normalized()
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        axis = t_prev.cross(t)
        if axis.length > 1e-8:
            nrm = Quaternion(axis.normalized(), t_prev.angle(t)) @ nrm
        t_prev = t
        b = t.cross(nrm)
        u = i / (n - 1)
        r = radius * (1.0 - taper * (2 * abs(u - 0.5)) ** 4)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            V.append(p + (nrm * math.cos(a) + b * math.sin(a)) * r)
    F = grid_faces(n, sides, wrap=True)
    me = mesh_from(name, V, F)
    return bpy_obj(name, me, mat, parent)


def bpy_obj(name, me, mat, parent, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    me.shade_smooth()
    ob.parent = parent
    ob.location = loc
    return ob


# ================================================================================================ parts
NSX = 0.87                              # nostril spread, for the smaller nose
NOSTRIL = {sx: np.array([mz(0.0092 * NSX * sx, -0.1806, -0.0612), mz(0.0150 * NSX * sx, -0.1794, -0.0600),
                         mz(0.0198 * NSX * sx, -0.1768, -0.0573), mz(0.0232 * NSX * sx, -0.1728, -0.0545),
                         mz(0.0248 * NSX * sx, -0.1684, -0.0530)], np.float32)
           for sx in (1, -1)}


def build_nose(tag, head, mat):
    C = _v(NOSE_C)

    def nose(P):                         # r7: the first-sculpt nose, scaled by NS about its centre
        return nose0(C + (P - C) / NS) * NS

    def nose0(P):
        d = sd_ell(P, mz(0, -0.1655, -0.0560), (0.0260, 0.0168, 0.0170))
        d = smax(d, P[:, 2] - (-0.0560 + MDZ + 0.0140), 0.006)                              # flatter top
        d = smin(d, sd_ell(P, mz(0, -0.1555, -0.0455), (0.0190, 0.0140, 0.0105)), 0.006)     # dorsum into the muzzle
        d = smax(d, -(0.1792 - MDY) - P[:, 1], 0.0035)                                        # flat planum
        for sx in (1, -1):
            d = smin(d, sd_ell(P, mz(0.0155 * sx, -0.1755, -0.0548), (0.0078, 0.0072, 0.0062)), 0.003)  # wing
        for sx in (1, -1):
            d = smax(d, -sd_path(P, NOSTRIL[sx], 0.0034, 0.0009), 0.0009)                     # comma nostril
            d = smax(d, -sd_rcone(P, NOSTRIL[sx][0] + np.array([0.0, -0.0040, 0.0], np.float32),
                                  NOSTRIL[sx][0] + np.array([0.0010 * sx, 0.0080, 0.0030], np.float32),
                                  0.0042, 0.0026), 0.0008)                                       # its round opening
        d = smax(d, -sd_rcone(P, mz(0, -0.1815, -0.0560), mz(0, -0.1790, -0.0740), 0.0010, 0.0013), 0.0010)
        return d

    me, V = sdf_mesh(tag + '_nose', nose, (-0.038, -0.190, -0.078), (0.038, -0.116, -0.014), 0.00055, 1)
    V = C + (V - C) / NS                 # colour in the unscaled sculpt's space
    # colour: rosy liver-brown leather (r7: rosier), pinker on top, darker blots, dark nostrils
    col = np.tile(np.asarray(srgb('#82605a')[:3], np.float32), (len(V), 1))
    blot = np.sin(V[:, 0] * 610.0 + 1.3) * np.sin(V[:, 2] * 540.0 + 0.4) * np.sin(V[:, 1] * 470.0)
    col += (np.asarray(srgb('#634945')[:3]) - col) * np.clip((blot - 0.35) / 0.4, 0, 1)[:, None] * 0.7
    top = np.clip((V[:, 2] + 0.0490 - MDZ) / 0.011, 0, 1)[:, None]
    col += (np.asarray(srgb('#bc8f88')[:3]) - col) * top * 0.85
    for sx in (1, -1):
        dd = np.minimum(sd_path(V, NOSTRIL[sx], 0.0034, 0.0009),
                        sd_rcone(V, NOSTRIL[sx][0] + np.array([0.0, -0.0040, 0.0], np.float32),
                                 NOSTRIL[sx][0] + np.array([0.0010 * sx, 0.0080, 0.0030], np.float32), 0.0042, 0.0026))
        m = np.clip(1.0 - (dd - 0.0002) / 0.0012, 0, 1)[:, None]
        col += (np.asarray(srgb('#1e1412')[:3]) - col) * m
    set_colors(me, 'piper_col', col)
    return bpy_obj(tag + '_nose', me, mat, head)


def build_eye(tag, sx, head, mats):
    c, q = eye_frame(sx)
    piv = bpy.data.objects.new(f'{tag}_eyepiv{sx}', None)
    bpy.context.scene.collection.objects.link(piv)
    piv.empty_display_size = 0.02
    piv.parent = head
    piv.location = c
    piv.rotation_mode = 'QUATERNION'
    piv.rotation_quaternion = q

    # eyeball with a recessed iris (pole on -Y)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=R_E)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, 'X'))
    for v in bm.verts:
        n = v.co.normalized()
        th = math.acos(max(-1.0, min(1.0, -n.y)))
        if th < TH_I:
            v.co = n * R_E * (1.0 - 0.055 * (1.0 - (th / TH_I) ** 2))
    me = bpy.data.meshes.new(f'{tag}_eye{sx}')
    bm.to_mesh(me)
    bm.free()
    eye = bpy_obj(f'{tag}_eye{sx}', me, mats['iris'] if sx > 0 else mats['iris_r'], piv)

    # cornea: a clear skin with a small bulge
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=40, radius=1.0)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, 'X'))
    tb = TH_I + math.radians(6)
    for v in bm.verts:
        n = v.co.normalized()
        th = math.acos(max(-1.0, min(1.0, -n.y)))
        bulge = 0.00023 * max(0.0, 1.0 - (th / tb) ** 2) ** 1.5
        v.co = n * (R_E + 0.00012 + bulge)
    me = bpy.data.meshes.new(f'{tag}_cornea{sx}')
    bm.to_mesh(me)
    bm.free()
    cornea = bpy_obj(f'{tag}_cornea{sx}', me, mats['cornea'], piv)
    cornea.visible_shadow = False

    # upper lid: a thin shell whose edge follows the upper border, pivoting about local X
    nb, na = 56, 44
    betas = np.linspace(-(BETA_C + 0.10), BETA_C + 0.10, nb)
    U, _ = borders(betas, sx)
    edge = U - U0 - LID_DELTA
    prof = []                                    # (alpha offset from the edge, rho) around the rounded edge
    for k in range(na):                          # inner surface, far end -> edge
        prof.append((LID_SPAN * (1 - k / (na - 1)), LID_RI))
    rm, th = 0.5 * (LID_RI + LID_RO), 0.5 * (LID_RO - LID_RI)
    for k in range(1, 6):                        # rounded margin
        ph = math.pi * k / 6
        prof.append((-th / rm * math.sin(ph) * 1.3, rm - th * math.cos(ph)))
    for k in range(na):                          # outer surface, edge -> far end
        prof.append((LID_SPAN * k / (na - 1), LID_RO))
    npf = len(prof)
    V = []
    for j in range(nb):
        for da, rr in prof:
            V.append(sph(np.array(betas[j]), np.array(edge[j] + da), np.array(rr)).tolist())
    F = []
    for j in range(nb - 1):
        for k in range(npf - 1):
            a0, a1 = j * npf + k, j * npf + k + 1
            b0, b1 = (j + 1) * npf + k, (j + 1) * npf + k + 1
            F.append((a0, b0, b1, a1))
    me = mesh_from(f'{tag}_lid{sx}', V, F)
    Vn = np.array(V, np.float32)
    # colour: dark margin, chocolate-grey lid skin, pink inner side
    kk = np.tile(np.arange(npf), nb)
    is_outer = kk >= na + 5
    da_all = np.tile(np.array([p[0] for p in prof], np.float32), nb)
    col = np.tile(np.asarray(srgb('#b07a72')[:3], np.float32), (len(V), 1))
    skin = np.asarray(srgb('#55392e')[:3], np.float32)
    marg = np.asarray(MARGIN_UP[:3], np.float32)
    w = np.clip((da_all - 0.05) / 0.10, 0, 1)[:, None]
    oc = marg * (1 - w) + skin * w
    col[is_outer] = oc[is_outer]
    rim = (kk >= na) & (kk < na + 5)
    col[rim] = marg
    set_colors(me, 'piper_col', col)
    ld = (is_outer & (da_all > 0.06) & (da_all < 0.75)).astype(np.float32)        # fur on the visible outer band
    a = me.attributes.new('piper_dens', 'FLOAT', 'POINT')
    a.data.foreach_set('value', ld)
    nrm = Vn / np.linalg.norm(Vn, axis=1, keepdims=True)
    tang = np.cross(nrm, np.array([1, 0, 0], np.float32))
    set_vectors(me, 'piper_tan', tang)
    lid = bpy_obj(f'{tag}_lid{sx}', me, mats['skin'], piv)
    lid.rotation_mode = 'XYZ'
    lid.rotation_euler = (LID_REST, 0.0, 0.0)

    # lower rim (pink), tear line, inner corner
    bs = np.linspace(-BETA_C * 0.97, BETA_C * 0.97, 40)
    _, Lb = borders(bs, sx)
    rim_pts = sph(bs, Lb + math.radians(1.5), np.full(len(bs), R_E + 0.00055))
    tube(f'{tag}_lowrim{sx}', rim_pts.tolist(), 0.00080, mats['rim'], piv, sides=10, taper=0.6)
    tear = sph(bs * 0.96, Lb + math.radians(4.0), np.full(len(bs), R_E + 0.00022))
    tube(f'{tag}_tear{sx}', tear.tolist(), 0.00030, mats['tear'], piv, sides=8, taper=0.8)
    med = -BETA_C * sx * 0.86                     # inner corner (toward the nose), sitting low on the lower rim
    a_c = float(-TILT * 0.93) - math.radians(14.0)
    p_c = Vector(sph(np.array(med), np.array(a_c), np.array(R_E + 0.0012)).tolist())
    big = 1.3                                     # r8: small, neat inner corners (were her swollen 4.0 / 2.7)
    car = bpy.data.meshes.new(f'{tag}_caruncle{sx}')
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
    bmesh.ops.scale(bm, vec=(0.0024 * big, 0.0016 * big, 0.0019 * big), verts=bm.verts)
    bm.to_mesh(car)
    bm.free()
    cob = bpy_obj(f'{tag}_caruncle{sx}', car, mats['caruncle'], piv, loc=p_c)
    cob.rotation_mode = 'QUATERNION'
    cob.rotation_quaternion = p_c.normalized().to_track_quat('-Y', 'Z')
    return piv, eye, lid


def ear_surface(sx, nu=36, nv=22):
    """Front (inner) sheet and back (outer) sheet of a cupped ear; ear space: root at origin, length +Z, inner
    surface facing -Y, lateral edge toward +X*sx."""
    us = np.linspace(0.0, 0.975, nu)
    vs = np.linspace(-1.0, 1.0, nv)
    U, Vv = np.meshgrid(us, vs, indexing='ij')
    w = 0.5 * EAR_W * (1 - U) ** 0.92 * (1 + 0.25 * U * (1 - U))      # tapers to a pointed tip
    x = Vv * w + 0.10 * EAR_W * np.clip(Vv, 0, 1) ** 2 * np.sin(np.pi * U)
    z = U * EAR_L - 0.05 * EAR_L * np.clip(Vv, 0, 1) * np.sin(np.pi * U) * 0.6
    cup = 0.55 * w * (1 - 0.40 * U) * (1 + 0.6 * (1 - U) ** 3)
    y = -cup * Vv ** 2 + cup * 0.35 + 0.12 * EAR_L * U ** 2.2
    Pf = np.stack([x * sx, y, z], -1)
    du = np.gradient(Pf, axis=0)
    dv = np.gradient(Pf, axis=1)
    n = np.cross(du, dv) * sx
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    n = np.where((n[..., 1:2] < 0), -n, n)       # toward the back (+Y)
    t = (0.0030 * (1 - U) + 0.0013 * U)[..., None]
    Pb = Pf + n * t
    return Pf, Pb, n, U, Vv, du, dv


def build_ear(tag, sx, head, root, mats, spread, tilt_back, turn):
    piv = bpy.data.objects.new(f'{tag}_earpiv{sx}', None)
    bpy.context.scene.collection.objects.link(piv)
    piv.empty_display_size = 0.03
    piv.parent = head
    piv.location = root
    piv.rotation_mode = 'XYZ'
    Pf, Pb, n, U, Vv, du, dv = ear_surface(sx)
    nu, nv = U.shape
    # outer object: back sheet + rim around the free edge
    loop = [(i, 0) for i in range(nu)] + [(nu - 1, j) for j in range(1, nv)] + [(i, nv - 1) for i in range(nu - 2, -1, -1)]
    V = Pb.reshape(-1, 3).tolist()
    F = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a, b, c, d = i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j
            F.append((a, d, c, b) if sx > 0 else (a, b, c, d))
    base = len(V)
    rows = []
    for (i, j) in loop:
        f_, b_ = Pf[i, j], Pb[i, j]
        if j == 0:
            out = -dv[i, j]
        elif j == nv - 1:
            out = dv[i, j]
        else:
            out = du[i, j]
        out = out - n[i, j] * np.dot(out, n[i, j])
        out = out / (np.linalg.norm(out) + 1e-9)
        tt = np.linalg.norm(b_ - f_)
        mid = 0.5 * (f_ + b_) + out * 0.55 * tt
        rows.append((f_.tolist(), mid.tolist(), b_.tolist()))
    for r in rows:
        V.extend(r)
    for k in range(len(rows) - 1):
        o, o2 = base + 3 * k, base + 3 * (k + 1)
        for m in range(2):
            F.append((o + m, o2 + m, o2 + m + 1, o + m + 1) if sx > 0 else (o + m, o + m + 1, o2 + m + 1, o2 + m))
    me = mesh_from(f'{tag}_ear{sx}', V, F)
    nb_ = nu * nv
    Uo = np.concatenate([U.ravel(), np.repeat([U[i, j] for i, j in loop], 3)])
    Vo = np.concatenate([Vv.ravel(), np.repeat([Vv[i, j] for i, j in loop], 3)])
    col = np.tile(np.asarray(CHOC_EAR[:3], np.float32), (len(V), 1))
    edge = np.clip((np.abs(Vo) - 0.70) / 0.30, 0, 1) * (0.45 + 0.55 * Uo) * 0.5
    tipc = np.clip((Uo - 0.6) / 0.4, 0, 1) * 0.25
    lite = np.asarray(srgb('#7a5240')[:3], np.float32)
    col += (lite - col) * np.clip(edge + tipc, 0, 1)[:, None]
    col[nb_:] = col[nb_:] * 0.8 + np.asarray(srgb('#6a4a3a')[:3]) * 0.2         # the free edge: no pale outline
    set_colors(me, 'piper_col', col)
    ud = np.concatenate([du.reshape(-1, 3), np.repeat([du[i, j] for i, j in loop], 3, axis=0)])
    set_vectors(me, 'piper_tan', ud / (np.linalg.norm(ud, axis=1, keepdims=True) + 1e-9))
    holder = bpy.data.objects.new(f'{tag}_earrest{sx}', None)      # the natural pose lives here
    bpy.context.scene.collection.objects.link(holder)
    holder.parent = piv
    holder.rotation_mode = 'QUATERNION'
    holder.rotation_quaternion = (Quaternion((0, 1, 0), spread * sx) @ Quaternion((1, 0, 0), -tilt_back) @
                                  Quaternion((0, 0, 1), turn * sx))
    holder.location = (0, 0, 0)
    outer = bpy_obj(f'{tag}_ear{sx}', me, mats['ear_out'], holder, loc=(0, 0, -0.008))
    # inner skin sheet, a hair in front of the front face
    Vi = (Pf - n * 0.00015).reshape(-1, 3)
    Fi = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            a, b, c, d = i * nv + j, i * nv + j + 1, (i + 1) * nv + j + 1, (i + 1) * nv + j
            Fi.append((a, b, c, d) if sx > 0 else (a, d, c, b))
    mi = mesh_from(f'{tag}_earin{sx}', Vi.tolist(), Fi)
    Uu, Vu = U.ravel(), Vv.ravel()
    ci = np.tile(np.asarray(srgb('#bb886c')[:3], np.float32), (len(Vi), 1))      # peach-tan skin (r7: warmer)
    pink = np.clip(1 - np.abs(Vu) / 0.6, 0, 1) * np.clip(1 - Uu / 0.55, 0, 1)
    ci += (np.asarray(srgb('#c68e7a')[:3]) - ci) * (pink * 0.75)[:, None]
    con = np.clip(1 - Uu / 0.16, 0, 1) * np.clip(1 - np.abs(Vu) / 0.8, 0, 1)
    ci += (np.asarray(srgb('#8c5a4a')[:3]) - ci) * (con * 0.8)[:, None]
    tipd = np.clip((Uu - 0.62) / 0.30, 0, 1)                                       # darker toward the tip
    ci += (np.asarray(srgb('#72503e')[:3]) - ci) * (tipd * 0.55)[:, None]
    latd = np.clip((Vu * sx - 0.35) / 0.45, 0, 1)                                  # and along the lateral edge
    ci += (np.asarray(srgb('#7c5644')[:3]) - ci) * (latd * 0.45)[:, None]
    rimz = np.clip((np.abs(Vu) - 0.80) / 0.20, 0, 1)
    rimc = np.where((Vu * sx < 0)[:, None], np.asarray(srgb('#c4a68c')[:3]), np.asarray(srgb('#5a3a2c')[:3]))
    ci += (rimc - ci) * (rimz * 0.8)[:, None]
    set_colors(mi, 'piper_col', ci)
    hc = np.tile(np.asarray(srgb('#e8d2b6')[:3], np.float32), (len(Vi), 1))       # pale furnishings (r7: warmer)
    hc += (np.asarray(srgb('#c79e80')[:3]) - hc) * np.clip(Uu / 0.8, 0, 1)[:, None] * 0.6
    set_colors(mi, 'piper_hair', hc)
    med = np.clip((-Vu * sx - 0.15) / 0.6, 0, 1)                                   # medial half and the base
    hd = np.clip(0.10 + 0.75 * med + 0.6 * np.clip(1 - Uu / 0.3, 0, 1), 0, 1) * np.clip((0.88 - Uu) / 0.2, 0, 1)
    hd *= np.clip((0.97 - np.abs(Vu)) / 0.12, 0, 1)                                # off the very edge (no pale outline)
    a = mi.attributes.new('piper_dens', 'FLOAT', 'POINT')
    a.data.foreach_set('value', hd.astype(np.float32))
    inner = bpy_obj(f'{tag}_earin{sx}', mi, mats['ear_in'], holder, loc=(0, 0, -0.008))
    return piv, outer, inner


def build_whiskers(tag, head, sc, mat, seed=7):
    rng = np.random.default_rng(seed)
    roots, dirs, lens = [], [], []

    def add(p0, d, L):
        p = project(sc, np.array([p0], np.float32), 4)[0]
        nrm = grad(sc, np.array([p], np.float32))[0]
        nrm /= np.linalg.norm(nrm)
        roots.append(p - nrm * 0.0008)
        dd = np.asarray(d, np.float32)
        dd /= np.linalg.norm(dd)
        dirs.append(dd)
        lens.append(L)

    for sx in (1, -1):
        for row in range(3):        # mystacial rows on the lip pad: few, fine, forward (r7: 2.5 mm out, off the nose)
            for col in range(3):
                p0 = mz(sx * (0.0225 + 0.0060 * col + 0.002 * row), -0.155 + 0.0110 * col, -0.064 - 0.0060 * row)
                d = (sx * 0.55, -0.62 + 0.10 * col, -0.24 - 0.12 * row + rng.normal(0, 0.06))
                add(p0, d, 0.048 + 0.020 * rng.random() - 0.004 * row + 0.004 * col)
        c, _ = eye_frame(sx)
        for k in range(2):                                      # above the eye
            add((c.x - 0.002 * sx + 0.007 * k * sx, c.y - 0.004, c.z + 0.024 + 0.003 * k),
                (sx * (0.40 + 0.15 * k), -0.50, 0.75), 0.030 + 0.008 * rng.random())
        add((0.066 * sx, -0.092, -0.040), (sx * 0.8, -0.35, -0.05), 0.026)        # cheek
    for k in range(3):                                          # chin
        add(mz((k - 1) * 0.005, -0.130, -0.100, 0.7), ((k - 1) * 0.35, -0.5, -0.8), 0.018)
    npts = 9
    P, Rd = [], []
    for p, d, L in zip(roots, dirs, lens):
        side = np.cross(d, np.array([0, 0, 1], np.float32))
        for i in range(npts):
            t = i / (npts - 1)
            q = p + d * L * t + np.array([0, 0, -1], np.float32) * 0.18 * L * t * t - side * 0.0 * t
            P.append(q)
            Rd.append(0.00022 * (1 - t) + 0.00003 * t)
    cv = bpy.data.hair_curves.new(tag + '_whiskers')
    cv.add_curves([npts] * len(roots))
    cv.attributes['position'].data.foreach_set('vector', np.asarray(P, np.float32).ravel())
    if 'radius' not in cv.attributes:
        cv.attributes.new('radius', 'FLOAT', 'POINT')
    cv.attributes['radius'].data.foreach_set('value', np.asarray(Rd, np.float32))
    cv.materials.append(mat)
    ob = bpy.data.objects.new(tag + '_whiskers', cv)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = head
    return ob


def build_blep(tag, head, sc, mat):
    """The tongue tip, out between the lips under the nose; origin in the mouth so scale 0 -> 1 grows it out.
    r7: bigger, longer and tipped down over the lower lip (it used to point straight at the lens, end on), so the
    pink lobe reads from the front at film scale, as in IMG_0717."""
    front = sc.crease_surface[len(sc.crease_surface) // 2]
    org = Vector(front.tolist()) + Vector((0, 0.0035, -0.0008))
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=18, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co
        # a flat lobe hanging forward and down, with a shallow groove down the middle
        X = x * 0.0200
        Y = y * 0.0112 - 0.0078
        Z = z * 0.0044 - 0.0034 - 0.0064 * max(0.0, -y)
        Z -= 0.0014 * max(0.0, 1 - (x / 0.35) ** 2) * (1 if z > 0 else 0)
        v.co = Vector((X, Y, Z))
    me = bpy.data.meshes.new(tag + '_blep')
    bm.to_mesh(me)
    bm.free()
    ob = bpy_obj(tag + '_blep', me, mat, head, loc=org)
    ob.rotation_mode = 'XYZ'
    ob.rotation_euler = (math.radians(16), 0, 0)
    ob.scale = (0, 0, 0)
    return ob


# ================================================================================================ main entry
NOSE_C, NOSE_R = mz(0, -0.1655, -0.0560), (0.0260, 0.0168, 0.0170)
NOSE_TIP = mz(0, -0.200, -0.060)


def head_fur_maps(V, sc):
    """Density and length factors per vertex of the skull mesh."""
    dens = np.ones(len(V), np.float32)
    ln = np.interp(V[:, 1], [-0.20, -0.15, -0.10, -0.06, -0.02, 0.03], [0.45, 0.52, 0.62, 0.80, 0.95, 1.0])
    ln = ln.astype(np.float32)
    for (c, R), sx in zip(sc.eyes, (1, -1)):
        rho, beta, alpha = eye_angles(V, c, R)
        dens *= np.clip((rho - (R_E + 0.0026)) / 0.0018, 0, 1)
        ln *= 0.40 + 0.60 * np.clip((rho - (R_E + 0.003)) / 0.011, 0, 1)
    d = sd_path(V, sc.crease_surface, 0.0, 0.0)
    dens *= np.clip((d - 0.0007) / 0.0016, 0, 1)                  # white lip hair closes over the mouth line
    ln *= 0.55 + 0.45 * np.clip((d - 0.0015) / 0.008, 0, 1)
    dn = sd_ell(V, NOSE_C, (NOSE_R[0] * NS + 0.001, NOSE_R[1] * NS + 0.001, NOSE_R[2] * NS + 0.001))
    dens *= np.clip(dn / 0.0015, 0, 1)
    throat = np.clip((-0.095 - V[:, 2]) / 0.04, 0, 1)
    ln *= 1.0 + 0.5 * throat
    return dens, ln


def ticking_zones(sc=None):
    """Senior salt-and-pepper: white ticking in the chocolate round the eyes and down the cheeks, brown freckles in
    the white muzzle, chocolate hairs through the cream brows, a few grey hairs over the forehead (fur_kit speck
    zones: that fraction of strands takes the colour)."""
    Z = [dict(c=(0, -0.070, 0.050), r=(0.070, 0.060, 0.050), soft=0.5, speck=(TICK_WHITE, 0.05))]   # forehead
    for sx in (1, -1):
        c, _ = eye_frame(sx)
        Z.append(dict(c=(c.x, c.y, c.z - 0.008), r=(0.026, 0.024, 0.024), soft=0.5, speck=(TICK_WHITE, 0.28)))
        Z.append(dict(c=(0.050 * sx, -0.100, -0.022), r=(0.030, 0.030, 0.024), soft=0.5, speck=(TICK_WHITE, 0.30)))
    Z.append(dict(c=mz(0, -0.146, -0.086), r=(0.050, 0.055, 0.040), soft=0.5, speck=(TICK_BROWN, 0.12)))
    for sx in (1, -1):                                       # ticked brows: hair, not paint, with a soft frosted edge
        for q in brow_points(sc, sx):                        # (r7: lighter frosting, more chocolate through the pip)
            Z.append(dict(c=tuple(float(v) for v in q), r=tuple(1.5 * v for v in BROW_R), soft=0.5,
                          speck=(TICK_WHITE, 0.14)))
        for q in brow_points(sc, sx):
            Z.append(dict(c=tuple(float(v) for v in q), r=BROW_R, soft=0.45, speck=(srgb('#6a4a3c'), 0.26)))
    return Z


def add_piper_fur(fk, tag, head, me_head, V, sc, ears, lids, whisk, extra_receivers):
    hm = fk.hair_material(tag + '_Hair', roughness=0.14, radial=0.30, coat=0.25)
    dens, ln = head_fur_maps(V, sc)
    a = me_head.attributes.new('piper_dens', 'FLOAT', 'POINT')
    a.data.foreach_set('value', dens)
    a = me_head.attributes.new('piper_len', 'FLOAT', 'POINT')
    a.data.foreach_set('value', ln)
    zones = [dict(c=(0, -0.020, -0.165), r=(0.075, 0.090, 0.070), soft=0.4, comb=(0, 0.35, -1.0), flat=0.9),
             dict(c=(0, -0.090, -0.104), r=(0.045, 0.060, 0.022), soft=0.5, comb=(0, 0.6, -0.8))]
    zones += ticking_zones(sc)
    spec = fk.recipe('sleek', length=0.0060, density=2.0e6, max_strands=230000, comb_from=NOSE_TIP, base=CHOC,
                     col_attr='piper_col', dens_attr='piper_dens', len_attr='piper_len', zones=zones, seed=3)
    fk.add_fur(head, spec, hm)
    ear_hm = fk.hair_material(tag + '_EarHair', roughness=0.30, radial=0.40, coat=0.05)
    for k, (outer, inner) in enumerate(ears):
        sp = fk.recipe('sleek', length=0.0042, density=2.2e6, max_strands=30000, comb_dir=(0, 0.05, 1.0),
                       base=CHOC_EAR, col_attr='piper_col', seed=11 + k)
        fk.add_fur(outer, sp, hm)
        sp = dict(density=2.8e6, max_strands=30000, length=0.0100, length_rand=0.5, flat=0.55, jitter=0.25,
                  comb_dir=(0, -0.35, 1.0), droop=0.1, frizz=0.10, r_root=0.000110, r_tip=0.000020, taper=1.4,
                  lock=0.5, clump=0.35, lock_size=14,
                  segments=6, base=srgb('#d9bfa0'), col_attr='piper_hair', dens_attr='piper_dens', rand=0.2,
                  seed=21 + k)
        fk.add_fur(inner, sp, ear_hm)
    for k, lid in enumerate(lids):
        sp = fk.recipe('sleek', length=0.0016, density=2.4e6, max_strands=5000, comb_dir=(0, -0.2, -1.0),
                       flat=0.95, base=srgb('#4a2e24'), col_attr='piper_col', dens_attr='piper_dens', seed=31 + k)
        fk.add_fur(lid, sp, hm)
    coll = fk.fur_collection()
    for ob in [whisk] + list(extra_receivers):
        if ob.name not in coll.objects:
            coll.objects.link(ob)


def build_head(tag, M, neck, bh):
    try:
        import fur_kit as fk
    except ImportError:
        fk = None
    fur_on = fk is not None and bh.A.get('fur', '1') != '0'
    sc = Sculpt()
    mats = dict(
        skin=mat_skin(bh, tag + '_Skin', darken=0.8 if fur_on else 1.0),
        # r8: clear, dark pupils in both eyes (her cloudy senior lens read as sickly close up); the catchlights are
        # added by the film (dog_delivery.add_catchlights), so the cornea's own key-light glint is off
        iris=mat_iris(bh, tag + '_Iris', haze_col='#121418'),
        iris_r=mat_iris(bh, tag + '_IrisR', haze_col='#121418'),
        cornea=mat_cornea(bh, tag + '_Cornea', catch=0.0),
        nose=mat_nose(bh, tag + '_Nose'),
        rim=mat_simple(bh, tag + '_LidRim', srgb('#3b2722'), rough=0.3, coat=0.5, sss=0.2),      # r8: dark, not red
        tear=mat_simple(bh, tag + '_Tear', (1, 1, 1, 1), rough=0.02, trans=1.0, ior=1.33),
        caruncle=mat_simple(bh, tag + '_Caruncle', srgb('#a8605c'), rough=0.25, coat=0.6, sss=0.3),
        lip=mat_simple(bh, tag + '_LipLine', LIP_DARK, rough=0.42),
        tongue=mat_simple(bh, tag + '_Tongue', srgb('#e58a96'), rough=0.28, coat=0.5, sss=0.3),
        ear_out=mat_skin(bh, tag + '_EarOut', sss=0.12, darken=0.85 if fur_on else 1.0),
        ear_in=mat_skin(bh, tag + '_EarIn', rough=0.55, aniso=0.0, sheen=0.35, sss=0.35, grain=1400.0),
        whisker=mat_whisker(bh, tag + '_Whisker'),
    )
    me, V = sdf_mesh(tag + '_head', sc, (-0.128, -0.212, -0.198), (0.128, 0.142, 0.118), 0.0012, 2)
    N = grad(sc, V)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    set_colors(me, 'piper_col', head_colors(V, sc))
    set_vectors(me, 'piper_tan', comb_dirs(V, N))
    head = bpy_obj(tag + '_head', me, mats['skin'], neck, loc=HEAD_LOC)

    build_nose(tag, head, mats['nose'])
    eyes, lids = [], []
    for sx in (1, -1):
        piv, eye, lid = build_eye(tag, sx, head, mats)
        eyes.append(eye)
        lids.append(lid)
    ears, ear_objs = [], []
    for sx in (1, -1):                       # symmetric rest: tall pointed ears up and out, leaning back a little
        r0 = np.array([[EAR_ROOT[0] * sx, EAR_ROOT[1], EAR_ROOT[2]]], np.float32)
        root = project(sc, r0, 4)[0]
        piv, outer, inner = build_ear(tag, sx, head, Vector(root.tolist()), mats, EAR_SPREAD, EAR_TILT, EAR_TURN)
        ears.append(piv)
        ear_objs.append((outer, inner))
    smile = tube(tag + '_lipline', sc.crease.tolist(), 0.0006, mats['lip'], head, sides=8, taper=0.8)
    blep = build_blep(tag, head, sc, mats['tongue'])
    whisk = build_whiskers(tag, head, sc, mats['whisker'])
    if fur_on:
        corneas = [o for o in head.children_recursive if '_cornea' in o.name or '_tear' in o.name]
        nose = [o for o in head.children if o.name.endswith('_nose')]
        add_piper_fur(fk, tag, head, me, V, sc, ear_objs, lids, whisk, corneas + nose + [blep])
    head['piper_sculpt'] = True
    return dict(head=head, eyes=eyes, lids=lids, ears=ears, smile=smile, open=None, blep=blep, tongue=None)
