"""Polar bear hockey: the intro film for andysottiaux.com/wishlist.

Two plush polar bears play hockey on a frozen pond at night. The puck is a tiny present wrapped in the
wish list page's own paper. The shooter's slapshot sends it into the lens in slow motion until its
paper fills the frame, and the page takes over from there.

    blender -b --factory-startup -P bear_hockey.py -- --bh-aspect portrait --bh-scale 50 \
        --bh-samples 48 --bh-frames 100,140 --bh-out renders/proof

--bh-frames takes "all", a list "1,40,90" or ranges "1-90". Frames go to <out>/f####.png.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))


def _args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    d, i = {}, 0
    while i < len(a):
        if a[i].startswith('--bh-'):
            key = a[i][5:]
            if i + 1 < len(a) and not a[i + 1].startswith('--'):
                d[key] = a[i + 1]
                i += 2
                continue
            d[key] = '1'
        i += 1
    return d


A = _args()
ASPECT = A.get('aspect', 'portrait')
PORTRAIT = ASPECT == 'portrait'
SCALE = int(A.get('scale', '50'))
SAMPLES = int(A.get('samples', '48'))
FRAMES = A.get('frames', '100')
OUT = os.path.abspath(os.path.join(HERE, A.get('out', 'renders/proof')))
LOOK = A.get('look', 'AgX - Base Contrast')
EXPOSURE = float(A.get('exposure', '0.0'))
SAVE_BLEND = A.get('blend')
NO_RENDER = A.get('norender') == '1'
FPS, F_END = 30, 180
TEX = os.path.join(HERE, 'tex')

# ----------------------------------------------------------------------------------------------- timeline
F_DEKE = 42          # shooter shows the present to the defender
F_CUT = 51           # ...and pulls it back as the defender pokes
F_SPIN = (56, 74)    # defender whiffs and spins out
F_PLOP = 78          # defender lands on its bottom
F_STOP = 97          # shooter stops in front of the lens
F_WIND = (101, 118)  # wind-up
F_HIT = 122          # stick meets the present
F_SLOW = (126, 140)  # time slows to 0.3x
F_ARRIVE = 168       # the present's paper fills the frame
END_LIGHT = float(A.get('endlight', '2.2'))
SLOW_RATE = 0.3


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0)) if e1 != e0 else float(x >= e1)
    return t * t * (3 - 2 * t)


def smoother(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0))
    return t * t * t * (t * (t * 6 - 15) + 10)


def lerp(a, b, t):
    return a + (b - a) * t


def warp(f):
    """Story time: real time until F_SLOW, then easing into slow motion."""
    a, b = F_SLOW
    if f <= a:
        return float(f)
    # integral of rate(f) = 1 - (1 - SLOW_RATE) * smooth(a, b, f), numerically
    steps = 64
    hi = min(f, b)
    total, prev = 0.0, a
    for k in range(1, steps + 1):
        x = a + (hi - a) * k / steps
        mid = 0.5 * (prev + x)
        total += (x - prev) * (1 - (1 - SLOW_RATE) * smooth(a, b, mid))
        prev = x
    t = a + total
    if f > b:
        t += (f - b) * SLOW_RATE
    return t


def real_frame(story):
    """The (fractional) real frame at which story time reaches `story`."""
    lo, hi = 1.0, float(F_END) + 40
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if warp(mid) < story:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# ----------------------------------------------------------------------------------------------- helpers
def srgb(h, a=1.0):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = (lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return (f(c[0]), f(c[1]), f(c[2]), a)


def sock(coll, ident):
    for s in coll:
        if s.identifier == ident:
            return s
    raise KeyError(ident)


def link_obj(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def empty(name, parent=None, loc=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    ob.empty_display_size = 0.05
    link_obj(ob)
    if parent:
        ob.parent = parent
    ob.location = loc
    return ob


def mesh_obj(name, me, mat=None, parent=None, loc=(0, 0, 0), smooth_shade=True, mats=None):
    ob = bpy.data.objects.new(name, me)
    link_obj(ob)
    for m in (mats or ([mat] if mat else [])):
        ob.data.materials.append(m)
    if smooth_shade:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    if parent:
        ob.parent = parent
    ob.location = loc
    return ob


def bm_to_mesh(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def bm_sphere(seg=40, rings=20):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    return bm


def ellipsoid(name, radii, loc, mat, parent=None, rot=None, seg=40, rings=20):
    bm = bm_sphere(seg, rings)
    m = Matrix.Diagonal((radii[0], radii[1], radii[2], 1.0))
    if rot is not None:
        m = rot.to_matrix().to_4x4() @ m
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return mesh_obj(name, bm_to_mesh(name, bm), mat, parent, loc)


def capsule(name, radius, length, mat, parent=None, loc=(0, 0, 0), seg=32, rings=16):
    """Along local -Z from the origin: top cap centred at 0, bottom cap at -length."""
    bm = bm_sphere(seg, rings)
    for v in bm.verts:
        v.co *= radius
        if v.co.z < 0:
            v.co.z -= length
    return mesh_obj(name, bm_to_mesh(name, bm), mat, parent, loc)


def box(name, size, mat, parent=None, loc=(0, 0, 0), bevel=0.0, segs=3):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=segs, affect='EDGES', profile=0.5)
    return mesh_obj(name, bm_to_mesh(name, bm), mat, parent, loc, smooth_shade=bevel > 0)


def torus(name, major, minor, mat, parent=None, loc=(0, 0, 0), seg=64, ring=20, zscale=1.0):
    bm = bmesh.new()
    rows = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        c, s = math.cos(a), math.sin(a)
        row = []
        for j in range(ring):
            b = 2 * math.pi * j / ring
            r = major + minor * math.cos(b)
            row.append(bm.verts.new((r * c, r * s, minor * math.sin(b) * zscale)))
        rows.append(row)
    for i in range(seg):
        for j in range(ring):
            bm.faces.new((rows[i][j], rows[(i + 1) % seg][j], rows[(i + 1) % seg][(j + 1) % ring],
                          rows[i][(j + 1) % ring]))
    return mesh_obj(name, bm_to_mesh(name, bm), mat, parent, loc)


def cone(name, r1, r2, depth, mat, parent=None, loc=(0, 0, 0), seg=48):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r1, radius2=r2, depth=depth)
    bmesh.ops.translate(bm, vec=(0, 0, depth / 2), verts=bm.verts)   # base at z = 0
    return mesh_obj(name, bm_to_mesh(name, bm), mat, parent, loc)


def tube_path(name, pts, radius, mat, parent, loc, rot):
    """A thin tube through pts (a drawn line: smile, closed eye), placed at loc with quaternion rot."""
    bm = bmesh.new()
    for a, c in zip(pts, pts[1:]):
        g = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=radius, radius2=radius,
                                  depth=(c - a).length + 0.002)
        mid = (a + c) / 2
        r = (c - a).normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=Matrix.Translation(mid) @ r, verts=g['verts'])
    ob = mesh_obj(name, bm_to_mesh(name, bm), mat, parent, loc)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = rot
    return ob


def puffy_star(name, r_out, r_in, depth, mat, parent=None, loc=(0, 0, 0)):
    """A chunky five-point star, faceted like a gem, facing local +Z."""
    bm = bmesh.new()
    top, bot = [], []
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        r = r_out if k % 2 == 0 else r_in
        top.append(bm.verts.new((r * math.cos(a), r * math.sin(a), depth * 0.22)))
        bot.append(bm.verts.new((r * math.cos(a), r * math.sin(a), -depth * 0.22)))
    ct, cb = bm.verts.new((0, 0, depth)), bm.verts.new((0, 0, -depth))
    for k in range(10):
        j = (k + 1) % 10
        bm.faces.new((ct, top[k], top[j]))
        bm.faces.new((cb, bot[j], bot[k]))
        bm.faces.new((top[k], bot[k], bot[j], top[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, bm_to_mesh(name, bm), mat, parent, loc, smooth_shade=False)


K_MB = 0.5748   # isolated metaball surface radius per unit radius (stiffness 2, threshold 0.6), measured


def metaball_mesh(name, elems, res=0.005):
    mb = bpy.data.metaballs.new(name + 'MB')
    mb.resolution = res
    mb.render_resolution = res
    mb.threshold = 0.6
    for kind, co, radii, stiff in elems:
        if kind == 'E':
            e = mb.elements.new(type='ELLIPSOID')
            r = max(radii)
            e.radius = r / K_MB
            e.size_x, e.size_y, e.size_z = radii[0] / r, radii[1] / r, radii[2] / r
        else:
            e = mb.elements.new(type='BALL')
            e.radius = radii / K_MB
        e.co = co
        e.stiffness = stiff
    ob = link_obj(bpy.data.objects.new(name + 'MBO', mb))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.metaballs.remove(mb)
    me.name = name
    return me


# ----------------------------------------------------------------------------------------------- materials
def new_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, nt, out


def principled(nt, values):
    p = nt.nodes.new('ShaderNodeBsdfPrincipled')
    for k, v in values.items():
        p.inputs[k].default_value = v
    return p


def simple_mat(name, values):
    m, nt, out = new_material(name)
    p = principled(nt, values)
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def noise_node(nt, scale, detail=2.0, coord='Object', roughness=0.5):
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = detail
    nz.inputs['Roughness'].default_value = roughness
    nt.links.new(tc.outputs[coord], nz.inputs['Vector'])
    return nz


def bump_from(nt, height_socket, strength, distance, normal_in=None):
    bp = nt.nodes.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = strength
    bp.inputs['Distance'].default_value = distance
    nt.links.new(height_socket, bp.inputs['Height'])
    if normal_in is not None:
        nt.links.new(normal_in, bp.inputs['Normal'])
    return bp


def math_node(nt, op, a, b=None):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs['Value']


def mix_color(nt, fac, a, b):
    mx = nt.nodes.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    if isinstance(fac, (int, float)):
        sock(mx.inputs, 'Factor_Float').default_value = fac
    else:
        nt.links.new(fac, sock(mx.inputs, 'Factor_Float'))
    for ident, v in (('A_Color', a), ('B_Color', b)):
        if isinstance(v, tuple):
            sock(mx.inputs, ident).default_value = v
        else:
            nt.links.new(v, sock(mx.inputs, ident))
    return sock(mx.outputs, 'Result_Color')


FUR = srgb('#f1eee7')


def mat_fur(name, cheeks=None):
    m, nt, out = new_material(name)
    p = principled(nt, {'Base Color': FUR, 'Roughness': 0.62, 'Subsurface Weight': 0.55,
                        'Subsurface Radius': (1.0, 0.82, 0.68), 'Subsurface Scale': 0.02,
                        'Sheen Weight': 0.75, 'Sheen Roughness': 0.38, 'Specular IOR Level': 0.3})
    fine = noise_node(nt, 420.0, 2.0)
    coarse = noise_node(nt, 38.0, 3.0)
    h = math_node(nt, 'ADD', fine.outputs['Fac'], math_node(nt, 'MULTIPLY', coarse.outputs['Fac'], 0.6))
    bp = bump_from(nt, h, 0.12, 0.0015)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    if cheeks:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        mask = None
        for c in cheeks:
            vm = nt.nodes.new('ShaderNodeVectorMath')
            vm.operation = 'DISTANCE'
            nt.links.new(tc.outputs['Object'], vm.inputs[0])
            vm.inputs[1].default_value = c
            mr = nt.nodes.new('ShaderNodeMapRange')
            mr.interpolation_type = 'SMOOTHSTEP'
            mr.inputs['From Min'].default_value = 0.004
            mr.inputs['From Max'].default_value = 0.040
            mr.inputs['To Min'].default_value = 1.0
            mr.inputs['To Max'].default_value = 0.0
            nt.links.new(vm.outputs['Value'], mr.inputs['Value'])
            mask = mr.outputs['Result'] if mask is None else math_node(nt, 'MAXIMUM', mask, mr.outputs['Result'])
        col = mix_color(nt, math_node(nt, 'MULTIPLY', mask, 0.95), FUR, srgb('#f37f8c'))
        nt.links.new(col, p.inputs['Base Color'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_fluffy(name, color):
    m, nt, out = new_material(name)
    p = principled(nt, {'Base Color': color, 'Roughness': 0.7, 'Subsurface Weight': 0.4,
                        'Subsurface Radius': (1.0, 0.85, 0.7), 'Subsurface Scale': 0.01,
                        'Sheen Weight': 1.0, 'Sheen Roughness': 0.45, 'Specular IOR Level': 0.25})
    a = noise_node(nt, 140.0, 4.0)
    b = noise_node(nt, 28.0, 3.0)
    h = math_node(nt, 'ADD', a.outputs['Fac'], b.outputs['Fac'])
    bp = bump_from(nt, h, 0.45, 0.004)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_knit(name, color, stripe=None, stripe_z=None, rib_axis='X', rib_scale=260.0, row_scale=180.0):
    """Ribbed knit: vertical ribs crossed by stitch rows, as bump."""
    m, nt, out = new_material(name)
    p = principled(nt, {'Base Color': color, 'Roughness': 0.82, 'Sheen Weight': 0.7,
                        'Sheen Roughness': 0.5, 'Specular IOR Level': 0.25})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    rib = nt.nodes.new('ShaderNodeTexWave')
    rib.wave_type = 'BANDS'
    rib.bands_direction = rib_axis
    rib.inputs['Scale'].default_value = rib_scale / 10
    rib.inputs['Distortion'].default_value = 0.6
    nt.links.new(tc.outputs['Object'], rib.inputs['Vector'])
    row = nt.nodes.new('ShaderNodeTexWave')
    row.wave_type = 'BANDS'
    row.bands_direction = 'Z'
    row.inputs['Scale'].default_value = row_scale / 10
    nt.links.new(tc.outputs['Object'], row.inputs['Vector'])
    h = math_node(nt, 'MULTIPLY', rib.outputs['Fac'], math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', row.outputs['Fac'], 0.5), 0.5))
    bp = bump_from(nt, h, 0.5, 0.0025)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    if stripe is not None:
        sep = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
        lo, hi = stripe_z
        band = math_node(nt, 'MULTIPLY', math_node(nt, 'GREATER_THAN', sep.outputs['Z'], lo),
                         math_node(nt, 'LESS_THAN', sep.outputs['Z'], hi))
        nt.links.new(mix_color(nt, band, color, stripe), p.inputs['Base Color'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_paper(name, tile, gold_amount=1.0):
    """The wish list page's wrapping paper: pine with its gold four-point sparkles (mask from the page's SVG)."""
    m, nt, out = new_material(name)
    p = principled(nt, {'Roughness': 0.42, 'Coat Weight': 0.25, 'Coat Roughness': 0.25,
                        'Specular IOR Level': 0.45})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1 / tile, 1 / tile, 1 / tile)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    img = nt.nodes.new('ShaderNodeTexImage')
    img.image = bpy.data.images.load(os.path.join(TEX, 'sparkle_mask.png'), check_existing=True)
    img.image.colorspace_settings.name = 'Non-Color'
    img.projection = 'BOX'
    img.projection_blend = 0.15
    img.interpolation = 'Cubic'
    nt.links.new(mp.outputs['Vector'], img.inputs['Vector'])
    mask = math_node(nt, 'MULTIPLY', img.outputs['Color'], gold_amount)
    nt.links.new(mix_color(nt, mask, srgb(A.get('pine', '#014a36')), (1.0, 0.74, 0.34, 1.0)), p.inputs['Base Color'])
    nt.links.new(mask, p.inputs['Metallic'])
    rough = nt.nodes.new('ShaderNodeMapRange')
    rough.inputs['To Min'].default_value = 0.45
    rough.inputs['To Max'].default_value = 0.2
    nt.links.new(mask, rough.inputs['Value'])
    nt.links.new(rough.outputs['Result'], p.inputs['Roughness'])
    crinkle = noise_node(nt, 9.0 / tile * 0.1, 3.0)
    bp = bump_from(nt, crinkle.outputs['Fac'], 0.05, 0.0004)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_emission(name, color, strength, random_per_island=False):
    m, nt, out = new_material(name)
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = color
    em.inputs['Strength'].default_value = strength
    if random_per_island:
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.interpolation = 'CONSTANT'
        els = ramp.color_ramp.elements
        els[0].position, els[0].color = 0.0, (1.0, 0.70, 0.40, 1)       # warm white
        els[1].position, els[1].color = 0.62, (1.0, 0.56, 0.18, 1)      # gold
        e = els.new(0.80)
        e.color = (1.0, 0.18, 0.12, 1)                                 # red
        e = els.new(0.90)
        e.color = (0.25, 0.95, 0.35, 1)                                # green
        nt.links.new(geo.outputs['Random Per Island'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
        k = nt.nodes.new('ShaderNodeMapRange')
        k.inputs['To Min'].default_value = strength * 0.55
        k.inputs['To Max'].default_value = strength * 1.25
        nt.links.new(geo.outputs['Random Per Island'], k.inputs['Value'])
        nt.links.new(k.outputs['Result'], em.inputs['Strength'])
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    return m


def mat_ice():
    m, nt, out = new_material('Ice')
    p = principled(nt, {'Base Color': (0.045, 0.075, 0.115, 1), 'Roughness': 0.14, 'Specular IOR Level': 0.55,
                        'Coat Weight': 0.45, 'Coat Roughness': 0.05})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.2, 26.0, 1.0)
    mp.inputs['Rotation'].default_value = (0.0, 0.0, 0.35)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    scr = nt.nodes.new('ShaderNodeTexNoise')          # long skate scratches: noise stretched along one axis
    scr.inputs['Scale'].default_value = 2.5
    scr.inputs['Detail'].default_value = 6.0
    scr.inputs['Roughness'].default_value = 0.62
    nt.links.new(mp.outputs['Vector'], scr.inputs['Vector'])
    blotch = noise_node(nt, 0.9, 4.0)
    frost = noise_node(nt, 3.5, 5.0)
    rough = nt.nodes.new('ShaderNodeMapRange')
    rough.inputs['From Min'].default_value = 0.35
    rough.inputs['From Max'].default_value = 0.75
    rough.inputs['To Min'].default_value = 0.10
    rough.inputs['To Max'].default_value = 0.32
    nt.links.new(blotch.outputs['Fac'], rough.inputs['Value'])
    sc2 = nt.nodes.new('ShaderNodeMapRange')
    sc2.inputs['From Min'].default_value = 0.55
    sc2.inputs['From Max'].default_value = 0.80
    sc2.inputs['To Max'].default_value = 0.12
    nt.links.new(scr.outputs['Fac'], sc2.inputs['Value'])
    nt.links.new(math_node(nt, 'ADD', rough.outputs['Result'], sc2.outputs['Result']), p.inputs['Roughness'])
    fr = nt.nodes.new('ShaderNodeMapRange')
    fr.inputs['From Min'].default_value = 0.55
    fr.inputs['From Max'].default_value = 0.72
    nt.links.new(frost.outputs['Fac'], fr.inputs['Value'])
    nt.links.new(mix_color(nt, math_node(nt, 'MULTIPLY', fr.outputs['Result'], 0.22), (0.045, 0.075, 0.115, 1),
                           (0.42, 0.50, 0.60, 1)), p.inputs['Base Color'])
    bp = bump_from(nt, scr.outputs['Fac'], 0.012, 0.0004)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_snow():
    m, nt, out = new_material('Snow')
    p = principled(nt, {'Base Color': (0.80, 0.84, 0.92, 1), 'Roughness': 0.55, 'Subsurface Weight': 0.35,
                        'Subsurface Radius': (0.6, 0.75, 1.0), 'Subsurface Scale': 0.03,
                        'Specular IOR Level': 0.4})
    a = noise_node(nt, 60.0, 3.0)
    bp = bump_from(nt, a.outputs['Fac'], 0.18, 0.003)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_tree():
    m, nt, out = new_material('Tree')
    p = principled(nt, {'Roughness': 0.75, 'Specular IOR Level': 0.3})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    nz = noise_node(nt, 9.0, 3.0, coord='Generated')
    edge = math_node(nt, 'ADD', sep.outputs['Z'], math_node(nt, 'MULTIPLY', nz.outputs['Fac'], 0.35))
    snow = nt.nodes.new('ShaderNodeMapRange')
    snow.inputs['From Min'].default_value = 0.70
    snow.inputs['From Max'].default_value = 0.76
    nt.links.new(edge, snow.inputs['Value'])
    nt.links.new(mix_color(nt, snow.outputs['Result'], (0.020, 0.075, 0.042, 1), (0.82, 0.86, 0.93, 1)),
                 p.inputs['Base Color'])
    needles = noise_node(nt, 70.0, 2.0)
    bp = bump_from(nt, needles.outputs['Fac'], 0.4, 0.01)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_candy():
    """Candy-cane stripes, running diagonally in each stick part's own coordinates."""
    m, nt, out = new_material('Candy')
    p = principled(nt, {'Roughness': 0.3, 'Coat Weight': 0.8, 'Coat Roughness': 0.06,
                        'Subsurface Weight': 0.25, 'Subsurface Radius': (1.0, 0.5, 0.4), 'Subsurface Scale': 0.004,
                        'Specular IOR Level': 0.5})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    s = math_node(nt, 'ADD', sep.outputs['Z'],
                  math_node(nt, 'MULTIPLY', math_node(nt, 'ADD', sep.outputs['X'], sep.outputs['Y']), 0.9))
    band = math_node(nt, 'GREATER_THAN', math_node(nt, 'FRACT', math_node(nt, 'DIVIDE', s, 0.032)), 0.55)
    nt.links.new(mix_color(nt, band, srgb('#f8f4ec'), srgb('#d0202f')), p.inputs['Base Color'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_wood():
    m, nt, out = new_material('Wood')
    p = principled(nt, {'Roughness': 0.45, 'Coat Weight': 0.35, 'Coat Roughness': 0.2})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    wv = nt.nodes.new('ShaderNodeTexWave')
    wv.wave_type = 'BANDS'
    wv.bands_direction = 'X'
    wv.inputs['Scale'].default_value = 60.0
    wv.inputs['Distortion'].default_value = 2.5
    nt.links.new(tc.outputs['Object'], wv.inputs['Vector'])
    nt.links.new(mix_color(nt, math_node(nt, 'MULTIPLY', wv.outputs['Fac'], 0.45), srgb('#d6a46a'), srgb('#a8743f')),
                 p.inputs['Base Color'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def make_materials():
    M = {}
    M['fur'] = mat_fur('Fur')
    M['head'] = mat_fur('FurHead', cheeks=[(0.074, -0.076, -0.030), (-0.074, -0.076, -0.030)])
    M['eye'] = simple_mat('Eye', {'Base Color': (0.004, 0.004, 0.005, 1), 'Roughness': 0.1,
                                  'Coat Weight': 1.0, 'Coat Roughness': 0.02})
    M['glint'] = mat_emission('Glint', (1, 1, 1, 1), 6.0)
    M['nose'] = simple_mat('Nose', {'Base Color': (0.012, 0.010, 0.010, 1), 'Roughness': 0.3,
                                    'Coat Weight': 0.7, 'Coat Roughness': 0.12})
    M['innerear'] = simple_mat('InnerEar', {'Base Color': srgb('#dcb0ad'), 'Roughness': 0.65,
                                            'Subsurface Weight': 0.3, 'Subsurface Radius': (1, 0.6, 0.5),
                                            'Subsurface Scale': 0.008})
    M['boot'] = simple_mat('Boot', {'Base Color': (0.018, 0.018, 0.022, 1), 'Roughness': 0.32,
                                    'Coat Weight': 0.7, 'Coat Roughness': 0.1})
    M['blade'] = simple_mat('Blade', {'Base Color': (0.86, 0.88, 0.92, 1), 'Metallic': 0.7, 'Roughness': 0.22})
    m, nt, out = new_material('Velvet')
    p = principled(nt, {'Base Color': srgb('#c72a35'), 'Roughness': 0.72, 'Sheen Weight': 1.0,
                        'Sheen Roughness': 0.3, 'Sheen Tint': (1.0, 0.72, 0.72, 1), 'Specular IOR Level': 0.3})
    bp = bump_from(nt, noise_node(nt, 90.0, 2.0).outputs['Fac'], 0.15, 0.002)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    M['velvet'] = m
    M['trim'] = mat_fluffy('Trim', srgb('#f7f4ec'))
    M['knit_green'] = mat_knit('KnitGreen', srgb('#2f8a58'))
    M['knit_white'] = mat_knit('KnitWhite', srgb('#f2efe8'))
    M['knit_red'] = mat_knit('KnitRed', srgb('#c62c37'), rib_axis='Z', row_scale=120.0)
    M['scarf_green'] = mat_knit('ScarfGreen', srgb('#2f8a58'), rib_axis='Z', row_scale=120.0)
    M['wood'] = mat_candy()
    M['tape'] = simple_mat('Tape', {'Base Color': srgb('#2f8a58'), 'Roughness': 0.6, 'Sheen Weight': 0.4})
    M['mitt_red'] = mat_knit('MittRed', srgb('#c62c37'), rib_axis='Z', row_scale=140.0)
    M['mitt_green'] = mat_knit('MittGreen', srgb('#2f8a58'), rib_axis='Z', row_scale=140.0)
    M['mouth'] = simple_mat('Mouth', {'Base Color': srgb('#3a0d12'), 'Roughness': 0.45,
                                      'Coat Weight': 0.5, 'Coat Roughness': 0.15})
    M['tongue'] = simple_mat('Tongue', {'Base Color': srgb('#e46d7c'), 'Roughness': 0.4,
                                        'Subsurface Weight': 0.3, 'Subsurface Radius': (1, 0.4, 0.3),
                                        'Subsurface Scale': 0.004})
    M['star'] = simple_mat('Star', {'Base Color': (1.0, 0.74, 0.30, 1), 'Metallic': 0.6, 'Roughness': 0.25,
                                    'Emission Color': (1.0, 0.72, 0.30, 1), 'Emission Strength': 5.0})
    M['ribbon'] = simple_mat('Ribbon', {'Base Color': srgb('#b3242f'), 'Roughness': 0.3, 'Sheen Weight': 0.8,
                                        'Sheen Roughness': 0.25, 'Sheen Tint': (1.0, 0.82, 0.82, 1),
                                        'Coat Weight': 0.2, 'Coat Roughness': 0.15, 'Specular IOR Level': 0.6})
    info = cam_setup()
    half_w = math.atan((10.125 if PORTRAIT else 18.0) / info['lens'])
    frame_w = 2 * info['d_end'] * math.tan(half_w)
    tile = float(A.get('tile', frame_w / (2.3 if PORTRAIT else 8.6)))   # page: 168 px tiles on a ~390 / ~1440 px screen
    print('[bh] paper tile', round(tile, 5), 'm')
    M['paper'] = mat_paper('Paper', tile)
    M['ice'] = mat_ice()
    M['snow'] = mat_snow()
    M['tree'] = mat_tree()
    M['trunk'] = simple_mat('Trunk', {'Base Color': srgb('#3b2616'), 'Roughness': 0.8})
    M['bulb'] = mat_emission('Bulbs', (1.0, 0.7, 0.4, 1), 62.0, random_per_island=True)
    M['flake'] = simple_mat('Flake', {'Base Color': (0.9, 0.93, 1.0, 1), 'Roughness': 0.5,
                                      'Emission Color': (0.85, 0.9, 1.0, 1), 'Emission Strength': 0.35})
    M['chip'] = simple_mat('Chip', {'Base Color': (0.88, 0.92, 0.98, 1), 'Roughness': 0.3,
                                    'Emission Color': (0.9, 0.95, 1.0, 1), 'Emission Strength': 0.2})
    return M


# ----------------------------------------------------------------------------------------------- environment
def build_environment(M):
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=180, radius=6.2)
    ice = mesh_obj('Ice', bm_to_mesh('Ice', bm), M['ice'], loc=(0, 2.6, 0.0), smooth_shade=False)

    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=45.0)
    mesh_obj('SnowField', bm_to_mesh('SnowField', bm), M['snow'], loc=(0, 10, -0.03), smooth_shade=False)

    bank = torus('SnowBank', 6.45, 0.55, M['snow'], loc=(0, 2.6, -0.10), seg=220, ring=24, zscale=0.42)
    tx = bpy.data.textures.new('BankNoise', 'CLOUDS')
    tx.noise_scale = 0.55
    d = bank.modifiers.new('Displace', 'DISPLACE')
    d.texture = tx
    d.strength = 0.22
    d.mid_level = 0.45
    for x, y, sx, sy, sz in ((-9, 19, 7, 3.5, 1.6), (6, 22, 9, 4, 2.2), (-17, 24, 8, 4, 2.6), (16, 18, 6, 3, 1.4),
                             (0, 30, 12, 5, 3.4)):
        ellipsoid('Hill', (sx, sy, sz), (x, y, -0.4), M['snow'], seg=48, rings=24)

    trees = [(-4.4, 9.6, 2.7), (-2.7, 10.9, 3.3), (-1.0, 9.9, 2.3), (0.9, 11.6, 3.5), (2.5, 9.7, 2.8),
             (4.2, 10.8, 3.1), (5.9, 9.4, 2.2), (-6.1, 10.4, 2.5), (-1.9, 13.6, 3.9), (3.4, 14.0, 3.7),
             (-7.8, 12.6, 3.1), (7.6, 12.9, 3.3), (-10.5, 14.5, 3.6), (10.0, 15.2, 3.9), (-4.6, 16.5, 4.2),
             (6.4, 17.5, 4.4)]
    bulbs = bmesh.new()

    def add_bulb(p, r=0.028):
        geom = bmesh.ops.create_icosphere(bulbs, subdivisions=1, radius=r)
        bmesh.ops.translate(bulbs, vec=p, verts=geom['verts'])

    for i, (x, y, h) in enumerate(trees):
        cone(f'Trunk{i}', 0.07 * h / 3, 0.05 * h / 3, 0.35, M['trunk'], loc=(x, y, -0.05), seg=16)
        tiers = 4
        for k in range(tiers):
            base = 0.22 * h + k * 0.19 * h
            r = 0.36 * h * (1 - 0.19 * k)
            cone(f'Tier{i}_{k}', r, 0.0, 0.42 * h, M['tree'], loc=(x, y, base), seg=40)
        if i < 10:                                     # spiral lights on the nearer trees
            turns, n = 3.2, 46
            for j in range(n):
                t = j / n
                z = 0.30 * h + t * 0.70 * h
                rr = 0.36 * h * (1.0 - t) * 0.92 + 0.04
                a = 2 * math.pi * turns * t + i
                add_bulb(Vector((x + rr * math.cos(a), y + rr * math.sin(a), z)))
    # strands strung between the front row of trees
    front = sorted(trees[:8], key=lambda t: t[0])
    for (x0, y0, h0), (x1, y1, h1) in zip(front, front[1:]):
        p0, p1 = Vector((x0, y0, 0.62 * h0)), Vector((x1, y1, 0.62 * h1))
        n = max(6, int((p1 - p0).length / 0.2))
        sag = 0.35
        for j in range(1, n):
            t = j / n
            p = p0.lerp(p1, t)
            p.z -= sag * 4 * t * (1 - t)
            add_bulb(p, 0.024)
    mesh_obj('Bulbs', bm_to_mesh('Bulbs', bulbs), M['bulb'], smooth_shade=False)

    w = bpy.data.worlds.new('Night')
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (0.030, 0.046, 0.085, 1)
    els[1].position, els[1].color = 0.35, (0.006, 0.010, 0.026, 1)
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.0
    mr.inputs['From Max'].default_value = 1.0
    nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0
    nt.links.new(bg.outputs['Background'], out.inputs['Surface'])
    return ice


# ----------------------------------------------------------------------------------------------- characters
PELVIS_Z = 0.10
HEAD_SCALE = 1.12
EYE_R = 0.0236
SHOULDER = (0.122, -0.012, 0.288 - PELVIS_Z)
HIP = (0.072, 0.0, 0.0)
GRIP = Vector((-0.060, -0.128, 0.275 - PELVIS_Z))     # top hand on the stick, pelvis space
STICK_LEN = 0.41
BLADE_C = Vector((0.052, 0.0, -STICK_LEN + 0.012))     # blade centre, stick space


class Bear:
    pass


def bent_cone(name, r0, h, droop, mat, parent, loc, rot, segs=40, rings=26):
    bm = bmesh.new()
    rows, centers = [], []
    c = Vector((0, 0, 0))
    step = h / rings
    for i in range(rings + 1):
        t = i / rings
        a = droop * t ** 1.7
        d = Vector((math.sin(a), 0, math.cos(a)))
        u = Vector((math.cos(a), 0, -math.sin(a)))
        v = Vector((0, 1, 0))
        r = r0 * (1 - t) ** 0.9 + 0.005
        rows.append([bm.verts.new(c + r * (math.cos(2 * math.pi * k / segs) * u + math.sin(2 * math.pi * k / segs) * v))
                     for k in range(segs)])
        centers.append(c.copy())
        c = c + d * step
    for i in range(rings):
        for k in range(segs):
            bm.faces.new((rows[i][k], rows[i][(k + 1) % segs], rows[i + 1][(k + 1) % segs], rows[i + 1][k]))
    bm.faces.new(list(reversed(rows[0])))
    bm.faces.new(rows[-1])
    ob = mesh_obj(name, bm_to_mesh(name, bm), mat, parent, loc)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = rot
    return ob, centers[-1]


def build_bear(tag, M, hat):
    b = Bear()
    b.tag = tag
    b.root = empty(f'{tag}_root')
    b.root.rotation_mode = 'XYZ'
    b.pelvis = empty(f'{tag}_pelvis', b.root, (0, 0, PELVIS_Z))
    b.pelvis.rotation_mode = 'XYZ'
    z0 = PELVIS_Z
    body_me = metaball_mesh(f'{tag}_body', [
        ('E', (0, 0.0, 0.205 - z0), (0.152, 0.142, 0.158), 2.0),
        ('B', (0, 0.008, 0.300 - z0), 0.112, 2.0),
        ('E', (0, 0.010, 0.125 - z0), (0.128, 0.118, 0.080), 2.0),
        ('B', (0, 0.150, 0.132 - z0), 0.030, 3.0),
    ], res=0.005)
    b.body = mesh_obj(f'{tag}_body', body_me, M['fur'], b.pelvis)

    b.neck = empty(f'{tag}_neck', b.pelvis, (0, -0.006, 0.352 - z0))
    b.neck.rotation_mode = 'XYZ'
    head_me = metaball_mesh(f'{tag}_head', [
        ('B', (0, 0, 0), 0.124, 2.0),
        ('E', (0, -0.096, -0.032), (0.060, 0.054, 0.046), 2.0),
        ('B', (0.066, -0.060, -0.042), 0.050, 2.0),
        ('B', (-0.066, -0.060, -0.042), 0.050, 2.0),
    ], res=0.004)
    b.head = mesh_obj(f'{tag}_head', head_me, M['head'], b.neck, (0, -0.006, 0.114))
    b.head.scale = (HEAD_SCALE, HEAD_SCALE, HEAD_SCALE)     # a bigger head reads younger and cuter
    bvh = BVHTree.FromPolygons([v.co.copy() for v in head_me.vertices], [p.vertices[:] for p in head_me.polygons])

    def surf(direction):
        d = Vector(direction).normalized()
        loc, nor, _, _ = bvh.ray_cast(Vector((0, 0, 0)), d)
        if loc is None:
            return d * 0.124, d
        if nor.dot(d) < 0:
            nor = -nor
        return loc, nor

    cheeks = [tuple(surf((0.60 * sx, -0.70, -0.40))[0]) for sx in (1, -1)]
    b.head.data.materials[0] = mat_fur(f'{tag}_FurHead', cheeks=cheeks)
    nloc, nnor = surf((0, -1, -0.30))
    ellipsoid(f'{tag}_nose', (0.024, 0.017, 0.016), nloc - nnor * 0.004, M['nose'], b.head,
              rot=nnor.to_track_quat('-Y', 'Z'))
    b.eyes, b.glints, b.happy = [], [], []
    for sx in (1, -1):
        eloc, enor = surf((0.42 * sx, -0.88, 0.17))
        ec = eloc - enor * 0.0085
        eye = ellipsoid(f'{tag}_eye{sx}', (EYE_R, EYE_R, EYE_R), ec, M['eye'], b.head, seg=32, rings=16)
        b.eyes.append(eye)
        # two catchlights, a big one up and to the side and a small one below, parented so blinks squash them too
        for k, (gd, gr) in enumerate((((-0.38, -0.72, 0.58), 0.0066), ((0.30, -0.85, -0.32), 0.0031))):
            g = Vector(gd).normalized() * (EYE_R - 0.0007)
            b.glints.append(ellipsoid(f'{tag}_glint{sx}_{k}', (gr, gr, gr), g, M['glint'], eye, seg=12, rings=6))
        # the closed, happy eye: a little arch drawn on the fur, hidden until the shooter celebrates
        arch = []
        for k in range(15):
            t = k / 14
            x = (t - 0.5) * 0.036
            arch.append(Vector((x, x * x / 0.26, 0.012 * (1 - (2 * t - 1) ** 2) - 0.004)))
        hap = tube_path(f'{tag}_happy{sx}', arch, 0.0031, M['eye'], b.head, eloc - enor * 0.0004,
                        enor.to_track_quat('-Y', 'Z'))
        hap.scale = (0, 0, 0)
        b.happy.append(hap)
        edir, eout = ((0.74 * sx, 0.04, 0.67), 0.024) if hat == 'santa' else ((0.56 * sx, 0.0, 0.83), 0.032)
        aloc, anor = surf(edir)
        q = Vector((0.32 * sx, -1.0, 0.25)).to_track_quat('-Y', 'Z')
        ear = ellipsoid(f'{tag}_ear{sx}', (0.041, 0.024, 0.039), aloc + anor * eout, M['fur'], b.head, rot=q)
        ellipsoid(f'{tag}_inner{sx}', (0.025, 0.009, 0.023), Vector((0, -0.016, -0.004)), M['innerear'], ear,
                  seg=24, rings=12)
    # a small smile under the nose
    pts = []
    for k in range(13):
        t = k / 12
        x = (t - 0.5) * 0.034
        pts.append(Vector((x, 0, -0.006 * math.cos((t - 0.5) * math.pi * 1.6) + 0.004 * abs(t - 0.5) * 2)))
    mloc, mnor = surf((0, -1, -0.62))
    b.smile = tube_path(f'{tag}_mouth', pts, 0.0022, M['nose'], b.head, mloc - mnor * 0.0015,
                        mnor.to_track_quat('-Y', 'Z'))
    # an open mouth, hidden until needed: the shooter laughs (a wide "D" with a tongue), the defender gasps ("o")
    if hat == 'santa':
        oloc, onor = surf((0, -1, -0.62))
        oq = onor.to_track_quat('-Y', 'Z')
        bm = bm_sphere(32, 16)
        for v in bm.verts:                    # flat top, round bottom: the jaw drops from the smile line
            x, y, z = v.co
            v.co = Vector((x * 0.024, y * 0.009, (z * 0.25 if z > 0 else z) * 0.019))
        bmesh.ops.transform(bm, matrix=oq.to_matrix().to_4x4(), verts=bm.verts)
        b.open = mesh_obj(f'{tag}_open', bm_to_mesh(f'{tag}_open', bm), M['mouth'], b.head, oloc - onor * 0.0028)
        down = Vector((0, 0, -1))
        down = (down - onor * down.dot(onor)).normalized()
        ellipsoid(f'{tag}_tongue', (0.0135, 0.006, 0.0072), onor * 0.0046 + down * 0.0105, M['tongue'], b.open,
                  rot=oq, seg=24, rings=12)
    else:
        oloc, onor = surf((0, -1, -0.70))
        b.open = ellipsoid(f'{tag}_open', (0.0105, 0.008, 0.0125), oloc - onor * 0.0045, M['mouth'], b.head,
                           rot=onor.to_track_quat('-Y', 'Z'), seg=32, rings=16)
    b.open.scale = (0, 0, 0)

    if hat == 'santa':
        tilt = Quaternion((1, 0, 0), -0.22) @ Quaternion((0, 1, 0), 0.10)
        brim = torus(f'{tag}_brim', 0.099, 0.027, M['trim'], b.head, (0.004, 0.012, 0.086), seg=64, ring=18)
        brim.rotation_mode = 'QUATERNION'
        brim.rotation_quaternion = tilt
        hat_ob, tip = bent_cone(f'{tag}_hat', 0.096, 0.215, 2.15, M['velvet'], brim, (0, 0, 0.004),
                                Quaternion((0, 0, 1), math.radians(200)))
        ellipsoid(f'{tag}_pompom', (0.034, 0.034, 0.034), tip, M['trim'], hat_ob)
        b.hat = hat_ob
    else:
        dome = ellipsoid(f'{tag}_beanie', (0.114, 0.114, 0.100), (0, 0.006, 0.046), M['knit_green'], b.head)
        bmd = bmesh.new()
        bmd.from_mesh(dome.data)
        bmesh.ops.delete(bmd, geom=[v for v in bmd.verts if v.co.z < -0.002], context='VERTS')
        bmd.to_mesh(dome.data)
        bmd.free()
        dome.rotation_euler = (-0.12, 0.06, 0)
        torus(f'{tag}_cuff', 0.110, 0.024, M['knit_white'], dome, (0, 0, 0.004), seg=64, ring=18)
        ellipsoid(f'{tag}_pompom', (0.040, 0.040, 0.040), (0, 0, 0.112), M['trim'], dome)
        b.hat = dome
        b.beanie = dome
        dome.rotation_mode = 'XYZ'
        dome.location = (0, 0.006, 0.046)

    scarf_mat = M['scarf_green'] if hat == 'santa' else M['knit_red']
    scarf = torus(f'{tag}_scarf', 0.096, 0.031, scarf_mat, b.pelvis, (0, -0.004, 0.338 - z0), seg=64, ring=18,
                  zscale=0.8)
    scarf.rotation_euler = (0.10, 0, 0)
    b.scarf_tail = empty(f'{tag}_tailpivot', b.pelvis, (0.050, -0.100, 0.330 - z0))
    b.scarf_tail.rotation_mode = 'XYZ'
    box(f'{tag}_scarftail', (0.046, 0.015, 0.125), scarf_mat, b.scarf_tail, (0, -0.004, -0.058), bevel=0.006)

    b.arms = []
    for sx in (1, -1):
        piv = empty(f'{tag}_shoulder{sx}', b.pelvis, (SHOULDER[0] * sx, SHOULDER[1], SHOULDER[2]))
        piv.rotation_mode = 'QUATERNION'
        capsule(f'{tag}_arm{sx}', 0.040, 0.108, M['fur'], piv)
        # knit mittens with a thumb and a fluffy cuff
        mitt = M['mitt_green'] if hat == 'santa' else M['mitt_red']
        ellipsoid(f'{tag}_mitt{sx}', (0.047, 0.044, 0.052), (0, 0, -0.118), mitt, piv, seg=32, rings=16)
        ellipsoid(f'{tag}_thumb{sx}', (0.017, 0.016, 0.022), (0, 0.036, -0.104), mitt, piv, seg=20, rings=10)
        torus(f'{tag}_mittcuff{sx}', 0.041, 0.011, M['trim'], piv, (0, 0, -0.082), seg=40, ring=12)
        b.arms.append(piv)
    b.legs = []
    for sx in (1, -1):
        piv = empty(f'{tag}_hip{sx}', b.pelvis, (HIP[0] * sx, HIP[1], HIP[2]))
        piv.rotation_mode = 'XYZ'
        capsule(f'{tag}_leg{sx}', 0.047, 0.030, M['fur'], piv)
        ellipsoid(f'{tag}_boot{sx}', (0.046, 0.066, 0.034), (0, -0.012, -0.068), M['boot'], piv)
        box(f'{tag}_holder{sx}', (0.012, 0.10, 0.012), M['boot'], piv, (0, -0.010, -0.092), bevel=0.003)
        box(f'{tag}_blade{sx}', (0.008, 0.155, 0.021), M['blade'], piv, (0, -0.012, -0.100), bevel=0.003)
        b.legs.append(piv)

    b.stick = empty(f'{tag}_stick', b.pelvis, GRIP)
    b.stick.rotation_mode = 'QUATERNION'
    build_stick_parts(tag, M, b.stick)
    return b


def build_stick_parts(prefix, M, parent):
    box(f'{prefix}_shaft', (0.016, 0.022, STICK_LEN), M['wood'], parent, (0, 0, -STICK_LEN / 2), bevel=0.004)
    box(f'{prefix}_bladestick', (0.118, 0.008, 0.032), M['wood'], parent, (0.050, 0, -STICK_LEN + 0.010), bevel=0.003)
    box(f'{prefix}_tape', (0.072, 0.0095, 0.027), M['tape'], parent, (0.066, 0, -STICK_LEN + 0.010), bevel=0.002)
    box(f'{prefix}_knob', (0.020, 0.026, 0.034), M['tape'], parent, (0, 0, -0.010), bevel=0.004)


def build_gift(M):
    g = empty('Gift')
    g.rotation_mode = 'QUATERNION'
    W, H, T = 0.090, 0.045, 0.0016
    box('GiftBox', (W, W, H), M['paper'], g, bevel=0.004)
    box('GiftBandX', (W + 2 * T, 0.015, H + 2 * T), M['ribbon'], g, bevel=0.0012)
    box('GiftBandY', (0.015, W + 2 * T, H + 2 * T), M['ribbon'], g, bevel=0.0012)
    top = H / 2 + T
    for sx in (1, -1):
        loop = torus(f'GiftLoop{sx}', 0.0135, 0.0042, M['ribbon'], g, (0.0125 * sx, 0, top + 0.009), seg=40,
                     ring=12)
        loop.scale = (1.0, 0.55, 1.0)
        loop.rotation_euler = (math.radians(90), math.radians(-28 * sx), 0)
        tail = box(f'GiftTail{sx}', (0.012, 0.03, 0.0016), M['ribbon'], g, (0.010 * sx, -0.020, top + 0.001),
                   bevel=0.0006)
        tail.rotation_euler = (0.0, 0.0, math.radians(22 * sx))
    ellipsoid('GiftKnot', (0.0085, 0.0078, 0.0066), (0, 0, top + 0.004), M['ribbon'], g, seg=20, rings=10)
    return g


# ----------------------------------------------------------------------------------------------- particles
def gn_object(name):
    me = bpy.data.meshes.new(name)
    ob = link_obj(bpy.data.objects.new(name, me))
    mod = ob.modifiers.new('GN', 'NODES')
    ng = bpy.data.node_groups.new(name + 'GN', 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    t_sock = ng.interface.new_socket('Time', in_out='INPUT', socket_type='NodeSocketFloat')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    mod.node_group = ng
    return ob, mod, ng, t_sock.identifier


class G:
    """Small geometry-nodes builder."""

    def __init__(self, ng):
        self.ng, self.N, self.L = ng, ng.nodes, ng.links
        self.gin = self.N.new('NodeGroupInput')
        self.gout = self.N.new('NodeGroupOutput')
        self.index = self.N.new('GeometryNodeInputIndex').outputs['Index']

    def time(self):
        return self.gin.outputs['Time']

    def rand(self, mn, mx, seed, vec=False):
        r = self.N.new('FunctionNodeRandomValue')
        r.data_type = 'FLOAT_VECTOR' if vec else 'FLOAT'
        r.inputs['Min'].default_value = mn
        r.inputs['Max'].default_value = mx
        r.inputs['Seed'].default_value = seed
        self.L.new(self.index, r.inputs['ID'])
        return r.outputs['Value']

    def m(self, op, a, b=None, c=None):
        n = self.N.new('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.L.new(v, n.inputs[i])
        return n.outputs['Value']

    def sep(self, v):
        n = self.N.new('ShaderNodeSeparateXYZ')
        self.L.new(v, n.inputs['Vector'])
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def comb(self, x, y, z):
        n = self.N.new('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                self.L.new(v, n.inputs[i])
        return n.outputs['Vector']

    def points(self, count, pos):
        n = self.N.new('GeometryNodePoints')
        n.inputs['Count'].default_value = count
        self.L.new(pos, n.inputs['Position'])
        return n.outputs['Points']

    def ico(self, subdiv, mat):
        n = self.N.new('GeometryNodeMeshIcoSphere')
        n.inputs['Radius'].default_value = 1.0
        n.inputs['Subdivisions'].default_value = subdiv
        sm = self.N.new('GeometryNodeSetMaterial')
        sm.inputs['Material'].default_value = mat
        self.L.new(n.outputs['Mesh'], sm.inputs['Geometry'])
        return sm.outputs['Geometry']

    def instance(self, pts, inst, scale, rot=None):
        n = self.N.new('GeometryNodeInstanceOnPoints')
        self.L.new(pts, n.inputs['Points'])
        self.L.new(inst, n.inputs['Instance'])
        self.L.new(scale, n.inputs['Scale'])
        if rot is not None:
            self.L.new(rot, n.inputs['Rotation'])
        return n.outputs['Instances']

    def out(self, geo):
        self.L.new(geo, self.gout.inputs['Geometry'])


def build_snowfall(M):
    ob, mod, ng, tid = gn_object('Snowfall')
    g = G(ng)
    t = g.time()
    lo, hi = Vector((-3.6, 0.15, -0.05)), Vector((3.6, 7.5, 2.7))
    p0 = g.rand(lo, hi, 1, vec=True)
    speed = g.rand(0.10, 0.24, 2)
    phase = g.rand(0.0, 6.283, 3)
    x0, y0, z0 = g.sep(p0)
    z = g.m('WRAP', g.m('SUBTRACT', z0, g.m('MULTIPLY', speed, t)), hi.z, lo.z)
    x = g.m('ADD', x0, g.m('MULTIPLY', g.m('SINE', g.m('ADD', g.m('MULTIPLY', t, 0.8), phase)), 0.045))
    y = g.m('ADD', y0, g.m('MULTIPLY', g.m('COSINE', g.m('ADD', g.m('MULTIPLY', t, 0.6), g.m('MULTIPLY', phase, 1.7))), 0.035))
    pts = g.points(2600, g.comb(x, y, z))
    g.out(g.instance(pts, g.ico(1, M['flake']), g.rand(0.0022, 0.0058, 4)))
    return mod, tid


def build_spray(M, origin_fn):
    """Ice shavings thrown up when the shooter stops. Positions come from Time (seconds after the stop)."""
    ob, mod, ng, tid = gn_object('Spray')
    g = G(ng)
    t = g.time()
    vel = g.rand(Vector((-0.55, -0.95, 0.35)), Vector((0.55, -0.25, 1.05)), 7, vec=True)
    vx, vy, vz = g.sep(vel)
    delay = g.rand(0.0, 0.10, 8)
    tau = g.m('MAXIMUM', g.m('SUBTRACT', t, delay), 0.0)
    drag = g.m('DIVIDE', g.m('SUBTRACT', 1.0, g.m('EXPONENT', g.m('MULTIPLY', tau, -2.2))), 2.2)
    x = g.m('MULTIPLY', vx, drag)
    y = g.m('MULTIPLY', vy, drag)
    z = g.m('MAXIMUM', g.m('SUBTRACT', g.m('MULTIPLY', vz, drag), g.m('MULTIPLY', g.m('MULTIPLY', tau, tau), 2.6)), 0.0)
    alive = g.m('MULTIPLY', g.m('GREATER_THAN', t, delay), g.m('LESS_THAN', tau, 0.75))
    size = g.m('MULTIPLY', g.m('MULTIPLY', g.rand(0.0025, 0.007, 9), alive), g.m('SUBTRACT', 1.0, g.m('DIVIDE', tau, 0.8)))
    pts = g.points(160, g.comb(x, y, z))
    g.out(g.instance(pts, g.ico(1, M['chip']), size))
    return ob, mod, tid


# ----------------------------------------------------------------------------------------------- choreography
def catmull(keys, f):
    """Centripetal-ish Catmull-Rom through (frame, x, y) keys, evaluated at frame f."""
    if f <= keys[0][0]:
        return Vector(keys[0][1:])
    if f >= keys[-1][0]:
        return Vector(keys[-1][1:])
    for i in range(len(keys) - 1):
        if keys[i][0] <= f <= keys[i + 1][0]:
            break
    k0 = keys[max(i - 1, 0)]
    k1, k2 = keys[i], keys[i + 1]
    k3 = keys[min(i + 2, len(keys) - 1)]
    t = (f - k1[0]) / (k2[0] - k1[0])
    p0, p1, p2, p3 = (Vector(k[1:]) for k in (k0, k1, k2, k3))
    d1 = (k2[0] - k0[0]) or 1
    d2 = (k3[0] - k1[0]) or 1
    m1 = (p2 - p0) * ((k2[0] - k1[0]) / d1)
    m2 = (p3 - p1) * ((k2[0] - k1[0]) / d2)
    t2, t3 = t * t, t * t * t
    return (2 * t3 - 3 * t2 + 1) * p1 + (t3 - 2 * t2 + t) * m1 + (-2 * t3 + 3 * t2) * p2 + (t3 - t2) * m2


B1_KEYS = [(1, -1.50, 3.30), (16, -1.12, 3.02), (30, -0.70, 2.72), (42, -0.42, 2.50), (50, -0.34, 2.36),
           (56, -0.33, 2.22), (64, -0.27, 2.00), (74, -0.17, 1.74), (84, -0.06, 1.52), (92, 0.01, 1.38),
           (97, 0.03, 1.32), (110, 0.03, 1.31), (180, 0.03, 1.31)]
B2_KEYS = [(1, 1.50, 2.70), (18, 1.00, 2.58), (34, 0.46, 2.46), (44, 0.20, 2.40), (52, 0.06, 2.37),
           (58, 0.14, 2.40), (66, 0.28, 2.46), (74, 0.38, 2.52), (80, 0.42, 2.56), (92, 0.46, 2.60),
           (110, 0.48, 2.62), (180, 0.49, 2.62)]


def heading_of(v, fallback):
    if v.length < 1e-4:
        return fallback
    return math.atan2(v.x, -v.y)


def unwrap(prev, ang):
    while ang - prev > math.pi:
        ang -= 2 * math.pi
    while ang - prev < -math.pi:
        ang += 2 * math.pi
    return ang


def gaussian(vals, sigma):
    n = len(vals)
    r = int(sigma * 3)
    w = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-r, r + 1)]
    out = []
    for i in range(n):
        s = ws = 0.0
        for k in range(-r, r + 1):
            j = min(max(i + k, 0), n - 1)
            s += vals[j] * w[k + r]
            ws += w[k + r]
        out.append(s / ws)
    return out


def stick_matrix(pelvis_m, phi, theta, roll=0.0, grip=None):
    q = Quaternion((0, 0, 1), phi) @ Quaternion((1, 0, 0), theta) @ Quaternion((0, 0, 1), roll)
    return pelvis_m @ Matrix.Translation(GRIP if grip is None else grip) @ q.to_matrix().to_4x4(), q


def shaft_quat(direction, up=(0, 0, 1)):
    """Stick orientation whose shaft (local -Z, grip to blade) points along direction."""
    return Vector(direction).normalized().to_track_quat('-Z', 'Y')


GRIP_WIND = Vector((-0.115, 0.010, 0.225))
GRIP_FOLLOW = Vector((0.070, -0.120, 0.235))
Q_WIND = shaft_quat((-0.40, 0.42, 0.82))
Q_FOLLOW = shaft_quat((0.42, -0.58, 0.70))
# celebration: left paw raises the stick blade-up, right paw waves; paw = shoulder + arm direction * 0.12
GRIP_CEL = Vector((-0.122, -0.012, 0.188)) + Vector((-0.50, -0.20, 0.84)).normalized() * 0.12
RIGHT_UP = Vector((0.122, -0.012, 0.188)) + Vector((0.55, -0.25, 0.80)).normalized() * 0.12
Q_CEL = shaft_quat((-0.28, 0.12, 0.95))


def solve_theta(pelvis_m, phi, roll=0.0, target_z=0.012):
    lo, hi = -1.45, 0.4          # theta: more negative = stick tilted further forward
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        m, _ = stick_matrix(pelvis_m, phi, mid, roll)
        z = (m @ BLADE_C).z
        if z > target_z:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def pelvis_matrix(pos, heading, bob, pitch, roll, twist, squash):
    root = Matrix.Translation((pos.x, pos.y, 0)) @ Matrix.Rotation(heading, 4, 'Z')
    rot = Matrix.Rotation(twist, 4, 'Z') @ Matrix.Rotation(roll, 4, 'Y') @ Matrix.Rotation(pitch, 4, 'X')
    sq = Matrix.Diagonal((1 / math.sqrt(squash), 1 / math.sqrt(squash), squash, 1))
    return root, root @ Matrix.Translation((0, 0, PELVIS_Z + bob)) @ rot @ sq


def fcurves_of(ob):
    """F-curves of an object's action, for both legacy and slotted (Blender 4.4+) actions."""
    ad = ob.animation_data
    act = ad.action
    try:
        from bpy_extras import anim_utils
        bag = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
        if bag is not None:
            return list(bag.fcurves)
    except Exception as e:
        print('[bh] channelbag lookup', e)
    return list(getattr(act, 'fcurves', []))


def key(ob, f, *paths):
    for p in paths:
        ob.keyframe_insert(p, frame=f)


def aim_arms(b, pelvis_m, stick_m, f, free=None):
    top = stick_m @ Vector((0, 0, -0.01))
    low = stick_m @ Vector((0, 0, -0.10))
    inv = pelvis_m.inverted()
    targets = [inv @ low, inv @ top] if free is None else free
    for piv, tgt in zip(b.arms, targets):
        d = Vector(tgt) - piv.location
        piv.rotation_quaternion = d.normalized().to_track_quat('-Z', 'Y')
        key(piv, f, 'rotation_quaternion')


def animate(b1, b2, gift, cam_info):
    """Keys every frame for both bears and the present. Returns per-frame data the camera needs."""
    n = F_END
    p1 = [catmull(B1_KEYS, f) for f in range(1, n + 1)]
    p2 = [catmull(B2_KEYS, f) for f in range(1, n + 1)]

    def vel(path, i):
        a, c = path[max(i - 2, 0)], path[min(i + 2, n - 1)]
        return (c - a) / (min(i + 2, n - 1) - max(i - 2, 0))

    # headings: along travel, smoothed; the shooter turns to face the lens as he stops
    h1, h2 = [], []
    prev1, prev2 = 0.6, -1.9
    for i in range(n):
        f = i + 1
        v = vel(p1, i)
        h = unwrap(prev1, heading_of(v, prev1))
        h = lerp(h, 0.0, smooth(86, 100, f))
        h1.append(h)
        prev1 = h
        # defender faces the shooter while backing in, then spins out and lands facing the lens
        to_b1 = p1[i] - p2[i]
        face = unwrap(prev2, heading_of(to_b1, prev2))
        h2.append(face)
        prev2 = face
    h1 = gaussian(h1, 3.0)
    h2 = gaussian(h2, 2.0)
    spin0, spin1 = F_SPIN
    base_spin = h2[spin0 - 1]
    for i in range(n):
        f = i + 1
        if f >= spin0:
            s = smoother(spin0, spin1 + 4, f)
            h2[i] = lerp(base_spin, -4 * math.pi, s) if f < spin1 + 4 else -4 * math.pi
    blade_pos = []
    hit_blade = None
    for i in range(n):
        f = i + 1
        tw = warp(f)
        # ---------------- shooter
        cel = smoother(F_HIT + 5, F_HIT + 11, tw) if f >= F_HIT else 0.0     # celebration, in story time
        speed = vel(p1, i).length * FPS
        skate = clamp(speed / 0.9)
        stride = 2 * math.pi * f / 26.0
        bob = 0.007 * math.sin(2 * stride) * skate
        stance = 1 - smooth(F_WIND[0] - 6, F_WIND[0], f)
        pitch = 0.20 * skate + 0.06
        roll = 0.07 * math.sin(stride) * skate
        dh = (h1[min(i + 1, n - 1)] - h1[max(i - 1, 0)]) * 0.5
        roll += clamp(dh * 6.0, -0.25, 0.25)
        twist = 0.0
        squash = 1.0
        z_hop = 0.0
        # wind-up and shot
        w0, w1 = F_WIND
        if f >= w0 - 6:
            wu = smoother(w0 - 6, w1, f)
            sw = smoother(F_HIT - 3, F_HIT + 1, f)
            ft = smoother(F_HIT, F_HIT + 10, tw) if f >= F_HIT else 0.0
            twist = (0.55 * wu * (1 - sw) - 0.50 * ft) * (1 - 0.85 * cel)
            pitch = lerp(pitch, -0.05, wu) + 0.22 * sw - 0.30 * cel
            squash = 1 - 0.06 * wu + 0.08 * sw * (1 - ft)
        # happy hops after the shot, in story time
        hop_t = tw - (F_HIT + 7)
        for h0, hlen, hz in ((0.0, 9.0, 0.085), (9.5, 8.0, 0.05)):
            ph = (hop_t - h0) / hlen
            if 0.0 <= ph < 1.0:
                z_hop = hz * math.sin(math.pi * ph)
                if ph < 0.12:
                    squash *= 1 - 0.18 * math.sin(math.pi * ph / 0.12)
                else:
                    squash *= 1 + 0.10 * math.sin(math.pi * ph)
        root_m, pel_m = pelvis_matrix(p1[i], h1[i], bob + z_hop, pitch, roll, twist, squash)
        b1.root.location = (p1[i].x, p1[i].y, 0)
        b1.root.rotation_euler = (0, 0, h1[i])
        b1.pelvis.location = (0, 0, PELVIS_Z + bob + z_hop)
        b1.pelvis.rotation_euler = (pitch, roll, twist)
        b1.pelvis.scale = (1 / math.sqrt(squash), 1 / math.sqrt(squash), squash)
        key(b1.root, f, 'location', 'rotation_euler')
        key(b1.pelvis, f, 'location', 'rotation_euler', 'scale')
        # legs push alternately while skating; both plant for the shot
        for k, leg in enumerate(b1.legs):
            sx = 1 if k == 0 else -1
            push = max(0.0, math.sin(stride + (0 if k == 0 else math.pi))) * 0.42 * skate * stance
            plant = 0.12 * (1 - stance)
            leg.rotation_euler = (-pitch * 0.85 + 0.15 * push, -sx * (push + plant), 0)
            key(leg, f, 'rotation_euler')
        # stick: dribble, deke, wind-up, slapshot
        if f < w0 - 6:
            phi = 0.30 * math.sin(2 * math.pi * f / 15.0)
            deke = 0.45 * smooth(F_DEKE - 6, F_DEKE + 2, f) * (1 - smooth(F_CUT - 2, F_CUT + 2, f))
            deke -= 0.55 * smooth(F_CUT - 2, F_CUT + 2, f) * (1 - smooth(F_CUT + 10, F_CUT + 22, f))
            phi = phi * (1 - abs(deke) * 1.4) + deke
            theta = solve_theta(pel_m, phi)
            stick_m, q = stick_matrix(pel_m, phi, theta)
        else:
            wu = smoother(w0 - 6, w1, f)
            sw = smoother(F_HIT - 3, F_HIT, f)
            ft = smoother(F_HIT, F_HIT + 12, tw) if f >= F_HIT else 0.0
            _, q_drib = stick_matrix(pel_m, 0.0, solve_theta(pel_m, 0.0))
            _, q_hit = stick_matrix(pel_m, -0.20, solve_theta(pel_m, -0.20))
            q = q_drib.slerp(Q_WIND, wu)
            q = q.slerp(q_hit, sw)
            q = q.slerp(Q_FOLLOW, ft)
            grip = GRIP.lerp(GRIP_WIND, wu)
            grip = grip.lerp(GRIP, sw)
            grip = grip.lerp(GRIP_FOLLOW, ft)
            if cel > 0:                       # the stick goes up in the left paw
                q = q.slerp(Q_CEL, cel)
                grip = grip.lerp(GRIP_CEL, cel)
            stick_m = pel_m @ Matrix.Translation(grip) @ q.to_matrix().to_4x4()
            b1.stick.location = grip
            if f == F_HIT:
                hit_m = pel_m @ Matrix.Translation(GRIP) @ q_hit.to_matrix().to_4x4()
                hit_blade = (hit_m @ BLADE_C, hit_m.to_3x3() @ Vector((0, -1, 0)))
        if f < w0 - 6:
            b1.stick.location = GRIP
        key(b1.stick, f, 'location')
        b1.stick.rotation_quaternion = q
        key(b1.stick, f, 'rotation_quaternion')
        if cel > 0:                           # ...and the right paw goes up and waves
            inv = pel_m.inverted()
            top_pt = inv @ (stick_m @ Vector((0, 0, -0.01)))
            low_pt = inv @ (stick_m @ Vector((0, 0, -0.10)))
            wave = 0.03 * math.sin((tw - F_HIT) * 0.85)
            aim_arms(b1, pel_m, stick_m, f, free=[low_pt.lerp(RIGHT_UP + Vector((wave, 0.0, 0.4 * wave)), cel),
                                                  top_pt.lerp(GRIP_CEL, cel)])
        else:
            aim_arms(b1, pel_m, stick_m, f)
        b1.neck.rotation_euler = (-pitch * 0.7 + 0.05 * math.sin(stride * 2) * skate - 0.12 * cel, 0,
                                  -twist * 0.65 + clamp(-dh * 4, -0.3, 0.3)
                                  + 0.12 * cel * math.sin((tw - F_HIT - 5) * 0.6))
        key(b1.neck, f, 'rotation_euler')
        b1.scarf_tail.rotation_euler = (-0.15 - 0.55 * skate + 0.12 * math.sin(f * 0.7), 0.1 * math.sin(f * 0.45), 0)
        key(b1.scarf_tail, f, 'rotation_euler')
        blade_pos.append((stick_m @ BLADE_C, stick_m.to_3x3() @ Vector((0, -1, 0))))

        # ---------------- defender
        speed2 = vel(p2, i).length * FPS
        skate2 = clamp(speed2 / 0.9) * (1 - smooth(F_SPIN[0], F_SPIN[0] + 4, f))
        stride2 = 2 * math.pi * f / 24.0 + 1.3
        lunge = smooth(F_DEKE + 2, F_CUT, f) * (1 - smooth(F_SPIN[0] + 2, F_SPIN[0] + 10, f))
        sit = smooth(F_PLOP - 5, F_PLOP, f)
        bob2 = 0.007 * math.sin(2 * stride2) * skate2 - 0.078 * sit
        plop = f - F_PLOP
        squash2 = 1.0
        if plop >= 0:
            squash2 = 1 - 0.20 * math.exp(-plop / 4.0) * math.cos(plop * 0.75)
        pitch2 = 0.16 * skate2 + 0.06 + 0.40 * lunge - 0.62 * sit
        roll2 = 0.06 * math.sin(stride2) * skate2 - 0.30 * lunge * (1 - sit)
        spin_t = smooth(F_SPIN[0], F_SPIN[1], f) * (1 - sit)
        roll2 += 0.22 * math.sin(spin_t * math.pi)
        wobble = 0.0
        if plop >= 0:
            wobble = 0.16 * math.exp(-plop / 14.0) * math.sin(plop * 0.55)
        root2, pel2 = pelvis_matrix(p2[i], h2[i], bob2, pitch2, roll2 + wobble, 0.0, squash2)
        b2.root.location = (p2[i].x, p2[i].y, 0)
        b2.root.rotation_euler = (0, 0, h2[i])
        b2.pelvis.location = (0, 0, PELVIS_Z + bob2)
        b2.pelvis.rotation_euler = (pitch2, roll2 + wobble, 0)
        b2.pelvis.scale = (1 / math.sqrt(squash2), 1 / math.sqrt(squash2), squash2)
        key(b2.root, f, 'location', 'rotation_euler')
        key(b2.pelvis, f, 'location', 'rotation_euler', 'scale')
        for k, leg in enumerate(b2.legs):
            sx = 1 if k == 0 else -1
            push = max(0.0, math.sin(stride2 + (0 if k == 0 else math.pi))) * 0.40 * skate2
            kick = sit * (1.25 + 0.15 * math.sin(f * 0.5 + k))
            spread = 0.18 * lunge + 0.10 * sit
            leg.rotation_euler = (-pitch2 * 0.85 + 0.15 * push - kick + 0.62 * sit, -sx * (push + spread), 0)
            key(leg, f, 'rotation_euler')
        if sit < 0.5 and f < F_SPIN[0] + 2:
            phi2 = 0.22 * math.sin(2 * math.pi * f / 19.0 + 0.7) * (1 - lunge) + 0.35 * lunge
            theta2 = solve_theta(pel2, phi2)
            stick2, q2 = stick_matrix(pel2, phi2, theta2)
            aim_arms(b2, pel2, stick2, f)
        else:
            flail = smooth(F_SPIN[0], F_SPIN[0] + 8, f)
            phi2 = -0.55 + 0.9 * flail + 0.25 * math.sin(f * 0.4) * (1 - sit)
            theta2 = lerp(-0.9, 0.9, flail)
            stick2, q2 = stick_matrix(pel2, phi2, theta2, roll=0.3 * flail)
            up = smooth(F_SPIN[0], F_SPIN[0] + 6, f)
            free = [Vector((0.30, -0.10, 0.20 + 0.10 * math.sin(f * 0.5))), Vector((-0.30, -0.08, 0.22 + 0.10 * math.sin(f * 0.5 + 2)))]
            top = pel2.inverted() @ (stick2 @ Vector((0, 0, -0.01)))
            low = pel2.inverted() @ (stick2 @ Vector((0, 0, -0.10)))
            targets = [low.lerp(free[0], up * 0.5), top.lerp(free[1], up * 0.2)]
            aim_arms(b2, pel2, stick2, f, free=targets)
        b2.stick.rotation_quaternion = q2
        key(b2.stick, f, 'rotation_quaternion')
        dizzy = 0.0
        if plop >= 0:
            dizzy = math.exp(-plop / 30.0)
        b2.neck.rotation_euler = (-pitch2 * 0.6 + 0.12 * dizzy * math.sin(plop * 0.35 if plop > 0 else 0),
                                  0.15 * dizzy * math.cos(plop * 0.35 if plop > 0 else 0),
                                  0.12 * math.sin(f * 0.1) * (1 - sit))
        key(b2.neck, f, 'rotation_euler')
        b2.scarf_tail.rotation_euler = (-0.15 - 0.5 * skate2 + 0.12 * math.sin(f * 0.6 + 1), 0.4 * spin_t, 0)
        key(b2.scarf_tail, f, 'rotation_euler')

    # ---------------- the defender's stick, knocked loose: hidden in its paws, a twin slides away on the ice
    f_drop = F_SPIN[0] + 4
    loose = b2.loose
    start = Vector((p2[f_drop - 1].x + 0.14, p2[f_drop - 1].y - 0.04, 0.011))
    slide = Vector((1.0, -0.30, 0.0)).normalized()
    for i in range(n):
        f = i + 1
        t = max(0.0, (f - f_drop) / FPS)
        loose.location = start + slide * (0.62 * (1 - math.exp(-t * 2.3)))
        yaw = 0.7 + 7.0 * (1 - math.exp(-t * 2.0))
        loose.rotation_quaternion = Quaternion((0, 0, 1), yaw) @ Quaternion((1, 0, 0), -math.pi / 2)
        key(loose, f, 'location', 'rotation_quaternion')
    for f, on in ((1, False), (f_drop, True)):
        loose.scale = (1, 1, 1) if on else (0, 0, 0)
        b2.stick.scale = (0, 0, 0) if on else (1, 1, 1)
        key(loose, f, 'scale')
        key(b2.stick, f, 'scale')
    for ob in (loose, b2.stick):
        for fc in fcurves_of(ob):
            if fc.data_path == 'scale':
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'

    # ---------------- the present: dribbled, then shot into the lens
    C, F, U, R, d_end, off = cam_info['C'], cam_info['F_end'], cam_info['U_end'], cam_info['R_end'], \
        cam_info['d_end'], cam_info['off']
    half = 0.045
    p_end = C + F * (d_end + half) + R * off[0] + U * off[1]
    q_end = Matrix((R, F, U)).transposed().to_quaternion()
    trail = Vector((0, 0, 0))
    hit_pos = None
    gift_pos = []
    hb, hn = hit_blade
    hn2 = Vector((hn.x, hn.y, 0)).normalized()
    rest = Vector((hb.x, hb.y, 0)) + hn2 * 0.058
    for i in range(n):
        f = i + 1
        bp, bn = blade_pos[i]
        bn2 = Vector((bn.x, bn.y, 0))
        bn2 = bn2.normalized() if bn2.length > 1e-6 else Vector((0, -1, 0))
        target = Vector((bp.x, bp.y, 0)) + bn2 * 0.058
        target = target.lerp(rest, smooth(F_WIND[0] - 12, F_WIND[0] - 2, f))
        if f < F_HIT:
            trail = target if f == 1 else trail.lerp(target, 0.55)
            # it hops a little each time the stick taps it, settling before the wind-up
            hop = 0.009 * abs(math.sin(math.pi * f / 7.5)) * (1 - smooth(F_WIND[0] - 16, F_WIND[0] - 8, f))
            pos = Vector((trail.x, trail.y, 0.0225 + 0.0016 + hop))
            yaw = h1[i] + 0.25 * math.sin(f * 0.21) * (1 - smooth(F_WIND[0] - 12, F_WIND[0] - 2, f))
            q = Quaternion((0, 0, 1), yaw)
            hit_pos = pos.copy()
            hit_yaw = yaw
        else:
            s = clamp((warp(f) - F_HIT) / (warp(F_ARRIVE) - F_HIT))
            u = 1 - (1 - s) ** 2.4
            a, d = hit_pos, p_end
            b_ = a + Vector((0, -0.25, 0.30))
            c_ = d + F * 0.30 - U * 0.04
            pos = (1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b_ + 3 * (1 - u) * u ** 2 * c_ + u ** 3 * d
            ue = smoother(0.0, 1.0, u)
            q_start = Quaternion((0, 0, 1), hit_yaw)
            tumble = Quaternion(R, (1 - ue) * 2 * math.pi * 1.25) @ Quaternion(U, (1 - ue) * math.pi * 0.6)
            q = q_start.slerp(tumble @ q_end, smoother(0.0, 0.35, u))
        gift.location = pos
        gift.rotation_quaternion = q
        # cartoon squash and stretch where the stick hits it; back to its true size long before the close-up
        dt = warp(f) - F_HIT
        sq = 1 - 0.28 * math.exp(-dt / 1.6) * math.cos(dt * 1.9) if 0 <= dt < 9 else 1.0
        gift.scale = (1 / math.sqrt(sq), 1 / math.sqrt(sq), sq)
        key(gift, f, 'location', 'rotation_quaternion', 'scale')
        gift_pos.append(pos.copy())
    return p1, p2, gift_pos


# ----------------------------------------------------------------------------------------------- faces and gags
ONE, ZERO = (1.0, 1.0, 1.0), (0.0, 0.0, 0.0)


def lin_keys(ob, path, keys):
    """Keys (frame, value) on ob.<path>, linear. Swaps sit between frames, where no shutter samples them,
    so they stay clean under motion blur."""
    for f, v in keys:
        setattr(ob, path, v)
        ob.keyframe_insert(path, frame=f)
    for fc in fcurves_of(ob):
        if fc.data_path == path:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'


def blink(f0, open_=ONE):
    shut = (open_[0] * 1.06, open_[1], 0.08)
    return [(f0 - 1.6, open_), (f0 - 0.2, shut), (f0 + 0.6, shut), (f0 + 2.2, open_)]


def glint_blink(f0):
    return [(f0 - 1.1, ONE), (f0 - 0.7, ZERO), (f0 + 1.5, ZERO), (f0 + 1.9, ONE)]


def animate_faces(b1, b2):
    s = float(round(real_frame(F_HIT + 6)))    # the shooter's face lights up as the present takes off
    # shooter: blinks while skating, a cheeky grin on the deke, then ^^ eyes and a big laugh
    for e in b1.eyes:
        lin_keys(e, 'scale', [(1, ONE)] + blink(20) + blink(67) + [(s + 0.3, ONE), (s + 0.7, ZERO), (F_END, ZERO)])
    for g in b1.glints:
        lin_keys(g, 'scale', [(1, ONE)] + glint_blink(20) + glint_blink(67) + [(F_END, ONE)])
    for h in b1.happy:
        lin_keys(h, 'scale', [(1, ZERO), (s + 0.3, ZERO), (s + 0.7, (1.0, 1.0, 0.55)), (s + 2.5, (1.04, 1.0, 1.2)),
                              (s + 4.2, ONE), (F_END, ONE)])
    d0, d1 = F_DEKE - 2, F_CUT + 7
    grin = (0.72, 0.72, 0.72)
    lin_keys(b1.open, 'scale', [(1, ZERO), (d0 + 0.3, ZERO), (d0 + 1.8, grin), (d1 - 1.5, grin), (d1 + 0.3, ZERO),
                                (s + 0.3, ZERO), (s + 2.0, (1.12, 1.12, 1.12)), (s + 3.6, ONE), (F_END, ONE)])
    lin_keys(b1.smile, 'scale', [(1, ONE), (d0 + 0.3, ONE), (d0 + 0.7, ZERO), (d1 + 0.3, ZERO), (d1 + 0.7, ONE),
                                 (s + 0.3, ONE), (s + 0.7, ZERO), (F_END, ZERO)])
    # defender: a blink, wide eyes and an "o" when the present is pulled away, then the beanie drops over its eyes
    p0 = F_PLOP
    big = (1.22, 1.22, 1.22)
    for e in b2.eyes:
        lin_keys(e, 'scale', [(1, ONE)] + blink(30) + [(F_CUT - 2, ONE), (F_CUT, (1.34, 1.34, 1.34)),
                                                       (F_CUT + 2, big), (p0 + 1.3, big), (p0 + 1.7, ZERO), (F_END, ZERO)])
    for g in b2.glints:
        lin_keys(g, 'scale', [(1, ONE)] + glint_blink(30) + [(F_END, ONE)])
    m0, m1 = F_CUT - 2, 112
    lin_keys(b2.open, 'scale', [(1, ZERO), (m0 + 0.3, ZERO), (m0 + 2.0, (1.15, 1.15, 1.15)), (m0 + 3.5, ONE),
                                (m1, ONE), (m1 + 1.5, ZERO), (F_END, ZERO)])
    lin_keys(b2.smile, 'scale', [(1, ONE), (m0 + 0.3, ONE), (m0 + 0.7, ZERO), (m1 + 1.1, ZERO), (m1 + 1.5, ONE),
                                 (F_END, ONE)])
    rest_r, rest_l = (-0.12, 0.06, 0.0), (0.0, 0.006, 0.046)
    slip = float(A.get('slip', '0.27'))
    sl = (0.0, float(A.get('slipy', '-0.004')), float(A.get('slipz', '0.036')))
    lin_keys(b2.beanie, 'rotation_euler', [(1, rest_r), (p0 - 0.5, rest_r), (p0 + 2.0, (slip + 0.08, 0.06, 0.0)),
                                           (p0 + 4.0, (slip - 0.04, 0.07, 0.0)), (p0 + 6.0, (slip + 0.015, 0.06, 0.0)),
                                           (p0 + 8.0, (slip, 0.06, 0.0)), (F_END, (slip, 0.06, 0.0))])
    lin_keys(b2.beanie, 'location', [(1, rest_l), (p0 - 0.5, rest_l), (p0 + 2.0, sl), (F_END, sl)])


def build_dizzy(b2, M):
    """Three little gold stars that circle the defender's head after it falls."""
    ring = empty('DizzyRing', b2.head, (0.0, 0.0, 0.150))
    ring.rotation_mode = 'ZYX'          # tilt (X) applied after the spin (Z): the ring turns in its tilted plane
    stars = []
    for k in range(3):
        a = 2 * math.pi * k / 3
        d = Vector((math.cos(a), math.sin(a), 0.0))
        st = puffy_star(f'DizzyStar{k}', 0.031, 0.013, 0.009, M['star'], ring, d * 0.165)
        st.rotation_mode = 'QUATERNION'
        stars.append((st, d.to_track_quat('Z', 'Y')))
    p0 = F_PLOP
    for f in range(1, F_END + 1):
        t = max(0.0, warp(f) - p0)
        ring.rotation_euler = (0.32, 0.0, 0.17 * t)
        key(ring, f, 'rotation_euler')
        for k, (st, q0) in enumerate(stars):
            st.rotation_quaternion = q0 @ Quaternion((0, 0, 1), 0.30 * t + k)
            key(st, f, 'rotation_quaternion')
    for k, (st, _) in enumerate(stars):
        o = p0 + 0.6 + 0.9 * k
        lin_keys(st, 'scale', [(1, ZERO), (o, ZERO), (o + 2.4, (1.3, 1.3, 1.3)), (o + 4.4, (0.92, 0.92, 0.92)),
                               (o + 5.9, ONE), (F_END, ONE)])
    return ring


# ----------------------------------------------------------------------------------------------- camera, lights
def cam_setup():
    if PORTRAIT:
        return dict(C=Vector((0.02, -0.72, 0.31)), lens=45.0, fstop=2.8, d_end=0.034, off=(0.026, 0.0))
    return dict(C=Vector((0.02, -0.98, 0.33)), lens=42.0, fstop=3.2, d_end=0.029, off=(0.026, 0.0))


def look_basis(C, T):
    F = (T - C).normalized()
    R = F.cross(Vector((0, 0, 1))).normalized()
    U = R.cross(F).normalized()
    return F, R, U


def build_camera(info, p1, p2):
    cam_data = bpy.data.cameras.new('Cam')
    cam = link_obj(bpy.data.objects.new('Cam', cam_data))
    bpy.context.scene.camera = cam
    cam_data.lens = info['lens']
    cam_data.sensor_width = 36.0
    cam_data.sensor_fit = 'AUTO'
    cam_data.clip_start = 0.002
    cam_data.clip_end = 300
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_blades = 0
    cam.rotation_mode = 'QUATERNION'
    n = F_END
    w = 0.60 if PORTRAIT else 0.50
    xs = []
    for i in range(n):
        f = i + 1
        mix = lerp(w * p1[i].x + (1 - w) * p2[i].x, p1[i].x, smooth(92, 112, f))
        xs.append(mix * (1.0 if PORTRAIT else 0.8))
    xs = gaussian(xs, 7.0)
    final_T = Vector((xs[-1], 1.31, 0.22))
    C0 = info['C']
    F_end, R_end, U_end = look_basis(C0 + Vector((0, 0.06, 0)), final_T)
    info.update(F_end=F_end, R_end=R_end, U_end=U_end, C=C0 + Vector((0, 0.06, 0)))
    frames = []
    for i in range(n):
        f = i + 1
        C = C0 + Vector((0, 0.06 * smooth(1, 120, f), 0.0))
        T = Vector((xs[i], lerp(2.30, 1.31, smooth(56, 110, f)), 0.22))
        Fv, Rv, Uv = look_basis(C, T)
        q = Matrix((Rv, Uv, -Fv)).transposed().to_quaternion()
        shake = f - (F_ARRIVE - 1)
        if 0 <= shake < 9:
            amp = 0.006 * math.exp(-shake / 2.5)
            q = q @ Quaternion((1, 0, 0), amp * math.sin(shake * 2.7)) @ Quaternion((0, 1, 0), amp * math.cos(shake * 3.1))
        cam.location = C
        cam.rotation_quaternion = q
        key(cam, f, 'location', 'rotation_quaternion')
        frames.append((C, Fv))
    return cam, frames


def focus_keys(cam, frames, p1, gift_pos, info):
    n = F_END
    dist = []
    for i in range(n):
        f = i + 1
        C, Fv = frames[i]
        hero = Vector((p1[i].x, p1[i].y, 0.30))
        d_hero = (hero - C).dot(Fv)
        d_gift = max((gift_pos[i] - C).dot(Fv) - 0.045, 0.01)
        rack = smooth(F_HIT + 10, F_HIT + 26, f)     # stay on the cheering shooter, then pull to the present
        dist.append(math.exp(lerp(math.log(max(d_hero, 0.05)), math.log(d_gift), rack)))
    for i in range(n):
        f = i + 1
        cam.data.dof.focus_distance = dist[i]
        cam.data.dof.aperture_fstop = lerp(info['fstop'], 11.0, smooth(150, F_ARRIVE, f))
        cam.data.dof.keyframe_insert('focus_distance', frame=f)
        cam.data.dof.keyframe_insert('aperture_fstop', frame=f)


def area_light(name, loc, target, energy, color, size):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.color = color
    ld.size = size
    ob = link_obj(bpy.data.objects.new(name, ld))
    ob.location = loc
    d = (Vector(target) - Vector(loc)).normalized()
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = d.to_track_quat('-Z', 'Y')
    ob.visible_glossy = False
    ob.visible_transmission = False
    return ob


def build_lights(info):
    area_light('Key', (1.9, -0.7, 2.5), (0, 1.4, 0.3), 140.0, (1.0, 0.80, 0.60), 1.4)
    area_light('Fill', (-2.4, -0.9, 1.3), (0, 1.4, 0.3), 40.0, (0.70, 0.82, 1.0), 2.2)
    area_light('Kicker', (-1.2, 3.6, 0.9), (0, 1.2, 0.3), 70.0, (0.62, 0.74, 1.0), 1.5)
    area_light('Rim', (1.5, 3.6, 1.0), (0.1, 1.7, 0.35), float(A.get('rim', '95')), (1.0, 0.70, 0.42), 1.2)
    sd = bpy.data.lights.new('Moon', 'SUN')
    sd.energy = 1.1
    sd.color = (0.62, 0.74, 1.0)
    sd.angle = math.radians(1.5)
    sun = link_obj(bpy.data.objects.new('Moon', sd))
    sun.rotation_euler = (math.radians(-62), math.radians(14), 0)
    # soft frontal light for the last close-up, so the paper reads like the page
    C, F = info['C'], info['F_end']
    end = area_light('EndLight', C - F * 0.35 + info['U_end'] * 0.12, C + F * 0.2, 0.0, (1.0, 0.93, 0.82), 0.6)
    for f, e in ((1, 0.0), (148, 0.0), (F_ARRIVE - 4, END_LIGHT), (F_END, END_LIGHT)):
        end.data.energy = e
        end.data.keyframe_insert('energy', frame=f)


# ----------------------------------------------------------------------------------------------- render setup
def setup_render():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == 'OPTIX'
    sc.cycles.device = 'GPU'
    sc.cycles.samples = SAMPLES
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.015
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.cycles.denoising_use_gpu = True
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 4
    sc.cycles.transmission_bounces = 4
    sc.cycles.transparent_max_bounces = 8
    sc.cycles.volume_bounces = 0
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.blur_glossy = 0.5
    sc.cycles.sample_clamp_indirect = 6.0
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 1, F_END
    rx, ry = (1080, 1920) if PORTRAIT else (1920, 1080)
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    sc.render.resolution_percentage = SCALE
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.5
    sc.render.use_persistent_data = True
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = LOOK
    sc.view_settings.exposure = EXPOSURE
    im = sc.render.image_settings
    if hasattr(im, 'media_type'):
        im.media_type = 'IMAGE'
    im.file_format = 'PNG'
    im.color_mode = 'RGB'
    im.color_depth = '8'

    ng = bpy.data.node_groups.new('Comp', 'CompositorNodeTree')
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new('CompositorNodeRLayers')
    gl = ng.nodes.new('CompositorNodeGlare')
    try:
        gl.inputs['Type'].default_value = 'Bloom'
    except Exception as e:
        print('[bh] glare type', e)
    gl.inputs['Quality'].default_value = 'High'
    gl.inputs['Threshold'].default_value = 1.0
    gl.inputs['Strength'].default_value = 0.55
    gl.inputs['Size'].default_value = 0.72
    out = ng.nodes.new('NodeGroupOutput')
    ng.links.new(rl.outputs['Image'], gl.inputs['Image'])
    ng.links.new(gl.outputs[0], out.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M = make_materials()
    build_environment(M)
    b1 = build_bear('Shooter', M, 'santa')
    b2 = build_bear('Defender', M, 'beanie')
    b2.loose = empty('LooseStick')
    b2.loose.rotation_mode = 'QUATERNION'
    build_stick_parts('Loose', M, b2.loose)
    gift = build_gift(M)
    info = cam_setup()
    p1 = [catmull(B1_KEYS, f) for f in range(1, F_END + 1)]
    p2 = [catmull(B2_KEYS, f) for f in range(1, F_END + 1)]
    cam, frames = build_camera(info, p1, p2)
    p1, p2, gift_pos = animate(b1, b2, gift, info)
    animate_faces(b1, b2)
    build_dizzy(b2, M)
    focus_keys(cam, frames, p1, gift_pos, info)
    build_lights(info)
    snow_mod, snow_id = build_snowfall(M)
    spray_ob, spray_mod, spray_id = build_spray(M, None)
    stop_pos = p1[F_STOP - 1]
    spray_ob.location = (stop_pos.x, stop_pos.y - 0.05, 0.01)
    snow_in = getattr(snow_mod.properties.inputs, snow_id)       # Blender 5.2: modifier inputs live here
    spray_in = getattr(spray_mod.properties.inputs, spray_id)
    for f in range(1, F_END + 1):
        snow_in.value = 4.0 + warp(f) / FPS
        snow_in.keyframe_insert('value', frame=f)
        spray_in.value = (f - (F_STOP - 3)) / FPS if f >= F_STOP - 3 else -1.0
        spray_in.keyframe_insert('value', frame=f)
    setup_render()
    sc = bpy.context.scene
    if A.get('checkswap') == '1':
        for f in (40, 59, 60, 61, 80):
            sc.frame_set(f)
            print('[bh] swap f%d loose=%.2f held=%.2f' % (f, b2.loose.scale.x, b2.stick.scale.x))
    if SAVE_BLEND:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, SAVE_BLEND))
    if NO_RENDER:
        return
    if FRAMES == 'all':
        frames_list = list(range(1, F_END + 1))
    else:
        frames_list = []
        for part in FRAMES.split(','):
            if '-' in part:
                a, b = part.split('-')
                frames_list += list(range(int(a), int(b) + 1))
            else:
                frames_list.append(int(part))
    os.makedirs(OUT, exist_ok=True)
    for f in frames_list:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(OUT, f'f{f:04d}.png')
        bpy.ops.render.render(write_still=True)
        print(f'[bh] wrote frame {f}', flush=True)


if __name__ == '__main__':      # dog_hockey.py imports this file for its scene, helpers and render setup
    main()
