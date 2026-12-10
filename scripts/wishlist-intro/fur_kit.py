"""fur_kit.py -- photoreal dog fur for the wish list intro films: hair curves grown from a mesh with geometry nodes.

    import fur_kit as fk
    mat = fk.hair_material('NalaHair', tip=fk.srgb('#f3dcb4'), tip_mix=0.3)
    spec = fk.recipe('golden_head', zones=[...])
    fk.add_fur(head_ob, spec, mat)                # a hair object parented to head_ob, grown in head_ob's space
    head_ob.data.materials.append(fk.skin_material(spec['base'], spec['zones']))

add_fur(ob, spec, material) grows hair curves from a mesh object's surface: a new hair (Curves) object parented to
the mesh with an identity transform, whose geometry nodes read the mesh in its own object space, so the fur moves
with the mesh and costs nothing to re-evaluate when only transforms are animated (Cycles renders it as real hair). KIT_API.md (DIR/heads/) lists every spec key with units and
recommended values for Nala, Oliver and Piper.

Spec keys (DEFAULT has them all):
  density      strands per square meter of the mesh surface (object space) before zone factors
  coverage     instead of a fixed density: how many strand silhouettes cover each bit of skin (1.5-3 hides it).
               The density then follows the local length (zone len factors, len_attr), so short hair (muzzle,
               around the eyes) gets denser automatically: density = coverage / (length * (r_root + r_tip)),
               capped at density_max; zone dens factors still apply on top
  max_strands  cap per add_fur call: the density is lowered so the estimated count fits
  length       strand length in meters (the length of the strand's spine; curls add arc length on top)
  length_rand  0..1: strands are shortened at random by up to this fraction
  flat         0 = hair stands along the surface normal, 1 = it lies along the comb direction
  comb_from    point (object space) the hair flows away from, e.g. the nose tip; None to use comb_dir
  comb_dir     fixed comb direction (object space) when comb_from is None
  comb_down    0..1 blend of the comb direction toward straight down (-Z)
  jitter       random tilt per strand (0..0.5)
  droop        gravity: the spine bends toward -Z along the strand (length is kept); 1 = tip about 70 deg down
  wave_amp     wave amplitude as a fraction of the length; wave_freq waves per strand; wave_helix 0..1 makes the
               wave three-dimensional; wave_scale sets the size of the noise field that sets each strand's phase
  curl_r       curl radius in meters (tight ringlets 0.0015-0.003); curl_turns turns per strand
  frizz        random noise offset toward the tip, as a fraction of the length; frizz_freq its waviness
  clump        0..1: strands converge toward their lock's guide strand toward the tip; clump_pow shapes it (<1 early),
               clump_rand leaves some strands loose
  lock         0..1: strands share their lock guide's wave/curl phase and plane (coherent locks, ringlets)
  lock_size    strands per lock (guide density = density / lock_size)
  r_root, r_tip  strand radius in meters at root and tip; taper > 1 keeps it thick longer; r_rand per strand
  segments     points per strand (raised automatically for curls and waves)
  base         RGBA root colour (linear, e.g. srgb('#c47c3c'))
  rand         0..1 per-strand brightness variation; hue_rand (0..0.06) and sat_rand (0..0.4) vary hue and
               saturation per strand (golden coats: some strands redder, some paler)
  stray        fraction of strands that are strays: stray_len x longer, frizzier, never clumped (silhouette realism)
  zones        list of dicts, applied in order; inside a zone its values replace the running ones (soft edges blend):
                 c=(x,y,z) centre, r=(rx,ry,rz) radii (object space), soft=0.3 edge softness (fraction of radius),
                 col=RGBA root colour, speck=(RGBA, fraction) (that fraction of strands takes that colour: roan,
                 salt and pepper), len=k length factor, dens=k density factor (0 = bare skin), flat=, droop=,
                 comb=(x,y,z) direction or comb_from=(x,y,z) point, curl=k (factor on curl_r), wave=k (factor on
                 wave_amp), frizz=k (factor), clump= (absolute)
  zones_only   True: no hair outside the zones (whiskers, lashes, tufts)
  seed         random seed (use different seeds for objects that touch)
  dens_attr    name of a float attribute painted on the mesh that multiplies the density (0 = bare)
  len_attr     name of a float mesh attribute that multiplies the length
  col_attr     name of a colour mesh attribute used as the root colour instead of base (zones still apply on top)
  tip_attr     name of a colour mesh attribute stored per strand as "fur_tip" (hair_material(tip='attr') reads it)
               Every other named mesh attribute also reaches the strands (curve domain, interpolated at the root),
               so a material can read painted attributes directly with an Attribute node.
  deform_motion  False (default) turns off Cycles deformation blur for the object: transform blur still works
  viewport     False skips evaluating the fur in the viewport depsgraph (renders still have it)
  static_source  True (default): the fur reads a hidden static copy of the mesh (<name>Src) so it is built once,
               not every frame the head moves; if ob has modifiers, its evaluated mesh is baked at add_fur time

The strand's root colour is stored as the curve attribute "fur_col"; hair_material() reads it and blends toward a
tip colour along the strand. skin_material() colours the mesh under the fur with the same zones.
"""
import math

import bpy
from mathutils import Vector

DEFAULT = dict(density=6.0e5, max_strands=250000, length=0.010, length_rand=0.35, flat=0.75, comb_from=None,
               comb_dir=(0.0, 1.0, 0.0), comb_down=0.0, jitter=0.12, droop=0.0, wave_amp=0.0, wave_freq=2.0,
               wave_helix=0.35, wave_scale=40.0, curl_r=0.0, curl_turns=3.0, frizz=0.03, frizz_freq=2.0,
               clump=0.0, clump_pow=0.7, clump_rand=0.3, lock=0.0, lock_size=40, r_root=0.00010, r_tip=0.00003,
               taper=2.0, r_rand=0.25, segments=8, base=(0.5, 0.3, 0.15, 1.0), rand=0.25, zones=(),
               zones_only=False, seed=0, deform_motion=False, viewport=True, dens_attr=None, len_attr=None,
               col_attr=None, tip_attr=None, static_source=True, hue_rand=0.0, sat_rand=0.0, stray=0.0,
               stray_len=1.8, coverage=None, density_max=8.0e6)

TAU = 2.0 * math.pi


def srgb(h, a=1.0):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = (lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return (f(c[0]), f(c[1]), f(c[2]), a)


# ----------------------------------------------------------------------------------------------- node builder
class NB:
    """A small node builder for geometry-node and shader trees."""

    def __init__(self, tree):
        self.t, self.N, self.L = tree, tree.nodes, tree.links

    def _in(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
        else:
            if isinstance(v, (list, tuple)) and sock.type == 'RGBA' and len(v) == 3:
                v = tuple(v) + (1.0,)
            sock.default_value = v

    def node(self, kind, **props):
        n = self.N.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    @staticmethod
    def sock(coll, ident):
        for s in coll:
            if s.identifier == ident:
                return s
        raise KeyError(ident)

    def math(self, op, a, b=None, c=None):
        n = self.node('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b, c)):
            self._in(n.inputs[i], v)
        return n.outputs[0]

    def vmath(self, op, a, b=None, c=None, scale=None):
        n = self.node('ShaderNodeVectorMath', operation=op)
        for i, v in enumerate((a, b, c)):
            self._in(n.inputs[i], v)
        if scale is not None:
            self._in(n.inputs['Scale'], scale)
        if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE'):
            return n.outputs['Value']
        return n.outputs['Vector']

    def scale(self, v, s):
        return self.vmath('SCALE', v, scale=s)

    def add(self, *vs):
        out = vs[0]
        for v in vs[1:]:
            out = self.vmath('ADD', out, v)
        return out

    def norm(self, v):
        return self.vmath('NORMALIZE', v)

    def comb(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            self._in(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, data_type, fac, a, b, blend=None):
        n = self.node('ShaderNodeMix', data_type=data_type)
        if blend:
            n.blend_type = blend
        suffix = {'FLOAT': 'Float', 'VECTOR': 'Vector', 'RGBA': 'Color'}[data_type]
        self._in(self.sock(n.inputs, 'Factor_Float'), fac)
        self._in(self.sock(n.inputs, 'A_' + suffix), a)
        self._in(self.sock(n.inputs, 'B_' + suffix), b)
        return self.sock(n.outputs, 'Result_' + suffix)

    def smooth(self, x, lo, hi, to_lo=0.0, to_hi=1.0):
        n = self.node('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        self._in(n.inputs['Value'], x)
        n.inputs['From Min'].default_value = lo
        n.inputs['From Max'].default_value = hi
        n.inputs['To Min'].default_value = to_lo
        n.inputs['To Max'].default_value = to_hi
        return n.outputs['Result']

    def noise(self, vec, scale, detail=2.0, roughness=0.5):
        n = self.node('ShaderNodeTexNoise')
        self._in(n.inputs['Vector'], vec)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = roughness
        return n.outputs['Fac'], n.outputs['Color']

    def rand(self, lo, hi, seed, vec=False):
        n = self.node('FunctionNodeRandomValue', data_type='FLOAT_VECTOR' if vec else 'FLOAT')
        n.inputs['Min'].default_value = (lo, lo, lo) if vec else lo
        n.inputs['Max'].default_value = (hi, hi, hi) if vec else hi
        n.inputs['Seed'].default_value = int(seed)
        return n.outputs['Value']

    def store(self, geo, name, value, data_type, domain='POINT'):
        n = self.node('GeometryNodeStoreNamedAttribute', data_type=data_type, domain=domain)
        self._in(n.inputs['Geometry'], geo)
        n.inputs['Name'].default_value = name
        self._in(n.inputs['Value'], value)
        return n.outputs['Geometry']

    def attr(self, name, data_type):
        n = self.node('GeometryNodeInputNamedAttribute', data_type=data_type)
        n.inputs['Name'].default_value = name
        return n.outputs['Attribute']

    def sample_index(self, geo, value, index, data_type):
        n = self.node('GeometryNodeSampleIndex', data_type=data_type, domain='POINT')
        self._in(n.inputs['Geometry'], geo)
        self._in(n.inputs['Value'], value)
        self._in(n.inputs['Index'], index)
        return n.outputs['Value']


# ----------------------------------------------------------------------------------------------- zones
def _mask(nb, pos, z):
    r = tuple(max(1e-6, float(v)) for v in z['r'])
    d = nb.vmath('LENGTH', nb.vmath('DIVIDE', nb.vmath('SUBTRACT', pos, tuple(z['c'])), r))
    s = float(z.get('soft', 0.3))
    return nb.smooth(d, 1.0 - s, 1.0 + s, 1.0, 0.0)


def _mask_py(p, z):
    c, r = Vector(z['c']), [max(1e-6, float(v)) for v in z['r']]
    d = Vector(((p.x - c.x) / r[0], (p.y - c.y) / r[1], (p.z - c.z) / r[2])).length
    s = float(z.get('soft', 0.3))
    t = min(1.0, max(0.0, (d - (1.0 - s)) / (2.0 * s))) if s > 0 else float(d > 1.0)
    return 1.0 - t * t * (3.0 - 2.0 * t)


def _chain_f(nb, masks, zones, key, start):
    v = start
    for m, z in zip(masks, zones):
        if key in z:
            v = nb.mix('FLOAT', m, v, float(z[key]))
    return v


def _chain_py(p, zones, key, start):
    v = start
    for z in zones:
        if key in z:
            m = _mask_py(p, z)
            v = v + (float(z[key]) - v) * m
    return v


def estimate_strands(ob, spec):
    """Expected strand count for ob (object space area x density x zone density factors)."""
    sp = dict(DEFAULT)
    sp.update(spec)
    zones = list(sp['zones'])
    me = ob.data
    total = 0.0
    start = 0.0 if sp['zones_only'] else 1.0
    vals = None
    at = me.attributes.get(sp['dens_attr']) if sp.get('dens_attr') else None
    if at is not None and at.data_type == 'FLOAT':
        vals = [d.value for d in at.data]
    cov = sp.get('coverage')
    l0 = sp['length'] * (1.0 - 0.5 * sp['length_rand'])
    rr = sp['r_root'] + sp['r_tip']
    lvals = None
    lat = me.attributes.get(sp['len_attr']) if sp.get('len_attr') else None
    if lat is not None and lat.data_type == 'FLOAT' and lat.domain == 'POINT':
        lvals = [d.value for d in lat.data]
    for poly in me.polygons:
        f = max(0.0, _chain_py(poly.center, zones, 'dens', start))
        if cov:
            lf = max(1e-3, _chain_py(poly.center, zones, 'len', 1.0))
            if lvals is not None:
                lf *= max(1e-3, sum(lvals[i] for i in poly.vertices) / len(poly.vertices))
            f *= min(cov / (l0 * lf * rr), sp['density_max']) / sp['density']
        if vals is not None:
            if at.domain == 'POINT':
                f *= sum(vals[i] for i in poly.vertices) / len(poly.vertices)
            elif at.domain == 'FACE':
                f *= vals[poly.index]
            elif at.domain == 'CORNER':
                f *= sum(vals[i] for i in poly.loop_indices) / poly.loop_total
        total += poly.area * f
    return total * sp['density']


# ----------------------------------------------------------------------------------------------- the fur
def _static_source(ob, name):
    """A hidden, unparented, never-moving object with ob's mesh, for the fur's geometry nodes to read: Object Info
    also depends on its object's transform, so reading the animated head itself would rebuild the fur every frame.
    It shares ob's mesh datablock (later edits and painted attributes still reach the fur) unless ob has
    modifiers, in which case ob's evaluated mesh is baked now."""
    if ob.modifiers:
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        me.name = name + 'SrcMesh'
    else:
        me = ob.data
    src = bpy.data.objects.new(name + 'Src', me)
    bpy.context.scene.collection.objects.link(src)
    src.hide_render = True
    src.visible_camera = src.visible_shadow = src.visible_diffuse = src.visible_glossy = False
    src.visible_transmission = src.visible_volume_scatter = False
    src.display_type = 'BOUNDS'
    return src


def add_fur(ob, spec, material, name=None):
    """Grow hair on mesh object ob: a new hair (Curves) object named <name> (default ob.name + 'Fur'), parented to ob
    with an identity transform, whose geometry nodes read ob's evaluated mesh in ob's own space. Zones, comb points
    and directions are in ob's object space. Returns the fur object's modifier (mod.id_data is the fur object;
    fur['fur_est'] holds the estimated strand count). Hide the fur by hiding that object."""
    sp = dict(DEFAULT)
    sp.update(spec)
    zones = [dict(z) for z in sp['zones']]
    name = name or ob.name + 'Fur'
    density = float(sp['density'])
    est = estimate_strands(ob, sp)
    if est > sp['max_strands']:
        density *= sp['max_strands'] / est
        print(f'[fur] {name}: density lowered to {density:.0f}/m2 to fit {sp["max_strands"]} strands')
        est = sp['max_strands']
    curly = sp['curl_r'] > 0
    wavy = sp['wave_amp'] > 0
    segs = int(sp['segments'])
    if curly:
        segs = max(segs, int(sp['curl_turns'] * 7 + 4))
    if wavy:
        segs = max(segs, int(sp['wave_freq'] * 6 + 4))
    segs = max(3, min(segs, 64))
    use_guides = sp['clump'] > 0 or sp['lock'] > 0

    # the fur is its own hair (Curves) object, a child of ob with an identity transform, so Cycles renders it as
    # hair; its geometry nodes read ob's evaluated mesh in ob's own space (Object Info, Original)
    cd = bpy.data.hair_curves.new(name)
    cd.materials.append(material)
    fur = bpy.data.objects.new(name, cd)
    for coll in (ob.users_collection or [bpy.context.scene.collection]):
        coll.objects.link(fur)
    fur.parent = ob
    fur.matrix_parent_inverse.identity()
    fur_collection().objects.link(fur)
    _install_check()
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nb = NB(ng)
    gout = nb.node('NodeGroupOutput')
    oi = nb.node('GeometryNodeObjectInfo', transform_space='ORIGINAL')
    oi.inputs['Object'].default_value = _static_source(ob, name) if sp['static_source'] else ob
    mesh = oi.outputs['Geometry']
    pos = nb.node('GeometryNodeInputPosition').outputs[0]
    masks = [_mask(nb, pos, z) for z in zones]

    # ---- roots (and lock guides), scattered by the zone density
    dens_f = _chain_f(nb, masks, zones, 'dens', 0.0 if sp['zones_only'] else 1.0)
    if isinstance(dens_f, float):
        dens_f = None
    if sp['dens_attr']:
        da = nb.attr(sp['dens_attr'], 'FLOAT')
        dens_f = da if dens_f is None else nb.math('MULTIPLY', dens_f, da)

    if sp['coverage']:
        # density from coverage: short hair gets denser so the skin stays hidden
        l0 = float(sp['length']) * (1.0 - 0.5 * float(sp['length_rand']))
        lm = _chain_f(nb, masks, zones, 'len', 1.0)
        lm = l0 if isinstance(lm, float) else nb.math('MULTIPLY', lm, l0)
        if sp['len_attr']:
            lm = nb.math('MULTIPLY', lm, nb.attr(sp['len_attr'], 'FLOAT'))
        lm = nb.math('MAXIMUM', lm, l0 * 1e-3)
        dfield = nb.math('MINIMUM', nb.math('DIVIDE', float(sp['coverage']) / (sp['r_root'] + sp['r_tip']), lm),
                         float(sp['density_max']))
        dfield = nb.math('MULTIPLY', dfield, density / float(sp['density']))      # the strand cap's factor
    else:
        dfield = density

    def scatter(dens, seed):
        dist = nb.node('GeometryNodeDistributePointsOnFaces', distribute_method='RANDOM')
        nb._in(dist.inputs['Mesh'], mesh)
        nb._in(dist.inputs['Density'], dens if dens_f is None else nb.math('MULTIPLY', dens_f, dens))
        dist.inputs['Seed'].default_value = int(seed)
        return nb.store(dist.outputs['Points'], 'fk_nor', dist.outputs['Normal'], 'FLOAT_VECTOR')

    strands = scatter(dfield, sp['seed'])
    gdens = (nb.math('DIVIDE', dfield, max(1.0, float(sp['lock_size']))) if not isinstance(dfield, float)
             else dfield / max(1.0, float(sp['lock_size'])))
    guides = scatter(gdens, sp['seed'] + 101) if use_guides else None

    # ---- per-strand fields (evaluated on whichever point cloud they are stored on)
    seed = int(sp['seed'])
    nor = nb.attr('fk_nor', 'FLOAT_VECTOR')
    r_len = nb.rand(0.0, 1.0, seed + 11)
    r_ph = nb.rand(0.0, 1.0, seed + 23)
    r_col = nb.rand(0.0, 1.0, seed + 37)
    r_dir = nb.rand(-1.0, 1.0, seed + 41, vec=True)
    r_cl = nb.rand(0.0, 1.0, seed + 53)
    r_rad = nb.rand(0.0, 1.0, seed + 67)

    length = nb.math('MULTIPLY', float(sp['length']),
                     nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', r_len, float(sp['length_rand']))))
    len_f = _chain_f(nb, masks, zones, 'len', 1.0)
    if not isinstance(len_f, float):
        length = nb.math('MULTIPLY', length, len_f)
    if sp['len_attr']:
        length = nb.math('MULTIPLY', length, nb.attr(sp['len_attr'], 'FLOAT'))

    if sp['comb_from'] is not None:
        comb = nb.norm(nb.vmath('SUBTRACT', pos, tuple(sp['comb_from'])))
    else:
        comb = tuple(Vector(sp['comb_dir']).normalized())
    for m, z in zip(masks, zones):
        if 'comb' in z:
            comb = nb.norm(nb.mix('VECTOR', m, comb, tuple(Vector(z['comb']).normalized())))
        elif 'comb_from' in z:
            comb = nb.norm(nb.mix('VECTOR', m, comb, nb.norm(nb.vmath('SUBTRACT', pos, tuple(z['comb_from'])))))
    if sp['comb_down'] > 0:
        comb = nb.norm(nb.mix('VECTOR', float(sp['comb_down']), comb, (0.0, 0.0, -1.0)))
    comb = nb.vmath('ADD', comb, (0.0123, -0.0071, 0.0033))          # never exactly along the normal
    tang = nb.norm(nb.vmath('SUBTRACT', comb, nb.scale(nor, nb.vmath('DOT_PRODUCT', comb, nor))))
    flat = _chain_f(nb, masks, zones, 'flat', float(sp['flat']))
    grow = nb.norm(nb.mix('VECTOR', flat, nor, tang))
    if sp['jitter'] > 0:
        grow = nb.norm(nb.vmath('ADD', grow, nb.scale(r_dir, float(sp['jitter']))))
    side = nb.norm(nb.vmath('CROSS_PRODUCT', nor, tang))
    ph_f, _ = nb.noise(pos, float(sp['wave_scale']), 1.0)
    phase = nb.math('ADD', nb.math('MULTIPLY', ph_f, 4.0 * TAU), nb.math('MULTIPLY', r_ph, 1.3))

    col = nb.attr(sp['col_attr'], 'FLOAT_COLOR') if sp['col_attr'] else tuple(sp['base'])
    for m, z in zip(masks, zones):
        if 'col' in z:
            col = nb.mix('RGBA', m, col, tuple(z['col']))
        if 'speck' in z:
            sc, frac = z['speck']
            pick = nb.math('MULTIPLY', m, nb.math('LESS_THAN', nb.rand(0.0, 1.0, seed + 79 + len(str(z))), float(frac)))
            col = nb.mix('RGBA', pick, col, tuple(sc))
    if sp['rand'] > 0:
        bright = nb.math('ADD', 1.0, nb.math('MULTIPLY', nb.math('SUBTRACT', r_col, 0.5), float(sp['rand'])))
        col = nb.mix('RGBA', 1.0, col, nb.comb(bright, bright, bright), blend='MULTIPLY')
    if isinstance(col, tuple):
        rgb = nb.node('FunctionNodeInputColor')
        rgb.value = col
        col = rgb.outputs[0]
    if sp['hue_rand'] > 0 or sp['sat_rand'] > 0:
        sepc = nb.node('FunctionNodeSeparateColor', mode='HSV')
        nb._in(sepc.inputs[0], col)
        hue = nb.math('FRACT', nb.math('ADD', sepc.outputs[0], nb.math('MULTIPLY', nb.rand(-0.5, 0.5, seed + 83),
                                                                         float(sp['hue_rand']))))
        sat = nb.math('MULTIPLY', sepc.outputs[1], nb.math('ADD', 1.0, nb.math('MULTIPLY', nb.rand(-0.5, 0.5, seed + 89),
                                                                               float(sp['sat_rand']))))
        cc = nb.node('FunctionNodeCombineColor', mode='HSV')
        nb._in(cc.inputs[0], hue)
        nb._in(cc.inputs[1], nb.math('MINIMUM', sat, 1.0))
        nb._in(cc.inputs[2], sepc.outputs[2])
        cc.inputs[3].default_value = 1.0
        col = cc.outputs[0]
    stray = nb.math('LESS_THAN', nb.rand(0.0, 1.0, seed + 97), float(sp['stray'])) if sp['stray'] > 0 else None

    def zf(key, base_val):
        v = _chain_f(nb, masks, zones, key, 1.0)
        return base_val if isinstance(v, float) else nb.math('MULTIPLY', v, base_val)

    curl_w = zf('curl', float(sp['curl_r'])) if curly else None
    wave_a = nb.math('MULTIPLY', zf('wave', float(sp['wave_amp'])), length) if wavy else None
    frizz_a = nb.math('MULTIPLY', zf('frizz', float(sp['frizz'])), length) if sp['frizz'] > 0 else None
    droop = _chain_f(nb, masks, zones, 'droop', float(sp['droop']))
    clump = _chain_f(nb, masks, zones, 'clump', float(sp['clump'])) if use_guides else None
    if clump is not None:
        clump = nb.math('MULTIPLY', clump, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', r_cl, float(sp['clump_rand']))))
    rad_f = nb.math('ADD', 1.0, nb.math('MULTIPLY', nb.math('SUBTRACT', r_rad, 0.5), float(sp['r_rand'])))

    # ---- lock guides: nearest guide's root, phase and plane
    g = strands
    if use_guides:
        idx = nb.node('GeometryNodeSampleNearest', domain='POINT')
        nb._in(idx.inputs['Geometry'], guides)
        gi = idx.outputs['Index']
        g_root = nb.sample_index(guides, pos, gi, 'FLOAT_VECTOR')
        g = nb.store(g, 'fk_goff', nb.vmath('SUBTRACT', g_root, pos), 'FLOAT_VECTOR')
        # a lock's strands grow parallel to its guide (so they stay together when clumped) and share its length a bit
        coh = max(float(sp['lock']), float(sp['clump']))
        g_grow = nb.sample_index(guides, grow, gi, 'FLOAT_VECTOR')
        g_len = nb.sample_index(guides, length, gi, 'FLOAT')
        if sp['lock'] > 0:
            g_ph = nb.sample_index(guides, phase, gi, 'FLOAT')
            g_side = nb.sample_index(guides, side, gi, 'FLOAT_VECTOR')
            lk = float(sp['lock'])
            phase = nb.mix('FLOAT', lk, phase, g_ph)
            side = nb.norm(nb.mix('VECTOR', lk, side, g_side))
        grow = nb.norm(nb.mix('VECTOR', coh, grow, g_grow))
        length = nb.mix('FLOAT', coh * 0.6, length, g_len)
    if stray is not None:
        length = nb.math('MULTIPLY', length, nb.math('ADD', 1.0, nb.math('MULTIPLY', stray, float(sp['stray_len']) - 1.0)))
        if frizz_a is not None:
            frizz_a = nb.math('MULTIPLY', frizz_a, nb.math('ADD', 1.0, nb.math('MULTIPLY', stray, 2.0)))
        if clump is not None:
            clump = nb.math('MULTIPLY', clump, nb.math('SUBTRACT', 1.0, stray))
    stores = [('fk_root', pos, 'FLOAT_VECTOR'), ('fk_grow', grow, 'FLOAT_VECTOR'), ('fk_side', side, 'FLOAT_VECTOR'),
              ('fk_len', length, 'FLOAT'), ('fk_ph', phase, 'FLOAT'), ('fk_rad', rad_f, 'FLOAT'),
              ('fur_col', col, 'FLOAT_COLOR')]
    if sp['tip_attr']:
        stores.append(('fur_tip', nb.attr(sp['tip_attr'], 'FLOAT_COLOR'), 'FLOAT_COLOR'))
    if not isinstance(droop, float):
        stores.append(('fk_droop', droop, 'FLOAT'))
    for nm, val in (('fk_curl', curl_w), ('fk_wave', wave_a), ('fk_frizz', frizz_a), ('fk_clump', clump)):
        if val is not None and not isinstance(val, float):
            stores.append((nm, val, 'FLOAT'))
    for nm, val, dt in stores:
        g = nb.store(g, nm, val, dt)

    # ---- strands: a unit polyline per root, realized, then reshaped from the stored values
    line = nb.node('GeometryNodeMeshLine')
    line.inputs['Count'].default_value = segs
    line.inputs['Start Location'].default_value = (0, 0, 0)
    line.inputs['Offset'].default_value = (0, 0, 1.0 / (segs - 1))
    m2c = nb.node('GeometryNodeMeshToCurve')
    nb._in(m2c.inputs['Mesh'], line.outputs[0])
    inst = nb.node('GeometryNodeInstanceOnPoints')
    nb._in(inst.inputs['Points'], g)
    nb._in(inst.inputs['Instance'], m2c.outputs[0])
    real = nb.node('GeometryNodeRealizeInstances')
    nb._in(real.inputs['Geometry'], inst.outputs[0])
    curves = real.outputs[0]

    t = nb.node('GeometryNodeSplineParameter').outputs['Factor']
    A = lambda n: nb.attr(n, 'FLOAT_VECTOR')        # noqa: E731
    F = lambda n: nb.attr(n, 'FLOAT')               # noqa: E731
    root, grow_a, side_a = A('fk_root'), A('fk_grow'), A('fk_side')
    L, ph = F('fk_len'), F('fk_ph')
    droop_a = F('fk_droop') if 'fk_droop' in [s[0] for s in stores] else float(sp['droop'])
    have = {s[0] for s in stores}

    # spine: integrate the direction (bent by gravity) so the strand keeps its length
    if isinstance(droop_a, float) and droop_a == 0.0:
        T = grow_a
        spine = nb.vmath('ADD', root, nb.scale(grow_a, nb.math('MULTIPLY', t, L)))
    else:
        gd = nb.vmath('DOT_PRODUCT', grow_a, (0.0, 0.0, -1.0))
        gperp = nb.vmath('SUBTRACT', (0.0, 0.0, -1.0), nb.scale(grow_a, gd))
        bend = nb.math('MULTIPLY', nb.math('MULTIPLY', t, 3.0), droop_a)
        T = nb.norm(nb.vmath('ADD', grow_a, nb.scale(gperp, bend)))
        acc = nb.node('GeometryNodeAccumulateField', data_type='FLOAT_VECTOR', domain='POINT')
        nb._in(acc.inputs[0], nb.scale(T, nb.math('DIVIDE', L, float(segs - 1))))
        cop = nb.node('GeometryNodeCurveOfPoint')
        nb._in(acc.inputs[1], cop.outputs['Curve Index'])
        spine = nb.vmath('ADD', root, acc.outputs['Trailing'])
    S = nb.norm(nb.vmath('SUBTRACT', side_a, nb.scale(T, nb.vmath('DOT_PRODUCT', T, side_a))))
    B = nb.vmath('CROSS_PRODUCT', T, S)
    p = spine
    if wavy:
        ang = nb.math('ADD', nb.math('MULTIPLY', t, TAU * float(sp['wave_freq'])), ph)
        amp = F('fk_wave') if 'fk_wave' in have else wave_a
        amp = nb.math('MULTIPLY', amp, nb.smooth(t, 0.0, 0.35))
        w = nb.vmath('ADD', nb.scale(S, nb.math('SINE', ang)),
                     nb.scale(B, nb.math('MULTIPLY', nb.math('COSINE', ang), float(sp['wave_helix']))))
        p = nb.vmath('ADD', p, nb.scale(w, amp))
    if curly:
        ang = nb.math('ADD', nb.math('MULTIPLY', t, TAU * float(sp['curl_turns'])), ph)
        r = F('fk_curl') if 'fk_curl' in have else curl_w
        r = nb.math('MULTIPLY', r, nb.smooth(t, 0.0, 0.12))
        c = nb.vmath('ADD', nb.scale(S, nb.math('COSINE', ang)), nb.scale(B, nb.math('SINE', ang)))
        p = nb.vmath('ADD', p, nb.scale(c, r))
    if sp['frizz'] > 0:
        fa = F('fk_frizz') if 'fk_frizz' in have else frizz_a
        fv = nb.vmath('ADD', nb.scale(root, 211.0), nb.comb(0.0, 0.0, nb.math('MULTIPLY', t, float(sp['frizz_freq']))))
        _, ncol = nb.noise(fv, 1.0, 1.0)
        off = nb.vmath('SUBTRACT', ncol, (0.5, 0.5, 0.5))
        p = nb.vmath('ADD', p, nb.scale(off, nb.math('MULTIPLY', nb.math('POWER', t, 1.3), nb.math('MULTIPLY', fa, 2.0))))
    if use_guides:
        cl = F('fk_clump') if 'fk_clump' in have else clump
        k = nb.math('MULTIPLY', cl, nb.math('POWER', t, float(sp['clump_pow'])))
        p = nb.vmath('ADD', p, nb.scale(A('fk_goff'), k))
    setp = nb.node('GeometryNodeSetPosition')
    nb._in(setp.inputs['Geometry'], curves)
    nb._in(setp.inputs['Position'], p)
    rad = nb.node('GeometryNodeSetCurveRadius')
    nb._in(rad.inputs['Curve'], setp.outputs[0])
    taper = nb.math('POWER', t, float(sp['taper']))
    nb._in(rad.inputs['Radius'], nb.math('MULTIPLY', nb.mix('FLOAT', taper, float(sp['r_root']), float(sp['r_tip'])),
                                           F('fk_rad')))
    geo = rad.outputs[0]
    rm = nb.node('GeometryNodeRemoveAttribute')
    nb._in(rm.inputs['Geometry'], geo)
    try:
        rm.inputs['Pattern Mode'].default_value = 'Wildcard'
        rm.inputs['Name'].default_value = 'fk_*'
    except Exception as e:
        print('[fur] attribute cleanup skipped:', e)
        rm.inputs['Name'].default_value = 'fk_none'
    setm = nb.node('GeometryNodeSetMaterial')
    nb._in(setm.inputs['Geometry'], rm.outputs[0])
    setm.inputs['Material'].default_value = material
    nb._in(gout.inputs[0], setm.outputs[0])
    mod = fur.modifiers.new(name, 'NODES')
    mod.node_group = ng
    mod.show_viewport = bool(sp['viewport'])
    fur['fur_est'] = int(est)
    try:
        fur.cycles.use_deform_motion = bool(sp['deform_motion'])
    except Exception:
        pass
    print(f'[fur] {name}: ~{int(est)} strands x {segs} points')
    return mod


# ----------------------------------------------------------------------------------------------- materials
def hair_material(name, tip=None, tip_mix=0.35, tip_pow=1.5, roughness=0.30, radial=0.40, coat=0.10, ior=1.55,
                  offset_deg=2.0, random_rough=0.15, model='CHIANG', bright=1.0, gamma=1.6, sat=1.0):
    """Principled Hair BSDF coloured by the strand attribute fur_col (direct colouring), blending toward tip along
    the strand (Hair Info intercept ** tip_pow * tip_mix; tip='attr' uses the per-strand "fur_tip" from
    spec['tip_attr']). gamma=1.6 is calibrated so the fur renders close to the
    requested colour (direct colouring alone renders paler and less saturated); sat and bright fine-tune it."""
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    out = nb.node('ShaderNodeOutputMaterial')
    hb = nb.node('ShaderNodeBsdfHairPrincipled')
    try:
        hb.model = model
    except Exception:
        pass
    hb.parametrization = 'COLOR'
    at = nb.node('ShaderNodeAttribute', attribute_name='fur_col')
    col = at.outputs['Color']
    if tip is not None:
        info = nb.node('ShaderNodeHairInfo')
        fac = nb.math('MULTIPLY', nb.math('POWER', info.outputs['Intercept'], float(tip_pow)), float(tip_mix))
        tip_c = nb.node('ShaderNodeAttribute', attribute_name='fur_tip').outputs['Color'] if tip == 'attr' else tuple(tip)
        col = nb.mix('RGBA', fac, col, tip_c)
    if gamma != 1.0:
        gm = nb.node('ShaderNodeGamma')
        nt.links.new(col, gm.inputs['Color'])
        gm.inputs['Gamma'].default_value = gamma
        col = gm.outputs['Color']
    if sat != 1.0:
        hs = nb.node('ShaderNodeHueSaturation')
        nt.links.new(col, hs.inputs['Color'])
        hs.inputs['Saturation'].default_value = sat
        col = hs.outputs['Color']
    if bright != 1.0:
        col = nb.mix('RGBA', 1.0, col, (bright, bright, bright, 1.0), blend='MULTIPLY')
    nt.links.new(col, hb.inputs['Color'])
    for k, v in (('Roughness', roughness), ('Radial Roughness', radial), ('Coat', coat), ('IOR', ior),
                 ('Offset', math.radians(offset_deg)), ('Random Roughness', random_rough)):
        if k in hb.inputs:
            hb.inputs[k].default_value = v
    nt.links.new(hb.outputs[0], out.inputs['Surface'])
    return m


def skin_material(base, zones=(), name='FurSkin', darken=0.75, roughness=0.65, sheen=0.6, speck_scale=900.0):
    """Principled BSDF for the mesh under the fur, coloured with the same zones (object space) as the hair roots so
    gaps between strands never show a wrong colour. darken < 1 because skin seen through fur sits in shadow."""
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    nb = NB(nt)
    out = nb.node('ShaderNodeOutputMaterial')
    p = nb.node('ShaderNodeBsdfPrincipled')
    p.inputs['Roughness'].default_value = roughness
    p.inputs['Sheen Weight'].default_value = sheen
    p.inputs['Sheen Roughness'].default_value = 0.35
    p.inputs['Specular IOR Level'].default_value = 0.25
    co = nb.node('ShaderNodeTexCoord').outputs['Object']
    col = tuple(base)
    for z in zones:
        if 'col' not in z and 'speck' not in z:
            continue
        mk = _mask(nb, co, z)
        if 'col' in z:
            col = nb.mix('RGBA', mk, col, tuple(z['col']))
        if 'speck' in z:
            sc, frac = z['speck']
            fac, _ = nb.noise(co, speck_scale, 1.0)
            pick = nb.smooth(fac, 0.5 + 0.2 * (0.5 - frac), 0.52 + 0.2 * (0.5 - frac))
            col = nb.mix('RGBA', nb.math('MULTIPLY', mk, pick), col, tuple(sc))
    if isinstance(col, tuple):
        rgb = nb.node('ShaderNodeRGB')
        rgb.outputs[0].default_value = col
        col = rgb.outputs[0]
    col = nb.mix('RGBA', 1.0, col, (darken, darken, darken, 1.0), blend='MULTIPLY')
    nt.links.new(col, p.inputs['Base Color'])
    fac, _ = nb.noise(co, 600.0, 2.0)
    bp = nb.node('ShaderNodeBump')
    bp.inputs['Strength'].default_value = 0.25
    bp.inputs['Distance'].default_value = 0.0008
    nt.links.new(fac, bp.inputs['Height'])
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


# ----------------------------------------------------------------------------------------------- whiskers, lashes
def whiskers(ob, pads, material, length=0.045, density=2.2e4, col=(0.03, 0.025, 0.022, 1.0), comb_dir=None,
             comb_from=None, flat=0.30, droop=0.15, r_root=0.00024, seed=7, name=None):
    """Sparse long, stiff, tapered whiskers from the given zones (whisker pads, brows, chin) of mesh ob.
    pads: list of zone dicts (c, r, soft; optional len/dens). Hair grows away from comb_from (e.g. a point inside the
    muzzle) or along comb_dir. Returns the modifier."""
    spec = dict(density=density, length=length, length_rand=0.45, flat=flat, droop=droop, jitter=0.10,
                comb_from=comb_from, comb_dir=comb_dir or (0.0, -1.0, 0.0), frizz=0.0, r_root=r_root, r_tip=0.00002,
                taper=1.0, r_rand=0.2, segments=10, base=col, rand=0.15, zones=[dict(z, dens=z.get('dens', 1.0))
                                                                                for z in pads],
                zones_only=True, seed=seed, max_strands=4000)
    return add_fur(ob, spec, material, name=name or ob.name + 'Whiskers')


def eyelashes(lid_ob, material, r_eye, length=0.009, density=2.5e5, col=(0.02, 0.016, 0.014, 1.0), seed=13,
              name=None):
    """Upper lashes on a film eyelid (a dome over the eye in lid space: rim at z = 0, front at -Y). They sit on the
    rim's front half and curve out and up, moving with the lid."""
    rim = dict(c=(0.0, -r_eye * 1.0, 0.0), r=(r_eye * 0.85, r_eye * 0.45, r_eye * 0.22), soft=0.3)
    spec = dict(density=density, length=length, length_rand=0.4, flat=0.9, comb_dir=(0.0, -1.0, -0.9),
                droop=-0.25, jitter=0.15, frizz=0.0, r_root=0.00009, r_tip=0.00002, taper=1.0, segments=8,
                base=col, rand=0.1, zones=[dict(rim, dens=1.0)], zones_only=True, seed=seed, max_strands=600)
    return add_fur(lid_ob, spec, material, name=name or lid_ob.name + 'Lashes')


# ----------------------------------------------------------------------------------------------- recipes
RECIPES = {
    # Piper: very short, sleek, glossy coat lying flat, combed back from the nose
    'sleek': dict(density=2.4e6, max_strands=300000, length=0.0045, length_rand=0.4, flat=0.93, jitter=0.06,
                  droop=0.0, frizz=0.02, r_root=0.000055, r_tip=0.000018, taper=1.5, segments=5, rand=0.12),
    # Nala's face and skull: short-medium soft golden hair combed back from the nose
    'golden_head': dict(density=1.1e6, max_strands=260000, length=0.010, length_rand=0.45, flat=0.82, jitter=0.12,
                        droop=0.15, frizz=0.05, wave_amp=0.04, wave_freq=1.2, r_root=0.000065, r_tip=0.00002,
                        segments=8, rand=0.18, lock=0.4, clump=0.15, lock_size=30),
    # Nala's ears: long wavy feathering that hangs past the leather in soft wavy locks
    'wavy_ear': dict(density=7.0e5, max_strands=160000, length=0.100, length_rand=0.30, flat=0.70, jitter=0.12,
                     comb_dir=(0.0, 0.15, -1.0), droop=0.6, wave_amp=0.07, wave_freq=2.5, wave_helix=0.45,
                     wave_scale=25.0, frizz=0.03, lock=0.9, clump=0.45, clump_pow=0.6, lock_size=50,
                     r_root=0.000075, r_tip=0.00002, taper=2.0, segments=20, rand=0.2),
    # Oliver: black curls in short corkscrew locks (each lock is a coherent coil: lock=1 shares the coil's phase and
    # direction, clump pulls the lock together early), a messy topknot
    'curly': dict(density=7.0e5, max_strands=240000, length=0.030, length_rand=0.30, flat=0.50, jitter=0.35,
                  droop=0.25, curl_r=0.0025, curl_turns=3.5, frizz=0.025, frizz_freq=3.0, lock=1.0, clump=0.9,
                  clump_pow=0.3, clump_rand=0.25, lock_size=60, wave_scale=60.0, r_root=0.00006, r_tip=0.00002,
                  taper=2.0, segments=28, rand=0.15),
    # Oliver's ears: long hanging ringlets, tight corkscrews with gaps between them
    'curly_ear': dict(density=6.0e5, max_strands=150000, length=0.085, length_rand=0.25, flat=0.70, jitter=0.30,
                      comb_dir=(0.0, 0.1, -1.0), droop=0.6, curl_r=0.0022, curl_turns=9.0, frizz=0.02, lock=1.0,
                      clump=0.92, clump_pow=0.25, clump_rand=0.2, lock_size=90, wave_scale=30.0, r_root=0.00007,
                      r_tip=0.00002, segments=64, rand=0.15),
    # short soft muzzle/face hair (any dog): very short, lying toward the nose's back
    'muzzle': dict(density=1.6e6, max_strands=120000, length=0.0045, length_rand=0.4, flat=0.85, jitter=0.1,
                   frizz=0.04, r_root=0.00005, r_tip=0.000016, segments=5, rand=0.15),
}


def recipe(kind, **overrides):
    """A starting spec (see RECIPES) with overrides, e.g. recipe('curly', base=srgb('#151417'), zones=[...])."""
    sp = dict(RECIPES[kind])
    sp.update(overrides)
    return sp


FUR_COLLECTION = 'FurReceivers'


@bpy.app.handlers.persistent
def _fur_kit_check_twins(scene, *args):
    """Read-only render_pre check: warn in the log when fur exists but the film lights have no fur twins."""
    try:
        c = bpy.data.collections.get(FUR_COLLECTION)
        if c is None or not len(c.objects):
            return
        lights = [o for o in scene.objects if o.type == 'LIGHT']
        dark = [o for o in lights if not o.get('fur_twin') and not (o.visible_glossy and o.visible_transmission)]
        twins = [o for o in lights if o.get('fur_twin')]
        if dark and not twins:
            print(f'[fur] WARNING: {len(c.objects)} fur objects but {len(dark)} lights cannot light hair and have no '
                  'twins: call fur_kit.setup_render(scene) after the lights are built', flush=True)
    except Exception as e:
        print('[fur] twin check failed:', e)


def _install_check():
    hs = bpy.app.handlers.render_pre
    if not any(getattr(h, '__name__', '') == '_fur_kit_check_twins' for h in hs):
        hs.append(_fur_kit_check_twins)


def fur_collection():
    """Every fur object add_fur makes is also linked here (a collection not linked to the scene): the receivers of
    the fur lights."""
    c = bpy.data.collections.get(FUR_COLLECTION)
    if c is None:
        c = bpy.data.collections.new(FUR_COLLECTION)
    return c


def fur_lights(scene=None):
    """The film's area lights have glossy and transmission visibility off (no highlights on the ice), and the hair
    BSDF is all glossy/transmission, so those lights would not light the fur at all. For each such light this adds a
    twin that shares its data (energy keys included) with glossy and transmission on, light-linked to the fur
    objects only. Call it after the lights exist; it is idempotent. Returns the twins."""
    scene = scene or bpy.context.scene
    coll = fur_collection()
    twins = []
    for ob in list(scene.objects):
        if ob.type != 'LIGHT' or ob.get('fur_twin'):
            continue
        if ob.visible_glossy and ob.visible_transmission:
            continue
        name = ob.name + 'FurTwin'
        if name in bpy.data.objects:
            continue
        tw = ob.copy()
        tw.name = name
        tw['fur_twin'] = 1
        tw.visible_glossy = True
        tw.visible_transmission = True
        tw.visible_diffuse = False
        tw.visible_volume_scatter = False
        tw.light_linking.receiver_collection = coll
        for c in (ob.users_collection or [scene.collection]):
            c.objects.link(tw)
        twins.append(tw)
    print(f'[fur] fur lights: {len(twins)} twins light-linked to {len(coll.objects)} fur objects')
    return twins


def setup_render(scene=None, shape='THICK', subdivisions=2, lights=True):
    """Call after bh.setup_render() and after the lights are built: Cycles curve settings for fur (THICK round 3D
    curves, best close up; RIBBONS are faster for far views) and the fur light twins (see fur_lights)."""
    scene = scene or bpy.context.scene
    try:
        scene.cycles_curves.shape = shape
        scene.cycles_curves.subdivisions = subdivisions
    except Exception as e:
        print('[fur] curve settings', e)
    if lights:
        fur_lights(scene)


def setup_curves(scene, shape='THICK'):
    """Backward compatible name for setup_render."""
    setup_render(scene, shape)
