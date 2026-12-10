"""Special delivery: the present and the film's last shot.

The present is a box wrapped in the wish list page's pine paper, with one satin band across its top near the +y edge,
a 3D satin bow modelled on the page's SVG bow, two strands of baker's twine and a kraft name tag. During play the tag
lies face down on the box (plain kraft up); tag_flip_keys() flips it face up as the present glides to the lens. Seen
from end_camera(), straight down, the top face is the top of the page at the reference viewport: a 390 x 844 phone
for the portrait film (1080 x 1920) and a 1440 x 900 laptop for the landscape film (1920 x 1080), the film being shown
object-fit: cover. So the last frame cross-fades into the page.

The page geometry was measured with headless Playwright on 10 Dec 2026 (page/page_geometry.json, page_measure.mjs).
The tag's face is the page's own name tag rendered alone (page/tag_*.png), stored as the scene-linear radiance that
Blender's AgX view needs to show exactly the page's pixels (tex/tag_*_radiance.exr, tools/make_targets.py). Every
colour is such a radiance divided by the irradiance the top face gets at the end (END_IRRADIANCE: the film's rig from
bh.build_lights plus end_light), times a small per-material correction measured from renders (CAL).

Gift-local axes: the box centre is the origin, +y is the top of the final frame, +x its right, +z up.

In the film, in this order:
    sys.path.insert(0, os.path.join(KIT_DIR, 'delivery')); import ending
    P = ending.build_present(M, bh.PORTRAIT)            # instead of bh.build_gift; PUCK_OFF = ending.PUCK_OFF,
    gift = P['gift']                                    # resting centre height H/2 + BAND_T; key it like the old gift
    ending.tag_flip_keys(P, f0, f1)                     # during the slow-motion glide
    bh.build_lights(info); remove bh's 'EndLight'       # its old keys would switch it on from frame 164
    sc.frame_set(last); mw = gift.matrix_world.copy()   # the gift where it rests
    light = ending.end_light(mw, bh.PORTRAIT)           # before fur_kit.setup_render (the fur gets its twin)
    key light.data.energy 0 -> ending.END_ENERGY over the crane; the glint twin follows by driver
    loc, rot, lens = ending.end_camera(mw, bh.PORTRAIT) # crane to it; sensor_width 36, sensor_fit AUTO
    dof: aperture_fstop -> END_FSTOP, focus_distance -> end_focus_distance(), by the hold (or dof off)
    bh.setup_render(); key the Glare node's Threshold 1.0 -> 8 over the crane (the kraft needs radiance 1.46)
    fur_kit.setup_render(sc)
"""
import math
import os
import re
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector, geometry

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
if KIT not in sys.path:
    sys.path.insert(0, KIT)
import bear_hockey as bh  # noqa: E402

TEX = os.path.join(HERE, 'tex')

# ----------------------------------------------------------------------------------------------- the present
W, D, H = 0.110, 0.110, 0.048    # box (m): the dogs pass it with hockey sticks
BEVEL = 0.003                    # the box's rounded edges (bh.box bevel)
BAND_T = 0.0004                  # satin band thickness
PUCK_OFF = W / 2 + BAND_T + 0.0008   # present centre to a stick blade's face: half the box, the band, a hair
TAG_T = 0.00035                  # kraft card thickness
TAG_YAW = math.radians(-5.0)     # the page's tag starts its swing at CSS rotate(5deg): clockwise on screen,
#                                  which is -5 deg about gift +z (the camera looks down -z)

# ----------------------------------------------------------------------------------------------- the end shot
FRAME_LONG = 0.100     # the end frame's long side on the top face (m); the flat top is W - 2 * BEVEL = 0.104
END_LENS = 85.0        # mm, sensor_width 36, sensor_fit AUTO (the long side gets the 36 mm): 0.236 m above the top
END_FSTOP = 64.0       # with focus END_FOCUS_UP above the paper, the paper and the bow's top (9.6 mm) blur < 1 px
END_FOCUS_UP = 0.0045
END_ENERGY = 1.6       # W: the end light, faded in by the film
GLINT_GAIN = 3.0       # the satin glint twin's energy, times the end light's (a driver keeps them together)
LIGHT_OFFSET = (0.0, 0.08, 0.50)   # from the frame centre on the top face, gift-local (m): high, a little to the top
LIGHT_SIZE = 0.35
GLINT_OFFSET = (0.0, 0.32, 0.30)   # the glint twin: from the frame's top at 43 deg, so only the loops' upper slopes
GLINT_SIZE = 0.20                  # mirror it to the camera (the page's highlight), never the flat paper or hollows
# radiance of a white diffuse card on the top face at the end, per channel: bh.build_lights' rig (its EndLight
# removed) plus end_light at END_ENERGY, measured with test_ending.py --bh-views white (present at (0, -0.5), yaw 0)
END_IRRADIANCE = {True: (1.876, 1.710, 1.601), False: (1.883, 1.713, 1.607)}

# per-material corrections, measured from end renders against the page (tools/calib.py)
_ONE = (1.0, 1.0, 1.0)
CAL = {
    True: dict(paper=(0.679, 1.137, 1.052), sparkle=(1.098, 1.140, 1.075), band=(1.028, 0.905, 0.956),
               satin=(1.45, 1.0, 1.0), tag=(1.014, 1.009, 1.020), kraft_back=(1.014, 1.009, 1.020)),
    False: dict(paper=(0.576, 1.119, 1.004), sparkle=(1.066, 1.115, 1.015), band=(0.993, 0.970, 0.925),
                satin=(1.50, 1.0, 1.0), tag=(1.014, 1.009, 1.020), kraft_back=(1.014, 1.009, 1.020)),
}

# scene-linear radiance that AgX shows as the page's colours (tools/make_targets.py; residual 0/255)
RAD = dict(
    kraft=(1.46257, 0.86860, 0.19459),       # the name tag's kraft body (median of the page tag)
    bow=(0.32996, 0.01570, 0.02990),         # median of the page's bow
    twine_red=(0.49123, 0.01292, 0.03539),   # #b3242f
    twine_cream=(1.50, 1.30, 1.00),          # #f4ece0 needs (7.0, 5.0, 2.3): capped, the strands are 3 px wide
)
# the band: the page's CSS gradient (#7d141d 0, #b3242f 22, #d9444e 46, #c02f3a 58, #9b1c27 80, #6f1018 100 %),
# top (+y) to bottom, sampled in sRGB like the browser and converted to radiance
BAND_STOPS = [
    (0.0, 0.21701, 0.01028, 0.02064), (0.0625, 0.27425, 0.01249, 0.02528), (0.125, 0.34333, 0.01437, 0.03005),
    (0.1875, 0.43379, 0.01373, 0.03371), (0.25, 0.53153, 0.01345, 0.03861), (0.3125, 0.63198, 0.01245, 0.04507),
    (0.375, 0.76068, 0.01061, 0.05117), (0.4375, 0.92727, 0.00416, 0.05627), (0.5, 0.84293, 0.00753, 0.05400),
    (0.5625, 0.65499, 0.01252, 0.04693), (0.625, 0.53886, 0.01529, 0.04229), (0.6875, 0.45432, 0.01596, 0.03820),
    (0.75, 0.38536, 0.01500, 0.03363), (0.8125, 0.32649, 0.01350, 0.02907), (0.875, 0.26681, 0.01203, 0.02461),
    (0.9375, 0.21620, 0.01014, 0.02039), (1.0, 0.17281, 0.00830, 0.01646)]
# the paper: pine #143d2c and its sparkles (20 % #d9ad55), under the page's top glow
# radial-gradient(70rem 36rem at 50% -8rem, rgba(255,236,190,0.12), transparent 70%), f = glow alpha / 0.12
GLOW_PINE = [
    (0.0, 0.01000, 0.05818, 0.03229), (0.125, 0.01266, 0.06231, 0.03468), (0.25, 0.01563, 0.06674, 0.03725),
    (0.375, 0.01813, 0.07149, 0.04008), (0.5, 0.02136, 0.07579, 0.04307), (0.625, 0.02507, 0.08042, 0.04579),
    (0.75, 0.02849, 0.08539, 0.04872), (0.875, 0.03187, 0.09070, 0.05186), (1.0, 0.03563, 0.09626, 0.05522)]
GLOW_SPARKLE = [
    (0.0, 0.04943, 0.10021, 0.04242), (0.125, 0.05321, 0.10484, 0.04521), (0.25, 0.05754, 0.10970, 0.04818),
    (0.375, 0.06233, 0.11477, 0.05133), (0.5, 0.06755, 0.12018, 0.05407), (0.625, 0.07287, 0.12588, 0.05689),
    (0.75, 0.07768, 0.13176, 0.05994), (0.875, 0.08314, 0.13727, 0.06325), (1.0, 0.08897, 0.14300, 0.06674)]
GLOW_RX, GLOW_RY, GLOW_UP, GLOW_END = 1120.0, 576.0, 128.0, 0.7    # CSS px: 70rem, 36rem, at -8rem, 70 %
GLOW_GAIN = 0.85       # the end light adds a little at the frame's top already (measured)

# ----------------------------------------------------------------------------------------------- the page
# CSS px at the reference viewports, measured with Playwright (page/page_geometry.json, animations off, tag at 0 deg)
PAGE = {
    True: dict(vw=390, vh=844, film=(1080, 1920), band_top=28.0, band_h=26.0,
               bow=(120.0, 2.21875, 150.0, 106.25), tag=(20.0, 128.0, 350.0, 246.890625), hole=(195.0, 158.0),
               twine_top=41.0, twine_h=123.0, tex='portrait'),
    False: dict(vw=1440, vh=900, film=(1920, 1080), band_top=40.0, band_h=34.0,
                bow=(620.0, 5.295467, 200.0, 141.65625), tag=(432.0, 156.0, 576.0, 306.828125), hole=(720.0, 186.0),
                twine_top=57.0, twine_h=135.0, tex='landscape'),
}
HOLE_R, TAG_CUT, HOLE_Y = 8.0, 28.0, 30.0          # px: the punched hole, the clipped corners, the hole below the top
TWINE_W, TWINE_ANG = 3.0, math.radians(2.4)       # px, two strands at +-2.4 deg from vertical, meeting at the hole
TILE_PX = 168.0                                    # the page's sparkle tile, anchored at the page's top-left corner
TEX_SCALE = 4                                      # the tag texture is the tag at deviceScaleFactor 4

# the page's bow: an SVG in a 240 x 170 box, mirrored about x = 120, its knot centred on the band
BOW_VB = (240.0, 170.0)
SVG_LOOP = 'M118 64C100 40 60 8 34 22C10 35 22 72 60 80C82 85 104 76 118 68Z'
SVG_OPEN = 'M116 66C98 56 70 44 54 50C44 55 50 66 66 70C84 74 102 71 116 68Z'
SVG_TAIL = 'M114 74C106 100 92 128 74 160L88 152L98 166C112 136 120 104 122 78Z'
SVG_KNOT = (105.0, 51.0, 30.0, 27.0, 9.0)          # rect x, y, w, h, rx

# the 3D bow, in SVG units: the loops are tall puffy mounds on the SVG's outlines (elliptical rise over R_E from the
# outline), a lower lip under each loop's opening, the opening a soft matte hollow painted darker (vertex 'shade' and
# 'gloss'); the knot a rounded block; the tails thin, draping off the band
BOW = dict(h_loop=130.0, r_e=34.0, knot_frac=0.72, lip=0.62, cavity=0.66, wall=16.0, knot_top=0.50,
           shade_top=1.35, shade_bottom=0.75, shade_inner=0.55,
           tail_t=3.0, tail_lift=14.0, tail_curl=10.0, tail_wave=2.5)


class Layout:
    """Maps the page (CSS px at the reference viewport) to the top face (gift-local metres) for the end camera."""

    def __init__(self, portrait, lens=END_LENS):
        P = PAGE[portrait]
        self.P = P
        self.portrait = portrait
        fw, fh = P['film']
        self.s = max(P['vw'] / fw, P['vh'] / fh)               # object-fit: cover scale
        self.film_m = FRAME_LONG / max(fw, fh)                  # metres per film pixel on the top face
        self.m = self.film_m / self.s                            # metres per page px
        self.Xc, self.Yc = P['vw'] / 2.0, P['vh'] / 2.0          # the page px at the frame centre
        half_h = fh * self.film_m / 2
        flat = W / 2 - BEVEL
        self.cx0 = 0.0
        self.cy0 = 0.0 if portrait else flat - 0.002 - half_h  # landscape: the frame's top 2 mm inside the flat top
        self.lens = lens
        self.d = lens * FRAME_LONG / 36.0                        # camera height above the top face
        self.tile = TILE_PX * self.m
        bx, by, bw, bh_ = P['bow']
        self.k = bw / BOW_VB[0]                                  # page px per SVG unit
        self.bow_x, self.bow_y = bx, by
        self.svg_m = self.k * self.m                             # metres per SVG unit

    def xy(self, X, Y):
        """Page px -> gift-local (x, y) on the top face."""
        return self.cx0 + (X - self.Xc) * self.m, self.cy0 - (Y - self.Yc) * self.m

    def persp(self, x, y, h):
        """Where to put a point h metres above the top face so the end camera sees it at (x, y)."""
        k = (self.d - h) / self.d
        return self.cx0 + (x - self.cx0) * k, self.cy0 + (y - self.cy0) * k

    def svg(self, u, v):
        """Bow SVG units -> gift-local (x, y) on the top face."""
        return self.xy(self.bow_x + u * self.k, self.bow_y + v * self.k)

    def band_y(self):
        P = self.P
        return self.xy(self.Xc, P['band_top'] + P['band_h'] / 2)[1], P['band_h'] * self.m


# ----------------------------------------------------------------------------------------------- geometry helpers
def _bez(p0, p1, p2, p3, t):
    u = 1 - t
    return (u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1])


def svg_poly(d, n=40, mirror=False):
    """Absolute M/C/L/Z path -> closed polygon (N x 2, SVG units, y down)."""
    toks = re.findall(r'[MCLZ]|-?\d+(?:\.\d+)?', d)
    pts, cur, cmd, i = [], None, None, 0
    while i < len(toks):
        t = toks[i]
        if t in 'MCLZ':
            cmd = t
            i += 1
            continue
        if cmd == 'M':
            cur = (float(toks[i]), float(toks[i + 1]))
            pts.append(cur)
            i += 2
            cmd = 'L'
        elif cmd == 'L':
            cur = (float(toks[i]), float(toks[i + 1]))
            pts.append(cur)
            i += 2
        elif cmd == 'C':
            c1 = (float(toks[i]), float(toks[i + 1]))
            c2 = (float(toks[i + 2]), float(toks[i + 3]))
            p = (float(toks[i + 4]), float(toks[i + 5]))
            for k in range(1, n + 1):
                pts.append(_bez(cur, c1, c2, p, k / n))
            cur = p
            i += 6
        else:
            i += 1
    a = np.array(pts, float)
    if np.allclose(a[0], a[-1]):
        a = a[:-1]
    if mirror:
        a = a.copy()
        a[:, 0] = BOW_VB[0] - a[:, 0]
        a = a[::-1]
    return a


def resample(poly, step):
    """Closed polygon resampled at about `step` spacing."""
    P = np.vstack([poly, poly[:1]])
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    cum = np.concatenate([[0], np.cumsum(seg)])
    n = max(8, int(round(cum[-1] / step)))
    t = np.linspace(0, cum[-1], n, endpoint=False)
    return np.stack([np.interp(t, cum, P[:, 0]), np.interp(t, cum, P[:, 1])], 1)


def inside(P, poly):
    x, y = P[:, 0][:, None], P[:, 1][:, None]
    x0, y0 = poly[:, 0][None], poly[:, 1][None]
    x1, y1 = np.roll(poly[:, 0], -1)[None], np.roll(poly[:, 1], -1)[None]
    c = ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / np.where(y1 == y0, 1e-30, y1 - y0) + x0)
    return c.sum(axis=1) % 2 == 1


def edge_dist(P, poly):
    A = poly[None]
    B = np.roll(poly, -1, 0)[None]
    AB = B - A
    AP = P[:, None] - A
    t = np.clip((AP * AB).sum(-1) / np.maximum((AB * AB).sum(-1), 1e-30), 0, 1)
    Q = A + t[..., None] * AB
    return np.sqrt(((P[:, None] - Q) ** 2).sum(-1)).min(axis=1)


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def fill_2d(outline, interior=(), holes=()):
    """Constrained Delaunay fill of a closed outline (with optional holes and interior points). Returns verts (N x 2)
    and the triangles inside the outline and outside the holes."""
    loops = [outline] + list(holes)
    verts, edges = [], []
    for lp in loops:
        n0 = len(verts)
        verts += [Vector((float(p[0]), float(p[1]))) for p in lp]
        edges += [(n0 + i, n0 + (i + 1) % len(lp)) for i in range(len(lp))]
    verts += [Vector((float(p[0]), float(p[1]))) for p in interior]
    out = geometry.delaunay_2d_cdt(verts, edges, [], 0, 1e-7)
    vs = np.array([(v.x, v.y) for v in out[0]])
    T = np.array([f for f in out[2] if len(f) == 3])
    cen = vs[T].mean(axis=1)
    keep = inside(cen, outline)
    for h in holes:
        keep &= ~inside(cen, h)
    return vs, T[keep]


def grid_inside(poly, step, margin):
    lo, hi = poly.min(axis=0), poly.max(axis=0)
    xs = np.arange(lo[0] + step / 2, hi[0], step)
    ys = np.arange(lo[1] + step / 2, hi[1], step)
    G = np.stack(np.meshgrid(xs, ys), -1).reshape(-1, 2)
    G = G[inside(G, poly)]
    return G[edge_dist(G, poly) > margin]


def mesh_from(name, verts3, tris, mat, parent, smooth=True):
    tris = [list(t) for t in tris]
    for t in tris:                    # every triangle faces +z
        a, b, c = (Vector(verts3[i]) for i in t)
        if (b - a).cross(c - a).z < 0:
            t[1], t[2] = t[2], t[1]
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts3], [], tris)
    me.validate()
    return bh.mesh_obj(name, me, mat, parent, smooth_shade=smooth)


def _uv_from(me, uvs):
    uvl = me.uv_layers.new(name='UVMap')
    for poly in me.polygons:
        for li in poly.loop_indices:
            uvl.data[li].uv = uvs[me.loops[li].vertex_index]


def _outward(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


# ----------------------------------------------------------------------------------------------- materials
def albedo(rad, E, gain=_ONE):
    return tuple(rad[i] / E[i] * gain[i] for i in range(3)) + (1.0,)


def _find(nt, idname):
    return [n for n in nt.nodes if n.bl_idname == idname]


def _ramp(nt, stops, E, gain):
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = stops[0][0], albedo(stops[0][1:], E, gain)
    els[1].position, els[1].color = stops[-1][0], albedo(stops[-1][1:], E, gain)
    for s in stops[1:-1]:
        e = els.new(s[0])
        e.color = albedo(s[1:], E, gain)
    return ramp


def mat_paper(L, E, cal):
    """The page's paper on the box: bh.mat_paper with the tile and phase of the page's 168 px sparkle tile at the
    reference viewport, the page's colours as albedo (pine, the sparkles' 20 % gold) and, on the top face, the page's
    warm top glow."""
    m = bh.mat_paper('GiftPaper', L.tile)
    nt = m.node_tree
    mp = _find(nt, 'ShaderNodeMapping')[0]
    # Cycles' box projection maps a +z face to uv = (1 - y, x) (checked against the page by render). Rotating the
    # mapping by -90 deg about z gives uv = (x / tile - Ty, y / tile + Tx), so the page's tile lines up with:
    ox = -L.cx0 / L.tile + L.Xc / TILE_PX
    oy = -L.cy0 / L.tile - L.Yc / TILE_PX
    mp.inputs['Rotation'].default_value = (0.0, 0.0, -math.pi / 2)
    mp.inputs['Location'].default_value = (oy % 1.0, (1.0 - ox) % 1.0, 0.0)
    mix = [n for n in _find(nt, 'ShaderNodeMix') if n.data_type == 'RGBA'][0]
    p = _find(nt, 'ShaderNodeBsdfPrincipled')[0]
    for lk in list(nt.links):
        if lk.to_node == p and lk.to_socket.name == 'Metallic':
            nt.links.remove(lk)
    p.inputs['Metallic'].default_value = 0.0
    # bh's paper has a broad base specular (roughness 0.45): the film's Moon (a sun with glossy on) would veil the
    # top face from above; keep the gloss in a sharper coat (which also keeps the bow's reflection to its own foot),
    # drop the broad layer to a trace
    p.inputs['Specular IOR Level'].default_value = 0.12
    p.inputs['Coat Roughness'].default_value = 0.08
    # the glow: f = max(0, 1 - r / 0.7), r the CSS ellipse radius, on the top face only
    tc = nt.nodes.new('ShaderNodeTexCoord')
    gm = nt.nodes.new('ShaderNodeMapping')
    gm.inputs['Scale'].default_value = (1 / (L.m * GLOW_RX), -1 / (L.m * GLOW_RY), 0.0)
    gm.inputs['Location'].default_value = (-L.cx0 / (L.m * GLOW_RX), (L.Yc + GLOW_UP) / GLOW_RY
                                           + L.cy0 / (L.m * GLOW_RY), 0.0)
    nt.links.new(tc.outputs['Object'], gm.inputs['Vector'])
    ln = nt.nodes.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    nt.links.new(gm.outputs['Vector'], ln.inputs[0])
    f = nt.nodes.new('ShaderNodeMapRange')
    f.inputs['From Min'].default_value = 0.0
    f.inputs['From Max'].default_value = GLOW_END
    f.inputs['To Min'].default_value = 1.0
    f.inputs['To Max'].default_value = 0.0
    nt.links.new(ln.outputs['Value'], f.inputs['Value'])
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Normal'], sep.inputs['Vector'])
    top = nt.nodes.new('ShaderNodeMapRange')
    top.inputs['From Min'].default_value = 0.6
    top.inputs['From Max'].default_value = 0.9
    nt.links.new(sep.outputs['Z'], top.inputs['Value'])
    fac = bh.math_node(nt, 'MULTIPLY', bh.math_node(nt, 'MULTIPLY', f.outputs['Result'], top.outputs['Result']),
                       GLOW_GAIN)
    rp = _ramp(nt, GLOW_PINE, E, cal['paper'])
    rs = _ramp(nt, GLOW_SPARKLE, E, cal['sparkle'])
    nt.links.new(fac, rp.inputs['Fac'])
    nt.links.new(fac, rs.inputs['Fac'])
    nt.links.new(rp.outputs['Color'], bh.sock(mix.inputs, 'A_Color'))
    nt.links.new(rs.outputs['Color'], bh.sock(mix.inputs, 'B_Color'))
    return m


def mat_satin(name, rad, E, gain):
    """Satin: no sheen and a tight specular lobe (a broad one picks up the film's Moon and greys the page's saturated
    reds from above); the end light's glint twin gives the highlights."""
    m, nt, out = bh.new_material(name)
    p = bh.principled(nt, {'Roughness': 0.26})
    ca = nt.nodes.new('ShaderNodeVertexColor')       # 'shade': the page bow's lighter tops and darker inner shapes
    ca.layer_name = 'shade'
    mul = nt.nodes.new('ShaderNodeVectorMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = albedo(rad, E, gain)[:3]
    nt.links.new(ca.outputs['Color'], mul.inputs[0])
    nt.links.new(mul.outputs['Vector'], p.inputs['Base Color'])
    gi = nt.nodes.new('ShaderNodeVertexColor')       # 'gloss': 0 in the loops' inner shapes (matte, like the page)
    gi.layer_name = 'gloss'
    nt.links.new(bh.math_node(nt, 'MULTIPLY', gi.outputs['Color'], 0.16), p.inputs['Specular IOR Level'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def set_shade(ob, values, gloss=None):
    """The satin's per-vertex albedo factor (1 = the material's colour) and gloss (1 = the material's)."""
    me = ob.data
    for name, vals in (('shade', values), ('gloss', gloss if gloss is not None else [1.0] * len(values))):
        at = me.color_attributes.new(name=name, type='FLOAT_COLOR', domain='POINT')
        for i, v in enumerate(vals):
            at.data[i].color = (v, v, v, 1.0)


def mat_band(E, gain):
    """Satin band: the page's ribbon gradient painted across its width (UV v: 0 at the -y edge, 1 at +y)."""
    m, nt, out = bh.new_material('GiftBandSatin')
    p = bh.principled(nt, {'Roughness': 0.10, 'Specular IOR Level': 0.2})
    uv = nt.nodes.new('ShaderNodeUVMap')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv.outputs['UV'], sep.inputs['Vector'])
    t = bh.math_node(nt, 'SUBTRACT', 1.0, sep.outputs['Y'])          # CSS 0 % is the top (+y) edge
    ramp = _ramp(nt, BAND_STOPS, E, gain)
    nt.links.new(t, ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_tag_front(aspect, E, gain):
    """The page's name tag: radiance texture / irradiance = albedo, the page's alpha for the clipped corners and hole."""
    m, nt, out = bh.new_material('GiftTagFront')
    p = bh.principled(nt, {'Roughness': 0.85, 'Specular IOR Level': 0.05})      # matte, so the ink stays ink
    img = nt.nodes.new('ShaderNodeTexImage')
    img.image = bpy.data.images.load(os.path.join(TEX, f'tag_{aspect}_radiance.exr'), check_existing=True)
    img.image.colorspace_settings.name = 'Linear Rec.709'
    img.interpolation = 'Cubic'
    img.extension = 'EXTEND'
    al = nt.nodes.new('ShaderNodeTexImage')
    al.image = bpy.data.images.load(os.path.join(TEX, f'tag_{aspect}_alpha.png'), check_existing=True)
    al.image.colorspace_settings.name = 'Non-Color'
    al.interpolation = 'Linear'
    al.extension = 'EXTEND'
    mul = nt.nodes.new('ShaderNodeVectorMath')
    mul.operation = 'MULTIPLY'
    nt.links.new(img.outputs['Color'], mul.inputs[0])
    mul.inputs[1].default_value = tuple(gain[i] / E[i] for i in range(3))
    nt.links.new(mul.outputs['Vector'], p.inputs['Base Color'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    mx = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(al.outputs['Color'], mx.inputs['Fac'])
    nt.links.new(tr.outputs['BSDF'], mx.inputs[1])
    nt.links.new(p.outputs['BSDF'], mx.inputs[2])
    nt.links.new(mx.outputs['Shader'], out.inputs['Surface'])
    return m


def mat_kraft_back(E, gain):
    """Plain kraft: the page tag's kraft with a fine paper mottle (the page uses an feTurbulence noise)."""
    m, nt, out = bh.new_material('GiftTagBack')
    p = bh.principled(nt, {'Roughness': 0.85, 'Specular IOR Level': 0.05})
    nz = bh.noise_node(nt, 2400.0, 4.0, roughness=0.6)
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.3
    mr.inputs['From Max'].default_value = 0.7
    mr.inputs['To Min'].default_value = 0.88
    mr.inputs['To Max'].default_value = 1.08
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    mul = nt.nodes.new('ShaderNodeVectorMath')
    mul.operation = 'SCALE'
    mul.inputs[0].default_value = albedo(RAD['kraft'], E, gain)[:3]
    nt.links.new(mr.outputs['Result'], mul.inputs['Scale'])
    nt.links.new(mul.outputs['Vector'], p.inputs['Base Color'])
    bp = bh.bump_from(nt, nz.outputs['Fac'], 0.08, 0.0002)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_twine(E):
    """Baker's twine: cream and red twisted stripes (UV u: along, in stripe periods; v: around, 0..1)."""
    m, nt, out = bh.new_material('GiftTwine')
    p = bh.principled(nt, {'Roughness': 0.8, 'Sheen Weight': 0.5, 'Sheen Roughness': 0.5,
                           'Specular IOR Level': 0.2})
    uv = nt.nodes.new('ShaderNodeUVMap')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uv.outputs['UV'], sep.inputs['Vector'])
    ph = bh.math_node(nt, 'FRACT', bh.math_node(nt, 'ADD', sep.outputs['X'], sep.outputs['Y']))
    band = bh.math_node(nt, 'LESS_THAN', ph, 0.5)
    nt.links.new(bh.mix_color(nt, band, albedo(RAD['twine_red'], E), albedo(RAD['twine_cream'], E)),
                 p.inputs['Base Color'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


# ----------------------------------------------------------------------------------------------- parts
def build_band(L, mat, parent):
    """The band: a satin ring around the box (x-z profile, the box's rounded section plus BAND_T), across the top at
    the page's band, with a slight crown. UV u runs round the ring, v across it (0 at -y, 1 at +y)."""
    yb, wb = L.band_y()
    k = (L.d - BAND_T) / L.d                       # its top sits BAND_T above the paper
    yb_c = L.cy0 + (yb - L.cy0) * k
    wb_c = wb * k
    hx, hz = W / 2, H / 2

    def ring(off, n_c=8):
        r = BEVEL + off
        cx, cz = hx - BEVEL, hz - BEVEL
        pts = []
        for qx, qz, a0 in ((cx, cz, 0.0), (-cx, cz, 90.0), (-cx, -cz, 180.0), (cx, -cz, 270.0)):
            for i in range(n_c + 1):
                a = math.radians(a0 + 90.0 * i / n_c)
                pts.append((qx + r * math.cos(a), qz + r * math.sin(a)))
        return pts

    outer, inner = ring(BAND_T), ring(0.00002)
    rows = 9
    verts, faces, uvs = [], [], []
    per = len(outer)
    seg = [math.dist(outer[i], outer[(i + 1) % per]) for i in range(per)]
    cum = [0.0]
    for s in seg:
        cum.append(cum[-1] + s)
    for j in range(rows):
        t = j / (rows - 1)
        y = yb_c - wb_c / 2 + wb_c * t
        crown = 0.00012 * (1 - (2 * t - 1) ** 2)
        for i, (x, z) in enumerate(outer):
            verts.append((x, y, z + (crown if z > hz else 0.0)))
            uvs.append((cum[i] / cum[-1], t))
    i0 = len(verts)
    for j in (0, rows - 1):
        t = j / (rows - 1)
        y = yb_c - wb_c / 2 + wb_c * t
        for i, (x, z) in enumerate(inner):
            verts.append((x, y, z))
            uvs.append((cum[i] / cum[-1], t))
    i1 = i0 + per
    for j in range(rows - 1):
        for i in range(per):
            a, b = j * per + i, j * per + (i + 1) % per
            faces.append((a, b, b + per, a + per))
    for i in range(per):
        faces.append((i0 + (i + 1) % per, i0 + i, i1 + i, i1 + (i + 1) % per))
        faces.append((i, (i + 1) % per, i0 + (i + 1) % per, i0 + i))
        o = (rows - 1) * per
        faces.append((o + (i + 1) % per, o + i, i1 + i, i1 + (i + 1) % per))
    me = bpy.data.meshes.new('GiftBand')
    me.from_pydata(verts, [], faces)
    _uv_from(me, uvs)
    me.validate()
    _outward(me)
    ob = bh.mesh_obj('GiftBand', me, mat, parent, smooth_shade=True)
    return ob, yb_c, wb_c


def band_lift(L, y):
    """Height of the band's top above the paper at gift-local y (0 off the band), smoothed over its edges."""
    yb, wb = L.band_y()
    e = 0.04 * wb
    on = smoothstep(yb - wb / 2 - e, yb - wb / 2 + e, y) * (1 - smoothstep(yb + wb / 2 - e, yb + wb / 2 + e, y))
    return BAND_T * on


class LoopFrame:
    """Station coordinates along one bow loop: s from the pinch at the knot towards the loop's tip, a across it."""

    def __init__(self, outline, opening, K0):
        self.K0 = np.array(K0, float)
        P = outline
        T = P[np.argmax(np.linalg.norm(P - self.K0, axis=1))]
        d = (T - self.K0) / np.linalg.norm(T - self.K0)
        n = np.array([d[1], -d[0]])
        if n[1] > 0:          # a grows upwards in the SVG (towards the page's top, gift +y)
            n = -n
        self.d, self.n = d, n
        self.s_tip = float((T - self.K0) @ d)
        self.sg = np.linspace(-5.0, self.s_tip + 5.0, 600)
        lo, hi = self._ext(opening)
        ok = ~np.isnan(lo)
        self.op_s = (self.sg[ok].min(), self.sg[ok].max())
        self.mid = np.interp(self.sg, self.sg[ok], ((lo + hi) / 2)[ok])     # held flat beyond the opening

    def _ext(self, poly):
        S = (poly - self.K0) @ self.d
        A = (poly - self.K0) @ self.n
        S1, A1 = np.roll(S, -1), np.roll(A, -1)
        lo = np.full(len(self.sg), np.nan)
        hi = np.full(len(self.sg), np.nan)
        for s0, s1, a0, a1 in zip(S, S1, A, A1):
            if s0 == s1:
                continue
            msk = (self.sg >= min(s0, s1)) & (self.sg <= max(s0, s1))
            a = a0 + (a1 - a0) * (self.sg[msk] - s0) / (s1 - s0)
            lo[msk] = np.fmin(lo[msk], a)
            hi[msk] = np.fmax(hi[msk], a)
        return lo, hi

    def sa(self, P):
        return (P - self.K0) @ self.d, (P - self.K0) @ self.n


def loop_heights(F, P, outline, opening):
    """A puffy satin loop on the SVG outline: an elliptical rise from the outline, a lower lip under the opening, the
    opening a cavity (all in SVG units)."""
    s, a = F.sa(P)
    sig = np.clip(s / F.s_tip, 0, 1)
    g = BOW['knot_frac'] + (1 - BOW['knot_frac']) * np.sin(0.5 * np.pi * np.clip(sig / 0.5, 0, 1))
    t = np.clip(edge_dist(P, outline) / BOW['r_e'], 0, 1)
    prof = np.sqrt(1 - (1 - t) ** 2)
    mid = np.interp(s, F.sg, F.mid)
    w_top = smoothstep(mid - 7.0, mid + 7.0, a)
    present_ = smoothstep(F.op_s[0] - 6, F.op_s[0] + 10, s) * (1 - smoothstep(F.op_s[1] - 10, F.op_s[1] + 6, s))
    lip = 1.0 + (BOW['lip'] - 1.0) * present_
    z = BOW['h_loop'] * g * prof * (lip + (1 - lip) * w_top)
    din = edge_dist(P, opening)
    c = np.where(inside(P, opening), smoothstep(0, BOW['wall'], din), 0.0)
    return z * (1 - (1 - BOW['cavity']) * c), c      # the opening: a soft hollow, like the page's darker inner shape


def _bow_mesh(name, L, vs, T, hz, mat, parent, drape=False):
    """Heights in SVG units above the band's top (loops, knot), or, for the tails (drape), above the band and then
    down onto the paper below it over 1.5 mm."""
    yb, wb = L.band_y()
    verts = []
    for (u, v), h in zip(vs, hz):
        x, y = L.svg(u, v)
        base = BAND_T * (float(smoothstep(yb - wb / 2 - 0.0015, yb - wb / 2 + 0.0002, y)) if drape else 1.0)
        hh = base + h * L.svg_m
        x, y = L.persp(x, y, hh)
        verts.append((x, y, H / 2 + hh))
    return mesh_from(name, verts, T, mat, parent)


def build_loop(L, mat, parent, mirror):
    outline = svg_poly(SVG_LOOP, 48, mirror)
    opening = svg_poly(SVG_OPEN, 48, mirror)
    K0 = (BOW_VB[0] - 118.0, 66.0) if mirror else (118.0, 66.0)
    F = LoopFrame(outline, opening, K0)
    bnd = resample(outline, 1.1)
    G = grid_inside(outline, 1.6, 0.7)
    near = resample(opening, 0.9)
    G = np.vstack([G, near[inside(near, outline) & (edge_dist(near, outline) > 0.7)]])
    vs, T = fill_2d(bnd, G)
    hz, c = loop_heights(F, vs, outline, opening)
    ob = _bow_mesh('GiftBowLoop' + ('R' if mirror else 'L'), L, vs, T, hz, mat, parent)
    # the page's loop: satin lighter at the top (#de4a54) than the bottom (#86161f), its inner shape darker (#7a111a)
    grad = np.interp(vs[:, 1], [12.0, 84.0], [BOW['shade_top'], BOW['shade_bottom']])
    soft = np.where(inside(vs, opening), smoothstep(0, 4.0, edge_dist(vs, opening)), 0.0)
    set_shade(ob, grad * (1 - BOW['shade_inner'] * soft), 1 - soft)
    return ob


def build_tail(L, mat, parent, mirror):
    outline = svg_poly(SVG_TAIL, 32, mirror)
    bnd = resample(outline, 0.9)
    G = grid_inside(outline, 1.3, 0.5)
    vs, T = fill_2d(bnd, G)
    v0, v1 = 74.0, 166.0
    sig = np.clip((vs[:, 1] - v0) / (v1 - v0), 0, 1)
    e = np.sqrt(np.clip(edge_dist(vs, outline) / 1.2, 0, 1))
    side = -1.0 if mirror else 1.0
    h = (BOW['tail_t'] * (0.35 + 0.65 * e) + BOW['tail_lift'] * np.exp(-sig / 0.10)
         + BOW['tail_curl'] * smoothstep(0.72, 1.0, sig) ** 2
         + BOW['tail_wave'] * np.sin(2 * np.pi * (1.3 * sig + 0.15 * side)) * np.clip(sig * 3, 0, 1))
    ob = _bow_mesh('GiftBowTail' + ('R' if mirror else 'L'), L, vs, T, np.maximum(h, 0.4), mat, parent, drape=True)
    set_shade(ob, np.interp(vs[:, 1], [74.0, 166.0], [1.0, 0.8]))      # the page's tails darken to their ends
    return ob


def build_knot(L, mat, parent):
    x, y, w, h_, rx = SVG_KNOT
    cu, cv = x + w / 2, y + h_ / 2
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=1.0)
    hk = BOW['h_loop'] * BOW['knot_top']
    zc = 0.45 * hk

    def f(c, pw):
        return math.copysign(abs(c) ** pw, c)
    for vtx in bm.verts:
        px, py, pz = vtx.co
        u = cu + (w / 2) * f(px, 0.62)
        v = cv - (h_ / 2) * f(py, 0.62)
        zz = zc + (hk - zc) * f(pz, 0.8) if pz > 0 else zc + (zc + 0.15 * hk) * f(pz, 0.8)
        X, Y = L.svg(u, v)
        hh = BAND_T + zz * L.svg_m
        X, Y = L.persp(X, Y, hh)
        vtx.co = (X, Y, H / 2 + hh)
    ob = bh.mesh_obj('GiftBowKnot', bh.bm_to_mesh('GiftBowKnot', bm), mat, parent)
    set_shade(ob, [0.9] * len(ob.data.vertices))                      # #a51f2a, a little darker than the loops
    return ob


def tag_outline(L):
    """The name tag's outline and hole in tag-local metres (origin at the hole, +y towards the tag's top edge), and a
    function giving the texture UV of a tag-local point."""
    P = L.P
    _, _, tw, th = P['tag']
    m = L.m
    css = [(TAG_CUT, 0), (tw - TAG_CUT, 0), (tw, TAG_CUT), (tw, th), (0, th), (0, TAG_CUT)]
    out = []
    for (x0, y0), (x1, y1) in zip(css, css[1:] + css[:1]):
        n = max(2, int(math.dist((x0, y0), (x1, y1)) / 4))
        for i in range(n):
            t = i / n
            X, Y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            out.append(((X - tw / 2) * m, (HOLE_Y - Y) * m))
    hole = [(HOLE_R * m * math.cos(-2 * math.pi * i / 48), HOLE_R * m * math.sin(-2 * math.pi * i / 48))
            for i in range(48)]
    tex_w = math.ceil(tw * TEX_SCALE) / TEX_SCALE
    tex_h = math.ceil(th * TEX_SCALE) / TEX_SCALE

    def uv(x, y):
        X = x / m + tw / 2
        Y = HOLE_Y - y / m
        return (X / tex_w, 1.0 - Y / tex_h)
    return np.array(out), np.array(hole), uv


def build_tag(L, mats, parent):
    outline, hole, uv = tag_outline(L)
    vs, T = fill_2d(outline, (), [hole])
    n = len(vs)
    k = (L.d - (TAG_T + TWINE_W * L.m)) / L.d      # flat on the box: shrunk for the end camera's perspective
    verts, faces, uvs, mat_idx = [], [], [], []
    for z in (TAG_T / 2, -TAG_T / 2):
        for (x, y) in vs:
            verts.append((x * k, y * k, z))
            uvs.append(uv(x, y))
    for t in T:
        a, b, c = (Vector(verts[i]) for i in t)
        t = list(t)
        if (b - a).cross(c - a).z < 0:
            t[1], t[2] = t[2], t[1]
        faces.append(tuple(t))
        mat_idx.append(0)
        faces.append((t[0] + n, t[2] + n, t[1] + n))
        mat_idx.append(1)
    cnt = {}                                        # side walls along the outline and the hole
    for t in T:
        for i in range(3):
            key_ = tuple(sorted((t[i], t[(i + 1) % 3])))
            cnt[key_] = cnt.get(key_, 0) + 1
    for (a, b), c in cnt.items():
        if c == 1:
            faces.append((a, b, b + n, a + n))
            mat_idx.append(1)
    me = bpy.data.meshes.new('GiftTag')
    me.from_pydata(verts, [], faces)
    _uv_from(me, uvs)
    me.polygons.foreach_set('material_index', mat_idx)
    me.validate()
    _outward(me)
    return bh.mesh_obj('GiftTag', me, None, parent, smooth_shade=False, mats=mats)


def build_twine(L, mat, parent):
    """Two striped strands from under the knot to the tag's hole, lying on the band and the paper (and under the tag),
    as the page draws them: 3 px wide, +-2.4 deg from vertical, meeting 6 px below the hole's centre. The vertex group
    'hook' (1 at the hole end, 0 under the knot) lets the end follow the tag."""
    P = L.P
    r = TWINE_W / 2 * L.m
    Xh = P['hole'][0]
    y_top, hgt = P['twine_top'], P['twine_h']
    Yb = y_top + hgt
    sides = 10
    verts, faces, uvs, weights = [], [], [], []
    period = 2 * math.pi * r                        # 45 deg stripes, like the page's 135 deg gradient
    hole_xy = L.xy(Xh, P['hole'][1])
    for sgn in (1.0, -1.0):
        top = (Xh + sgn * math.sin(TWINE_ANG) * hgt, Yb - math.cos(TWINE_ANG) * hgt)
        n = 160
        pts = []
        for i in range(n + 1):
            t = i / n
            X, Y = top[0] + (Xh - top[0]) * t, top[1] + (Yb - top[1]) * t
            x, y = L.xy(X, Y)
            zz = float(band_lift(L, y)) + r
            x, y = L.persp(x, y, zz)
            pts.append(Vector((x, y, H / 2 + zz)))
        total = sum((pts[i] - pts[i - 1]).length for i in range(1, len(pts)))
        length = 0.0
        base = len(verts)
        for i, p in enumerate(pts):
            if i:
                length += (p - pts[i - 1]).length
            tng = (pts[min(i + 1, n)] - pts[max(i - 1, 0)]).normalized()
            side = tng.cross(Vector((0, 0, 1))).normalized()
            up = side.cross(tng).normalized()
            wgt = 1.0 - float(smoothstep(0.08 * total, 0.80 * total, total - length))
            for j in range(sides + 1):
                a = 2 * math.pi * j / sides
                verts.append(tuple(p + (side * math.cos(a) + up * math.sin(a)) * r))
                uvs.append((length / period, j / sides))
                weights.append(wgt)
        for i in range(n):
            for j in range(sides):
                a = base + i * (sides + 1) + j
                faces.append((a, a + 1, a + sides + 2, a + sides + 1))
        for end, row in ((0, base), (1, base + n * (sides + 1))):   # end caps
            c = len(verts)
            p = pts[0] if end == 0 else pts[-1]
            tng = (pts[1] - pts[0]).normalized() if end == 0 else (pts[-1] - pts[-2]).normalized()
            verts.append(tuple(p + tng * (r * (0.6 if end else -0.6))))
            uvs.append((0.0, 0.0))
            weights.append(1.0 if end else 0.0)
            for j in range(sides):
                a, b = row + j, row + j + 1
                faces.append((c, b, a) if end == 0 else (c, a, b))
    me = bpy.data.meshes.new('GiftTwine')
    me.from_pydata(verts, [], faces)
    _uv_from(me, uvs)
    me.validate()
    _outward(me)
    ob = bh.mesh_obj('GiftTwine', me, mat, parent, smooth_shade=True)
    vg = ob.vertex_groups.new(name='hook')
    for i, w_ in enumerate(weights):
        if w_ > 0:
            vg.add([i], w_, 'REPLACE')
    return ob, hole_xy


# ----------------------------------------------------------------------------------------------- the API
def build_present(M=None, portrait=True, irradiance=None):
    """Builds the present for one aspect (the band, bow, tag and paper tile are sized for that aspect's reference
    viewport). Returns a dict:
      gift      the root empty (rotation_mode QUATERNION), origin at the box centre, box bottom at z = -H/2
      tag       the tag's pivot empty (at the hole; key it with tag_flip_keys); the tag lies face down until then
      size      (W, D, H) in metres
      tag_mesh, box, band, bow (loops, tails, knot), twine, hook (the twine end's hook empty), satin (the bow's
      light-link collection), layout (the page <-> top face mapping), puck_off (PUCK_OFF), tag_rest, tag_q_up
    M is unused (the present makes its own materials). irradiance (r, g, b) overrides END_IRRADIANCE: the radiance
    of a white diffuse card on the top face at the end in your scene (test_ending.py --bh-views white measures it)."""
    L = Layout(portrait)
    cal = CAL[portrait]
    E = tuple(irradiance) if irradiance is not None else END_IRRADIANCE[portrait]
    aspect = PAGE[portrait]['tex']
    gift = bh.empty('Gift')
    gift.rotation_mode = 'QUATERNION'
    paper = mat_paper(L, E, cal)
    satin = mat_satin('GiftSatin', RAD['bow'], E, cal['satin'])
    box = bh.box('GiftBox', (W, D, H), paper, gift, bevel=BEVEL)
    box.visible_diffuse = False       # no green bounce on the satin, twine and tag (the page's reds are clean)
    band, yb, wb = build_band(L, mat_band(E, cal['band']), gift)
    bow = [build_loop(L, satin, gift, False), build_loop(L, satin, gift, True),
           build_tail(L, satin, gift, False), build_tail(L, satin, gift, True), build_knot(L, satin, gift)]
    twine, hole_xy = build_twine(L, mat_twine(E), gift)
    # the tag: pivot at the hole, resting on the twine
    z_rest = H / 2 + TWINE_W * L.m + TAG_T / 2 + 0.00003
    hx, hy = L.persp(hole_xy[0], hole_xy[1], z_rest - H / 2)
    pivot = bh.empty('GiftTagPivot', gift, (hx, hy, z_rest))
    pivot.empty_display_size = 0.01
    pivot.rotation_mode = 'QUATERNION'
    tag = build_tag(L, [mat_tag_front(aspect, E, cal['tag']), mat_kraft_back(E, cal['kraft_back'])], pivot)
    q_up = Quaternion((0, 0, 1), TAG_YAW)
    pivot.rotation_quaternion = q_up @ Quaternion((0, 1, 0), math.pi)       # face down until the flip
    hook = bh.empty('GiftTwineHook', gift, (hx, hy, z_rest))
    hook.empty_display_size = 0.005
    mod = twine.modifiers.new('Hook', 'HOOK')
    mod.object = hook
    mod.vertex_group = 'hook'
    mod.matrix_inverse = hook.matrix_basis.inverted() @ twine.matrix_basis
    coll = bpy.data.collections.get('GiftSatin') or bpy.data.collections.new('GiftSatin')
    for ob in bow:                    # the bow only: the flat band would mirror the glint across its width
        if ob.name not in coll.objects:
            coll.objects.link(ob)
        ob.visible_diffuse = False    # no red bounce on the paper around it (the page's paper has none)
    return dict(gift=gift, tag=pivot, size=(W, D, H), tag_mesh=tag, box=box, band=band, bow=bow, twine=twine,
                hook=hook, satin=coll, layout=L, puck_off=PUCK_OFF, tag_rest=Vector((hx, hy, z_rest)),
                tag_q_up=q_up, portrait=portrait)


def _key_tag(present, f, loc, q):
    pv, hk = present['tag'], present['hook']
    pv.location = loc
    pv.rotation_quaternion = q
    pv.keyframe_insert('location', frame=f)
    pv.keyframe_insert('rotation_quaternion', frame=f)
    hk.location = loc
    hk.keyframe_insert('location', frame=f)


def tag_flip_keys(present, f_start, f_end, direction=1.0, hop=None, twist=0.0):
    """Keys the tag's flip: face down (plain kraft up) in its final place until f_start, then it lifts, half-barrel-
    rolls about its own vertical centre line (through the hole) and lands face up at about 70 % of the way, rotated
    TAG_YAW in the paper's plane as the page's tag starts its swing, then settles (a damped rock) by f_end. Keys every
    frame from f_start - 1 to f_end + 1, quaternion signs kept continuous. direction (+1 / -1) picks which edge rises.
    The twine's end follows the hole (hook). The lift clears the box: the tag's half-width at mid-flip, plus `hop`
    (default 25 % of the half-width). Seen from straight in front of (or above) the present, the roll shows the card
    edge-on at mid-flip; `twist` (radians, e.g. -1.0) yaws it about the vertical through the hole during the flip,
    back to TAG_YAW on landing, so its face turns towards a camera on the gift's -y side at mid-flip."""
    L = present['layout']
    q_up = present['tag_q_up']
    rest = present['tag_rest']
    pg = PAGE[present['portrait']]
    half_w = pg['tag'][2] / 2 * L.m
    below = (pg['tag'][3] - HOLE_Y) * L.m          # hole to the tag's bottom edge
    hop = 0.25 * half_w if hop is None else hop
    f_start, f_end = int(f_start), int(f_end)
    n = f_end - f_start
    f_land = f_start + max(4, int(round(0.70 * n)))
    prev = None
    for f in range(f_start - 1, f_end + 2):
        if f <= f_start:
            phi, z_off, roll = math.pi, 0.0, 0.0
        elif f < f_land:
            u = (f - f_start) / (f_land - f_start)
            e = u * u * u * (u * (u * 6 - 15) + 10)            # smootherstep: an even roll, soft at both ends
            phi = math.pi * (1 - e)
            z_off = half_w * abs(math.sin(phi)) + TAG_T * 0.5 * (1 - abs(math.cos(phi))) + hop * math.sin(math.pi * u)
            roll = 0.0
        else:
            u = min(1.0, (f - f_land) / max(1, (f_end - f_land)))
            amp = math.radians(5.0) * math.exp(-3.2 * u) * (1 - u)
            phi = -amp * math.sin(2.6 * math.pi * u)
            z_off = half_w * abs(math.sin(phi)) + 0.0006 * math.exp(-4 * u) * abs(math.sin(math.pi * 2.2 * u)) * (1 - u)
            roll = math.radians(1.2) * math.exp(-3 * u) * math.sin(2 * math.pi * 1.3 * u) * (1 - u)
        z_off += below * max(0.0, math.sin(roll))         # a roll dips the bottom edge: keep it off the paper
        yaw = twist * math.sin(math.pi * min(1.0, max(0.0, (f - f_start) / (f_land - f_start)))) ** 2
        q = Quaternion((0, 0, 1), yaw) @ q_up @ Quaternion((1, 0, 0), roll) @ Quaternion((0, 1, 0), phi * direction)
        if prev is not None and q.dot(prev) < 0:
            q.negate()
        prev = q.copy()
        _key_tag(present, f, rest + Vector((0, 0, z_off)), q)


def end_camera(gift_matrix_world, portrait, lens_mm=None):
    """The last shot: straight down at the top face, frame up = gift +y, frame right = gift +x, framed so the top face
    is the page at the reference viewport. Returns (location, rotation_quaternion, lens_mm) in world space. Use
    sensor_width 36 and sensor_fit 'AUTO'. Keep everything sharp: dof.aperture_fstop END_FSTOP with focus_distance
    end_focus_distance(portrait), or dof off. Another lens_mm keeps the framing (the camera moves) but the bow, built
    for END_LENS's perspective, then lands slightly off the page's (about 1 px per 10 mm of lens change)."""
    L = Layout(portrait, lens_mm or END_LENS)
    Mw = Matrix(gift_matrix_world)
    loc = Mw @ Vector((L.cx0, L.cy0, H / 2 + L.d))
    rot = Mw.to_3x3().normalized().to_quaternion()
    return loc, rot, L.lens


def end_focus_distance(portrait, lens_mm=None):
    return Layout(portrait, lens_mm or END_LENS).d - END_FOCUS_UP


def end_light(gift_matrix_world, portrait, energy=END_ENERGY, name='GiftEndLight'):
    """The soft light for the last shot: a LIGHT_SIZE m white area light high above the frame, a little to its top,
    with glossy and transmission off like the film's lights (fur_kit gives it a fur twin). A pink glint twin
    (GLINT_OFFSET, from the frame's top at 43 deg), with its own light data whose energy a driver keeps at GLINT_GAIN
    times this light's, has glossy on and is light-linked to the bow only: the satin's highlights on the loops' upper
    slopes, where the page draws them. Returns the light object: key light.data.energy from 0 to END_ENERGY."""
    L = Layout(portrait)
    Mw = Matrix(gift_matrix_world)
    target = Mw @ Vector((L.cx0, L.cy0, H / 2))
    pos = Mw @ Vector((L.cx0 + LIGHT_OFFSET[0], L.cy0 + LIGHT_OFFSET[1], H / 2 + LIGHT_OFFSET[2]))
    ob = bh.area_light(name, tuple(pos), tuple(target), energy, (1.0, 1.0, 1.0), LIGHT_SIZE)
    tw = ob.copy()
    tw.data = ob.data.copy()
    gpos = Mw @ Vector((L.cx0 + GLINT_OFFSET[0], L.cy0 + GLINT_OFFSET[1], H / 2 + GLINT_OFFSET[2]))
    tw.location = gpos
    tw.rotation_quaternion = (target - gpos).normalized().to_track_quat('-Z', 'Y')
    tw.data.size = GLINT_SIZE
    tw.name = name + 'Glint'
    tw.data.name = name + 'Glint'
    tw.data.color = (1.0, 0.62, 0.64)                 # the page's satin highlight is pink (#f2949a)
    tw.visible_diffuse = False
    tw.visible_glossy = True
    tw.visible_transmission = True
    tw.visible_volume_scatter = False
    coll = bpy.data.collections.get('GiftSatin')
    if coll is not None:
        tw.light_linking.receiver_collection = coll
    for c in ob.users_collection:
        c.objects.link(tw)
    fc = tw.data.driver_add('energy')
    drv = fc.driver
    drv.type = 'SCRIPTED'
    var = drv.variables.new()
    var.name = 'e'
    var.type = 'SINGLE_PROP'
    var.targets[0].id_type = 'LIGHT'
    var.targets[0].id = ob.data
    var.targets[0].data_path = 'energy'
    drv.expression = f'e * {GLINT_GAIN:g}'
    return ob
