"""oliver.py -- Oliver's near-photoreal head for the dog hockey film (agent head_oliver).

    build_head(tag, M, neck, bh) -> dict(head, eyes, lids, ears, smile, open, blep, tongue)

Oliver: a young black-and-white parti/roan American cocker spaniel, curly. His head and ears read BLACK in every
photo (IMG_4814, IMG_4743, IMG_4515): crown, forehead, cheeks and ears black with a soft brownish-black sheen on the
curl highlights (warm-brown strand tips), at most a faint grey sprinkle on the forehead; soft loose wavy curls (the
dry coat of IMG_4515, CB3672BB, IMG_4353), a round dome, a salt-and-pepper muzzle and grey-white chin beard, a thin
white blaze from the stop up the forehead, deep warm-brown eyes set high over a deep muzzle, a black wet leathery
nose, long wavy ears hanging from the sides of the skull and fanning out below the chin.

How it is built (all in head-local units; the head object is scaled by DEF['scale'], so everything scales together):
  skin     metaball sculpt (domed cranium, steep stop, broad deep square muzzle with pendulous flews, cheeks,
           neck down into the body); the eye sockets are then carved so the skin meets the eyeball along an
           almond opening, its rim stored as the point attribute ho_rim (black, wet lid margins in mat_skin)
  eyes     eyeball + warm-brown iris disc (radial fibres, crypts, collarette, limbal ring, pupil about half the
           iris) under one clear refractive cornea whose seam hides under the lids; upper lid = a shell pivoting on
           the eye centre (film values: -1.15 open, -1.40 wide, ~-0.2..0 squint/half, +1.25 shut) with short fur
           and lashes; the opening is a little hooded, so the lid covers the top of the iris
  nose     explicit mesh: rounded wedge, top planum sloping to the bridge, philtrum groove, comma nostrils with
           alar slits (depth in the attribute ho_pit), cobblestone wet-leather shader
  mouth    smile = the black lip margin (tube); open = Oliver's surprised "o" (lip ring, mouth, tongue, canines)
  ears     metaball leathers on pivots set low on the sides of the skull (about level with the eyes, as on a
           cocker), flaring out toward the tips; rest pose = rotation (0, 0, 0)
  fur      fur_kit: soft wavy-curly coat in loose locks (forehead, brow, crown, topknot, temples, beard, throat,
           neck-ruff zones), short face hair combed back from the nose, long wavy black ear locks fanning out,
           short lid fur; the black coat's strand tips lean warm brown (the painted tip colour ho_tip and the ear
           material, DEF tip_warm / ear_warm; grey tips kept on the muzzle, beard, blaze and throat); whiskers and
           lashes are explicit curves; the corneas and nose join fur_kit's light-twin receivers
  catch    a small glossy-only card on the neck, light-linked to the eyes and nose: catchlights at any angle

Head-local frame: origin at the skull centre, -Y is where the face points, +Z up, +X the dog's left.
Every DEF value can be overridden from the command line as --bh-ho_<name> <value> (for experiments).
"""
import math
import os
import sys
import time

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for _p in (ROOT, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

HEAD_LOC = (0.0, -0.012, 0.114)       # the film's spaniel head offset from the neck empty
K_MB = 0.5748                         # isolated metaball surface radius per unit radius (stiffness 2)


def log(*a):
    print('[oliver]', *a, flush=True)


# ----------------------------------------------------------------------------------------------- parameters
DEF = dict(
    scale=1.12,          # head object scale
    res=0.0021,          # skin metaball resolution (local units)
    eye_x=0.039,         # eye centres, local units: set high over the deep muzzle, as on a cocker
    eye_z=0.013,
    eye_out=0.15,        # gaze: outward and upward tilt of the eye axes
    eye_up=0.04,
    eye_depth=0.0094,    # eye centre below the skin along the gaze
    er=0.0170,           # eyeball radius
    ri=0.0114,           # iris radius
    rp=0.0068,           # pupil radius (r8, the cute pass: bigger and darker eyes; was 0.0056, half the iris)
    open_w=0.0106,       # lid opening half width / half height
    open_h=0.0103,
    hood=1.0,            # upper half of the opening relative to the lower (r8: round and open; was 0.84, a hooded
                         # look that read as heavy-lidded close up). The opening stays inside the iris: no white shows
    fur=1.0,             # 0 renders the bare sculpt
    catch=110.0,         # catchlight card emission
    dens=1.0,            # fur density factor
    coat_dens=7.0e5,     # curly coat: soft, loose wavy curls (dry coat), not tight ringlets
    coat_len=0.027,
    curl_r=0.0065,
    curl_turns=1.3,
    clump=0.45,
    clump_pow=0.5,
    clump_rand=0.30,
    frizz=0.17,
    jitter=0.15,
    len_rand=0.5,
    lock_size=30,
    flat=0.55,
    droop=0.2,
    r_root=0.00009,
    coat_segs=20,        # points per coat strand (1.3 turns need no more)
    ear_dens=9.0e5,      # ear locks: long, loose and wavy, fanning out below the chin
    ear_len=0.095,
    ear_curl_r=0.010,
    ear_turns=1.4,
    ear_segs=24,
    ear_fan=0.8,         # sideways comb of the ear hair (fans the bottoms out)
    ear_oy=0.004,        # ear root: a ray from (0, ear_oy, ear_oz) toward (+-1, ear_ay, ear_az) meets the skull;
    ear_oz=0.008,        # set low, about level with the eyes, as on a cocker (the leathers hang from the sides of
    ear_ay=-0.03,        # the skull, so the crown is a round dome of its own)
    ear_az=0.12,
    ear_lz=0.9,          # ear leather length factor (below the root): shorter, so the lower set keeps the tips up
    ear_flare=0.008,     # extra outward set of the leather's lower half (local units at the tip): a bell shape;
                         # with ear_lz 0.9 the leathers clear the bib and the arms in every film frame
    tip_warm=0.5,        # strand tips of the black coat and face: 1 = TIP_WARM, 0 = TIP_GREY; half-way gives the soft
                         # brownish-black sheen of IMG_4814 (at 1 the backlit ear edges turn auburn in the film light)
    ear_warm=0.5,        # the same for the ear locks
)


def params(bh):
    P = dict(DEF)
    for k in DEF:
        v = bh.A.get('ho_' + k)
        if v is not None:
            P[k] = float(v)
    return P


# ----------------------------------------------------------------------------------------------- geometry helpers
def mb_mesh(name, elems, res, bh):
    """Metaball mesh. Elements: (kind, co, radii[, stiffness[, rotation quaternion]]); kind B ball (radius), E
    ellipsoid (radii), NB / N negative ball / ellipsoid. Radii are the isolated surface radii."""
    mb = bpy.data.metaballs.new(name + 'MB')
    mb.resolution = res
    mb.render_resolution = res
    mb.threshold = 0.6
    for el in elems:
        kind, co, radii = el[0], el[1], el[2]
        stiff = el[3] if len(el) > 3 else 2.0
        if kind in ('E', 'N'):
            e = mb.elements.new(type='ELLIPSOID')
            r = max(radii)
            e.radius = r / K_MB
            e.size_x, e.size_y, e.size_z = radii[0] / r, radii[1] / r, radii[2] / r
        else:
            e = mb.elements.new(type='BALL')
            e.radius = radii / K_MB
        e.co = co
        e.stiffness = stiff
        if len(el) > 4 and el[4] is not None:
            e.rotation = el[4]
        if kind in ('N', 'NB'):
            e.use_negative = True
    ob = bh.link_obj(bpy.data.objects.new(name + 'MBO', mb))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.metaballs.remove(mb)
    me.name = name
    return me


def lathe(name, prof, segs, mat, parent, bh, loc=(0, 0, 0), smooth=True):
    """Surface of revolution about local Y through prof [(r, y), ...]. Going from +y to -y the normals face out."""
    bm = bmesh.new()
    rings = []
    for r, y in prof:
        if r < 1e-8:
            rings.append([bm.verts.new((0.0, y, 0.0))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * k / segs), y, r * math.sin(2 * math.pi * k / segs)))
                          for k in range(segs)])
    for a, b in zip(rings, rings[1:]):
        for k in range(segs):
            k1 = (k + 1) % segs
            if len(a) == 1 and len(b) == 1:
                continue
            if len(a) == 1:
                bm.faces.new((a[0], b[k1], b[k]))
            elif len(b) == 1:
                bm.faces.new((a[k], a[k1], b[0]))
            else:
                bm.faces.new((a[k], a[k1], b[k1], b[k]))
    return bh.mesh_obj(name, bh.bm_to_mesh(name, bm), mat, parent, loc, smooth_shade=smooth)


def surface_fn(me):
    bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [p.vertices[:] for p in me.polygons])

    def surf(direction, origin=(0.0, 0.0, 0.0), fallback=0.08):
        o = Vector(origin)
        d = Vector(direction).normalized()
        loc, nor, _, _ = bvh.ray_cast(o, d)
        if loc is None:
            return o + d * fallback, d
        if nor.dot(d) < 0:
            nor = -nor
        return loc, nor
    return surf, bvh


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------------------------- shader helpers
class SB:
    """A small shader-node builder."""

    def __init__(self, nt):
        self.nt, self.N, self.L = nt, nt.nodes, nt.links

    def _in(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
        else:
            sock.default_value = v

    @staticmethod
    def sock(coll, ident):
        for s in coll:
            if s.identifier == ident:
                return s
        raise KeyError(ident)

    def node(self, kind, **props):
        n = self.N.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def coord(self, kind='Object'):
        return self.node('ShaderNodeTexCoord').outputs[kind]

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self._in(n.inputs[i], v)
        return n.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        n = self.node('ShaderNodeVectorMath', operation=op)
        self._in(n.inputs[0], a)
        self._in(n.inputs[1], b)
        if scale is not None:
            self._in(n.inputs['Scale'], scale)
        if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE'):
            return n.outputs['Value']
        return n.outputs['Vector']

    def sep(self, v):
        n = self.node('ShaderNodeSeparateXYZ')
        self._in(n.inputs[0], v)
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def comb(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            self._in(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, fac, a, b, kind='RGBA', blend=None):
        n = self.node('ShaderNodeMix', data_type=kind)
        if blend:
            n.blend_type = blend
        suf = {'FLOAT': 'Float', 'VECTOR': 'Vector', 'RGBA': 'Color'}[kind]
        self._in(self.sock(n.inputs, 'Factor_Float'), fac)
        self._in(self.sock(n.inputs, 'A_' + suf), a)
        self._in(self.sock(n.inputs, 'B_' + suf), b)
        return self.sock(n.outputs, 'Result_' + suf)

    def ramp(self, x, lo, hi, to_lo=0.0, to_hi=1.0, kind='SMOOTHSTEP'):
        n = self.node('ShaderNodeMapRange', interpolation_type=kind)
        self._in(n.inputs['Value'], x)
        n.inputs['From Min'].default_value = lo
        n.inputs['From Max'].default_value = hi
        n.inputs['To Min'].default_value = to_lo
        n.inputs['To Max'].default_value = to_hi
        return n.outputs['Result']

    def noise(self, vec, scale, detail=2.0, rough=0.5, dist=0.0):
        n = self.node('ShaderNodeTexNoise')
        self._in(n.inputs['Vector'], vec)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = dist
        return n.outputs['Fac']

    def voronoi(self, vec, scale, feature='F1', rand=1.0):
        n = self.node('ShaderNodeTexVoronoi', feature=feature)
        self._in(n.inputs['Vector'], vec)
        n.inputs['Scale'].default_value = scale
        n.inputs['Randomness'].default_value = rand
        return n.outputs['Distance']

    def bump(self, h, strength, distance, normal=None):
        n = self.node('ShaderNodeBump')
        n.inputs['Strength'].default_value = strength
        n.inputs['Distance'].default_value = distance
        self._in(n.inputs['Height'], h)
        self._in(n.inputs['Normal'], normal)
        return n.outputs['Normal']

    def attr(self, name, out='Fac'):
        n = self.node('ShaderNodeAttribute', attribute_name=name)
        return n.outputs[out]

    def ellipsoid_mask(self, co, c, r, soft):
        d = self.vmath('LENGTH', self.vmath('DIVIDE', self.vmath('SUBTRACT', co, tuple(c)), tuple(r)))
        return self.ramp(d, 1 - soft, 1 + soft, 1.0, 0.0)


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, SB(nt), out


def principled(sb, **vals):
    p = sb.node('ShaderNodeBsdfPrincipled')
    names = {'base': 'Base Color', 'rough': 'Roughness', 'spec': 'Specular IOR Level', 'coat': 'Coat Weight',
             'coat_rough': 'Coat Roughness', 'sss': 'Subsurface Weight', 'sss_r': 'Subsurface Radius',
             'sss_s': 'Subsurface Scale', 'sheen': 'Sheen Weight', 'sheen_rough': 'Sheen Roughness',
             'normal': 'Normal', 'emit': 'Emission Color', 'emit_s': 'Emission Strength', 'ior': 'IOR',
             'metal': 'Metallic', 'coat_ior': 'Coat IOR'}
    for k, v in vals.items():
        sb._in(p.inputs[names.get(k, k)], v)
    return p


def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = (lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return (f(c[0]), f(c[1]), f(c[2]), 1.0)


# ----------------------------------------------------------------------------------------------- markings
BLACK = srgb('#151211')               # a warm black (IMG_4814): the head and ears read black, not charcoal
SKIN_DARK = srgb('#1e1b1c')
SKIN_PALE = srgb('#a99289')
WHITE = srgb('#ece9e3')
TIP_WARM = srgb('#3c312b')            # strand tips of the black coat: a soft brownish-black sheen on the curls
                                      # (a stronger brown read as chocolate under the film's warm lights)
TIP_GREY = srgb('#3a3634')            # strand tips on the grey and white zones (muzzle, beard, blaze, throat)


def markings(L):
    """Colour zones in head-local units: (centre, radii, kind, colour or (colour, fraction), softness). kind 'col'
    paints the root colour, 'speck' turns that fraction of strands to the colour (roan)."""
    ny = L['nose_y']
    ex, ez = L['eye_x'], L['eye_z']
    return [
        # the head is black (IMG_4814, IMG_4743, IMG_4515): only a faint grey sprinkle on the forehead above the
        # blaze, none over the crown, temples or ears
        ((0, -0.050, 0.034), (0.026, 0.022, 0.022), 'speck', (srgb('#8a847e'), 0.06), 0.5),
        # solid black round each eye, up over the brows and down the cheeks
        ((ex, -0.048, ez), (0.030, 0.028, 0.032), 'col', BLACK, 0.45),
        ((-ex, -0.048, ez), (0.030, 0.028, 0.032), 'col', BLACK, 0.45),
        # the muzzle: salt-and-pepper roan, greyer toward the lips
        ((0, ny + 0.034, -0.030), (0.040, 0.044, 0.036), 'col', srgb('#444242'), 0.35),
        ((0, ny + 0.034, -0.030), (0.040, 0.044, 0.036), 'speck', (srgb('#c8c3bb'), 0.60), 0.35),
        ((0, ny + 0.020, -0.050), (0.036, 0.038, 0.024), 'speck', (WHITE, 0.38), 0.4),
        # the bridge just behind the nose: grey ticked
        ((0, ny + 0.022, -0.006), (0.016, 0.024, 0.012), 'speck', (srgb('#c9c4bc'), 0.50), 0.45),
        # thin white blaze from the stop up the forehead, between the eyes
        ((0, ny + 0.062, 0.013), (0.0022, 0.016, 0.022), 'col', srgb('#d2cec7'), 0.45),
        # chin beard: grey-white, and the white throat
        ((0, ny + 0.040, -0.070), (0.032, 0.036, 0.022), 'col', srgb('#aaa69f'), 0.4),
        ((0, ny + 0.040, -0.070), (0.032, 0.036, 0.022), 'speck', (WHITE, 0.62), 0.4),
        ((0, -0.030, -0.110), (0.050, 0.055, 0.050), 'col', WHITE, 0.4),
    ]


# ----------------------------------------------------------------------------------------------- materials
def mat_skin(tag, zones):
    """Skin under the coat: dark under black hair, pale pink-grey under white, with the lid rims (attribute
    ho_rim) dark, wet and glossy."""
    m, sb, out = new_mat(f'{tag}_HOSkin')
    co = sb.coord()
    col = SKIN_DARK
    for c, r, kind, zc, soft in zones:
        if kind == 'col':
            tint = SKIN_PALE if sum(zc[:3]) > 1.2 else (SKIN_DARK if sum(zc[:3]) < 0.1 else srgb('#5d5452'))
            col = sb.mix(sb.ellipsoid_mask(co, c, r, soft), col, tint)
    spots = sb.ramp(sb.noise(co, 160.0, 3.0), 0.52, 0.60)               # roan skin is spotted
    col = sb.mix(sb.math('MULTIPLY', spots, 0.6), col, SKIN_DARK)
    rim = sb.attr('ho_rim')
    col = sb.mix(rim, col, srgb('#060505'))
    rough = sb.mix(rim, 0.62, 0.25, kind='FLOAT')
    nrm = sb.bump(sb.noise(co, 900.0, 2.0), 0.25, 0.0004)
    p = principled(sb, base=col, rough=rough, spec=0.4, sss=0.12, sss_r=(1.0, 0.45, 0.3), sss_s=0.003,
                   sheen=0.25, sheen_rough=0.5, normal=nrm)
    sb.L.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_sclera(tag):
    """The bit of eyeball around the iris: dark pigmented conjunctiva, a little paler toward the back."""
    m, sb, out = new_mat(f'{tag}_HOSclera')
    co = sb.coord()
    _, y, _ = sb.sep(co)
    back = sb.ramp(y, -0.0116, -0.0088)
    col = sb.mix(back, srgb('#120c09'), srgb('#7d7069'))
    vein = sb.ramp(sb.noise(co, 700.0, 4.0, dist=1.5), 0.6, 0.75)
    col = sb.mix(sb.math('MULTIPLY', vein, 0.0), col, srgb('#7a2a22'))      # r8: no red veins (read as a red ring)
    p = principled(sb, base=col, rough=0.08, spec=0.6, coat=1.0, coat_rough=0.03, sss=0.2,
                   sss_r=(1.0, 0.5, 0.4), sss_s=0.002)
    sb.L.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_iris(tag, P):
    """Deep warm-brown iris (IMG_4814; the old medium brown read orange under the film's warm lights): radial fibres
    and crypts, a soft collarette just outside the pupil, a thin limbal ring and a black pupil about half the iris."""
    m, sb, out = new_mat(f'{tag}_HOIris')
    co = sb.coord()
    x, _, z = sb.sep(co)
    r = sb.math('DIVIDE', sb.vmath('LENGTH', sb.comb(x, 0.0, z)), P['ri'])          # 0 centre .. 1 limbus
    ang_v = sb.vmath('NORMALIZE', sb.comb(x, z, 0.0))
    fib_co = sb.comb(sb.math('MULTIPLY', sb.sep(ang_v)[0], 9.0), sb.math('MULTIPLY', sb.sep(ang_v)[1], 9.0),
                     sb.math('MULTIPLY', r, 1.2))
    fib = sb.noise(fib_co, 4.0, 6.0, rough=0.62)                                       # radial streaks
    crypt = sb.ramp(sb.voronoi(sb.comb(sb.math('MULTIPLY', sb.sep(ang_v)[0], 5.0),
                                       sb.math('MULTIPLY', sb.sep(ang_v)[1], 5.0), sb.math('MULTIPLY', r, 3.0)),
                               2.5), 0.05, 0.22, 1.0, 0.0)
    col = sb.mix(sb.ramp(fib, 0.35, 0.68), srgb('#33231a'), srgb('#4c3424'))      # r8: a shade darker, less orange
    col = sb.mix(sb.math('MULTIPLY', crypt, 0.25), col, srgb('#281a11'))
    rr = P['rp'] / P['ri']                                                              # collarette just outside the pupil
    gold = sb.math('MULTIPLY', sb.ramp(r, rr, rr + 0.06), sb.ramp(r, rr + 0.12, rr + 0.24, 1.0, 0.0))
    col = sb.mix(sb.math('MULTIPLY', gold, 0.30), col, srgb('#6e4f36'))
    col = sb.mix(sb.ramp(r, 0.93, 1.0), col, srgb('#22160e'))                          # limbal ring
    col = sb.mix(sb.ramp(r, 1.0, 1.06), col, srgb('#120b08'))                          # pigmented sclera
    pupil = sb.ramp(r, P['rp'] / P['ri'] - 0.02, P['rp'] / P['ri'] + 0.03, 1.0, 0.0)
    col = sb.mix(pupil, col, (0.004, 0.003, 0.003, 1.0))
    nrm = sb.bump(sb.math('ADD', fib, sb.math('MULTIPLY', crypt, -0.5)), 0.5, 0.0002)
    p = principled(sb, base=col, rough=0.45, spec=0.3, normal=nrm)
    sb.L.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_cornea(tag):
    """Clear cornea: refractive glass to the camera and to reflections; transparent for shadow and diffuse rays,
    so the iris under it is lit."""
    m, sb, out = new_mat(f'{tag}_HOCornea')
    glass = sb.node('ShaderNodeBsdfGlass')
    glass.inputs['IOR'].default_value = 1.376
    glass.inputs['Roughness'].default_value = 0.0
    glass.inputs['Color'].default_value = (1, 1, 1, 1)
    tr = sb.node('ShaderNodeBsdfTransparent')
    lp = sb.node('ShaderNodeLightPath')
    fac = sb.math('MAXIMUM', lp.outputs['Is Shadow Ray'], lp.outputs['Is Diffuse Ray'])
    mx = sb.node('ShaderNodeMixShader')
    sb.L.new(fac, mx.inputs[0])
    sb.L.new(glass.outputs[0], mx.inputs[1])
    sb.L.new(tr.outputs[0], mx.inputs[2])
    sb.L.new(mx.outputs[0], out.inputs['Surface'])
    return m


def mat_lid(tag):
    """Upper lid: black skin with a fine short-hair sheen; the margin (lid-local z near 0) dark and wet."""
    m, sb, out = new_mat(f'{tag}_HOLid')
    co = sb.coord()
    _, _, z = sb.sep(co)
    margin = sb.ramp(z, 0.0004, 0.0030, 1.0, 0.0)
    col = sb.mix(margin, srgb('#151315'), srgb('#080707'))
    rough = sb.mix(margin, 0.75, 0.25, kind='FLOAT')
    nrm = sb.bump(sb.noise(co, 2500.0, 2.0), 0.5, 0.0003)
    p = principled(sb, base=col, rough=rough, spec=0.3, sheen=0.8, sheen_rough=0.3, normal=nrm)
    sb.L.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_nose(tag):
    """Leathery dog nose: cobblestone bumps, darker grooves, moist sheen; deep nostrils darkened by AO."""
    m, sb, out = new_mat(f'{tag}_HONose')
    co = sb.coord()
    cell = sb.voronoi(co, 1150.0, 'DISTANCE_TO_EDGE', 1.0)
    groove = sb.ramp(cell, 0.0, 0.12, 1.0, 0.0)
    fine = sb.noise(co, 2600.0, 2.0)
    h = sb.math('ADD', sb.ramp(cell, 0.0, 0.35), sb.math('MULTIPLY', fine, 0.15))
    col = sb.mix(groove, srgb('#121111'), srgb('#060505'))
    pit = sb.ramp(sb.attr('ho_pit'), 0.15, 0.75)
    col = sb.mix(pit, col, (0.0015, 0.0012, 0.0012, 1))
    rough = sb.mix(groove, 0.34, 0.6, kind='FLOAT')
    nrm = sb.bump(h, 0.8, 0.0002)
    p = principled(sb, base=col, rough=rough, spec=0.5, coat=0.40, coat_rough=0.20, normal=nrm)
    sb.L.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def simple(tag, name, **vals):
    m, sb, out = new_mat(f'{tag}_HO{name}')
    p = principled(sb, **vals)
    sb.L.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_hair_curves(tag, name, melanin, rough=0.3, redness=0.3, coat=0.0):
    m, sb, out = new_mat(f'{tag}_HO{name}')
    h = sb.node('ShaderNodeBsdfHairPrincipled')
    h.parametrization = 'MELANIN'
    h.inputs['Melanin'].default_value = melanin
    h.inputs['Melanin Redness'].default_value = redness
    h.inputs['Roughness'].default_value = rough
    h.inputs['Radial Roughness'].default_value = 0.4
    h.inputs['Coat'].default_value = coat
    h.inputs['Random Color'].default_value = 0.1
    sb.L.new(h.outputs[0], out.inputs['Surface'])
    return m


def mat_catch(tag, strength):
    m, sb, out = new_mat(f'{tag}_HOCatch')
    em = sb.node('ShaderNodeEmission')
    em.inputs['Color'].default_value = (1.0, 0.97, 0.92, 1)
    em.inputs['Strength'].default_value = strength
    tr = sb.node('ShaderNodeBsdfTransparent')
    lp = sb.node('ShaderNodeNewGeometry')
    mx = sb.node('ShaderNodeMixShader')
    sb.L.new(lp.outputs['Backfacing'], mx.inputs[0])
    sb.L.new(em.outputs[0], mx.inputs[1])
    sb.L.new(tr.outputs[0], mx.inputs[2])
    sb.L.new(mx.outputs[0], out.inputs['Surface'])
    return m


# ----------------------------------------------------------------------------------------------- the sculpt
def skin_elements():
    """The skull, face, muzzle, flews, chin, cheeks and neck as metaball elements (local units)."""
    return [
        ('E', (0, 0.012, 0.016), (0.071, 0.066, 0.063)),            # domed cranium, short, round and broad
        ('E', (0, -0.030, 0.024), (0.044, 0.032, 0.040)),           # forehead rising steeply from the stop
        ('B', (0.028, -0.048, 0.022), 0.017), ('B', (-0.028, -0.048, 0.022), 0.017),       # brows
        ('E', (0, -0.030, -0.008), (0.064, 0.036, 0.037)),          # orbital / cheekbone block, broad
        ('E', (0, -0.078, -0.034), (0.035, 0.032, 0.030)),          # muzzle, back half: broad and deep
        ('E', (0, -0.093, -0.035), (0.033, 0.024, 0.028)),          # muzzle, front half
        ('E', (0, -0.087, -0.019), (0.026, 0.032, 0.012)),          # flat, square bridge
        ('E', (0.026, -0.088, -0.053), (0.019, 0.029, 0.025)),      # flews: deep, square, pendulous
        ('E', (-0.026, -0.088, -0.053), (0.019, 0.029, 0.025)),
        ('E', (0, -0.078, -0.064), (0.022, 0.029, 0.013)),          # lower jaw and chin
        ('B', (0.043, -0.048, -0.032), 0.023), ('B', (-0.043, -0.048, -0.032), 0.023),     # cheeks
        ('E', (0, 0.016, -0.058), (0.050, 0.056, 0.048)),           # throat and nape
        ('E', (0, 0.022, -0.112), (0.048, 0.050, 0.052)),           # neck, down into the body
    ]


def cornea_base(P):
    return min(P['er'] * 0.86, P['open_w'] + 0.0014)


def eye_surface_h(P, r):
    """Height of the front of the eye (cornea or eyeball, whichever is higher) at lateral radius r (arrays)."""
    er, dlt = P['er'], 0.0008
    rcb = cornea_base(P)
    ycb = math.sqrt(er * er - rcb * rcb)
    k = er + dlt - ycb
    rc = (rcb * rcb + k * k) / (2 * k)
    c0 = er + dlt - rc
    ball = np.sqrt(np.clip(er * er - r * r, 0.0, None))
    corn = np.where(r < rcb, c0 + np.sqrt(np.clip(rc * rc - r * r, 0.0, None)), 0.0)
    return np.maximum(ball, corn)


def eye_frames(P, surf):
    """Eye centre and frame per side (+X first): placed under the skin along the gaze."""
    out = []
    for sx in (1, -1):
        n = Vector((P['eye_out'] * sx, -1.0, P['eye_up'])).normalized()
        o = Vector((P['eye_x'] * sx, -0.020, P['eye_z']))
        hit, _ = surf(n, o)
        E = hit - n * P['eye_depth']
        q = n.to_track_quat('-Y', 'Z')
        R = q.to_matrix()
        out.append(dict(sx=sx, E=E, n=n, q=q, side=R.col[0].copy(), up=R.col[2].copy()))
    return out


def carve_sockets(me, frames, P):
    """Pull the skin into each eye so it meets the eyeball along an almond opening (the lid margins); skin inside
    the opening tucks behind the eyeball. Stores the lid-rim mask as the point attribute ho_rim."""
    nv = len(me.vertices)
    co = np.empty(nv * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    rim = np.zeros(nv)
    er, Aw, Ah = P['er'], P['open_w'], P['open_h']
    ycb = math.sqrt(er * er - cornea_base(P) ** 2)               # the iris plane: hidden skin goes behind it
    RHO_OUT = 2.0
    for f in frames:
        E, sx_v, up_v, n_v = (np.array(f[k][:]) for k in ('E', 'side', 'up', 'n'))
        q = co - E
        a, b, h = q @ sx_v, q @ up_v, q @ n_v
        Ab = np.where(b > 0.0, Ah * P['hood'], Ah)                  # the upper lid sits a little lower: soft look
        rho = np.sqrt((a / Aw) ** 2 + (b / Ab) ** 2) + 1e-9
        sel = (h > -0.004) & (rho < RHO_OUT)
        edge_r = np.sqrt(a * a + b * b) / rho                       # lateral radius of the opening edge here
        h_margin = eye_surface_h(P, edge_r) + 0.0003
        t = smoothstep(1.0, RHO_OUT, rho)
        h_eye = np.sqrt(np.clip(er * er - (a * a + b * b), 0.0, None))
        h_new = np.where(rho < 1.0, np.minimum(h_eye - 0.0035, ycb - 0.0022), h_margin + (h - h_margin) * t)
        new = E + np.outer(a, sx_v) + np.outer(b, up_v) + np.outer(h_new, n_v)
        co[sel] = new[sel]
        rim = np.maximum(rim, np.where(sel, smoothstep(1.45, 1.02, rho), 0.0))
    me.vertices.foreach_set('co', co.ravel())
    at = me.attributes.new('ho_rim', 'FLOAT', 'POINT')
    at.data.foreach_set('value', rim)
    me.update()


# ----------------------------------------------------------------------------------------------- parts
def build_eye(tag, f, head, P, mats, bh):
    sx = f['sx']
    piv = bh.empty(f'{tag}_eyepiv{sx}', head, f['E'])
    piv.rotation_mode = 'QUATERNION'
    piv.rotation_quaternion = f['q']
    er, ri = P['er'], P['ri']
    rcb, dlt = cornea_base(P), 0.0008
    ycb = math.sqrt(er * er - rcb * rcb)
    th_c = math.asin(rcb / er)
    prof = [(er * math.sin(t), er * math.cos(t)) for t in np.linspace(0.0, math.pi - th_c, 30)]
    eye = lathe(f'{tag}_eye{sx}', prof, 56, mats['sclera'], piv, bh)
    # iris disc out to the cornea's base (dark sclera beyond the iris), its pupil margin a touch forward
    iprof = [(rcb * u, -ycb + 0.0002 - 0.0005 * max(0.0, 1 - (rcb * u / ri) ** 2)) for u in np.linspace(1.0, 0.0, 20)]
    lathe(f'{tag}_iris{sx}', iprof, 56, mats['iris'], piv, bh)
    # cornea: one smooth clear cap over the whole visible eye; its seam with the eyeball lies under the lids
    k = er + dlt - ycb
    rc = (rcb * rcb + k * k) / (2 * k)
    c0 = er + dlt - rc
    th = math.asin(min(1.0, rcb / rc))
    cprof = [(rc * math.sin(t), -c0 - rc * math.cos(t)) for t in np.linspace(th, 0.0, 18)]
    cornea = lathe(f'{tag}_cornea{sx}', cprof, 56, mats['cornea'], piv, bh)
    # upper lid: a shell over the eye that the film rotates about local X (see the module docstring)
    rl = er + 0.0012
    bm = bh.bm_sphere(48, 24)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context='VERTS')
    bmesh.ops.scale(bm, vec=(rl, rl, rl), verts=bm.verts)
    lid = bh.mesh_obj(f'{tag}_lid{sx}', bh.bm_to_mesh(f'{tag}_lid{sx}', bm), mats['lid'], piv)
    lid.rotation_mode = 'XYZ'
    lid.rotation_euler = (-1.15, 0.0, 0.0)
    return piv, eye, lid, cornea


def build_lashes(tag, lid, P, mat, bh, sx):
    """Upper lashes on the lid margin: they ride on the lid, so they follow every blink."""
    rl = P['er'] + 0.0012
    n = 26
    pts_per = 6
    cu = bpy.data.hair_curves.new(f'{tag}_lashes{sx}')
    cu.add_curves([pts_per] * n)
    pos = []
    rad = []
    rng = np.random.default_rng(7 + (sx > 0))
    for i in range(n):
        t = math.pi + 0.45 + (math.pi - 0.9) * (i + rng.uniform(-0.3, 0.3)) / (n - 1)
        root = Vector((rl * math.cos(t), rl * math.sin(t), 0.0004))
        radial = Vector((math.cos(t), math.sin(t), 0.0))
        L = 0.0065 * (0.75 + 0.5 * math.sin((i + 0.5) / n * math.pi)) * rng.uniform(0.85, 1.1)
        d0 = (radial * 0.97 + Vector((0, 0, -0.24))).normalized()
        for k in range(pts_per):
            u = k / (pts_per - 1)
            p = root + d0 * (L * u) + Vector((0, 0, 1)) * (L * 0.5 * u * u)
            pos.extend(p[:])
            rad.append(0.00011 * (1 - u) + 0.00003)
    cu.position_data.foreach_set('vector', pos)
    at = cu.attributes.new('radius', 'FLOAT', 'POINT')
    at.data.foreach_set('value', rad)
    cu.materials.append(mat)
    ob = bh.link_obj(bpy.data.objects.new(f'{tag}_lashes{sx}', cu))
    ob.parent = lid
    return ob


def _ss(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def build_nose(tag, head, Np, mats, bh):
    """Explicit dog nose (front = -Y): a rounded wedge whose top planum slopes back into the bridge, a philtrum
    groove down the lower front, and two comma-shaped nostrils at the lower outer front whose slits run out and
    back round the alae. The nostril depth is stored as the point attribute ho_pit (the material blackens it)."""
    A, B, C = 0.0257, 0.0158, 0.0157
    bm = bh.bm_sphere(176, 88)
    pits = []
    for v in bm.verts:
        x, y, z = v.co
        X = math.copysign(abs(x) ** 0.70, x) * A
        Y = math.copysign(abs(y) ** 0.80, y) * B
        Z = math.copysign(abs(z) ** 0.78, z) * C
        X *= 1.0 - 0.10 * _ss(-0.3 * C, -C, Z)                    # a touch narrower at the bottom
        if Z > 0:
            Y += 0.55 * Z * (Z / C)                                 # the top planum slopes back to the bridge
        n = Vector((x / A, y / B, z / C)).normalized()
        P = Vector((X, Y, Z))
        front = _ss(0.15 * B, -0.65 * B, Y)
        # philtrum: a groove down the lower front centre
        g = math.exp(-(X / 0.0016) ** 2) * _ss(0.15 * C, -0.75 * C, Z) * front
        depth = 0.0024 * g
        pit = 0.0
        for sx in (1, -1):
            cx, cz = 0.0108 * sx, -0.0022
            dx, dz = X - cx, Z - cz
            ang = -0.62 * sx                                        # long axis runs out and down
            q1 = (dx * math.cos(ang) - dz * math.sin(ang)) * sx
            q2 = dx * math.sin(ang) + dz * math.cos(ang)
            d = math.sqrt((q1 / 0.0052) ** 2 + (q2 / 0.0036) ** 2)
            m = (1.0 - _ss(0.72, 1.05, d)) * front
            # the slit: a thin groove from the nostril's outer end, out and back round the ala
            dt = math.sqrt((max(q1 - 0.0035, 0.0) / 0.0080) ** 2 + (q2 / 0.0011) ** 2) if q1 > 0.0 else 9.0
            mt = (1.0 - _ss(0.6, 1.0, dt)) * _ss(0.012, 0.004, Y + 0.012) * 0.55
            depth += 0.0072 * m + 0.0020 * mt
            pit = max(pit, m, mt * 0.8)
        v.co = P - n * depth
        pits.append(pit)
    me = bh.bm_to_mesh(f'{tag}_nose', bm)
    at = me.attributes.new('ho_pit', 'FLOAT', 'POINT')
    at.data.foreach_set('value', pits)
    return bh.mesh_obj(f'{tag}_nose', me, mats['nose'], head, Np)


def build_mouth(tag, head, surf, L, mats, bh):
    """smile: the black lip margin from the philtrum round to each mouth corner; open: Oliver's surprised 'o'."""
    ny = L['nose_y']
    front = Vector((0, ny + 0.010, -0.044))
    path = []
    for sx in (-1, 1):
        side = [(0.004, 0.011, -0.046), (0.011, 0.013, -0.050), (0.018, 0.018, -0.055), (0.024, 0.026, -0.059),
                (0.028, 0.036, -0.061), (0.030, 0.047, -0.059), (0.0305, 0.056, -0.055)]
        pts = []
        for x, dy, z in side:
            o = Vector((0.0, ny + dy + 0.02, z))
            d = Vector((x * sx, ny + dy, z)) - o
            hit, nor = surf(d, o)
            pts.append(hit - nor * 0.0001)
        if sx == -1:
            path = list(reversed(pts))
        else:
            path = path + pts
    rel = [p - front for p in path]
    smile = bh.tube_path(f'{tag}_lips', rel, 0.0008, mats['lip'], head, front, Quaternion())
    # the "o": black lip ring, a dark mouth, the tongue and two lower canines; grows from its centre
    oc, onor = surf(Vector((0, -1, -0.62)), Vector((0, ny + 0.03, -0.040)))
    q = onor.to_track_quat('-Y', 'Z')
    cav = bh.ellipsoid(f'{tag}_open', (0.0105, 0.0042, 0.0092), oc + onor * 0.0012, mats['mouth'], head, rot=q,
                       seg=32, rings=16)
    ring = bh.torus(f'{tag}_openlip', 0.0102, 0.0021, mats['lip'], cav, (0, 0, 0), seg=48, ring=12)
    ring.rotation_mode = 'XYZ'
    ring.rotation_euler = (math.pi / 2, 0, 0)
    ring.scale = (1.0, 0.92, 1.0)
    ring.location = (0, -0.0022, 0)
    tongue = bh.ellipsoid(f'{tag}_opentongue', (0.0072, 0.0040, 0.0036), (0, -0.0012, -0.0050), mats['tongue'],
                          cav, seg=24, rings=12)
    for sx in (1, -1):
        bh.cone(f'{tag}_canine{sx}', 0.0011, 0.0002, 0.0030, mats['tooth'], cav, (0.0058 * sx, -0.0024, -0.0072),
                seg=10)
    del tongue
    cav.rotation_mode = 'QUATERNION'
    cav.rotation_quaternion = q
    cav.data.transform(q.to_matrix().inverted().to_4x4())     # keep the mesh as built, rotation on the object
    cav.scale = (0, 0, 0)
    return smile, cav


def ear_elements(sx, lz=1.0, flare=0.0):
    """The ear leather: a long flat lobe hanging from the root (pivot space), flaring out below the cheek. lz scales
    its length (z), flare sets the lower half further out (0 at the root, full at the tip)."""
    els = [
        ('E', (0.003, 0.002, -0.006), (0.011, 0.024, 0.014)),
        ('E', (0.010, 0.001, -0.034), (0.0085, 0.036, 0.022)),
        ('E', (0.019, -0.001, -0.070), (0.0072, 0.044, 0.028)),
        ('E', (0.027, -0.002, -0.110), (0.0064, 0.045, 0.027)),
        ('E', (0.031, -0.001, -0.148), (0.0056, 0.038, 0.022)),
        ('E', (0.032, 0.000, -0.172), (0.0048, 0.022, 0.012)),
    ]
    out = []
    for kind, (x, y, z), (rx, ry, rz) in els:
        x += flare * max(0.0, (-z - 0.05) / 0.122)
        out.append((kind, (x * sx, y, z * lz), (rx, ry, rz * (0.5 + 0.5 * lz))))
    return out


def build_ears(tag, head, surf, mats, bh, P):
    ears, leathers = [], []
    for sx in (1, -1):
        hit, nor = surf(Vector((sx, P['ear_ay'], P['ear_az'])), Vector((0, P['ear_oy'], P['ear_oz'])))
        loc = hit - nor * 0.004
        piv = bh.empty(f'{tag}_earpiv{sx}', head, loc)
        piv.rotation_mode = 'XYZ'
        me = mb_mesh(f'{tag}_ear{sx}', ear_elements(sx, P['ear_lz'], P['ear_flare']), 0.0016, bh)
        leathers.append(bh.mesh_obj(f'{tag}_ear{sx}', me, mats['ear'], piv))
        ears.append(piv)
    return ears, leathers


def build_whiskers(tag, head, surf, L, mat, bh):
    """Muzzle whiskers in rows on the whisker pads, a few over the eyes and on the chin; thin, pale, tapering."""
    ny = L['nose_y']
    rng = np.random.default_rng(3)
    specs = []
    for sx in (1, -1):
        for row in range(3):
            for k in range(5):
                y = ny + 0.016 + 0.007 * k + rng.uniform(-0.002, 0.002)
                z = -0.026 - 0.0075 * row + rng.uniform(-0.002, 0.002)
                specs.append((Vector((0.03 * sx, y, z)), Vector((sx * 0.75, -0.55, -0.12 - 0.08 * row)),
                              rng.uniform(0.032, 0.055), 0.00020, 'pad'))
        for k in range(4):                                          # over the eye
            specs.append((Vector((0.034 * sx, -0.052 + 0.004 * k, L['eye_z'] + 0.023)), Vector((sx * 0.6, -0.55, 0.55)),
                          rng.uniform(0.022, 0.034), 0.00016, 'brow'))
    for k in range(4):                                              # chin
        specs.append((Vector(((k - 1.5) * 0.006, ny + 0.035, -0.066)), Vector(((k - 1.5) * 0.3, -0.4, -0.85)),
                      rng.uniform(0.018, 0.026), 0.00014, 'chin'))
    pts_per = 8
    cu = bpy.data.hair_curves.new(f'{tag}_whiskers')
    cu.add_curves([pts_per] * len(specs))
    pos, rad = [], []
    for target, d, length, r0, kind in specs:
        o = Vector((0.0, target.y + 0.01, target.z))
        hit, nor = surf(target - o, o)
        d = d.normalized()
        for k in range(pts_per):
            u = k / (pts_per - 1)
            p = hit - nor * 0.001 + d * (length * u) + Vector((0, 0, -1)) * (length * 0.22 * u * u)
            pos.extend(p[:])
            rad.append(r0 * (1 - 0.85 * u))
    cu.position_data.foreach_set('vector', pos)
    at = cu.attributes.new('radius', 'FLOAT', 'POINT')
    at.data.foreach_set('value', rad)
    cu.materials.append(mat)
    ob = bh.link_obj(bpy.data.objects.new(f'{tag}_whiskers', cu))
    ob.parent = head
    return ob


def build_catchlight(tag, neck, receivers, P, bh):
    """A soft window for the eyes to reflect, seen only in glossy rays and light-linked to the eyes and nose, so
    it puts living catchlights in the corneas without lighting or reflecting in anything else."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    card = bh.mesh_obj(f'{tag}_catch', bh.bm_to_mesh(f'{tag}_catch', bm), mat_catch(tag, P['catch']), neck)
    card.scale = (0.07, 0.05, 1.0)
    d = Vector((0.42, -0.70, 0.58)).normalized()
    card.location = Vector(HEAD_LOC) + (Vector((0, -0.06, 0.0)) + d * 0.30) * P['scale']
    card.rotation_mode = 'QUATERNION'
    card.rotation_quaternion = (-d).to_track_quat('Z', 'Y')
    for attr in ('visible_camera', 'visible_diffuse', 'visible_shadow', 'visible_transmission',
                 'visible_volume_scatter'):
        setattr(card, attr, False)
    card.visible_glossy = True
    coll = bpy.data.collections.new(f'{tag}_catch_receivers')
    for ob in receivers:
        coll.objects.link(ob)
    card.light_linking.receiver_collection = coll
    return card


# ----------------------------------------------------------------------------------------------- fur
def kit_zones(zones, extra=()):
    out = []
    for c, r, kind, zc, soft in zones:
        z = dict(c=tuple(c), r=tuple(r), soft=soft)
        if kind == 'col':
            z['col'] = tuple(zc)
        else:
            z['speck'] = (tuple(zc[0]), zc[1])
        out.append(z)
    return out + list(extra)


def paint_tip(me, zones, warm=1.0, name='ho_tip'):
    """Per-vertex strand-tip colour (point attribute, read by fur_kit as tip_attr): warm brown where the coat is
    black (the brownish-black sheen of IMG_4814 / IMG_4743), the old grey tip where the zones make it grey or white
    (muzzle, bridge, beard, blaze, throat), so those keep their look. The zones are replayed as fur_kit applies them
    (colour replaced inside each mask, a speck blended by its fraction)."""
    nv = len(me.vertices)
    co = np.empty(nv * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    col = np.tile(np.array(BLACK[:3]), (nv, 1))
    for c, r, kind, zc, soft in zones:
        d = np.linalg.norm((co - np.array(c)) / np.maximum(np.array(r), 1e-6), axis=1)
        t = np.clip((d - (1.0 - soft)) / (2.0 * soft), 0.0, 1.0)
        m = (1.0 - t * t * (3.0 - 2.0 * t))[:, None]
        if kind == 'col':
            col = col + (np.array(zc[:3]) - col) * m
        else:
            col = col + (np.array(zc[0][:3]) - col) * (m * zc[1])
    lum = col @ np.array((0.2126, 0.7152, 0.0722))
    w = smoothstep(0.012, 0.040, lum)[:, None]                  # 0 on the black coat, 1 on grey and white
    tw = np.array(TIP_WARM[:3]) * warm + np.array(TIP_GREY[:3]) * (1.0 - warm)
    tip = tw * (1.0 - w) + np.array(TIP_GREY[:3]) * w
    at = me.attributes.new(name, 'FLOAT_COLOR', 'POINT')
    at.data.foreach_set('color', np.hstack([tip, np.ones((nv, 1))]).ravel())
    me.update()
    return name


def face_regions(L, frames):
    """Ellipsoids (local units) of the short-haired face: muzzle, bridge and stop, and around each eye."""
    ny = L['nose_y']
    regs = [dict(c=(0.0, ny + 0.032, -0.026), r=(0.036, 0.042, 0.026), soft=0.30),
            dict(c=(0.0, -0.068, 0.002), r=(0.019, 0.022, 0.022), soft=0.35)]
    for f in frames:
        regs.append(dict(c=tuple(f['E']), r=(0.021, 0.016, 0.019), soft=0.35))
    return regs


def grow_fur(tag, head, skin_me, leathers, lids, frames, L, zones, P, bh):
    """Hair from fur_kit: a curly coat over the skull, cheeks, beard, topknot and neck; short face hair on the
    muzzle and round the eyes; long curly locks on the ears. Returns the estimated strand count."""
    kp = bh.A.get('ho_kit')
    if kp:
        sys.path.insert(0, os.path.join(ROOT, kp))
    try:
        import fur_kit as fk
    except Exception as e:                                       # the kit is not there yet: bare sculpt
        log('no fur_kit:', e)
        return 0
    D = P['dens']
    ny = L['nose_y']
    nose_tip = (0.0, ny - 0.014, -0.020)
    marks = kit_zones(zones)
    no_eyes = [dict(c=tuple(Vector(f['E']) + Vector(f['n']) * 0.008),
                    r=(P['open_w'] * 1.2, 0.011, P['open_h'] * 1.2), soft=0.2, dens=0.0) for f in frames]
    no_nose = [dict(c=(0.0, ny + 0.001, -0.020), r=(0.026, 0.020, 0.017), soft=0.15, dens=0.0)]
    face = face_regions(L, frames)
    hair = fk.hair_material(f'{tag}_HOHair', tip=TIP_GREY, tip_mix=0.3, roughness=0.26, radial=0.5,
                            coat=0.08)
    # coat and face: tips from the painted ho_tip (warm brown on black, grey on the grey and white zones)
    tip_attr = paint_tip(skin_me, zones, P['tip_warm'])
    hair_t = fk.hair_material(f'{tag}_HOHairT', tip='attr', tip_mix=0.3, roughness=0.26, radial=0.5, coat=0.08)
    # ears: all black, warm-brown tips
    ear_tip = tuple(a * P['ear_warm'] + b * (1.0 - P['ear_warm']) for a, b in zip(TIP_WARM, TIP_GREY))
    hair_e = fk.hair_material(f'{tag}_HOHairE', tip=ear_tip, tip_mix=0.3, roughness=0.26, radial=0.5, coat=0.08)
    total = 0

    # curly coat: everything but the face; zones shape the topknot, beard, throat and neck ruff
    coat_z = [dict(z, dens=0.0) for z in face] + [
        dict(c=(0.0, -0.050, 0.040), r=(0.042, 0.030, 0.030), soft=0.6, len=0.75, curl=0.6, flat=0.8,
             comb=(0.0, 0.7, 0.7)),                                                                # forehead
        dict(c=(0.0, -0.058, 0.018), r=(0.056, 0.022, 0.020), soft=0.6, len=0.40, curl=0.25, flat=0.95,
             comb=(0.0, 0.6, 1.0)),                                                                # brow band
        dict(c=tuple(frames[0]['E']), r=(0.030, 0.026, 0.030), soft=0.5, len=0.42, curl=0.6),     # round the eyes
        dict(c=tuple(frames[1]['E']), r=(0.030, 0.026, 0.030), soft=0.5, len=0.42, curl=0.6),
        dict(c=(0.0, 0.004, 0.060), r=(0.060, 0.070, 0.040), soft=0.6, len=1.0),                   # crown
        dict(c=(0.0, -0.012, 0.074), r=(0.028, 0.032, 0.024), soft=0.6, len=1.15, flat=0.15, curl=1.0,
             droop=0.5, frizz=1.0, comb=(0.0, -0.2, 1.0)),                                         # topknot
        dict(c=(0.0, -0.004, 0.0), r=(0.078, 0.032, 0.05), soft=0.6, len=1.45),                    # temples
        dict(c=(0.0, ny + 0.036, -0.062), r=(0.042, 0.044, 0.028), soft=0.45, len=1.05, flat=0.70,
             comb=(0.0, -0.25, -1.0), droop=0.3, curl=0.8, frizz=1.0),                             # beard
        dict(c=(0.0, -0.030, -0.100), r=(0.052, 0.056, 0.046), soft=0.45, len=1.35, flat=0.72,
             comb=(0.0, -0.1, -1.0), droop=0.3),                                                   # throat
        dict(c=(0.0, 0.030, -0.122), r=(0.062, 0.062, 0.040), soft=0.4, len=1.30, flat=0.75,
             comb=(0.0, 0.2, -1.0), droop=0.5),                                                    # neck ruff
    ] + marks + no_eyes + no_nose
    coat = fk.recipe('curly', base=BLACK, density=P['coat_dens'] * D, length=P['coat_len'], comb_from=(0.0, -0.15, 0.02),
                     comb_down=0.35, curl_r=P['curl_r'], curl_turns=P['curl_turns'], clump=P['clump'],
                     lock_size=int(P['lock_size']), r_root=P['r_root'], jitter=P['jitter'], frizz=P['frizz'],
                     frizz_freq=3.0, clump_rand=P['clump_rand'], length_rand=P['len_rand'],
                     clump_pow=P['clump_pow'], flat=P['flat'], droop=P['droop'], lock=1.0,
                     segments=int(P['coat_segs']), zones=coat_z, tip_attr=tip_attr, seed=11)
    m = fk.add_fur(head, coat, hair_t, name=f'{tag}_coat')
    total += int(m.id_data.get('fur_est', 0))

    # short face hair, combed back from the nose
    face_spec = fk.recipe('muzzle', base=BLACK, density=1.8e6 * D, length=0.0058, comb_from=nose_tip,
                          wave_amp=0.16, wave_freq=1.4, frizz=0.10, segments=8,
                          zones=[dict(z, dens=1.0) for z in face] + [
                              dict(c=nose_tip, r=(0.020, 0.020, 0.016), soft=0.45, len=0.55),
                              dict(c=(0.0, ny + 0.024, -0.050), r=(0.036, 0.030, 0.018), soft=0.5, len=1.4,
                                   flat=0.78, comb=(0.0, -0.5, -0.7), wave=2.2, frizz=2.0),
                              dict(c=(0.0, ny + 0.062, 0.013), r=(0.0042, 0.017, 0.024), soft=0.5, len=1.4, dens=1.8)]
                          + marks + no_eyes + no_nose, zones_only=True, tip_attr=tip_attr, seed=12)
    m = fk.add_fur(head, face_spec, hair_t, name=f'{tag}_face')
    total += int(m.id_data.get('fur_est', 0))

    # ears: long curly locks, black (IMG_4814, IMG_4743): no silver ticking
    for k, ob in enumerate(leathers):
        ear = fk.recipe('curly_ear', base=BLACK, density=P['ear_dens'] * D, seed=21 + k, length=P['ear_len'],
                        curl_r=P['ear_curl_r'], curl_turns=P['ear_turns'], clump=0.52, lock_size=30,
                        clump_pow=0.5, frizz=P['frizz'] * 1.3, jitter=P['jitter'], clump_rand=0.5,
                        length_rand=0.45, lock=1.0, r_root=P['r_root'] * 1.1, segments=int(P['ear_segs']),
                        comb_dir=(P['ear_fan'] * (1 if k == 0 else -1), 0.1, -1.0), flat=0.42, droop=0.5,
                        zones=[
                               # short, flat hair at the very root: no wisps standing up over the skull
                               dict(c=(0.0, 0.0, 0.004), r=(0.035, 0.045, 0.026), soft=0.6, len=0.45,
                                    flat=0.75)])
        m = fk.add_fur(ob, ear, hair_e, name=f'{tag}_earfur{k}')
        total += int(m.id_data.get('fur_est', 0))
    for k, lid in enumerate(lids):
        lf = fk.recipe('muzzle', base=BLACK, density=1.6e6 * D, length=0.0028, flat=0.85, comb_dir=(0.0, 0.0, 1.0),
                       zones=[dict(c=(0.0, 0.0, 0.0), r=(0.03, 0.03, 0.03), soft=0.2, dens=1.0),
                              dict(c=(0.0, 0.0, 0.0), r=(0.04, 0.04, 0.0035), soft=0.3, dens=0.0)],
                       seed=31 + k)
        m = fk.add_fur(lid, lf, hair, name=f'{tag}_lidfur{k}')
        total += int(m.id_data.get('fur_est', 0))
    log('fur built, strands ~', total)
    return total


# ----------------------------------------------------------------------------------------------- build
def build_head(tag, M, neck, bh):
    t0 = time.time()
    P = params(bh)
    mats = dict(
        sclera=mat_sclera(tag), iris=mat_iris(tag, P), cornea=mat_cornea(tag), lid=mat_lid(tag),
        nose=mat_nose(tag),
        lip=simple(tag, 'Lip', base=srgb('#0d0b0b'), rough=0.3, spec=0.5, coat=0.4, coat_rough=0.15),
        mouth=simple(tag, 'Mouth', base=srgb('#3b1015'), rough=0.4, spec=0.5, sss=0.2, sss_r=(1, 0.3, 0.2),
                     sss_s=0.003),
        tongue=simple(tag, 'Tongue', base=srgb('#d9707d'), rough=0.35, spec=0.5, sss=0.35,
                      sss_r=(1, 0.35, 0.25), sss_s=0.003, coat=0.3, coat_rough=0.12),
        tooth=simple(tag, 'Tooth', base=srgb('#efe8d8'), rough=0.25, spec=0.6),
        ear=simple(tag, 'EarSkin', base=SKIN_DARK, rough=0.6, sheen=0.4),
        lash=mat_hair_curves(tag, 'Lash', 1.0, rough=0.28),
        whisker=mat_hair_curves(tag, 'Whisker', 0.12, rough=0.22, redness=0.2),
    )

    # skin: metaball sculpt, eye sockets carved after the eyes are placed
    me = mb_mesh(f'{tag}_head', skin_elements(), P['res'], bh)
    surf, _ = surface_fn(me)
    frames = eye_frames(P, surf)
    carve_sockets(me, frames, P)
    surf, _ = surface_fn(me)
    nose_hit, _ = surf(Vector((0, -1, 0.10)), Vector((0, -0.08, -0.022)))
    L = dict(eye_x=P['eye_x'], eye_z=P['eye_z'], nose_y=nose_hit.y - 0.004)
    zones = markings(L)
    head = bh.mesh_obj(f'{tag}_head', me, mat_skin(tag, zones), neck, HEAD_LOC)
    s = P['scale']
    head.scale = (s, s, s)

    eyes, lids, corneas = [], [], []
    for f in frames:
        piv, eye, lid, cornea = build_eye(tag, f, head, P, mats, bh)
        build_lashes(tag, lid, P, mats['lash'], bh, f['sx'])
        eyes.append(eye)
        lids.append(lid)
        corneas.append(cornea)
    nose = build_nose(tag, head, Vector((0, nose_hit.y - 0.001, nose_hit.z + 0.001)), mats, bh)
    smile, open_ = build_mouth(tag, head, surf, L, mats, bh)
    ears, leathers = build_ears(tag, head, surf, mats, bh, P)
    build_whiskers(tag, head, surf, L, mats['whisker'], bh)
    build_catchlight(tag, neck, corneas + eyes + [nose], P, bh)
    n = grow_fur(tag, head, me, leathers, lids, frames, L, zones, P, bh) if P['fur'] > 0 else 0
    fk = sys.modules.get('fur_kit')
    if fk is not None and hasattr(fk, 'fur_collection'):
        for ob in corneas + [nose]:
            if ob.name not in fk.fur_collection().objects:
                fk.fur_collection().objects.link(ob)
    log(f'built in {time.time() - t0:.1f}s; nose at y {nose_hit.y:.4f}; strands ~{n}')
    return dict(head=head, eyes=eyes, lids=lids, ears=ears, smile=smile, open=open_, blep=None, tongue=None)
