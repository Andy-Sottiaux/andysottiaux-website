"""cute.py -- "Special delivery": Piper's skating and comic beats, and the string lights switching on.

Piper is the small chocolate chihuahua (dog_hockey kind 'chi', built with dh.CHI_GOALIE = False: paws on both arms,
no stick). Everything here keys Blender properties; nothing runs per frame at render time.

Call order for the film
    M = bh.make_materials(); dh.dog_materials(M); bh.build_environment(M)
    dh.CHI_GOALIE = False
    chi = dh.build_dog('Chi', 'chi', M, dh.head_builder('chi'))
    cute.lights_on(M, 8, 40)                      # any time after build_environment
    sn = cute.sneeze(chi, F_BURST)                # before Piper's per-frame loop: its offsets feed that loop
    fl = cute.snowflake(M, chi, F_FALL, F_LAND, F_BURST + 1)
    for f in frames (increasing):                 # exactly ONE of these per frame for Piper, every frame
        ex = cute.merge(extra, sn.extra(f))
        cute.chi_skate(chi, f, pos, heading, heading_rate, speed, cadence, ex)
        # or, during the dive:  cute.belly_slide(chi, f, pos, heading, s, look)  -> where the present sits
    cute.cross_eyes(chi, [(f, amount), ...])
    dh.lin_keys_all(chi.lids, sorted(film_lid_keys + sn.lid_keys))   # keep the film's own keys out of sn.window
    cute.blep_keys(chi, F_BLEP)
    cute.finalize(chi)                            # LAST, after every key on Piper: flake fall/blow-off, sneeze puff
    (after the film's lights exist: cute.glow_up(8, 40), optional; then fur_kit.setup_render(scene))
Head tilts for all three: extra['tilt'] = +/- cute.TILT[d.kind] (+ = toward the dog's own left); for Nala and
Oliver, optionally cute.hang_ears(d, f, tilt) right after their dh.spaniel_body call.
Never call dh.spaniel_body / ear_keys / tail_keys / bh.aim_arms on Piper: chi_skate and belly_slide key all of it.
"""
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KIT not in sys.path:
    sys.path.insert(0, KIT)
import bear_hockey as bh  # noqa: E402
import dog_hockey as dh  # noqa: E402

FPS = bh.FPS
smooth, smoother, lerp, clamp, key = bh.smooth, bh.smoother, bh.lerp, bh.clamp, bh.key
PZ = bh.PELVIS_Z
PAW_AT, ARM_LEN = dh.PAW_AT, dh.ARM_LEN
SHOULDER = Vector(bh.SHOULDER)

# stride periods (frames): her calm skate, and the quick scrambly strides of a chase
CALM, SCRAMBLE = 22.0, 13.0
SKATE_V = 0.55            # m/s at which her stride is full (she is small: a spaniel's is 0.9)

# head tilts (extra['tilt'], radians of neck roll): + tips the top of the head toward the dog's own LEFT
# (screen right when the dog faces the camera), - toward her/his right. Chosen from test renders (see report).
TILT = {'gold': 0.30, 'oliver': 0.34, 'chi': 0.38}

LID_OPEN = -1.08          # Piper's resting (hooded) lid
LID_SHUT = 1.25


# =============================================================================================== small helpers
def merge(base, *more):
    """Combine extra dicts: 'squash' multiplies, every other key adds. Returns a new dict."""
    out = dict(base or {})
    for m in more:
        for k, v in (m or {}).items():
            if k == 'squash':
                out[k] = out.get(k, 1.0) * v
            else:
                out[k] = out.get(k, 0.0) + v
    return out


def _curve(keys, x):
    """Smooth (Catmull-Rom style, zero end slopes) interpolation through sorted (x, value) keys."""
    if x <= keys[0][0]:
        return keys[0][1]
    if x >= keys[-1][0]:
        return keys[-1][1]
    for i in range(len(keys) - 1):
        if keys[i][0] <= x <= keys[i + 1][0]:
            break
    x0, y0 = keys[i]
    x1, y1 = keys[i + 1]
    t = (x - x0) / (x1 - x0)

    def slope(j):
        if j <= 0 or j >= len(keys) - 1:
            return 0.0
        return (keys[j + 1][1] - keys[j - 1][1]) / (keys[j + 1][0] - keys[j - 1][0])
    m0, m1 = slope(i) * (x1 - x0), slope(i + 1) * (x1 - x0)
    t2, t3 = t * t, t * t * t
    return (2 * t3 - 3 * t2 + 1) * y0 + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * y1 + (t3 - t2) * m1


def _set_interp(idb, path_prefix, mode):
    for fc in bh.fcurves_of(idb):
        if fc.data_path.startswith(path_prefix):
            for kp in fc.keyframe_points:
                kp.interpolation = mode


def _root_scale(d):
    return d.root.scale[0]


NECK_REST = (0.0, -0.010, 0.352 - bh.PELVIS_Z)     # dh.build_dog's neck empty, pelvis space


def _neck_rest(d):
    r = getattr(d, '_cute_neck_rest', None)
    if r is None:
        r = tuple(d.neck.location) if not (d.neck.animation_data and d.neck.animation_data.action) else NECK_REST
        d._cute_neck_rest = r
    return r


def _rotq(m):
    return m.to_3x3().normalized().to_quaternion()


# --------------------------------------------------------------------------- matrices from keyed animation
def _channels(ob):
    ch = {}
    ad = getattr(ob, 'animation_data', None)
    if ad is None or ad.action is None:
        return ch
    for fc in bh.fcurves_of(ob):
        ch.setdefault(fc.data_path, {})[fc.array_index] = fc
    return ch


def _basis_at(ob, f):
    """ob's local matrix at frame f, from its f-curves (static values where a channel has none)."""
    ch = _channels(ob)
    loc, sc = Vector(ob.location), Vector(ob.scale)
    for i, fc in ch.get('location', {}).items():
        loc[i] = fc.evaluate(f)
    for i, fc in ch.get('scale', {}).items():
        sc[i] = fc.evaluate(f)
    if ob.rotation_mode == 'QUATERNION':
        q = Quaternion(ob.rotation_quaternion)
        for i, fc in ch.get('rotation_quaternion', {}).items():
            q[i] = fc.evaluate(f)
        rot = q.normalized().to_matrix().to_4x4()
    else:
        e = Euler(ob.rotation_euler, ob.rotation_mode)
        for i, fc in ch.get('rotation_euler', {}).items():
            e[i] = fc.evaluate(f)
        rot = e.to_matrix().to_4x4()
    return Matrix.Translation(loc) @ rot @ Matrix.Diagonal((sc.x, sc.y, sc.z, 1.0))


def world_at(ob, f):
    """ob's world matrix at (fractional) frame f, evaluated from the keyed f-curves of it and its parents (no
    depsgraph, no frame change). Valid for Piper's rig: plain parenting, no constraints or drivers."""
    m = _basis_at(ob, f)
    if ob.parent is not None:
        m = world_at(ob.parent, f) @ ob.matrix_parent_inverse @ m
    return m


def _world_now(ob, cache):
    """ob's world matrix from its current (just set, maybe unkeyed) properties."""
    m = cache.get(ob)
    if m is None:
        m = ob.matrix_basis.copy()
        if ob.parent is not None:
            m = _world_now(ob.parent, cache) @ ob.matrix_parent_inverse @ m
        cache[ob] = m
    return m


# --------------------------------------------------------------------------- Piper's geometry (cached)
def _mesh_co(ob):
    co = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get('co', co)
    return co.reshape(-1, 3)


def _geo(d):
    """Every mesh under Piper's root: (object, local vertices, ice margin in m, group). Groups: leg, arm, ear,
    head, body. The margins cover fur: her skull coat (longest on the throat) and the ear coat."""
    g = getattr(d, '_cute_geo', None)
    if g is not None:
        return g
    groups = {}
    for ob in [d.head] + list(d.head.children_recursive):
        groups[ob] = 'head'
    for e in d.ears:
        for ob in [e] + list(e.children_recursive):
            groups[ob] = 'ear'
    for leg in d.legs:
        for ob in [leg] + list(leg.children_recursive):
            groups[ob] = 'leg'
    for arm in d.arms:
        for ob in [arm] + list(arm.children_recursive):
            groups[ob] = 'arm'
    margins = {'ear': 0.0030, 'head': 0.0045, 'leg': 0.0004, 'arm': 0.0015, 'body': 0.0015}
    items = []
    for ob in [d.root] + list(d.root.children_recursive):
        if ob.type != 'MESH' or ob.hide_render or ob.name.endswith('Src'):
            continue
        grp = groups.get(ob, 'body')
        items.append((ob, _mesh_co(ob), margins[grp], grp))
    d._cute_geo = items
    return items


def lowest(d, which='all', cache=None):
    """Lowest world z of Piper's meshes in the CURRENT pose (each less its fur/ice margin), and that object.
    which: 'all', 'legs', or a tuple of groups (leg, arm, ear, head, body)."""
    cache = {} if cache is None else cache
    if which == 'all':
        sel = None
    elif which == 'legs':
        sel = ('leg',)
    else:
        sel = tuple(which)
    best = (1e9, None)
    for ob, co, margin, grp in _geo(d):
        if sel is not None and grp not in sel:
            continue
        m = np.array(_world_now(ob, cache), np.float32)
        z = co @ m[2, :3] + m[2, 3]
        zmin = float(z.min()) - margin
        if zmin < best[0]:
            best = (zmin, ob)
    return best


def _nose(d):
    """The nose object, the landing spot on top of its leather (head-local; the nose has an identity transform)
    and the surface normal there."""
    c = getattr(d, '_cute_nose', None)
    if c is not None:
        return c
    nose = [o for o in d.head.children if o.name.endswith('_nose')][0]
    me = nose.data
    co = _mesh_co(nose)
    bvh = BVHTree.FromPolygons([Vector(v) for v in co], [p.vertices[:] for p in me.polygons])
    mid = co[np.abs(co[:, 0]) < 0.004]
    c = Vector((0.0, float(mid[:, 1].mean()), float(mid[:, 2].mean())))
    best = None
    for k in range(40):                       # along the midline profile, the point whose normal is ~48 deg up
        a = math.radians(10 + 2.0 * k)        # ray direction angle above the horizontal, from the front
        dirn = Vector((0.0, math.cos(a), -math.sin(a)))
        hit = bvh.ray_cast(c - dirn * 0.08, dirn)
        if hit[0] is None:
            continue
        n = hit[1] if hit[1].dot(dirn) < 0 else -hit[1]
        tilt = math.degrees(math.atan2(-n.y, n.z))          # 0 = facing straight up, 90 = straight forward
        if best is None or abs(tilt - 48.0) < abs(best[2] - 48.0):
            best = (hit[0], n, tilt)
    p, n = best[0], best[1]
    p = nose.matrix_basis @ p
    d._cute_nose = (nose, p, n.normalized())
    return d._cute_nose


def _chin(d):
    c = getattr(d, '_cute_chin', None)
    if c is None:
        co = _mesh_co(d.head)
        sel = co[(co[:, 1] < -0.10) & (np.abs(co[:, 0]) < 0.02)]
        c = Vector(sel[np.argmin(sel[:, 2])].tolist())
        d._cute_chin = c
    return c


# =============================================================================================== 1. lights
FLICK = 3.2                                      # frames a bulb takes to pop on and settle
# a bulb's brightness through its pop (t frames after its on-time): a dim warm glow as the filament heats, a bright
# flash, a quick dip, a smaller flash, settled at 1 (values / 1.6 in a colour ramp's alpha)
FLICK_KEYS = [(0.0, 0.0), (0.22, 0.30), (0.75, 1.55), (1.30, 0.38), (1.85, 1.22), (2.45, 0.80), (3.2, 1.0)]
WARM = (1.0, 0.50, 0.20, 1.0)                    # filament tint multiplied in while it heats up


def _islands(me):
    n = len(me.vertices)
    e = np.empty(len(me.edges) * 2, np.int64)
    me.edges.foreach_get('vertices', e)
    e = e.reshape(-1, 2)
    lab = np.arange(n)
    while True:
        mn = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
        new = lab.copy()
        np.minimum.at(new, e[:, 0], mn)
        np.minimum.at(new, e[:, 1], mn)
        new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    _, isl = np.unique(lab, return_inverse=True)
    return isl


def lights_on(M, f0=8, f1=40, order='left_to_right', cam_xy=(0.0, -0.7), seed=3):
    """The string lights start dark and switch on tree by tree between frames f0 and f1, each bulb popping on with
    a quick warm flicker (about 3 frames) and settling at its normal colour and strength by about f1 (the last
    tree's top bulbs settle within half a frame of it).

    Each bulb island gets an on-frame (mesh point attribute 'cute_on' on 'Bulbs') from the tree it spirals round:
    the trees pop one after another in `order` ('left_to_right' by x, 'center_out' from x = 0, or 'nearest' to
    cam_xy), each one's bulbs running up its spiral in about 1.5 frames; the strands strung between trees light
    progressively from one tree's time to the next. The Bulbs material compares the attribute with one keyed Value
    node ('CuteLightsClock' = the frame number, linear), so no Python runs per frame; the ice reflections follow.
    Portrait frames show only the middle trees (about x -4..4): with 'left_to_right' the first two trees light off
    screen, so 'center_out' suits portrait better; 'left_to_right' reads best in landscape.
    Returns {'trees': [(x, y, on_frame), ...], 'clock': node}."""
    ob = bpy.data.objects['Bulbs']
    me = ob.data
    co = _mesh_co(ob)
    isl = _islands(me)
    nisl = int(isl.max()) + 1
    cnt = np.bincount(isl, minlength=nisl).astype(np.float64)
    cen = np.stack([np.bincount(isl, weights=co[:, k], minlength=nisl) / cnt for k in range(3)], -1)
    cen = cen + np.array(ob.location)
    # the trees, read from the scene (Trunk{i}, and Tier{i}_0 whose base sits at 0.22 h)
    trees = []
    i = 0
    while f'Trunk{i}' in bpy.data.objects:
        t = bpy.data.objects[f'Trunk{i}'].location
        tier = bpy.data.objects.get(f'Tier{i}_0')
        h = tier.location.z / 0.22 if tier else 3.0
        trees.append((i, t.x, t.y, h))
        i += 1
    owner = np.full(nisl, -1)
    tfrac = np.zeros(nisl)
    for k in range(nisl):
        x, y, z = cen[k]
        for ti, tx, ty, h in trees:
            u = (z - 0.30 * h) / (0.70 * h)
            if u < -0.02 or u > 1.02:
                continue
            rr = 0.36 * h * (1 - u) * 0.92 + 0.04
            if abs(math.hypot(x - tx, y - ty) - rr) < 0.03:
                owner[k], tfrac[k] = ti, clamp(u)
                break
    lit = sorted(set(int(o) for o in owner if o >= 0))
    tinfo = {ti: (tx, ty) for ti, tx, ty, h in trees}
    if order == 'center_out':
        rank_key = {ti: abs(tinfo[ti][0]) for ti in lit}
    elif order == 'nearest':
        rank_key = {ti: math.hypot(tinfo[ti][0] - cam_xy[0], tinfo[ti][1] - cam_xy[1]) for ti in lit}
    else:
        rank_key = {ti: tinfo[ti][0] for ti in lit}
    seq = sorted(lit, key=lambda ti: rank_key[ti])
    span = max(1.0, (f1 - f0) - FLICK - 1.5)
    t_tree = {ti: f0 + span * (r / max(1, len(seq) - 1)) for r, ti in enumerate(seq)}
    xs = np.array(sorted(tinfo[ti][0] for ti in lit))
    ts_by_x = np.array([t_tree[ti] for ti in sorted(lit, key=lambda ti: tinfo[ti][0])])
    rng = np.random.default_rng(seed)
    on = np.empty(nisl)
    for k in range(nisl):
        if owner[k] >= 0:
            on[k] = t_tree[owner[k]] + 1.5 * tfrac[k]
        else:                                   # strand bulbs: from one tree's time to the next along x
            on[k] = float(np.interp(cen[k, 0], xs, ts_by_x)) + 0.6
        on[k] += rng.uniform(-0.35, 0.35)
    attr = me.attributes.get('cute_on') or me.attributes.new('cute_on', 'FLOAT', 'POINT')
    attr.data.foreach_set('value', on[isl].astype(np.float32))

    mat = M['bulb']
    nt = mat.node_tree
    em = next(n for n in nt.nodes if n.type == 'EMISSION')
    col_link = em.inputs['Color'].links[0] if em.inputs['Color'].is_linked else None
    str_link = em.inputs['Strength'].links[0] if em.inputs['Strength'].is_linked else None
    col_src = col_link.from_socket if col_link else None
    str_src = str_link.from_socket if str_link else None
    base_col = tuple(em.inputs['Color'].default_value)
    base_str = em.inputs['Strength'].default_value
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_type = 'GEOMETRY'
    at.attribute_name = 'cute_on'
    clock = nt.nodes.new('ShaderNodeValue')
    clock.name = clock.label = 'CuteLightsClock'
    t = bh.math_node(nt, 'SUBTRACT', clock.outputs[0], at.outputs['Fac'])
    x = nt.nodes.new('ShaderNodeMapRange')
    x.clamp = True
    x.inputs['From Min'].default_value = 0.0
    x.inputs['From Max'].default_value = FLICK
    nt.links.new(t, x.inputs['Value'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'EASE'
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (1, 1, 1, FLICK_KEYS[0][1] / 1.6)
    els[1].position, els[1].color = 1.0, (1, 1, 1, FLICK_KEYS[-1][1] / 1.6)
    for tk, v in FLICK_KEYS[1:-1]:
        e = els.new(tk / FLICK)
        e.color = (1, 1, 1, v / 1.6)
    nt.links.new(x.outputs['Result'], ramp.inputs['Fac'])
    bright = bh.math_node(nt, 'MULTIPLY', ramp.outputs['Alpha'], 1.6)
    warm = nt.nodes.new('ShaderNodeMapRange')
    warm.clamp = True
    warm.interpolation_type = 'SMOOTHSTEP'
    warm.inputs['From Min'].default_value = 0.3
    warm.inputs['From Max'].default_value = FLICK + 0.3
    warm.inputs['To Min'].default_value = 1.0
    warm.inputs['To Max'].default_value = 0.0
    nt.links.new(t, warm.inputs['Value'])
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    mx.blend_type = 'MULTIPLY'
    nt.links.new(warm.outputs['Result'], bh.sock(mx.inputs, 'Factor_Float'))
    if col_src is not None:
        nt.links.new(col_src, bh.sock(mx.inputs, 'A_Color'))
    else:
        bh.sock(mx.inputs, 'A_Color').default_value = base_col
    bh.sock(mx.inputs, 'B_Color').default_value = WARM
    nt.links.new(bh.sock(mx.outputs, 'Result_Color'), em.inputs['Color'])
    st = bh.math_node(nt, 'MULTIPLY', str_src if str_src is not None else base_str, bright)
    nt.links.new(st, em.inputs['Strength'])
    sock = clock.outputs[0]
    for fr in (f0 - 30, f1 + 30):
        sock.default_value = float(fr)
        sock.keyframe_insert('default_value', frame=fr)
    for fc in bh.fcurves_of(nt):
        if 'CuteLightsClock' in fc.data_path:
            fc.extrapolation = 'LINEAR'
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
    order_out = [(round(tinfo[ti][0], 2), round(tinfo[ti][1], 2), round(t_tree[ti], 2)) for ti in seq]
    print(f'[cute] lights_on {f0}-{f1} ({order}): {nisl} bulbs, {len(seq)} trees', order_out,
          f'strand bulbs {(owner < 0).sum()}', flush=True)
    return {'trees': order_out, 'clock': clock}


def glow_up(f0=8, f1=40, levels=(('Rim', 0.35), ('Key', 0.80))):
    """Optional warm glow-up as the lights come on: keys each named light's energy from level x its current energy
    at f0 to its full energy at f1 (eased). Call after the film builds its lights; fur_kit's light twins share the
    light data, so they follow. Returns [(name, low, high)]."""
    out = []
    for name, lev in levels:
        ob = bpy.data.objects.get(name)
        if ob is None or ob.type != 'LIGHT':
            continue
        e = ob.data.energy
        for fr, v in ((f0 - 1, e * lev), (f0, e * lev), (f1, e)):
            ob.data.energy = v
            ob.data.keyframe_insert('energy', frame=fr)
        out.append((name, e * lev, e))
    return out


def hang_ears(d, f, tilt, k=0.75):
    """Optional, for Nala and Oliver: call right after dh.spaniel_body(...) has keyed frame f with extra['tilt']
    = tilt. Their long ears then keep hanging under the head tilt (each ear pivot swings back toward vertical by
    k * tilt about the head's front-back axis) instead of tilting rigidly with the head. Re-keys the ear pivots."""
    if d.kind == 'chi' or not tilt:
        return
    for piv in d.ears:
        r = piv.rotation_euler
        piv.rotation_euler = (r[0], r[1] - k * tilt, r[2])
        key(piv, f, 'rotation_euler')


# =============================================================================================== pose machinery
def _arm_quat(direction, prev=None):
    """Shoulder rotation pointing the arm (local -Z) along `direction` (pelvis space) with its local X kept toward
    the pelvis X (stable when the arm points along the pelvis Y or Z axes, unlike to_track_quat)."""
    z = -Vector(direction).normalized()
    x = Vector((1.0, 0.0, 0.0))
    x = (x - z * x.dot(z))
    if x.length < 1e-6:
        x = Vector((0.0, 1.0, 0.0)) - z * z.y
    x.normalize()
    y = z.cross(x)
    q = Matrix((x, y, z)).transposed().to_quaternion()
    if prev is not None and q.dot(prev) < 0:
        q.negate()
    return q


def _arm_dir(sx, fwd, out, up=0.0):
    """Unit arm direction in pelvis space: hanging down, swung forward by fwd (rad, toward -Y) and out by out (rad,
    away from the body), tipped by up."""
    v = Vector((sx * math.sin(out), -math.sin(fwd) * math.cos(out), -math.cos(fwd) * math.cos(out)))
    if up:
        v = Quaternion((1, 0, 0), up) @ v
    return v.normalized()


def _pel_basis(P):
    sx, sy, sz = P['scale']
    return Matrix.Translation((0, 0, P['pz'])) @ Euler(P['rot'], 'XYZ').to_matrix().to_4x4() @ \
        Matrix.Diagonal((sx, sy, sz, 1.0))


def _ear_off(d, f, back=0.0, flare=0.0, perk=0.0, swing=0.0, flutter=0.0):
    """Offsets for Piper's real ears (pivot axes: +x tips forward, +y spreads the +X ear out and the -X ear in,
    z turns the opening). With back = swing = flutter = 0 this is dh.ear_keys's chi formula."""
    out = []
    for k in (0, 1):
        sx = 1 if k == 0 else -1
        wig = 0.035 * math.sin(f * 0.37 + k) + 0.02 * math.sin(f * 0.91 + 2.0 * k)
        fl = flutter * math.sin(f * 2.3 + 1.7 * k)
        out.append((wig + 0.10 * perk - back + fl, sx * (0.22 * flare - 0.16 * perk) + swing + 0.4 * fl * sx,
                    sx * (-0.10 * perk)))
    return out


def _arm_angles(sx, v, ref_fwd=0.5):
    """(fwd, out) for a pelvis-space arm direction v (inverse of _arm_dir), fwd unwrapped near ref_fwd."""
    v = Vector(v).normalized()
    out = math.asin(clamp(sx * v.x, -1.0, 1.0))
    fwd = math.atan2(-v.y, -v.z)
    while fwd - ref_fwd > math.pi:
        fwd -= 2 * math.pi
    while fwd - ref_fwd < -math.pi:
        fwd += 2 * math.pi
    return fwd, out


def _blend(A, B, w):
    if w <= 0.0:
        return A
    if w >= 1.0:
        return B
    out = {}
    for k, a in A.items():
        b = B[k]
        if k in ('legs', 'ears', 'arms'):
            out[k] = [tuple(lerp(x, y, w) for x, y in zip(ta, tb)) for ta, tb in zip(a, b)]
        elif isinstance(a, tuple):
            out[k] = tuple(lerp(x, y, w) for x, y in zip(a, b))
        else:
            out[k] = lerp(a, b, w)
    return out


def _set_arms(d, arms):
    """arms: [(fwd, out, ext)] per arm (+X shoulder first): swing forward from hanging (rad; pi = straight along
    the pelvis +Z), out from the body (rad), stretch (root units)."""
    prev = getattr(d, '_cute_armq', [None, None])
    qs = []
    for k, (piv, (fwd, out, ext)) in enumerate(zip(d.arms, arms)):
        q = _arm_quat(_arm_dir(1 if k == 0 else -1, fwd, out), prev[k])
        piv.rotation_quaternion = q
        qs.append(q)
        if d.paws[k] is not None:
            e = clamp(ext, -0.03, 0.09)
            d.arm_meshes[k].scale = (1.0, 1.0, 1.0 + e / ARM_LEN)
            d.paws[k].location = (0.0, 0.0, -PAW_AT - e)
    d._cute_armq = qs


def _raise(d, P, which):
    d.pelvis.location = (0.0, 0.0, P['pz'])
    low, _ = lowest(d, which)
    if low < 0.0:
        P['pz'] += -low / _root_scale(d)
        d.pelvis.location = (0.0, 0.0, P['pz'])


def _apply(d, f, pos, heading, P, ground='legs', lift=0.0, arms_fn=None):
    """Set Piper's whole pose (root at pos/heading, pelvis, legs, neck, ears, tail, arms) and key it at frame f.
    ground='legs' raises the pelvis until the lowest blade or boot point clears the ice; 'all' checks every mesh
    (fur margins included). lift (root units) is added after the ground fix (stride bounce, hops). arms_fn(P), if
    given, aims the arms after the body is grounded (targets fixed in root space). Returns the pelvis world matrix
    (Piper's root scale included)."""
    d.root.location = (pos.x, pos.y, 0.0)
    d.root.rotation_euler = (0.0, 0.0, heading)
    d.pelvis.location = (0.0, 0.0, P['pz'])
    d.pelvis.rotation_euler = P['rot']
    d.pelvis.scale = P['scale']
    for leg, r in zip(d.legs, P['legs']):
        leg.rotation_euler = r
    d.neck.rotation_euler = P['neck']
    d.neck.location = P['neck_loc']
    for piv, r0, off in zip(d.ears, d.ear_rest, P['ears']):
        piv.rotation_euler = (r0[0] + off[0], r0[1] + off[1], r0[2] + off[2])
    d.tail.rotation_euler = P['tail']
    if arms_fn is None:
        _set_arms(d, P['arms'])
    if ground:
        _raise(d, P, ground if (arms_fn is None or ground == 'legs') else ('leg', 'ear', 'head', 'body'))
    if lift:
        P['pz'] += lift
        d.pelvis.location = (0.0, 0.0, P['pz'])
        if ground and lift < 0.0:
            _raise(d, P, ground)
    if arms_fn is not None:
        P['arms'] = arms_fn(P)
        _set_arms(d, P['arms'])
        if ground:
            _raise(d, P, 'all')
    d.pelvis.location = (0.0, 0.0, P['pz'])
    key(d.root, f, 'location', 'rotation_euler')
    key(d.pelvis, f, 'location', 'rotation_euler', 'scale')
    for leg in d.legs:
        key(leg, f, 'rotation_euler')
    key(d.neck, f, 'rotation_euler', 'location')
    for piv in d.ears:
        key(piv, f, 'rotation_euler')
    key(d.tail, f, 'rotation_euler')
    for k, piv in enumerate(d.arms):
        key(piv, f, 'rotation_quaternion')
        if d.paws[k] is not None:
            key(d.arm_meshes[k], f, 'scale')
            key(d.paws[k], f, 'location')
    d._cute_pose = P
    return _world_now(d.pelvis, {})


# =============================================================================================== 2. skating
def _phase(d, f, cadence):
    lf, ph = getattr(d, '_cute_f', None), getattr(d, '_cute_ph', None)
    if lf is None or ph is None or f <= lf:
        ph = 2 * math.pi * f / cadence
    else:
        ph += 2 * math.pi * (f - lf) / cadence
    d._cute_f, d._cute_ph = f, ph
    return ph


def _skate_pose(d, f, ph, speed, cadence, heading_rate, ex):
    """chi_skate's pose (no ground fix) and the lift it adds after the ground fix."""
    sk = clamp(speed / SKATE_V)
    scr = clamp((CALM - cadence) / (CALM - SCRAMBLE))
    amp = max(sk, 0.8 * scr)
    pitch = 0.20 * sk + 0.06 + 0.12 * scr * sk + ex.get('pitch', 0.0)
    roll = 0.07 * math.sin(ph) * amp * (1 + 0.5 * scr) + clamp(heading_rate * 6.0, -0.25, 0.25) + ex.get('roll', 0.0)
    twist = ex.get('twist', 0.0) + 0.10 * scr * amp * math.sin(ph)
    sq = ex.get('squash', 1.0)
    stance = ex.get('stance', 1.0)
    legs = []
    for k in (0, 1):
        sx = 1 if k == 0 else -1
        s_k = math.sin(ph + (0.0 if k == 0 else math.pi))
        push = max(0.0, s_k) * 0.42 * amp * stance * (1 - 0.45 * scr)
        run = 0.42 * scr * amp * s_k                      # the scramble: quick little fore-and-aft paddles
        plant = 0.12 * (1 - stance)
        legs.append((-pitch * 0.85 + 0.15 * push + run, -sx * (push + plant + 0.05 * scr), 0.0))
    yaw = ex.get('look', 0.0)
    neck = (-pitch * 0.7 + 0.05 * math.sin(ph * 2) * amp + ex.get('nod', 0.0), ex.get('tilt', 0.0),
            clamp(-twist * 0.65 + yaw, -1.0, 1.0))
    ears = _ear_off(d, f, back=0.16 * sk + 0.14 * scr + ex.get('ears_back', 0.0) + 0.06 * scr * math.sin(2 * ph),
                    flare=ex.get('flare', 0.0), perk=ex.get('perk', 0.0), swing=ex.get('ear_swing', 0.0),
                    flutter=0.05 * scr)
    wag_p = lerp(5.0, 3.6, scr)
    tail = (0.25 + ex.get('tail_up', 0.0), 0.0,
            (0.55 + 0.25 * scr) * (1.0 + ex.get('wag', 0.0)) * math.sin(2 * math.pi * f / wag_p))
    arms = []
    for k in (0, 1):
        sx = 1 if k == 0 else -1
        sw = -math.sin(ph + (0.0 if k == 0 else math.pi))          # opposite the leg on the same side
        a_amp = 0.55 * sk * (1 - scr) + 0.85 * scr * amp
        fwd = 0.28 + 0.10 * sk + a_amp * sw
        out = 0.30 + 0.18 * scr * abs(sw)
        arms.append((fwd, out, 0.0))
    P = dict(pz=PZ, rot=(pitch, roll, twist), scale=(1 / math.sqrt(sq), 1 / math.sqrt(sq), sq), legs=legs, neck=neck,
             neck_loc=_neck_rest(d), ears=ears, tail=tail, arms=arms)
    bounce = 0.0035 * (1 + math.sin(2 * ph)) * amp * (1 + 0.8 * scr)
    return P, bounce + ex.get('zhop', 0.0)


def chi_skate(d, f, pos, heading, heading_rate=0.0, speed=0.0, cadence=CALM, extra=None):
    """Piper skating as a player at frame f: root at pos (xy, world) and heading (0 faces -Y), heading_rate
    (rad/frame, she leans into turns), speed (m/s) and cadence = her stride period in frames (CALM 22 for easy
    skating, SCRAMBLE 13 for the scrambly little chase strides; it may change from frame to frame, the stride phase
    is integrated). extra takes spaniel_body's keys (look, nod, tilt, pitch, squash, twist, zhop, flare, stance)
    plus perk (ears forward), ears_back, ear_swing (both ears toward her left), roll, tail_up, wag.
    Keys root, pelvis, legs, neck (rotation and location), ears, tail, both arms (free, swinging opposite her legs;
    arm scale and paw position reset) every call; her blades and boots never go below the ice. Returns the pelvis world matrix
    (with her root scale, unlike spaniel_body's)."""
    ex = extra or {}
    pos = Vector((pos[0], pos[1]))
    ph = _phase(d, f, cadence)
    P, lift = _skate_pose(d, f, ph, speed, cadence, heading_rate, ex)
    # remembered for belly_slide's blend out of this pose
    d._cute_skate_args = (f, ph, speed, cadence, heading_rate, dict(ex))
    d._cute_prev = (f, pos.copy(), heading)
    return _apply(d, f, pos, heading, P, ground='legs', lift=lift)


# =============================================================================================== 3. belly slide
PITCH_FLAT = 1.50          # body pitch when flat on her belly (a touch chest-up)
TRAP_FWD = 0.395           # where the present sits ahead of her hips (root units), under her chin
NECK_LIFT = (0.0, 0.035, -0.020)   # neck pivot offset while flat (pelvis space: +y is up, -z back toward her chest)
PRESENT_H = 0.045 + 2 * 0.0016


def _slide_core(d, f, s, look, spd):
    """The dive / slide / scramble-up pose for s in 0..1 (before the blends with chi_skate's poses)."""
    # body pitch, height (pz before the ground fix), squash
    pitch = _curve([(0.0, 0.40), (0.05, 0.95), (0.11, 1.45), (0.15, PITCH_FLAT + 0.06), (0.21, PITCH_FLAT - 0.03),
                    (0.27, PITCH_FLAT), (0.80, PITCH_FLAT), (0.86, 1.10), (0.92, 0.55), (1.0, 0.06)], s)
    hop = _curve([(0.0, 0.0), (0.05, 0.050), (0.10, 0.045), (0.15, 0.0)], s) if s < 0.15 else 0.0
    pz = PZ + hop if s < 0.15 else PZ - 0.06            # the ground fix lays her belly on the ice
    sq_v = _curve([(0.0, 1.0), (0.13, 1.0), (0.16, 0.86), (0.20, 1.06), (0.25, 0.98), (0.30, 1.0), (1.0, 1.0)], s)
    # squash along the pelvis Y axis, which is vertical while she lies flat
    scale = (1 / math.sqrt(sq_v), sq_v, 1 / math.sqrt(sq_v))
    wob = 0.05 * math.sin(2 * math.pi * f / 7.0) * smooth(0.16, 0.25, s) * (1 - smooth(0.6, 0.8, s)) * clamp(spd / 0.5)
    rot = (pitch + 0.02 * math.sin(2 * math.pi * f / 5.0) * smooth(0.16, 0.3, s) * (1 - smooth(0.7, 0.8, s)), wob, 0.0)
    # legs: trailing straight back while flat (feet a little up, a happy flutter kick), paddling as she gets up
    kick = 0.10 * smooth(0.16, 0.24, s) * (1 - smooth(0.55, 0.75, s))
    paddle = smooth(0.80, 0.86, s) * (1 - smooth(0.94, 1.0, s))
    legs = []
    for k in (0, 1):
        sx = 1 if k == 0 else -1
        ph = 2 * math.pi * f / 4.0 + (0.0 if k == 0 else math.pi)
        x_flat = 0.10 + kick * math.sin(2 * math.pi * f / 5.0 + k * math.pi)
        x_up = -pitch * 0.85 + 0.55 * math.sin(ph) * paddle
        w = smooth(0.80, 0.95, s)
        x = lerp(x_flat, x_up, w) if s > 0.5 else lerp(-0.85 * 0.40, x_flat, smooth(0.0, 0.12, s))
        legs.append((x, -sx * lerp(0.05, 0.10, paddle), 0.0))
    # head: raised on her neck and looking ahead while flat (its world pitch held near level, a touch down at her
    # prize), looking up and ahead in the dive, back to chi_skate's neck as she rises
    head_w = _curve([(0.0, 0.0), (0.06, -0.14), (0.15, -0.06), (0.25, 0.05), (0.80, 0.05), (0.92, 0.0), (1.0, 0.0)], s)
    k_h = smooth(0.02, 0.12, s) * (1 - smooth(0.84, 1.0, s))
    neck = (lerp(-0.7 * pitch, head_w - pitch, k_h), 0.0, clamp(look, -0.8, 0.8))
    lift = smooth(0.04, 0.16, s) * (1 - smooth(0.80, 0.94, s))
    r0 = _neck_rest(d)
    neck_loc = tuple(r0[i] + NECK_LIFT[i] * lift for i in range(3))
    # ears streaming back while she flies and slides (with the speed), a flutter; a little shake as she gets up
    back = _curve([(0.0, 0.15), (0.07, 0.70), (0.15, 0.62), (0.80, 0.50), (0.90, 0.20), (1.0, 0.0)], s)
    back *= lerp(0.65, 1.0, clamp(spd / 0.8)) if 0.15 < s < 0.8 else 1.0
    ears = _ear_off(d, f, back=back, flare=_curve([(0.0, 0.0), (0.1, 0.25), (0.8, 0.15), (1.0, 0.0)], s),
                    flutter=0.07 * clamp(spd / 0.6) * smooth(0.04, 0.12, s) * (1 - smooth(0.78, 0.9, s))
                    + 0.08 * smooth(0.88, 0.94, s) * (1 - smooth(0.96, 1.0, s)))
    # tail up and wagging
    tail_x = _curve([(0.0, 0.25), (0.10, -0.6), (0.18, -1.15), (0.80, -1.15), (0.92, -0.3), (1.0, 0.25)], s)
    tail = (tail_x, 0.0, 0.7 * math.sin(2 * math.pi * f / 3.4))
    return dict(pz=pz, rot=rot, scale=scale, legs=legs, neck=neck, neck_loc=neck_loc, ears=ears, tail=tail,
                arms=None)


def _slide_arms(d, P, s, f):
    """Arm aims for the slide: reaching ahead in the dive, paws on the present's near top corners while flat,
    pushing on the ice as she gets up. Targets are set in root space and mapped into pelvis space."""
    inv = _pel_basis(P).inverted()
    pz = P['pz']
    out = []
    for k in (0, 1):
        sx = 1 if k == 0 else -1
        sh = SHOULDER.copy()
        sh.x *= sx
        # root-space targets (root units: -Y is forward, the ice at z = 0)
        reach = Vector((sx * 0.115, -0.47, 0.135))                          # superman: ahead, wide of her muzzle
        ptop = PRESENT_H / _root_scale(d)
        hold = Vector((sx * 0.060, -(TRAP_FWD - 0.052), ptop + 0.040))      # on the present's near top corners
        push = Vector((sx * 0.13, -0.20, 0.030))                            # palms on the ice under the shoulders
        t = _curve([(0.0, 0.0), (0.06, 1.0), (0.12, 1.0), (0.19, 0.0), (1.0, 0.0)], s)
        tgt = hold.lerp(reach, t) if s < 0.5 else hold.lerp(push, smooth(0.80, 0.88, s))
        local = inv @ tgt
        v = local - sh
        fwd, ang_out = _arm_angles(sx, v, ref_fwd=1.5)
        out.append((fwd, ang_out, v.length - PAW_AT))
    return out


def belly_slide(d, f, pos, heading, s, look=0.0):
    """Piper's dive and belly slide at frame f, for s = 0..1 over the move: 0-0.15 the dive (she pitches forward
    off her skates, arms reaching ahead, ears flying back), 0.15-0.8 flat on her belly sliding (body level, legs
    straight back, paws forward on the present, head up looking ahead (look = neck yaw), ears streaming back, tail
    up), 0.8-1 she scrambles back up onto her skates. At s = 0 the pose is chi_skate's with its last call's inputs
    and at s = 1 chi_skate's standing pose (speed 0, extra {}), so the film can switch on any frame. pos/heading
    are her root (the hips) as for chi_skate; drive pos along her slide (decelerating). Keys every channel
    chi_skate keys; nothing goes below the ice (fur margins included).
    Returns the world point where a trapped present (0.09 m box, 0.045 m tall) sits: under her chin, between her
    front paws, resting on the ice (z = its centre height), its sides square to her heading."""
    pos = Vector((pos[0], pos[1]))
    prev = getattr(d, '_cute_prev', None)
    spd = 0.0
    if prev is not None and 0 < f - prev[0] <= 2:
        spd = (pos - prev[1]).length / (f - prev[0]) * FPS
    d._cute_prev = (f, pos.copy(), heading)
    s = clamp(s)
    P = _slide_core(d, f, s, look, spd)
    # blends: out of chi_skate's pose (its last call's inputs, run on to this frame) and into her standing pose
    args = getattr(d, '_cute_skate_args', None) or (f, 0.0, 0.0, CALM, 0.0, {})
    f_s, ph_s, speed, cadence, hr, ex = args
    w_in = smooth(0.0, 0.10, s)
    w_out = smooth(0.88, 1.0, s)
    lift = 0.0
    A = B = None
    P['arms'] = [(0.0, 0.3, 0.0), (0.0, 0.3, 0.0)]          # placeholder: arms_fn aims them after the ground fix
    if w_in < 1.0:
        A, lift_a = _skate_pose(d, f, ph_s + 2 * math.pi * (f - f_s) / cadence, speed, cadence, hr, ex)
        lift = lift_a * (1 - w_in)
        P = _blend(A, P, w_in)
    if w_out > 0.0:
        B, _ = _skate_pose(d, f, 2 * math.pi * f / CALM, 0.0, CALM, 0.0, {})
        P = _blend(P, B, w_out)

    def arms_fn(Pf):
        arms = _slide_arms(d, Pf, s, f)
        if A is not None:
            arms = _blend({'arms': A['arms']}, {'arms': arms}, w_in)['arms']
        if B is not None:
            arms = _blend({'arms': arms}, {'arms': B['arms']}, w_out)['arms']
        return arms
    d._cute_f, d._cute_ph = f, 2 * math.pi * f / CALM       # chi_skate resumes from a fresh stride
    _apply(d, f, pos, heading, P, ground='all', lift=lift, arms_fn=arms_fn)
    root = Matrix.Translation((pos.x, pos.y, 0.0)) @ Matrix.Rotation(heading, 4, 'Z')
    sc = _root_scale(d)
    p = root @ Vector((0.0, -TRAP_FWD * sc, 0.0))
    return Vector((p.x, p.y, dh.Z_PUCK))


# =============================================================================================== 5. cross eyes
CROSS_IN, CROSS_DOWN = math.radians(21.0), math.radians(13.0)    # eyeball turn at amount 1 (in, down)


def _eye_parts(d):
    out = []
    for k, e in enumerate(d.eyes):
        piv = e.parent
        cor = [c for c in piv.children if '_cornea' in c.name]
        out.append((k, e, piv, cor))
    return out


def cross_eyes(d, keys, inward=CROSS_IN, down=CROSS_DOWN):
    """Key Piper's eyeballs (and their corneas) turning inward and down toward the top of her nose, where the
    snowflake lands: keys = [(frame, amount 0..1), ...] (0 = her normal gaze). The full turn follows the true
    direction from each eye to the nose, limited to `inward` / `down` (21 and 13 degrees), which keeps the pupils
    inside the openings. The lids are untouched."""
    nose, spot, _ = _nose(d)
    for k, e, piv, cor in _eye_parts(d):
        sx = 1 if k == 0 else -1
        c = Vector(piv.location)
        v = piv.rotation_quaternion.inverted() @ (spot - c)        # the spot in the eye's own frame (-Y = gaze)
        yaw_true = math.atan2(v.x, -v.y)                           # + toward the eye's +X
        pitch_true = math.atan2(-v.z, math.hypot(v.x, v.y))        # + down
        yaw = math.copysign(min(abs(yaw_true), inward), yaw_true)
        pit = min(max(pitch_true, 0.0), down)
        q_full = Quaternion((0, 0, 1), yaw) @ Quaternion((1, 0, 0), pit)      # +x pitch turns -Y (the gaze) down
        for ob in [e] + cor:
            ob.rotation_mode = 'QUATERNION'
            for fr, a in keys:
                ob.rotation_quaternion = Quaternion().slerp(q_full, clamp(a))
                ob.keyframe_insert('rotation_quaternion', frame=fr)
        print(f'[cute] cross_eyes eye {sx:+d}: true turn in {math.degrees(yaw_true):.1f} down '
              f'{math.degrees(pitch_true):.1f} deg -> used {math.degrees(yaw):.1f} / {math.degrees(pit):.1f}',
              flush=True)


def cross_keys(f_in, f_out, ramp=3.0):
    """A cross-eyed beat: eyes in by f_in (over `ramp` frames), a little focusing wobble, back out after f_out."""
    ks = [(f_in - ramp, 0.0), (f_in, 1.0)]
    f = f_in + 2.0
    k = 0
    while f < f_out - 1.0:
        ks.append((f, 0.90 if k % 2 == 0 else 1.0))
        f += 2.5
        k += 1
    ks += [(f_out, 1.0), (f_out + ramp, 0.0)]
    return ks


# =============================================================================================== 6. snowflake
def _mat_flake():
    m = bpy.data.materials.get('CuteFlake')
    if m is not None:
        return m
    m, nt, out = bh.new_material('CuteFlake')
    p = bh.principled(nt, {'Base Color': (0.93, 0.96, 1.0, 1), 'Roughness': 0.10, 'Coat Weight': 1.0,
                           'Coat Roughness': 0.02, 'Specular IOR Level': 0.8, 'Transmission Weight': 0.15,
                           'Emission Color': (0.86, 0.93, 1.0, 1), 'Emission Strength': 1.5})
    vor = nt.nodes.new('ShaderNodeTexVoronoi')               # glittery facets
    vor.inputs['Scale'].default_value = 1800.0
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])
    bp = bh.bump_from(nt, vor.outputs['Distance'], 0.35, 0.0002)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(bp.outputs['Normal'], p.inputs['Coat Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def _flake_mesh(name, R=0.0045, T=0.00034, seed=5):
    """A six-pointed dendrite snowflake in the XY plane: a hexagonal centre, six arms with three pairs of side
    branches at 60 degrees and little plate tips; each bar is rolled a few degrees so the facets glint in turn."""
    rng = random.Random(seed)
    bm = bmesh.new()

    def bar(p0, p1, w):
        v = p1 - p0
        g = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(v.length + w * 0.6, w, T), verts=g['verts'])
        m = Matrix.Translation((p0 + p1) / 2) @ Matrix.Rotation(math.atan2(v.y, v.x), 4, 'Z') @ \
            Matrix.Rotation(rng.uniform(-0.14, 0.14), 4, 'X')
        bmesh.ops.transform(bm, matrix=m, verts=g['verts'])

    def hexplate(c, r, rot):
        g = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=r, radius2=r, depth=T * 1.2)
        m = Matrix.Translation(c) @ Matrix.Rotation(rot, 4, 'Z') @ Matrix.Rotation(rng.uniform(-0.1, 0.1), 4, 'Y')
        bmesh.ops.transform(bm, matrix=m, verts=g['verts'])

    hexplate(Vector((0, 0, 0)), 0.27 * R, 0.0)
    for k in range(6):
        a = k * math.pi / 3
        dv = Vector((math.cos(a), math.sin(a), 0.0))
        bar(dv * 0.12 * R, dv * 0.90 * R, 0.17 * R)
        for u, lb in ((0.44, 0.36), (0.70, 0.24)):
            base = dv * u * R
            for sg in (1, -1):
                bd = Vector((math.cos(a + sg * math.pi / 3), math.sin(a + sg * math.pi / 3), 0.0))
                bar(base, base + bd * lb * R, 0.12 * R)
        hexplate(dv * 0.92 * R, 0.13 * R, a)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


class Flake:
    pass


def snowflake(M, d, f_start, f_land, f_gone, size=0.0090):
    """One six-pointed snowflake (`size` m across, sparkly white with a faint emission). It drifts down with a
    gentle sway from above Piper's head (0.0105 m per frame of fall, 0.12-0.30 m), homing onto her nose over the last
    frames, lands on the front-top edge of her nose leather at f_land (lying on it, facing up and forward), rides
    there as her head moves, and at f_gone is blown up and away in front of her face, tumbling, shrinking to nothing
    from f_gone + 9 to f_gone + 16. Use f_gone = the sneeze's burst frame + 1.

    How it sticks: an empty 'CuteFlakeAnchor' is parented to her nose at the landing spot; the flake object has
    Copy Location + Copy Rotation constraints to it whose influence is keyed 1 from f_land to f_gone (switching
    between frames). The fall and blow-off are world-space keys computed from Piper's keyed animation, so the
    film MUST call cute.finalize(d) after all of Piper's keys. Returns the Flake handle."""
    nose, spot, nrm = _nose(d)
    sc = _root_scale(d)
    anchor = bh.empty('CuteFlakeAnchor', nose, spot + nrm * (0.00024 / sc))
    anchor.empty_display_size = 0.01
    anchor.rotation_mode = 'QUATERNION'
    anchor.rotation_quaternion = nrm.to_track_quat('Z', 'Y') @ Quaternion((0, 0, 1), 0.35)
    anchor.scale = (1 / sc, 1 / sc, 1 / sc)
    me = _flake_mesh('CuteFlake', R=size / 2)
    ob = bh.mesh_obj('CuteFlake', me, _mat_flake(), smooth_shade=False)
    ob.rotation_mode = 'QUATERNION'
    ob.visible_shadow = False
    cl = ob.constraints.new('COPY_LOCATION')
    cl.target = anchor
    cr = ob.constraints.new('COPY_ROTATION')
    cr.target = anchor
    for c in (cl, cr):                       # constant keys: each value holds until the next key
        for fr, v in ((f_start - 2, 0.0), (f_land - 0.5, 1.0), (f_gone - 0.5, 0.0)):
            c.influence = v
            c.keyframe_insert('influence', frame=fr)
    _set_interp(ob, 'constraints', 'CONSTANT')
    fl = Flake()
    fl.ob, fl.anchor, fl.d = ob, anchor, d
    fl.f_start, fl.f_land, fl.f_gone = f_start, f_land, f_gone
    d.__dict__.setdefault('_cute_pending', []).append(('flake', fl))
    return fl


def _finalize_flake(fl):
    d, ob, an = fl.d, fl.ob, fl.anchor
    if ob.animation_data and ob.animation_data.action:
        for fc in list(bh.fcurves_of(ob)):
            if fc.data_path in ('location', 'rotation_quaternion', 'scale'):
                fc.keyframe_points.clear()
    A_land = world_at(an, fl.f_land)
    p_land = A_land.translation
    n = max(4, int(round(fl.f_land - fl.f_start)))
    H = clamp(0.0105 * n, 0.12, 0.30)
    rng = random.Random(11)
    ph1, ph2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
    prev_q = None
    for i in range(n + 1):
        f = fl.f_start + i
        u = i / n
        # world drift toward where the nose will be at landing, homing onto the moving nose over the last frames
        A_f = world_at(an, min(f, fl.f_land))
        home = smoother(0.55, 1.0, u)
        base = p_land.lerp(A_f.translation, home)
        h = H * (1 - u) ** 1.25
        sway = (1 - u) ** 0.8
        off = Vector((0.020 * math.sin(2 * math.pi * f / 22.0 + ph1) * sway,
                      0.010 * math.cos(2 * math.pi * f / 17.0 + ph2) * sway, h))
        ob.location = base + off
        tumble = Quaternion((1, 0, 0), 0.9 * math.sin(2 * math.pi * f / 19.0 + ph2) * sway) @ \
            Quaternion((0, 0, 1), 0.09 * f) @ Quaternion((0, 1, 0), 0.5 * math.sin(2 * math.pi * f / 13.0) * sway)
        q = tumble.slerp(_rotq(A_f), smoother(0.5, 1.0, u)) if u > 0 else tumble
        if prev_q is not None and q.dot(prev_q) < 0:
            q.negate()
        prev_q = q
        ob.rotation_quaternion = q
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_quaternion', frame=f)
    # while it rides on her nose the constraints place it; keep the own keys put there too (clean switch)
    A_gone = world_at(an, fl.f_gone)
    p0, q0 = A_gone.translation, _rotq(A_gone)
    for fr in (fl.f_land + 1, fl.f_gone - 1):
        A = world_at(an, fr)
        q = _rotq(A)
        if q.dot(prev_q) < 0:
            q.negate()
        prev_q = q
        ob.location, ob.rotation_quaternion = A.translation, q
        ob.keyframe_insert('location', frame=fr)
        ob.keyframe_insert('rotation_quaternion', frame=fr)
    if q0.dot(prev_q) < 0:
        q0.negate()
    # blown off: up and forward past her face (the sneeze), a little to the side, tumbling, slowing in the air,
    # then shrinking away
    fwd = world_at(d.head, fl.f_gone).to_3x3() @ Vector((0.0, -1.0, 0.0))
    fwd.z = 0.0
    fwd = fwd.normalized() if fwd.length > 1e-6 else Vector((0, -1, 0))
    side = Vector((-fwd.y, fwd.x, 0.0))
    v0 = fwd * 0.75 + Vector((0, 0, 1.05)) + side * 0.25
    for i in range(0, 17):
        f = fl.f_gone + i
        t = i / FPS
        k = 4.0
        trav = v0 * ((1 - math.exp(-k * t)) / k)
        ob.location = p0 + trav + Vector((0, 0, -0.15 * t * t)) + side * 0.012 * math.sin(i * 0.9)
        q = q0 @ Quaternion(Vector((0.6, 0.3, 0.75)).normalized(), 2.6 * i * (1 - 0.03 * i))
        if q.dot(prev_q) < 0:
            q.negate()
        prev_q = q
        ob.rotation_quaternion = q
        s_ = 1.0 - smooth(9, 16, i)
        ob.scale = (s_, s_, s_)
        ob.keyframe_insert('location', frame=f)
        ob.keyframe_insert('rotation_quaternion', frame=f)
        ob.keyframe_insert('scale', frame=f)
    ob.scale = (1, 1, 1)
    ob.keyframe_insert('scale', frame=fl.f_gone - 1)
    for fr, s_ in ((fl.f_start - 1, 0.0), (fl.f_start - 0.5, 1.0)):     # hidden until it starts to fall
        ob.scale = (s_, s_, s_)
        ob.keyframe_insert('scale', frame=fr)
    _set_interp(ob, 'scale', 'LINEAR')
    print(f'[cute] flake: falls {fl.f_start}-{fl.f_land} from {H:.2f} m, lands at '
          f'{tuple(round(c, 4) for c in p_land)}, blown off at {fl.f_gone}', flush=True)


# =============================================================================================== 7. sneeze
def _mat_mist(name, alpha, emit):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m, nt, out = bh.new_material(name)
    p = bh.principled(nt, {'Base Color': (0.92, 0.95, 1.0, 1), 'Roughness': 0.45, 'Alpha': alpha,
                           'Emission Color': (0.90, 0.95, 1.0, 1), 'Emission Strength': emit,
                           'Subsurface Weight': 0.3, 'Subsurface Radius': (1.0, 1.0, 1.0), 'Subsurface Scale': 0.002})
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


class Sneeze:
    """sneeze(d, f0)'s result: extra(f) offsets to merge into chi_skate's extra (cute.merge), lid_keys for
    dh.lin_keys_all, window = (first, last) frame the lid keys cover, puff = the mist burst object."""

    def __init__(self, d, f0):
        self.d, self.f0 = d, f0
        self.window = (f0 - 9, f0 + 11)
        u = f0
        # (frame offset from the burst, value) keys for each offset channel
        self._k = {
            'nod': [(-9, 0.0), (-6.5, -0.13), (-5.0, -0.07), (-3.2, -0.20), (-0.6, -0.34), (0.0, -0.30),
                    (1.0, 0.22), (2.0, 0.29), (3.4, 0.07), (5.0, -0.05), (7.0, 0.03), (9.5, 0.0)],
            'pitch': [(-9, 0.0), (-6.5, -0.04), (-5, -0.02), (-0.6, -0.12), (0.0, -0.11), (1.0, 0.08), (2.0, 0.11),
                      (4.0, 0.03), (6.0, -0.02), (8.0, 0.0)],
            'squash': [(-9, 1.0), (-6.5, 1.03), (-5, 1.01), (-0.6, 1.07), (0.0, 1.06), (1.0, 0.92), (2.0, 0.86),
                       (3.5, 1.05), (5.0, 0.98), (6.5, 1.0)],
            'zhop': [(-9, 0.0), (-6.5, 0.004), (-5, 0.002), (-0.6, 0.012), (0.0, 0.011), (1.0, 0.0), (2.0, -0.008),
                     (3.5, 0.004), (5.0, 0.0)],
            'perk': [(-9, 0.0), (-3, 0.0), (0.0, -0.6), (1.0, 0.6), (2.0, 1.4), (3.5, 0.5), (5.0, 0.0)],
            'ears_back': [(-9, 0.0), (-6.5, 0.12), (-5, 0.06), (-0.6, 0.30), (0.0, 0.32), (1.0, 0.0)],
            'flare': [(-9, 0.0), (0.5, 0.0), (2.0, 0.55), (4.0, 0.15), (6.0, 0.0)],
            'tilt': [(-9, 0.0), (-6.5, 0.05), (-3.2, -0.04), (-0.6, 0.06), (0.0, 0.06), (2.0, 0.0)],
        }
        self.puff = _build_puff(d, f0)
        self.lid_keys = [(u - 9, LID_OPEN), (u - 7, -0.45), (u - 5.5, -0.80), (u - 3.5, -0.15), (u - 1.3, LID_SHUT),
                         (u + 3.0, LID_SHUT), (u + 4.6, -0.40), (u + 6.5, -1.22), (u + 8.0, -0.95), (u + 9.0, LID_SHUT),
                         (u + 9.8, LID_SHUT), (u + 11.0, LID_OPEN)]

    def extra(self, f):
        u = f - self.f0
        if u < -9 or u > 16:
            return {}
        ex = {k: _curve(v, u) for k, v in self._k.items()}
        # the head shake after the burst: a few quick decaying yaws with some roll, ears whipping behind them
        if u > 2.0:
            tt = u - 2.0
            env = math.exp(-tt / 3.2) * smooth(0.0, 0.8, tt) * (1 - smooth(10.0, 14.0, tt))
            w = 2 * math.pi * tt / 3.4
            ex['look'] = 0.30 * env * math.sin(w)
            ex['tilt'] = ex.get('tilt', 0.0) + 0.16 * env * math.sin(w + 0.6)
            ex['ear_swing'] = -0.45 * env * math.sin(w - 0.9)
        return ex


def _build_puff(d, f0):
    """The sneeze's puff: 160 fine mist droplets and 12 faint soft clouds shot from her nostrils, fanning out and up,
    slowing and gone in about 8 frames (geometry nodes; its Time input is keyed for frames f0-3..f0+17). finalize()
    places it in front of her nostrils as the burst leaves them (f0 + 0.5) and aims it level along her face."""
    ob, mod, ng, tid = bh.gn_object('CuteSneezePuff')
    g = bh.G(ng)
    t = g.time()

    def burst(n, seed, vlo, vhi, size_lo, size_hi, life, grow, mat, k_drag):
        vel = g.rand(vlo, vhi, seed, vec=True)
        vx, vy, vz = g.sep(vel)
        delay = g.rand(0.0, 0.03, seed + 1)
        tau = g.m('MAXIMUM', g.m('SUBTRACT', t, delay), 0.0)
        drag = g.m('DIVIDE', g.m('SUBTRACT', 1.0, g.m('EXPONENT', g.m('MULTIPLY', tau, -k_drag))), k_drag)
        x = g.m('MULTIPLY', vx, drag)
        y = g.m('MULTIPLY', vy, drag)
        z = g.m('ADD', g.m('MULTIPLY', vz, drag), g.m('MULTIPLY', tau, 0.06))
        alive = g.m('MULTIPLY', g.m('GREATER_THAN', t, delay), g.m('LESS_THAN', tau, life))
        sz = g.m('MULTIPLY', g.rand(size_lo, size_hi, seed + 2), alive)
        sz = g.m('MULTIPLY', sz, g.m('ADD', 0.45, g.m('MULTIPLY', g.m('MINIMUM', g.m('DIVIDE', tau, 0.12), 1.0), grow)))
        sz = g.m('MULTIPLY', sz, g.m('SUBTRACT', 1.0, g.m('POWER', g.m('DIVIDE', tau, life), 2.0)))
        pts = g.points(n, g.comb(x, y, z))
        return g.instance(pts, g.ico(2, mat), sz)

    drops = burst(160, 31, Vector((-0.60, -1.40, -0.12)), Vector((0.60, -0.50, 0.60)), 0.00045, 0.0011, 0.22, 0.4,
                  _mat_mist('CuteMist', 1.0, 0.8), 7.5)
    soft = burst(12, 41, Vector((-0.25, -0.55, 0.0)), Vector((0.25, -0.20, 0.30)), 0.0018, 0.0032, 0.26, 2.0,
                 _mat_mist('CuteMistSoft', 0.08, 0.25), 6.0)
    jg = g.N.new('GeometryNodeJoinGeometry')
    g.L.new(drops, jg.inputs['Geometry'])
    g.L.new(soft, jg.inputs['Geometry'])
    g.out(jg.outputs['Geometry'])
    inp = getattr(mod.properties.inputs, tid) if hasattr(mod, 'properties') else None
    for f in range(int(f0) - 3, int(f0) + 18):
        v = (f - (f0 + 0.5)) / FPS if f >= f0 else -1.0
        if inp is not None:
            inp.value = v
            inp.keyframe_insert('value', frame=f)
        else:
            mod[tid] = v
            mod.keyframe_insert(f'["{tid}"]', frame=f)
    ob.rotation_mode = 'QUATERNION'
    d.__dict__.setdefault('_cute_pending', []).append(('puff', (ob, f0)))
    return ob


def sneeze(d, f0):
    """A big sneeze with its burst at frame f0: about 8 frames of wind-up (head tips back in two "ah"s, eyes squeeze
    shut, a little inhale lift and stretch), the burst over 2 frames (head snaps forward and down, ears flop forward,
    body squashes; a puff of mist from her nose), then recovery with a quick decaying head shake.
    Returns a Sneeze: merge sn.extra(f) into chi_skate's extra every frame (cute.merge), put sn.lid_keys into the
    film's lid keys (the film's own lid keys must stay outside sn.window), and call cute.finalize(d) at the end
    (it places the puff at her nose). Then key the blep (blep_keys) after the shake, f0 + 8 or later."""
    return Sneeze(d, f0)


def _finalize_puff(d, ob, f0):
    nose, spot, _ = _nose(d)
    Ah = world_at(d.head, f0 + 0.5)                         # (mid-snap, as the burst leaves her nose)
    p = Ah @ Vector((0.0, -0.176, -0.055))                  # just in front of her nostrils (head-local)
    fwd = (Ah.to_3x3() @ Vector((0.0, -1.0, 0.0))).normalized()
    h = Vector((fwd.x, fwd.y, 0.0)).normalized()             # level and forward: the head snaps down, the puff
    fwd = (h + Vector((0.0, 0.0, -0.06))).normalized()       # still shoots out in front of her (not into her chest)
    up = Vector((0.0, 0.0, 1.0))
    side = fwd.cross(up).normalized()
    up = side.cross(fwd).normalized()
    ob.location = p
    ob.rotation_quaternion = Matrix((-side, -fwd, up)).transposed().to_quaternion()
    print(f'[cute] sneeze puff at {tuple(round(c, 4) for c in p)} aimed {tuple(round(c, 3) for c in fwd)}',
          flush=True)


def blep_keys(d, f, f_off=None):
    """Key the little tongue blep: out over about 3 frames from f (a small overshoot), held; back in from f_off."""
    if d.blep is None:
        return
    ks = [(f - 0.2, bh.ZERO), (f + 2.0, (1.1, 1.1, 1.25)), (f + 3.6, bh.ONE)]
    if f_off is not None:
        ks += [(f_off, bh.ONE), (f_off + 2.5, bh.ZERO)]
    bh.lin_keys(d.blep, 'scale', ks)


# =============================================================================================== finalize
def finalize(d):
    """World-space keys that depend on Piper's finished animation: the snowflake's fall and blow-off and the
    sneeze puff's position. Call once, after every key on Piper (body, head, lids) is in. Safe to call again."""
    for kind, item in getattr(d, '_cute_pending', []):
        if kind == 'flake':
            _finalize_flake(item)
        elif kind == 'puff':
            _finalize_puff(d, *item)
