"""nala.py -- Nala's near-photoreal head for the dog hockey film.

Nala is a golden/apricot senior American cocker spaniel: domed skull with a clear stop, a broad square muzzle with a
flat top that is pale cream going gray, round dark eyes with dark rims and tear stains under the inner corners, a dark
brown-black nose (wider than tall, with a defined philtrum), very long, full, wavy-curly golden ears with paler tips
that frame the face, a soft golden topknot, and her pink tongue hanging out of the side of her mouth (the dog's
right, -X).

    import nala
    parts = nala.build_head('Goldie', M, neck, bh)

Head-local frame: origin at the skull centre, -Y is where the face points, +Z up, +X is the dog's left.
Everything is built by code: metaball skin with painted per-vertex attributes (colour, fur density and length),
glossy eyes with a refracting cornea, lids that slide under the socket skin, a leathery nose with nostrils, flews,
a wet tongue, long ears on their own pivots, and fur grown with fur_kit (painted by a small geometry-nodes pass).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
for _p in (_ROOT, _HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

HEAD_OFFSET = (0.0, -0.012, 0.114)

# ---- eyes (head-local metres) ---------------------------------------------------------------------------------
ER = 0.0192                                     # eyeball radius
EYE_C = Vector((0.054, -0.080, -0.004))         # +X eye centre (its depth is fitted to the skin in build_skin)
EYE_N = Vector((0.30, -0.95, 0.05)).normalized()
EYE_DEPTH = 0.90 * ER                           # eye centre below the bare skin along the eye axis (set in, no bulge)
R_LID_IN, R_LID_OUT = ER * 1.060, ER * 1.110    # the moving upper lid's shell
R_SOCK = ER * 1.150                             # socket skin around the eye
LID_TILT = math.radians(9.0)                    # open (-1.15) tucks the lid margin under the ring (57 deg = ALM_TOP)
ALM_C = math.radians(53.0)                      # almond aperture: corner half-angle
ALM_TOP = math.radians(57.0)                    # top of the aperture (the moving lid shows below it)
ALM_BOT = math.radians(36.0)                    # lower lid margin below the axis
ALM_TILT = math.radians(4.0)                    # outer corner a little higher than the inner one
LID_FUNNEL = 0.40                               # the skin sinks onto the socket within this angle (rad) of the aperture
LID_OPEN = -1.15                                # the film's open lid angle (the ring clears the lid parked there)

# ---- nose, mouth, tongue, ears ----------------------------------------------------------------------------------
NOSE_C = Vector((0.0, -0.173, -0.055))         # low on the muzzle front: a short upper lip under it
NOSE_R = (0.0268, 0.0152, 0.0172)              # about 0.55x the distance between the eyes, wider than tall
NOSE_S = (NOSE_R[0] / 0.0305, NOSE_R[2] / 0.0203)  # scale of the nostril layout (drawn for a 0.0305 x 0.0203 nose)
TONGUE_ROOT = Vector((-0.036, -0.136, -0.098))  # at the right lip corner, behind the canine
EAR_ROOT = Vector((0.088, 0.024, 0.008))        # set at the eye line and a little back, as a cocker's are


def _ss(e0, e1, x):
    if e1 == e0:
        return float(x >= e1)
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def _lerp(a, b, t):
    return a + (b - a) * t


def _mix3(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _hexlin(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def _hash3(x, y, z):
    """Cheap deterministic value noise in 0..1 (lattice, smooth)."""
    def h(i, j, k):
        n = (i * 73856093) ^ (j * 19349663) ^ (k * 83492791)
        n = (n << 13) ^ n
        return ((n * (n * n * 15731 + 789221) + 1376312589) & 0x7fffffff) / 0x7fffffff
    i, j, k = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - i, y - j, z - k
    ux, uy, uz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    acc = 0.0
    for di in (0, 1):
        for dj in (0, 1):
            for dk in (0, 1):
                w = (ux if di else 1 - ux) * (uy if dj else 1 - uy) * (uz if dk else 1 - uz)
                acc += w * h(i + di, j + dj, k + dk)
    return acc


def _fbm(p, scale, octaves=3):
    tot, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        s = scale * (2 ** o)
        tot += amp * _hash3(p[0] * s + 17.1 * o, p[1] * s - 3.7 * o, p[2] * s + 9.3 * o)
        norm += amp
        amp *= 0.5
    return tot / norm


def _seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
    return (p - (a + ab * t)).length, t


def _poly_dist(p, pts):
    best, bt = 1e9, 0.0
    n = len(pts) - 1
    for i in range(n):
        d, t = _seg_dist(p, pts[i], pts[i + 1])
        if d < best:
            best, bt = d, (i + t) / n
    return best, bt


# ----------------------------------------------------------------------------------------------- eye frames
def eye_frame(side):
    c = Vector((EYE_C.x * side, EYE_C.y, EYE_C.z))
    n = Vector((EYE_N.x * side, EYE_N.y, EYE_N.z))
    q = n.to_track_quat('-Y', 'Z')
    return c, q


def almond_s(p, side):
    """Signed angular distance (radians) of eye-local direction p to the almond aperture: < 0 inside."""
    ln = p.length
    if ln < 1e-9:
        return 1.0
    a = math.atan2(p.x, -p.y)
    b = math.asin(max(-1.0, min(1.0, p.z / ln)))
    t = a / ALM_C
    f = max(0.0, 1.0 - t * t)
    lateral = 1.0 if a * side > 0 else -1.0
    c = ALM_TILT * abs(t) * lateral * 0.5
    top = ALM_TOP * f ** 0.55 + c
    bot = -ALM_BOT * f ** 0.75 + c
    return max(b - top, bot - b, abs(a) - ALM_C)


# ----------------------------------------------------------------------------------------------- mesh helpers
def _attr_color(me, name, cols):
    a = me.color_attributes.get(name) or me.color_attributes.new(name, 'FLOAT_COLOR', 'POINT')
    flat = []
    for c in cols:
        flat.extend((c[0], c[1], c[2], 1.0))
    a.data.foreach_set('color', flat)


def _attr_float(me, name, vals):
    a = me.attributes.get(name) or me.attributes.new(name, 'FLOAT', 'POINT')
    a.data.foreach_set('value', list(vals))


def _grid_mesh(name, rows, closed_u=False, cap=False):
    """rows: list of rows of Vectors (v along rows, u along each row). Quads between rows."""
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in row] for row in rows]
    nu = len(rows[0])
    for j in range(len(rows) - 1):
        for i in range(nu if closed_u else nu - 1):
            i2 = (i + 1) % nu
            try:
                bm.faces.new((vr[j][i], vr[j][i2], vr[j + 1][i2], vr[j + 1][i]))
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


# ----------------------------------------------------------------------------------------------- materials
def _new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, nt, out


def _sock(coll, ident):
    for s in coll:
        if s.identifier == ident:
            return s
    raise KeyError(ident)


def _math(nt, op, a, b=None, c=None):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def _mixc(nt, fac, a, b):
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    for ident, v in (('Factor_Float', fac), ('A_Color', a), ('B_Color', b)):
        s = _sock(mx.inputs, ident)
        if isinstance(v, (int, float, tuple)):
            s.default_value = v if not isinstance(v, tuple) else (tuple(v) + (1.0,))[:4]
        else:
            nt.links.new(v, s)
    return _sock(mx.outputs, 'Result_Color')


def _principled(nt, vals):
    p = nt.nodes.new('ShaderNodeBsdfPrincipled')
    for k, v in vals.items():
        p.inputs[k].default_value = v
    return p


def _attr_node(nt, name, kind='Color'):
    a = nt.nodes.new('ShaderNodeAttribute')
    a.attribute_name = name
    return a.outputs[kind]


def _bump(nt, h, strength, dist, nrm=None):
    b = nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value = strength
    b.inputs['Distance'].default_value = dist
    nt.links.new(h, b.inputs['Height'])
    if nrm is not None:
        nt.links.new(nrm, b.inputs['Normal'])
    return b.outputs['Normal']


def _noise(nt, vec, scale, detail=2.0, rough=0.5):
    n = nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    if vec is not None:
        nt.links.new(vec, n.inputs['Vector'])
    return n


def _almond_inside_node(nt, pivot, side):
    """Shader mask: 1 inside the eye aperture of `pivot` (eye-local coords from a TexCoord bound to it)."""
    tc = nt.nodes.new('ShaderNodeTexCoord')
    tc.object = pivot
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs[0])
    ln = nt.nodes.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    nt.links.new(tc.outputs['Object'], ln.inputs[0])
    x, y, z = sep.outputs['X'], sep.outputs['Y'], sep.outputs['Z']
    ny = _math(nt, 'MULTIPLY', y, -1.0)
    a = _math(nt, 'ARCTAN2', x, ny)
    b = _math(nt, 'ARCSINE', _math(nt, 'DIVIDE', z, _math(nt, 'MAXIMUM', ln.outputs['Value'], 1e-6)))
    t = _math(nt, 'DIVIDE', a, ALM_C)
    f = _math(nt, 'MAXIMUM', _math(nt, 'SUBTRACT', 1.0, _math(nt, 'MULTIPLY', t, t)), 0.0)
    lat = _math(nt, 'SIGN', _math(nt, 'MULTIPLY', a, float(side)))
    c = _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', _math(nt, 'ABSOLUTE', t), lat), ALM_TILT * 0.5)
    top = _math(nt, 'ADD', _math(nt, 'MULTIPLY', _math(nt, 'POWER', f, 0.55), ALM_TOP), c)
    bot = _math(nt, 'ADD', _math(nt, 'MULTIPLY', _math(nt, 'POWER', f, 0.75), -ALM_BOT), c)
    m = _math(nt, 'LESS_THAN', b, top)
    m = _math(nt, 'MULTIPLY', m, _math(nt, 'GREATER_THAN', b, bot))
    m = _math(nt, 'MULTIPLY', m, _math(nt, 'LESS_THAN', _math(nt, 'ABSOLUTE', a), ALM_C))
    m = _math(nt, 'MULTIPLY', m, _math(nt, 'LESS_THAN', ln.outputs['Value'], R_SOCK * 1.35))
    m = _math(nt, 'MULTIPLY', m, _math(nt, 'GREATER_THAN', ny, 0.0))
    return m


def mat_skin(name, pivots=()):
    """Skin under the fur: painted colour attribute nl_col, soft subsurface, fine fur-like bump; transparent inside
    the eye apertures of the given (pivot, side) pairs so the eyes and lids show through."""
    m, nt, out = _new_mat(name)
    col = _attr_node(nt, 'nl_col')
    p = _principled(nt, {'Roughness': 0.62, 'Subsurface Weight': 0.25, 'Subsurface Radius': (1.0, 0.55, 0.4),
                         'Subsurface Scale': 0.004, 'Sheen Weight': 0.35, 'Sheen Roughness': 0.45,
                         'Specular IOR Level': 0.35})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = _noise(nt, tc.outputs['Object'], 900.0, 2.0)
    dark = _math(nt, 'ADD', 0.86, _math(nt, 'MULTIPLY', nz.outputs['Fac'], 0.28))
    cm = nt.nodes.new('ShaderNodeMix')
    cm.data_type = 'RGBA'
    cm.blend_type = 'MULTIPLY'
    _sock(cm.inputs, 'Factor_Float').default_value = 1.0
    nt.links.new(col, _sock(cm.inputs, 'A_Color'))
    cc = nt.nodes.new('ShaderNodeCombineColor')
    for i in range(3):
        nt.links.new(dark, cc.inputs[i])
    nt.links.new(cc.outputs[0], _sock(cm.inputs, 'B_Color'))
    nt.links.new(_sock(cm.outputs, 'Result_Color'), p.inputs['Base Color'])
    nt.links.new(_bump(nt, nz.outputs['Fac'], 0.25, 0.0008), p.inputs['Normal'])
    shader = p.outputs['BSDF']
    if pivots:
        mask = None
        for piv, side in pivots:
            mk = _almond_inside_node(nt, piv, side)
            mask = mk if mask is None else _math(nt, 'MAXIMUM', mask, mk)
        tr = nt.nodes.new('ShaderNodeBsdfTransparent')
        ms = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(mask, ms.inputs['Fac'])
        nt.links.new(shader, ms.inputs[1])
        nt.links.new(tr.outputs[0], ms.inputs[2])
        shader = ms.outputs[0]
    nt.links.new(shader, out.inputs['Surface'])
    return m


def mat_painted(name, rough=0.5, coat=0.0, sss=0.0, spec=0.4, bump=0.0, bump_scale=600.0):
    """Generic material coloured by the nl_col attribute (lids, lip margins, ear leather)."""
    m, nt, out = _new_mat(name)
    p = _principled(nt, {'Roughness': rough, 'Coat Weight': coat, 'Coat Roughness': 0.08,
                         'Subsurface Weight': sss, 'Subsurface Radius': (1.0, 0.5, 0.35), 'Subsurface Scale': 0.003,
                         'Specular IOR Level': spec})
    nt.links.new(_attr_node(nt, 'nl_col'), p.inputs['Base Color'])
    rgh = _attr_node(nt, 'nl_rough', 'Fac')
    nt.links.new(_math(nt, 'ADD', _math(nt, 'MULTIPLY', rgh, -0.45), rough), p.inputs['Roughness'])
    if bump > 0:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        nz = _noise(nt, tc.outputs['Object'], bump_scale, 3.0)
        nt.links.new(_bump(nt, nz.outputs['Fac'], bump, 0.0006), p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_eye_inner(name):
    """Dog eye under the cornea: a dark brown iris with fine radial fibres, a cloudy blue-grey senior pupil and a
    brownish sclera at the corners. Eye-local -Y is the axis."""
    m, nt, out = _new_mat(name)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    co = tc.outputs['Object']
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(co, sep.inputs[0])
    x, y, z = sep.outputs['X'], sep.outputs['Y'], sep.outputs['Z']
    rho = _math(nt, 'DIVIDE', _math(nt, 'SQRT', _math(nt, 'ADD', _math(nt, 'MULTIPLY', x, x),
                                                       _math(nt, 'MULTIPLY', z, z))), ER)
    ang = _math(nt, 'ARCTAN2', x, z)
    front = _math(nt, 'LESS_THAN', y, 0.0)
    # radial fibres: noise in (angle, radius)
    cv = nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(_math(nt, 'MULTIPLY', ang, 9.0), cv.inputs[0])
    nt.links.new(_math(nt, 'MULTIPLY', rho, 2.5), cv.inputs[1])
    fib = _noise(nt, cv.outputs[0], 3.0, 4.0, 0.62)
    iris_a, iris_b = _hexlin('#1c120b'), _hexlin('#4a2e1b')            # very dark brown (r8: a touch warmer)
    iris = _mixc(nt, _math(nt, 'POWER', fib.outputs['Fac'], 1.6), iris_a, iris_b)
    # darker collarette near the pupil and a dark limbal ring
    def band(lo, hi, inv=False):
        mr = nt.nodes.new('ShaderNodeMapRange')
        mr.interpolation_type = 'SMOOTHSTEP'
        mr.inputs['From Min'].default_value = lo
        mr.inputs['From Max'].default_value = hi
        if inv:
            mr.inputs['To Min'].default_value = 1.0
            mr.inputs['To Max'].default_value = 0.0
        nt.links.new(rho, mr.inputs['Value'])
        return mr.outputs['Result']
    iris = _mixc(nt, _math(nt, 'MULTIPLY', band(0.36, 0.46, True), 0.5), iris, _hexlin('#120b08'))
    col = _mixc(nt, band(0.70, 0.79), iris, _hexlin('#0e0907'))            # limbal ring
    col = _mixc(nt, band(0.80, 0.86), col, _hexlin('#2a1d16'))              # sclera: dark (r8; was brownish #6e5a4c)
    pupil = _mixc(nt, band(0.0, 0.30, True), _hexlin('#0b0b0c'), _hexlin('#111113'))   # r8: clear dark pupil, no haze
    col = _mixc(nt, band(0.32, 0.37, True), col, pupil)
    col = _mixc(nt, _math(nt, 'SUBTRACT', 1.0, front), col, _hexlin('#3a2c24'))
    p = _principled(nt, {'Roughness': 0.35, 'Specular IOR Level': 0.3, 'Subsurface Weight': 0.0})
    nt.links.new(col, p.inputs['Base Color'])
    nt.links.new(_bump(nt, fib.outputs['Fac'], 0.15, 0.0003), p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_cornea(name):
    m, nt, out = _new_mat(name)
    p = _principled(nt, {'Base Color': (1.0, 1.0, 1.0, 1.0), 'Roughness': 0.0, 'IOR': 1.376,
                         'Transmission Weight': 1.0, 'Specular IOR Level': 0.42})
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_nose(name):
    """Liver-brown nose leather: cobblestone cells, dark nostrils (attribute nl_nos), a little wet."""
    m, nt, out = _new_mat(name)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    co = tc.outputs['Object']
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 1500.0       # fine cobbles, not reptile scales
    vor.inputs['Randomness'].default_value = 0.85
    nt.links.new(co, vor.inputs['Vector'])
    edge = vor.outputs['Distance']
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs['From Min'].default_value = 0.0
    mr.inputs['From Max'].default_value = 0.22
    nt.links.new(edge, mr.inputs['Value'])
    cell = mr.outputs['Result']                     # 0 in the grooves, 1 on the cells
    nos = _attr_node(nt, 'nl_nos', 'Fac')
    top = _attr_node(nt, 'nl_top', 'Fac')
    nz = _noise(nt, co, 140.0, 3.0)
    base = _mixc(nt, _math(nt, 'MULTIPLY', nz.outputs['Fac'], 0.6), _hexlin('#211815'), _hexlin('#33251f'))
    base = _mixc(nt, _math(nt, 'MULTIPLY', top, 0.5), base, _hexlin('#57423a'))         # lighter taupe on top
    col = _mixc(nt, _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', 1.0, cell), 0.35), base, _hexlin('#120c0a'))
    col = _mixc(nt, nos, col, (0.004, 0.003, 0.003))
    p = _principled(nt, {'Roughness': 0.42, 'Coat Weight': 0.15, 'Coat Roughness': 0.22, 'Specular IOR Level': 0.5,
                         'Subsurface Weight': 0.05, 'Subsurface Radius': (1, 0.4, 0.3), 'Subsurface Scale': 0.002})
    nt.links.new(col, p.inputs['Base Color'])
    nt.links.new(_math(nt, 'ADD', 0.30, _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', 1.0, cell), 0.35)),
                 p.inputs['Roughness'])
    nt.links.new(_bump(nt, cell, 0.30, 0.0007), p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_tongue(name):
    m, nt, out = _new_mat(name)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    co = tc.outputs['Object']
    nz = _noise(nt, co, 900.0, 2.0)
    pap = _noise(nt, co, 150.0, 2.0)                 # coarser papillae: the tongue stays matte mauve at film scale
    big = _noise(nt, co, 60.0, 2.0)
    col = _mixc(nt, _math(nt, 'MULTIPLY', big.outputs['Fac'], 0.7), _hexlin('#7a3c50'), _hexlin('#925264'))
    col = _mixc(nt, _attr_node(nt, 'nl_dark', 'Fac'), col, _hexlin('#9c4a5c'))
    p = _principled(nt, {'Roughness': 0.5, 'Coat Weight': 0.12, 'Coat Roughness': 0.2,
                         'Subsurface Weight': 0.25, 'Subsurface Radius': (1.0, 0.35, 0.3), 'Subsurface Scale': 0.004,
                         'Specular IOR Level': 0.4})
    nt.links.new(col, p.inputs['Base Color'])
    nt.links.new(_bump(nt, pap.outputs['Fac'], 0.2, 0.0008, _bump(nt, nz.outputs['Fac'], 0.35, 0.0006)),
                 p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_simple(name, hexcol, rough=0.5, coat=0.0, spec=0.4, sss=0.0):
    m, nt, out = _new_mat(name)
    p = _principled(nt, {'Base Color': _hexlin(hexcol) + (1.0,), 'Roughness': rough, 'Coat Weight': coat,
                         'Coat Roughness': 0.1, 'Specular IOR Level': spec, 'Subsurface Weight': sss,
                         'Subsurface Radius': (1, 0.4, 0.3), 'Subsurface Scale': 0.003})
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_hair(name, tip_mix=0.45, rough=0.30, radial=0.40, coat=0.05, melanin_boost=1.0):
    """Principled hair (Chiang) coloured by the curve attributes fur_col (root) and fur_tip (tip)."""
    m, nt, out = _new_mat(name)
    hb = nt.nodes.new('ShaderNodeBsdfHairPrincipled')
    try:
        hb.model = 'CHIANG'
    except Exception:
        pass
    hb.parametrization = 'COLOR'
    root = _attr_node(nt, 'fur_col')
    tip = _attr_node(nt, 'fur_tip')
    info = nt.nodes.new('ShaderNodeHairInfo')
    fac = _math(nt, 'MULTIPLY', _math(nt, 'POWER', info.outputs['Intercept'], 1.4), tip_mix)
    col = _mixc(nt, fac, root, tip)
    nt.links.new(col, hb.inputs['Color'])
    for k, v in (('Roughness', rough), ('Radial Roughness', radial), ('Coat', coat), ('IOR', 1.55),
                 ('Offset', math.radians(2.0)), ('Random Roughness', 0.2), ('Random Color', 0.08)):
        if k in hb.inputs:
            hb.inputs[k].default_value = v
    nt.links.new(hb.outputs[0], out.inputs['Surface'])
    return m


# ----------------------------------------------------------------------------------------------- the skin
SKULL = [
    ('E', (0.0, 0.010, 0.008), (0.094, 0.092, 0.080), 2.0),        # cranium
    ('E', (0.0, -0.032, 0.036), (0.070, 0.056, 0.054), 2.0),       # domed forehead
    ('E', (0.040, -0.058, 0.020), (0.034, 0.028, 0.030), 2.0),     # brows (set back: no overhang over the eyes)
    ('E', (-0.040, -0.058, 0.020), (0.034, 0.028, 0.030), 2.0),
    ('E', (0.060, -0.046, -0.040), (0.031, 0.046, 0.042), 2.0),    # cheeks
    ('E', (-0.060, -0.046, -0.040), (0.031, 0.046, 0.042), 2.0),
    ('E', (0.0, -0.116, -0.046), (0.046, 0.056, 0.034), 2.0),      # muzzle
    ('E', (0.031, -0.134, -0.070), (0.027, 0.033, 0.030), 2.0),    # whisker pads: broad and square, not puffy
    ('E', (-0.031, -0.134, -0.070), (0.027, 0.033, 0.030), 2.0),
    ('E', (0.0, -0.148, -0.082), (0.028, 0.018, 0.020), 2.0),      # upper lip under the nose
    ('E', (0.036, -0.122, -0.094), (0.023, 0.048, 0.024), 2.0),    # flews, hanging at the sides
    ('E', (-0.036, -0.122, -0.094), (0.023, 0.048, 0.024), 2.0),
    ('E', (0.0, -0.104, -0.094), (0.027, 0.042, 0.016), 2.0),      # lower jaw / chin
    ('E', (0.0, -0.034, -0.078), (0.060, 0.066, 0.050), 2.0),      # under the jaw
    ('E', (0.0, 0.028, -0.100), (0.058, 0.058, 0.048), 2.0),       # throat to neck
]


def _lip_xy(t):
    """Plan position (x, y) and |t| of the lip line at t in -1 .. 1 (-X mouth corner, front, +X corner)."""
    s = abs(t)
    return 0.046 * t, _lerp(-0.158, -0.090, s ** 1.6), s


def _lip_line():
    """A first lip line (used until build_skin fits it to the skin)."""
    pts = []
    for k in range(17):
        x, y, s = _lip_xy(k / 16 * 2 - 1)
        pts.append(Vector((x, y, _lerp(-0.101, -0.097, s ** 2.2))))
    return pts


LIP_LINE = _lip_line()


def _fit_lip_line(me):
    """The lip line on the skin: the lower edge of the upper lip at the front and of the hanging flews along the sides
    (the lowest skin under each point of a U in plan view), rising to the mouth corners; 0.8 mm proud of the skin."""
    global LIP_LINE
    bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [p.vertices[:] for p in me.polygons])
    pts = []
    for k in range(17):
        x, y, s = _lip_xy(k / 16 * 2 - 1)
        hit = bvh.ray_cast(Vector((x, y, -0.4)), Vector((0.0, 0.0, 1.0)))
        zb = hit[0].z if hit[0] is not None else _lerp(-0.101, -0.097, s ** 2.2)
        g = Vector((x, y, _lerp(zb + 0.0015, -0.093, _ss(0.72, 1.0, s))))
        loc, nrm, _i, _d = bvh.find_nearest(g)
        pts.append(loc + nrm * 0.0008 if loc is not None else g)
    LIP_LINE = pts
    print('[nala] lip line front', tuple(round(v, 4) for v in pts[8]), 'corner', tuple(round(v, 4) for v in pts[16]))


def _subdivided(me, levels):
    """Catmull-Clark the mesh `levels` times (through a temporary object and the depsgraph)."""
    tmp = bpy.data.objects.new(me.name + 'Sub', me)
    bpy.context.scene.collection.objects.link(tmp)
    mod = tmp.modifiers.new('Sub', 'SUBSURF')
    mod.levels = mod.render_levels = levels
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    name = me.name
    bpy.data.objects.remove(tmp)
    bpy.data.meshes.remove(me)
    out.name = name
    return out


def build_skin(tag, bh):
    global EYE_C
    me = _subdivided(bh.metaball_mesh(f'{tag}_head', SKULL, res=0.005), 1)
    bm = bmesh.new()
    bm.from_mesh(me)
    # the stop: a soft groove between the eyes running up the forehead (the median furrow)
    for v in bm.verts:
        p = v.co
        g = math.exp(-(p.x / 0.010) ** 2) * _ss(-0.110, -0.075, p.y) * (1 - _ss(-0.030, 0.020, p.y)) \
            * _ss(-0.030, 0.000, p.z) * (1 - _ss(0.050, 0.080, p.z))
        p.y += 0.0025 * g
        # keep the skin behind the nose leather
        nx, nz_ = p.x / (NOSE_R[0] * 1.05), (p.z - NOSE_C.z) / (NOSE_R[2] * 1.05)
        if nx * nx + nz_ * nz_ < 1.0 and p.y < NOSE_C.y + 0.003:
            p.y = _lerp(p.y, NOSE_C.y + 0.003, _ss(1.0, 0.6, math.sqrt(nx * nx + nz_ * nz_)))
        # flatten the muzzle sides a little (square muzzle)
        if p.y < -0.10 and abs(p.x) > 0.02:
            p.x -= math.copysign(0.004 * _ss(-0.10, -0.15, p.y) * _ss(0.02, 0.05, abs(p.x)), p.x)
        # a flatter muzzle top: the bridge runs in a straight line from the stop to the nose (no domed bulb)
        if -0.175 < p.y < -0.090 and abs(p.x) < 0.045 and p.z > -0.045:
            tt = min(1.0, max(0.0, (-0.100 - p.y) / 0.060))
            zt = _lerp(-0.0062, -0.0232, tt)
            k = 0.004
            hh = max(k - abs(p.z - zt), 0.0) / k
            zs = min(p.z, zt) - hh * hh * k * 0.25
            w = _ss(-0.098, -0.110, p.y) * (1 - _ss(0.018, 0.042, abs(p.x))) * (1 - _ss(0.003, 0.010, p.z - zt))
            p.z = _lerp(p.z, zs, w)
    # fit the eye's depth: its centre sits EYE_DEPTH under the bare skin along the eye axis
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    n = EYE_N
    hit = bvh.ray_cast(EYE_C - n * 0.08, n)
    if hit[0] is not None:
        EYE_C = hit[0] - n * EYE_DEPTH
    print('[nala] eye centre', tuple(round(v, 4) for v in EYE_C))
    # eye sockets: wrap the skin over each eye (pushed out to R_SOCK), smooth falloff
    for side in (1, -1):
        c, q = eye_frame(side)
        for v in bm.verts:
            d = v.co - c
            r = d.length
            if r < R_SOCK + 0.012:
                k = 0.0060
                rn = 0.5 * (r + R_SOCK + math.sqrt((r - R_SOCK) ** 2 + k * k))
                v.co = c + d.normalized() * rn
    # eyelids: the skin round each aperture sinks onto the socket, so it meets the lid ring at the aperture edge
    # (otherwise the brow overhangs the eye as a dark crescent and the corners open onto the inside of the head).
    # Only the first layer of skin seen from the eye moves: the muzzle beyond the lower inner corner stays put.
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bvh0 = BVHTree.FromBMesh(bm)
    moves = []
    for side in (1, -1):
        c, q = eye_frame(side)
        qi = q.inverted()
        for v in bm.verts:
            d = v.co - c
            r = d.length
            if r <= R_SOCK or r > ER * 2.6:
                continue
            pl = qi @ d
            if pl.y >= 0.0:                    # behind the eye's equator
                continue
            w = 1.0 - _ss(0.0, LID_FUNNEL, almond_s(pl, side))
            if w <= 0.0:
                continue
            hit = bvh0.ray_cast(c, d / r, r - 0.002)
            if hit[0] is not None:             # other skin lies between the eye and this vertex
                continue
            moves.append((v, c + d * (_lerp(r, R_SOCK * 1.004, w) / r)))
    for v, co in moves:
        v.co = co
    # remove faces entirely inside an aperture (the shader makes the exact almond edge transparent)
    frames = []
    for side in (1, -1):
        c, q = eye_frame(side)
        frames.append((c, q.inverted(), side))
    inner = set()
    bm.verts.index_update()
    for v in bm.verts:
        for c, qi, side in frames:
            d = v.co - c
            if d.length < R_SOCK * 1.3 and almond_s(qi @ d, side) < -0.06:
                inner.add(v.index)
    dead = [f for f in bm.faces if all(v.index in inner for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bm.to_mesh(me)
    bm.free()
    _fit_lip_line(me)
    paint_skin(me)
    return me


# colours picked from the photos (sRGB); the kit's hair material renders strands close to these. Her face and muzzle
# are the palest part of her head (cream going grey), framed by golden ears; the crown is golden apricot.
C_GOLD = '#c07d40'          # crown, topknot, back of the skull (root): golden apricot
C_GOLD_TIP = '#d8a666'
C_DEEP = '#ae7843'          # throat and neck, toward the body coat
C_CREAM = '#dcbf94'         # face round the eyes: light golden cream (the muzzle below is paler)
C_CREAM_TIP = '#ecd7b3'
C_MUZZLE = '#e4cba5'        # pale, greying muzzle (still warm cream, never grey-white)
C_MUZZLE_TIP = '#f1e1c6'
C_GREY = '#d9cbb5'          # pale grey hairs through the muzzle (she is a senior)
C_TAN = '#c9a173'           # soft golden streak up the bridge between the eyes
C_STAIN = '#3a2216'         # tear stains
C_BEARD = '#a8927a'         # damp beard under the lower lip
C_LIP = '#241815'
C_RIM = '#1c1310'
C_GRIZZLE = '#f1ebe1'       # per-strand white hairs through the muzzle (fur zone speck)
STAINS = []                 # tear-stain centrelines on the skin (paint_skin), one list of points per eye


def paint_skin(me):
    """Per-vertex attributes for the skin shader and fur_kit: nl_col / nl_tip (root and tip colour), nl_dens_s /
    nl_len (short face coat), nl_dens_l / nl_len_l (long wavy coat), nl_rough (bare wet skin)."""
    gold, gold_tip, deep = _hexlin(C_GOLD), _hexlin(C_GOLD_TIP), _hexlin(C_DEEP)
    cream, cream_tip = _hexlin(C_CREAM), _hexlin(C_CREAM_TIP)
    muz, muz_tip, grey = _hexlin(C_MUZZLE), _hexlin(C_MUZZLE_TIP), _hexlin(C_GREY)
    tan, stain, beard = _hexlin(C_TAN), _hexlin(C_STAIN), _hexlin(C_BEARD)
    lip, rim = _hexlin(C_LIP), _hexlin(C_RIM)
    cols, tips, dens_s, dens_l, lens, lens_l, rough = [], [], [], [], [], [], []
    eyes = [eye_frame(s) + (s,) for s in (1, -1)]
    eyes = [(c, q, q.inverted(), s) for c, q, s in eyes]
    bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [f.vertices[:] for f in me.polygons])
    stains = []
    for c, q, qi, side in eyes:
        # a narrow streak from the inner lid corner straight down about 3 cm
        corner = c + q @ (Vector((-side * math.sin(ALM_C * 0.95), -math.cos(ALM_C * 0.95), -0.10)).normalized() * R_SOCK)
        pts = []
        for k in range(7):
            t = k / 6
            g = corner + Vector((side * 0.003 * t, -0.003 - 0.002 * t, -0.032 * t))
            loc = bvh.find_nearest(g)[0]
            pts.append(loc if loc is not None else g)
        stains.append(pts)
    STAINS[:] = stains                         # add_fur combs the stained hair down along these
    for v in me.vertices:
        p = v.co
        x, y, z = p.x, p.y, p.z
        ax = abs(x)
        # face mask: the front of the head below the brow line, fading toward the ears and the crown
        face = _ss(-0.030, -0.085, y + 0.40 * max(0.0, z - 0.02)) * (1 - _ss(0.068, 0.092, ax))
        col = _mix3(gold, cream, face)
        tip = _mix3(gold_tip, cream_tip, face)
        back = _ss(0.00, 0.08, y) * (1 - _ss(0.02, 0.07, z)) + _ss(-0.06, -0.11, z) * _ss(-0.06, 0.0, y)
        col = _mix3(col, deep, min(1.0, back) * 0.7)
        muzzle = _ss(-0.098, -0.140, y) * (1 - _ss(-0.010, 0.012, z + 0.02))
        muzzle = max(muzzle, _ss(-0.112, -0.150, y))
        # the lower cheeks beside the muzzle and the chin are as pale as the muzzle
        lowc = _ss(-0.060, -0.095, y) * _ss(-0.025, -0.055, z) * (1 - _ss(0.070, 0.090, ax))
        muzzle = max(muzzle, lowc * 0.85) * 0.92
        col = _mix3(col, muz, muzzle * 0.9)
        tip = _mix3(tip, muz_tip, muzzle * 0.9)
        # pale grey through the muzzle (the per-strand white grizzle is a fur zone in add_fur)
        speck = _fbm((x, y, z), 260.0, 2)
        g = muzzle * _ss(0.46, 0.62, speck) * 0.45
        col = _mix3(col, grey, g)
        # a soft golden streak up the bridge between the eyes
        bridge = math.exp(-(x / 0.016) ** 2) * _ss(-0.140, -0.110, y) * (1 - _ss(-0.092, -0.078, y)) \
            * _ss(-0.024, -0.008, z)
        col = _mix3(col, tan, bridge * 0.4)
        tip = _mix3(tip, _hexlin('#dcb98a'), bridge * 0.4)
        # cheeks warm a little toward the ears
        cw = _ss(0.070, 0.095, ax) * _ss(-0.07, -0.01, y) * 0.25
        col = _mix3(col, gold, cw)
        tip = _mix3(tip, gold_tip, cw)
        # beard: darker and damp under the lower lip only
        chin = _ss(-0.098, -0.110, z) * _ss(-0.090, -0.120, y)
        col = _mix3(col, beard, chin * 0.5)
        tip = _mix3(tip, _hexlin('#c4b29c'), chin * 0.4)
        # tear stains: narrow dark streaks from the inner lid corners straight down (centrelines on the skin)
        st = 0.0
        for pts in stains:
            d, t = _poly_dist(p, pts)
            w = 0.0050 + 0.0030 * t                 # wide enough to read at film scale
            st = max(st, math.exp(-(d / w) ** 2) * (1 - 0.25 * t))
        col = _mix3(col, stain, min(1.0, st * 1.4))
        tip = _mix3(tip, stain, min(1.0, st * 1.4))
        # pigmented eye rims (bare at the very edge), short hair near the eye
        rimw, ds, ln = 0.0, 1.0, 1.0
        for c, q, qi, side in eyes:
            pl = qi @ (p - c)
            if pl.length < R_SOCK * 1.7:
                s_ = almond_s(pl, side)
                near = 1 - _ss(R_SOCK * 1.03, R_SOCK * 1.14, pl.length)
                rimw = max(rimw, (1 - _ss(-0.02, 0.010, s_)) * near)
                ds = min(ds, _lerp(1.0, _ss(-0.015, 0.012, s_), near))      # the pale coat reaches the rim
                ln = min(ln, _lerp(1.0, _lerp(0.62, 1.0, _ss(0.0, 0.40, s_)), near)
                         * (1.0 + 0.10 * _ss(0.0, 0.6, pl.z / max(pl.length, 1e-6))))
        col = _mix3(col, rim, rimw)
        dlip, tl = _poly_dist(p, LIP_LINE)
        lipw = math.exp(-(dlip / 0.0040) ** 2)
        col = _mix3(col, lip, lipw * 0.9)
        ds = min(ds, 1 - 0.95 * math.exp(-(dlip / 0.0035) ** 2))
        nose_bare = _ss(0.032 * NOSE_S[0], 0.0205 * NOSE_S[0], (p - NOSE_C).length)
        ds *= (1 - nose_bare)
        # coat split: short coat on the face; long, wavy coat on the crown, the sides, the throat and the beard
        crown = _ss(-0.085, -0.035, y + 0.9 * max(0.0, z - 0.024))
        sides = _ss(0.055, 0.085, ax) * _ss(-0.065, -0.020, y)          # up and back over the ear roots
        throat = _ss(-0.068, -0.094, z) * _ss(-0.12, -0.06, y) + _ss(-0.05, 0.02, y) * _ss(-0.03, -0.08, z)
        longw = min(1.0, max(crown, sides, throat))
        dens_s.append(ds * (1 - 0.9 * longw))
        dens_l.append(ds * longw)
        # short coat length: shortest on the bridge and round the eyes, longer down the cheeks and over the crease
        # where the muzzle meets the cheek (so the muzzle never reads as a separate bulb); a little shorter over the
        # tear streaks so they stay crisp at film scale
        crease = math.exp(-((ax - 0.056) / 0.012) ** 2) * math.exp(-((y + 0.098) / 0.012) ** 2) \
            * _ss(0.0, -0.02, z) * (1 - _ss(-0.085, -0.100, z))
        lens.append(_lerp(1.10, 1.0, _ss(-0.15, -0.09, y)) * ln * _lerp(1.0, 1.5, _ss(0.045, 0.075, ax))
                    * (1 - 0.2 * min(1.0, st)) * (1 + 0.35 * crease))
        # long coat length: topknot a little shorter on the forehead, longest on the sides and throat; longer down
        # the nape so the coat overlaps the body instead of ending at a hairline
        ll = _lerp(0.62, 1.0, _ss(-0.07, 0.01, y))
        ll = max(ll, _lerp(0.6, 1.25, sides))
        ll *= _lerp(1.0, 0.55, chin)
        ll *= _lerp(1.0, 1.35, _ss(0.02, 0.07, y) * _ss(-0.03, -0.09, z))
        lens_l.append(ll)
        cols.append(col)
        tips.append(tip)
        rough.append(max(lipw, rimw) * 0.6)
    _attr_color(me, 'nl_col', cols)
    _attr_color(me, 'nl_tip', tips)
    _attr_float(me, 'nl_dens_s', dens_s)
    _attr_float(me, 'nl_dens_l', dens_l)
    _attr_float(me, 'nl_len', lens)
    _attr_float(me, 'nl_len_l', lens_l)
    _attr_float(me, 'nl_rough', rough)


# ----------------------------------------------------------------------------------------------- eyes and lids
def _eyeball_mesh(name):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=ER)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, 'X'), verts=bm.verts)
    # flatten the front into the iris plane (the anterior chamber sits between it and the cornea)
    th = math.radians(52.0)
    yp = -ER * math.cos(th)
    for v in bm.verts:
        if v.co.y < yp:
            rho = math.hypot(v.co.x, v.co.z) / (ER * math.sin(th))
            v.co.y = yp - ER * 0.035 * (1 - rho * rho)           # slightly domed iris
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def _cornea_mesh(name):
    k, b, th = ER, 0.030, math.radians(54.0)
    A = (1 + b) * k
    c = (A * A - k * k) / (2 * (A - k * math.cos(th)))
    rc = A - c
    rows = []
    nr, nu = 14, 48
    # from the apex (polar angle 0 on the cornea sphere) out past the limbus
    lim = math.acos(max(-1.0, min(1.0, (k * math.cos(th) - c) / rc)))
    for j in range(nr + 1):
        ph = lim * 1.06 * j / nr
        row = []
        for i in range(nu):
            a = 2 * math.pi * i / nu
            r = rc * math.sin(ph)
            row.append(Vector((r * math.cos(a), -(c + rc * math.cos(ph)), r * math.sin(a))))
        rows.append(row)
    rows[0] = [Vector((0, -(c + rc), 0))] * nu
    bm = bmesh.new()
    apex = bm.verts.new(rows[0][0])
    vr = [[apex] * nu] + [[bm.verts.new(p) for p in row] for row in rows[1:]]
    for j in range(nr):
        for i in range(nu):
            i2 = (i + 1) % nu
            if j == 0:
                bm.faces.new((apex, vr[1][i2], vr[1][i]))
            else:
                bm.faces.new((vr[j][i], vr[j][i2], vr[j + 1][i2], vr[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.calc_center_median().y > 0:
            pass
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def _lid_mesh(name, side):
    """The moving upper lid: a closed spherical shell over the top of the eye whose margin (a rolled, pigmented
    edge) lies on a great circle through the eye corners; built tilted by LID_TILT so rotation (a, 0, 0) matches the
    film's lid values. Coloured like the face around the eye; it carries a short coat (add_fur)."""
    nu = 72
    # (radius, polar angle from the lid's pole in degrees, pigment 0..1)
    prof = [(R_LID_OUT, 3.0, 0.0), (R_LID_OUT, 30.0, 0.0), (R_LID_OUT, 60.0, 0.0), (R_LID_OUT, 80.0, 0.0),
            (R_LID_OUT, 85.5, 0.35), (R_LID_OUT * 0.997, 88.8, 1.0), (R_LID_OUT * 0.985, 91.2, 1.0),
            ((R_LID_OUT + R_LID_IN) / 2, 92.4, 1.0), (R_LID_IN * 1.012, 91.6, 1.0), (R_LID_IN, 89.5, 1.0),
            (R_LID_IN, 84.0, 0.6), (R_LID_IN, 60.0, 0.3), (R_LID_IN, 20.0, 0.3), (R_LID_IN, 3.0, 0.3)]
    skin = _hexlin(C_CREAM)
    rim = _hexlin('#1b120f')
    bm = bmesh.new()
    rows, cols, rgh = [], [], []
    for r, thd, m in prof:
        th = math.radians(thd)
        rows.append([bm.verts.new((r * math.sin(th) * math.cos(2 * math.pi * i / nu),
                                   r * math.sin(th) * math.sin(2 * math.pi * i / nu), r * math.cos(th)))
                     for i in range(nu)])
        cols.append(_mix3(skin, rim, m))
        rgh.append(0.35 if m > 0.9 else 0.0)
    for j in range(len(rows) - 1):
        for i in range(nu):
            i2 = (i + 1) % nu
            bm.faces.new((rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i]))
    # close both poles so a shut lid has no hole in its middle
    po = bm.verts.new((0.0, 0.0, R_LID_OUT))
    pi_ = bm.verts.new((0.0, 0.0, R_LID_IN))
    for i in range(nu):
        i2 = (i + 1) % nu
        bm.faces.new((po, rows[0][i2], rows[0][i]))
        bm.faces.new((pi_, rows[-1][i], rows[-1][i2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.transform(Matrix.Rotation(LID_TILT, 4, 'X'))
    vc, vr = [], []
    for j in range(len(rows)):
        vc += [cols[j]] * nu
        vr += [rgh[j]] * nu
    vc += [cols[0], cols[-1]]
    vr += [0.0, 0.0]
    _attr_color(me, 'nl_col', vc)
    _attr_color(me, 'nl_tip', [_mix3(c, _hexlin(C_CREAM_TIP), 0.6) for c in vc])
    _attr_float(me, 'nl_rough', vr)
    return me


def _almond_loop(side, n=120):
    """Points (unit directions, eye-local) around the aperture edge, evenly spaced by arc length."""
    dense = []
    m = 800
    for k in range(m):
        u = k / m
        if u < 0.5:
            a = _lerp(-ALM_C, ALM_C, u * 2)
            top = True
        else:
            a = _lerp(ALM_C, -ALM_C, (u - 0.5) * 2)
            top = False
        t = a / ALM_C
        f = max(0.0, 1 - t * t)
        lateral = 1.0 if a * side > 0 else -1.0
        c = ALM_TILT * abs(t) * lateral * 0.5
        b = (ALM_TOP * f ** 0.55 + c) if top else (-ALM_BOT * f ** 0.75 + c)
        d = Vector((math.cos(b) * math.sin(a), -math.cos(b) * math.cos(a), math.sin(b)))
        dense.append((d, top))
    L = [0.0]
    for k in range(1, m + 1):
        L.append(L[-1] + (dense[k % m][0] - dense[k - 1][0]).length)
    out = []
    j = 0
    for k in range(n):
        s = L[-1] * k / n
        while L[j + 1] < s:
            j += 1
        w = (s - L[j]) / max(L[j + 1] - L[j], 1e-12)
        d = dense[j][0].lerp(dense[(j + 1) % m][0], w).normalized()
        out.append((d, dense[j][1]))
    return out


def _lip_ring_mesh(name, side):
    """The static lid margin around the aperture: rolls from the socket skin down to the eye (lower lid, corners)
    or to just above the moving lid (top). Pigmented, wet on the inner edge."""
    loop = _almond_loop(side)
    n = len(loop)
    rows = [[] for _ in range(7)]
    cols, rghs = [], []
    rim = _hexlin('#1a110e')
    face = _hexlin(C_CREAM)
    for k, (d, top) in enumerate(loop):
        dp, dn = loop[(k - 1) % n][0], loop[(k + 1) % n][0]
        tang = (dn - dp).normalized()
        out = d.cross(tang).normalized()
        if almond_s(d * 1.0 + out * 0.05, side) < almond_s(d, side):
            out = -out
        elev = math.asin(max(-1, min(1, d.z)))
        # the ring's inner edge clears the moving lid only where the open lid is parked (its margin is a great
        # circle at el_m); everywhere else it hugs the eye, so no gap shows between the ring and the eye
        az = math.atan2(d.x, -d.y)
        el_m = math.atan(math.tan(-(LID_TILT + LID_OPEN)) * math.cos(az))
        topw = _ss(el_m - 0.20, el_m - 0.06, elev)
        r_in = _lerp(ER * 1.006, R_LID_OUT * 1.015, topw)
        prof = [(R_SOCK * 0.992, 0.11), (R_SOCK * 0.994, 0.045), (R_SOCK * 0.990, 0.010),
                ((R_SOCK + r_in) / 2 * 1.004, -0.004), (r_in * 1.003, -0.010), (r_in * 0.998, -0.004),
                (r_in * 0.990, 0.012)]
        for j, (r, g) in enumerate(prof):
            dd = (d * math.cos(g) + out * math.sin(g)).normalized()
            rows[j].append(dd * r)
        cols.append(rim)                     # a thin dark rim all round, as in her photos (no pale outline)
        rghs.append(0.6)
    me = _grid_mesh(name, rows, closed_u=True)
    vc, vr = [], []
    for j in range(len(rows)):
        for k in range(n):
            c = cols[k] if j >= 3 else _mix3(cols[k], face, (0.92, 0.80, 0.45)[j])
            vc.append(c)
            vr.append(rghs[k] if j >= 2 else 0.0)
    _attr_color(me, 'nl_col', vc)
    _attr_float(me, 'nl_rough', vr)
    return me


def _lash_curves(name, mat, side):
    """Upper lashes along the moving lid's margin (lid space): irregular, in small clumps, curving out and up."""
    cv = bpy.data.hair_curves.new(name)
    lashes = []
    n = 8
    for k in range(n):
        u = (k + 0.5) / n + 0.02 * math.sin(k * 5.1)
        lat = (u - 0.5) * side                 # > 0 toward the outer corner
        a = math.radians(_lerp(-58, 58, u))
        L = (0.0026 + 0.0022 * math.sin(math.pi * min(1.0, max(0.0, u))) ** 0.8) * (1.0 + 0.25 * lat) \
            * (0.8 + 0.35 * _hash3(k * 1.7, side, 3.1))
        base = Vector((math.sin(a), -math.cos(a), 0.0))
        tang = Vector((math.cos(a), math.sin(a), 0.0))
        rootp = base * (R_LID_OUT * 0.996) + Vector((0, 0, -0.00025))
        clump = 0.25 * math.sin(k * 2.3)
        pts = []
        for j in range(5):
            t = j / 4
            outv = base * (L * 0.62 * t) + Vector((0, 0, L * (0.18 * t + 0.50 * t * t))) + tang * (L * clump * t * t)
            pts.append(rootp + outv)
        lashes.append(pts)
    cv.add_curves([5] * len(lashes))
    rot = Matrix.Rotation(LID_TILT, 4, 'X')
    pos = cv.attributes['position'].data
    i = 0
    for pts in lashes:
        for p in pts:
            pos[i].vector = rot @ p
            i += 1
    rad = cv.attributes.new('radius', 'FLOAT', 'POINT')
    i = 0
    for pts in lashes:
        for j in range(len(pts)):
            rad.data[i].value = _lerp(0.00007, 0.00002, j / (len(pts) - 1))
            i += 1
    colA = cv.attributes.new('fur_col', 'FLOAT_COLOR', 'CURVE')
    colB = cv.attributes.new('fur_tip', 'FLOAT_COLOR', 'CURVE')
    for k in range(len(lashes)):
        colA.data[k].color = _hexlin('#2a1c15') + (1.0,)
        colB.data[k].color = _hexlin('#5a4030') + (1.0,)
    cv.materials.append(mat)
    return cv


# ----------------------------------------------------------------------------------------------- nose
def _nostril_sdf(x, z):
    """Depth weight 0..1 of the comma-shaped nostrils on the nose front (x, z in nose-local metres)."""
    best = 0.0
    for sx in (1, -1):
        # main opening: an ellipse tilted outward-down
        cx, cz = 0.0128 * sx, -0.0040
        ang = math.radians(28) * sx
        dx, dz = x - cx, z - cz
        u = dx * math.cos(ang) + dz * math.sin(ang)
        w = -dx * math.sin(ang) + dz * math.cos(ang)
        e = (u / 0.0062) ** 2 + (w / 0.0034) ** 2
        best = max(best, 1 - _ss(0.55, 1.15, e))
        # the slit sweeping out and down to the wing
        cx2, cz2 = 0.0205 * sx, -0.0092
        ang2 = math.radians(58) * sx
        dx, dz = x - cx2, z - cz2
        u = dx * math.cos(ang2) + dz * math.sin(ang2)
        w = -dx * math.sin(ang2) + dz * math.cos(ang2)
        e = (u / 0.0050) ** 2 + (w / 0.0014) ** 2
        best = max(best, (1 - _ss(0.5, 1.2, e)) * 0.8)
    return best


def build_nose(tag, head, mat, bh):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=128, v_segments=64, radius=1.0)
    rx, ry, rz = NOSE_R
    nos_w, top_w = [], []
    for v in bm.verts:
        d = v.co.copy()
        # superellipsoid-ish: squarer front and sides
        sgn = lambda a: math.copysign(abs(a) ** 0.82, a)
        x, y, z = sgn(d.x), sgn(d.y), sgn(d.z)
        L = math.sqrt(x * x + y * y + z * z)
        x, y, z = x / L, y / L, z / L
        # flatter, slightly downward-facing front pad; the top rounds back into the muzzle
        y = y * (0.80 if y < 0 else 1.15)
        z = z * (1.0 if z > 0 else 0.92)
        p = Vector((x * rx, y * ry, z * rz))
        # widen the lower half into the alae (wings)
        p.x *= 1.0 + 0.10 * _ss(0.1, -0.6, d.z)
        # philtrum groove down the middle of the front, below the nostrils
        if d.y < 0:
            g = math.exp(-(p.x / 0.0016) ** 2) * _ss(0.002, -0.006, p.z) * _ss(-0.2, -0.6, d.y)
            p.y += 0.0032 * g * (1 - 0.45 * _ss(-0.45, -0.85, d.z))
            # the nostrils on the front face
            w = _nostril_sdf(p.x / NOSE_S[0], p.z / NOSE_S[1]) * _ss(-0.2, -0.6, d.y)
            p.y += 0.0060 * w
            nos_w.append(max(w, 0.55 * g))
            top_w.append(_ss(0.2, 0.75, d.z) * _ss(-0.1, -0.6, d.y))
        else:
            nos_w.append(0.0)
            top_w.append(_ss(0.2, 0.75, d.z))
        v.co = p
    me = bpy.data.meshes.new(f'{tag}_nose')
    bm.to_mesh(me)
    bm.free()
    _attr_float(me, 'nl_nos', [_ss(0.25, 0.75, w) for w in nos_w])
    _attr_float(me, 'nl_top', top_w)
    ob = bh.mesh_obj(f'{tag}_nose', me, mat, head, NOSE_C)
    ob.rotation_mode = 'XYZ'
    ob.rotation_euler = (math.radians(-8), 0, 0)
    return ob


# ----------------------------------------------------------------------------------------------- mouth, tongue
def build_mouth(tag, head, mats, bh, skin_bvh=None):
    # the mouth line (the film may hide it by scaling): a fine dark crease along the lip line (fitted to the skin);
    # the painted lip band carries most of it
    pts = list(LIP_LINE)
    centre = sum(pts, Vector()) / len(pts)
    smile = bh.tube_path(f'{tag}_mouth', [p - centre for p in pts], 0.0007, mats['lip'], head, centre, Quaternion())
    # the dark gap at the right lip corner where the tongue spills out: just inside the skin under the root
    at = TONGUE_ROOT + Vector((0.002, 0.004, 0.003))
    if skin_bvh is not None:
        hit = skin_bvh.ray_cast(TONGUE_ROOT, Vector((0.0, 0.0, -1.0)))
        if hit[0] is not None:
            at = hit[0] + Vector((0.0, 0.0, 0.0022))
    gap = bh.ellipsoid(f'{tag}_mouthgap', (0.015, 0.013, 0.0045), at, mats['mouth'], head, seg=24, rings=12)
    return smile, gap


def build_tongue(tag, head, mat, bh):
    """Her tongue, spilling out of the right lip corner: long and broad, widening to a rounded tip that curls
    forward, a centre groove, a slight twist along its length."""
    piv = bh.empty(f'{tag}_tonguepiv', head, TONGUE_ROOT)
    piv.rotation_mode = 'XYZ'
    nl, nw = 32, 16
    L, W, T = 0.100, 0.044, 0.0120
    rows, dark = [], []
    for j in range(nl + 1):
        u = j / nl
        # centreline: out of the lip corner, down past the flews, out and a little forward (clear of the raised
        # stick paw); the tip curls forward
        cx = -0.016 * u - 0.004 * math.sin(math.pi * u)
        cy = -0.012 * math.sin(math.pi * u * 0.8) - 0.006 * u - 0.010 * u ** 3
        cz = -L * u
        hw = W / 2 * _lerp(0.70, 1.0, _ss(0.0, 0.8, u))
        if u > 0.78:                          # rounded tip
            hw *= math.sqrt(max(0.0, 1 - ((u - 0.78) / 0.22) ** 2))
        tw = math.radians(25.0 + 15.0 * u)    # it lies turned out from the lip corner: its face shows from front and side
        ct, st_ = math.cos(tw), math.sin(tw)
        row = []
        for i in range(nw):
            a = 2 * math.pi * i / nw
            ca, sa = math.cos(a), math.sin(a)
            x = hw * ca
            th = T / 2 * (0.55 + 0.45 * (1 - abs(ca) ** 3)) * (1 - 0.6 * u * u)
            yy = th * sa
            # centre groove on the front face, slightly cupped sides
            if sa < 0:
                yy += 0.0018 * math.exp(-(x / (0.22 * W)) ** 2) * (1 - u * 0.5)
            yy -= 0.0018 * (x / (W / 2)) ** 2 * u
            row.append(Vector((cx + x * ct - yy * st_, cy + x * st_ + yy * ct, cz)))
        rows.append(row)
        dark += [_ss(0.0, 0.10, -u + 0.10)] * nw
    me = _grid_mesh(f'{tag}_tongue', rows, closed_u=True)
    _attr_float(me, 'nl_dark', dark)
    bh.mesh_obj(f'{tag}_tongue', me, mat, piv)
    return piv


# ----------------------------------------------------------------------------------------------- ears
def _ear_mesh(name, side, skin_bvh, root):
    """The ear leather: a long lobe hanging from the root along -Z, lying on the side of the head (it follows the
    skin, found by ray casts) and flaring out below the jaw; a thin padded solid for the long hair to grow from.
    Vertex attributes: nl_col / nl_tip (root and tip colour of the ear hair), nl_len (longer at the bottom edge),
    nl_dens (hair density: full on the outer face, sparse on the inner face where it lies against the head)."""
    nu, nv = 30, 18
    L, Wm = 0.155, 0.140
    top, bot = [], []
    for j in range(nu + 1):
        u = j / nu
        if u < 0.55:
            g = 0.45 + 0.55 * math.sin(u / 0.55 * math.pi / 2)
        else:
            g = math.sqrt(max(0.0, 1 - ((u - 0.55) / 0.47) ** 2))
        hw = Wm / 2 * max(g, 0.08)
        yc = -0.012 * u + 0.006
        rt, rb = [], []
        for i in range(nv + 1):
            v = i / nv * 2 - 1
            y = yc + v * hw
            z = -L * u
            # rest on the head where the head is, flare out below it
            wp = root + Vector((0.0, y, z))
            hit = skin_bvh.ray_cast(Vector((side * 0.25, wp.y, wp.z)), Vector((-side, 0.0, 0.0)))
            xs = (abs(hit[0].x) - abs(root.x) + 0.004) if hit[0] is not None else 0.0
            x = max(xs, 0.002) + 0.070 * _ss(0.30, 1.0, u) ** 1.3 - 0.006 * v * v * u
            th = (0.0040 + 0.0030 * (1 - v * v)) * (1 - 0.4 * u)
            rt.append(Vector((side * (x + th), y, z)))
            rb.append(Vector((side * (x - th * 0.6), y, z)))
        top.append(rt)
        bot.append(rb)
    bm = bmesh.new()
    vt = [[bm.verts.new(p) for p in row] for row in top]
    vb = [[bm.verts.new(p) for p in row] for row in bot]
    for j in range(nu):
        for i in range(nv):
            bm.faces.new((vt[j][i], vt[j][i + 1], vt[j + 1][i + 1], vt[j + 1][i]))
            bm.faces.new((vb[j][i], vb[j + 1][i], vb[j + 1][i + 1], vb[j][i + 1]))
    for j in range(nu):                      # rims front and back
        for i in (0, nv):
            try:
                bm.faces.new((vt[j][i], vt[j + 1][i], vb[j + 1][i], vb[j][i]))
            except ValueError:
                pass
    for i in range(nv):                      # bottom
        try:
            bm.faces.new((vt[nu][i], vt[nu][i + 1], vb[nu][i + 1], vb[nu][i]))
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    root_c, root_t = _hexlin('#c07f42'), _hexlin('#e6c08a')
    low_c, low_t = _hexlin('#c9965e'), _hexlin('#ecd0a4')       # golden, paler toward the bottom, blond wave tips
    cols, tips, lens, dens = [], [], [], []
    for v in me.vertices:
        u = min(1.0, max(0.0, -v.co.z / L))
        cols.append(_mix3(root_c, low_c, u))
        tips.append(_mix3(root_t, low_t, u))
        lens.append(_lerp(0.92, 1.10, u))     # the top hair falls over the rows below (no shingled ridges)
        # the outer face (normal away from the head) carries the feathering; the inner face only where it hangs free
        inner = v.normal.x * side < -0.2
        dens.append(_lerp(0.2, 0.85, _ss(0.30, 0.80, u)) if inner else 1.0)
    _attr_color(me, 'nl_col', cols)
    _attr_color(me, 'nl_tip', tips)
    _attr_float(me, 'nl_len', lens)
    _attr_float(me, 'nl_dens', dens)
    _attr_float(me, 'nl_rough', [0.0] * len(me.vertices))
    return me


def build_ear(tag, side, head, mat, bh, skin_bvh):
    loc = Vector((EAR_ROOT.x * side, EAR_ROOT.y, EAR_ROOT.z))
    piv = bh.empty(f'{tag}_earpiv{side}', head, loc)
    piv.rotation_mode = 'XYZ'
    ob = bh.mesh_obj(f'{tag}_ear{side}', _ear_mesh(f'{tag}_ear{side}', side, skin_bvh, loc), mat, piv)
    return piv, ob


# ----------------------------------------------------------------------------------------------- fur
def _kit(bh):
    try:
        import fur_kit as fk
        return fk
    except Exception as e:                     # the head still renders (painted skin) without the kit
        print('[nala] fur_kit unavailable, no hair:', e)
        return None


FUR = {}      # strand estimates per layer, filled by add_fur


def add_fur(tag, parts, bh, quality=1.0):
    """The coat, grown with fur_kit from the skin's painted attributes: a short dense face coat combed back from the
    nose, a long soft wavy coat on the crown, the sides, the beard and the throat (it covers the neck joint), and
    long wavy feathering in locks on the ears. Returns the fur objects."""
    fk = _kit(bh)
    if fk is None:
        return []
    head = parts['head']
    q = quality
    nose_tip = NOSE_C + Vector((0, -0.022, 0.006))
    m_face = fk.hair_material(f'{tag}_HairFace', tip='attr', tip_mix=0.35, roughness=0.30, radial=0.45, coat=0.08)
    m_long = fk.hair_material(f'{tag}_HairLong', tip='attr', tip_mix=0.45, roughness=0.32, radial=0.45, coat=0.10)
    m_ear = fk.hair_material(f'{tag}_HairEar', tip='attr', tip_mix=0.55, roughness=0.27, radial=0.45, coat=0.12)
    furs = []
    # the stained hair under each inner eye corner lies down along the streak (the face coat elsewhere flows back
    # from the nose and would hide the stained skin under unstained hair)
    stain_zones = [dict(c=tuple(pts[3]), r=(0.008, 0.008, 0.019), soft=0.5, comb=(0.0, -0.25, -1.0), flat=0.93)
                   for pts in STAINS if len(pts) > 3]
    face = fk.recipe('golden_head', density=2.4e6 * q, max_strands=int(95000 * q), length=0.0135, length_rand=0.50,
                     flat=0.86, jitter=0.18, droop=0.10, frizz=0.08, wave_amp=0.06, wave_freq=0.9, lock=0.35,
                     clump=0.20, lock_size=10,
                     comb_from=tuple(nose_tip), comb_down=0.20, r_root=0.000085, r_tip=0.000022, segments=6,
                     rand=0.30, seed=3, col_attr='nl_col', tip_attr='nl_tip', dens_attr='nl_dens_s',
                     len_attr='nl_len',
                     zones=[dict(c=(0.0, -0.150, -0.070), r=(0.065, 0.050, 0.050), soft=0.4, flat=0.74, frizz=0.16,
                                 droop=0.25, wave=2.4, clump=0.42),
                            # the top of the muzzle: the hair lies flat back along the bridge (a flat top line)
                            dict(c=(0.0, -0.136, -0.014), r=(0.034, 0.034, 0.016), soft=0.5, flat=0.92, len=0.78,
                                 wave=1.2, clump=0.25),
                            # white hairs through the muzzle, strand by strand: grizzled, not a grey stain
                            dict(c=(0.0, -0.140, -0.060), r=(0.060, 0.050, 0.050), soft=0.4,
                                 speck=(fk.srgb(C_GRIZZLE), 0.16)),
                            # and a few tan ones: salt and pepper texture rather than smooth felt
                            dict(c=(0.0, -0.140, -0.064), r=(0.060, 0.050, 0.048), soft=0.4,
                                 speck=(fk.srgb('#c4a073'), 0.16)),
                            # and some grey ones
                            dict(c=(0.0, -0.142, -0.062), r=(0.058, 0.048, 0.046), soft=0.4,
                                 speck=(fk.srgb('#aba398'), 0.14)),
                            # a touch of grey round the mouth and on the chin (she is a senior)
                            dict(c=(0.0, -0.128, -0.094), r=(0.058, 0.046, 0.024), soft=0.5,
                                 speck=(fk.srgb('#9a928a'), 0.38))] + stain_zones)
    furs.append(fk.add_fur(head, face, m_face, name=f'{tag}_furface').id_data)
    long_ = fk.recipe('golden_head', density=1.4e6 * q, max_strands=int(102000 * q), length=0.066, length_rand=0.40,
                      flat=0.70, jitter=0.12, droop=0.45, frizz=0.04, wave_amp=0.07, wave_freq=1.0, wave_scale=70.0,
                      wave_helix=0.4, lock=0.5, clump=0.18, lock_size=60, stray=0.015, hue_rand=0.03, sat_rand=0.25,
                      comb_from=tuple(nose_tip + Vector((0, 0.0, 0.045))), comb_down=0.40, r_root=0.000085,
                      r_tip=0.000022, segments=12, rand=0.26, seed=5, col_attr='nl_col', tip_attr='nl_tip',
                      dens_attr='nl_dens_l', len_attr='nl_len_l',
                      # a soft, slightly lifted topknot on the dome
                      zones=[dict(c=(0.0, -0.015, 0.088), r=(0.055, 0.050, 0.035), soft=0.5, flat=0.68, len=1.25,
                                  frizz=1.0)])
    furs.append(fk.add_fur(head, long_, m_long, name=f'{tag}_furlong').id_data)
    for ear, side in zip(parts['ear_meshes'], (1, -1)):
        # full, soft wavy-curly locks: a loose coil on a gentle wave, shared by thick locks of fine strands that stay
        # together down the ear (late clumping, so the locks gather and curl at the ends instead of splitting into
        # strings); they stand off the leather for volume, hang down it and fall below the chin
        spec = fk.recipe('wavy_ear', density=2.2e6 * q, max_strands=int(66000 * q), length=0.140, length_rand=0.15,
                         flat=0.64, jitter=0.07, comb_dir=(0.0, 0.10, -1.0), droop=0.62, wave_amp=0.06,
                         wave_freq=1.2, wave_helix=0.40, wave_scale=60.0, curl_r=0.0040, curl_turns=3.0, lock=0.9,
                         clump=0.32, clump_pow=1.4, lock_size=150, stray=0.0, hue_rand=0.02, sat_rand=0.25, taper=2.0,
                         frizz=0.03,
                         r_root=0.000066, r_tip=0.000026, segments=28, rand=0.20, seed=7 + side,
                         col_attr='nl_col', tip_attr='nl_tip', len_attr='nl_len', dens_attr='nl_dens')
        furs.append(fk.add_fur(ear, spec, m_ear, name=f'{ear.name}_fur').id_data)
    # a short coat on the moving lids, flowing from the lid's pole to its margin; the margin hairs are dark (lashes)
    pole = Matrix.Rotation(LID_TILT, 4, 'X') @ Vector((0.0, 0.0, R_LID_OUT * 1.6))
    for lid in parts['lids']:
        spec = fk.recipe('golden_head', density=2.6e6 * q, max_strands=int(7000 * q), length=0.0050, length_rand=0.4,
                         flat=0.95, jitter=0.06, droop=0.0, frizz=0.03, wave_amp=0.0, lock=0.0, clump=0.0,
                         comb_from=tuple(pole), r_root=0.000045, r_tip=0.000015, segments=4, rand=0.15,
                         seed=31, col_attr='nl_col', tip_attr='nl_tip')
        furs.append(fk.add_fur(lid, spec, m_face, name=f'{lid.name}_fur').id_data)
    for f in furs:
        FUR[f.name] = f.get('fur_est')
    if bh.A.get('nala_eyelight', '1') == '1':
        add_eye_light(tag, parts)
    # wet surfaces catch the key light's real highlight (the kit's light twins light only these receivers)
    coll = fk.fur_collection()
    for ob in parts.get('wet', []):
        if ob.name not in coll.objects:
            coll.objects.link(ob)
    return furs


def add_eye_light(tag, parts, energy=2.5):
    """A small soft light in front of and above the face, parented to the head, light-linked to the corneas only:
    the catchlight a photographer's eye light gives. Nothing else in the scene sees it."""
    corneas = [ob for ob in parts.get('wet', []) if 'cornea' in ob.name]
    if not corneas:
        return None
    coll = bpy.data.collections.new(f'{tag}_EyeLightReceivers')
    for ob in corneas:
        coll.objects.link(ob)
    ld = bpy.data.lights.new(f'{tag}_eyelight', 'AREA')
    ld.energy = energy
    ld.size = 0.10
    ld.color = (1.0, 0.95, 0.88)
    ob = bpy.data.objects.new(f'{tag}_eyelight', ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parts['head']
    ob.location = (0.10, -0.60, 0.26)
    d = (Vector((0.0, -0.08, 0.0)) - Vector(ob.location)).normalized()
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = d.to_track_quat('-Z', 'Y')
    ob.visible_camera = False
    ob.visible_diffuse = False
    ob.visible_transmission = False
    ob.visible_volume_scatter = False
    ob.light_linking.receiver_collection = coll
    return ob


# ----------------------------------------------------------------------------------------------- build
def make_mats(tag, pivots):
    return {
        'skin': mat_skin(f'{tag}_Skin', pivots),
        'eye': mat_eye_inner(f'{tag}_Eye'),
        'cornea': mat_cornea(f'{tag}_Cornea'),
        'lid': mat_painted(f'{tag}_Lid', rough=0.55, sss=0.15, bump=0.3, bump_scale=1400.0),
        'lip': mat_simple(f'{tag}_Lip', '#1c1310', rough=0.35, coat=0.3),
        'mouth': mat_simple(f'{tag}_MouthIn', '#3a1512', rough=0.4, coat=0.4),
        'nose': mat_nose(f'{tag}_Nose'),
        'tongue': mat_tongue(f'{tag}_Tongue'),
        'ear': mat_painted(f'{tag}_EarSkin', rough=0.6, sss=0.2, bump=0.4, bump_scale=900.0),
        'lash': mat_hair(f'{tag}_Lash', tip_mix=0.5, rough=0.35),
    }


def build_head(tag, M, neck, bh, fur=None):
    """Nala's head as children of `neck`. Returns the film's head interface dict."""
    me = build_skin(tag, bh)
    head = bh.mesh_obj(f'{tag}_head', me, None, neck, HEAD_OFFSET)
    skin_bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [p.vertices[:] for p in me.polygons])
    eyes, lids, pivs, wet = [], [], [], []
    for side in (1, -1):
        c, q = eye_frame(side)
        piv = bh.empty(f'{tag}_eyepiv{side}', head, c)
        piv.rotation_mode = 'QUATERNION'
        piv.rotation_quaternion = q
        pivs.append((piv, side))
    mats = make_mats(tag, pivs)
    head.data.materials.append(mats['skin'])
    for piv, side in pivs:
        eye = bh.mesh_obj(f'{tag}_eye{side}', _eyeball_mesh(f'{tag}_eye{side}'), mats['eye'], piv)
        cornea = bh.mesh_obj(f'{tag}_cornea{side}', _cornea_mesh(f'{tag}_cornea{side}'), mats['cornea'], piv)
        lid = bh.mesh_obj(f'{tag}_lid{side}', _lid_mesh(f'{tag}_lid{side}', side), mats['lid'], piv)
        lid.rotation_mode = 'XYZ'
        lid.rotation_euler = (-1.15, 0.0, 0.0)
        bh.mesh_obj(f'{tag}_lidring{side}', _lip_ring_mesh(f'{tag}_lidring{side}', side), mats['lid'], piv)
        lo = bh.link_obj(bpy.data.objects.new(f'{tag}_lashes{side}', _lash_curves(f'{tag}_lashes{side}',
                                                                                  mats['lash'], side)))
        lo.parent = lid
        eyes.append(eye)
        lids.append(lid)
        wet.append(cornea)
    nose = build_nose(tag, head, mats['nose'], bh)
    smile, gap = build_mouth(tag, head, mats, bh, skin_bvh)
    tongue = build_tongue(tag, head, mats['tongue'], bh)
    wet += [nose] + list(tongue.children)
    ears, ear_meshes = [], []
    for side in (1, -1):
        piv, ob = build_ear(tag, side, head, mats['ear'], bh, skin_bvh)
        ears.append(piv)
        ear_meshes.append(ob)
    parts = dict(head=head, eyes=eyes, lids=lids, ears=ears, smile=smile, open=None, blep=None, tongue=tongue,
                 ear_meshes=ear_meshes, wet=wet)
    if fur is None:
        fur = bh.A.get('nofur') != '1'
    if fur:
        add_fur(tag, parts, bh, quality=float(bh.A.get('furq', '1.0')))
    return {k: parts[k] for k in ('head', 'eyes', 'lids', 'ears', 'smile', 'open', 'blep', 'tongue')}
