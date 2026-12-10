"""Dog hockey: the second intro film for andysottiaux.com/wishlist.

Two cocker spaniels skate in and pass the present: the golden one (tongue out, as always) and Oliver, black
and white and curly. Oliver shoots on the chihuahua in goal, who makes the save in her pink sweater, and the
deflection flies into the lens in slow motion until the present's paper fills the frame, exactly like the bear
film. Built on bear_hockey.py: its pond, lights, camera, present, paper and render setup.

The film opens where it ends (and where the website's "Unwrap it" paper hands over): the present's paper fills
the end camera's frame under the end light's twin, then the present recedes out of the lens and lands on Nala's
blade as the camera pulls back to the pond (frames 1-24; the film stays 180 frames). Nala (left-handed shot)
carries the present in on the right, about 1.1 m from Oliver, and sweeps it across the ice to him, then glides
backward, facing the play, to hang back behind the shot lane; his blade waits on the pass line and gives with it;
he carries it in, sets it, and snap-shoots it side-on (right-handed, facing the camera) straight to Piper's
blade, arriving at F_HIT exactly where the v2 film had it. Piper is the small one (CHI_SCALE 0.53: skull top at
the spaniels' bandanas, as in the photos); her stance scales with her about the pinned save point. Everything
keyed from F_HIT on (the deflection, slow motion, flight, paper close-up, camera, end light) is the v2 film's,
unchanged. Real carbon sticks with taped blades at a lie angle are solved flat on the ice each frame.

    blender -b --factory-startup -P dog_hockey.py -- --bh-aspect portrait --bh-scale 50 \
        --bh-samples 48 --bh-frames 1,60,122,170 --bh-out renders/dogs_proof
    blender -b --factory-startup -P dog_hockey.py -- --bh-lineup 1 --bh-frames 1 --bh-out renders/lineup

The dogs wear the photoreal heads in heads/ (nala.py, oliver.py, piper.py: build_head(tag, M, neck, bh), fur from
fur_kit, whose light twins main() sets up); --bh-cartoon 1 brings back the plush heads.
Extra options: --bh-head-nala / --bh-head-oliver / --bh-head-piper <path.py | cartoon> swap one head;
--bh-verify 1 prints per-frame puck, blade and grip numbers; --bh-earlylens <mm> sets the portrait lens before
frame 92 (default 33); --bh-landlens <mm> the landscape lens before frame 88 (default 46); --bh-chiscale <s>
Piper's scale (default 0.53); --bh-looknod <rad> her neck pitch in the camera look; --bh-open 0 starts the film on
the pond as before (no paper opening).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bear_hockey as bh  # noqa: E402  (its main() only runs when it is the script itself)

A = bh.A
F_END, FPS = bh.F_END, bh.FPS
srgb, smooth, smoother, lerp, clamp = bh.srgb, bh.smooth, bh.smoother, bh.lerp, bh.clamp
key, lin_keys, warp = bh.key, bh.lin_keys, bh.warp
LINEUP = A.get('lineup') == '1'

# ----------------------------------------------------------------------------------------------- timeline
OPEN = A.get('open', '1') == '1'   # the film opens on the present's paper (as the website hands over) and pulls back
F_OPEN_HOLD = 2      # frames 1-2 hold the paper still (identical to the end frame), then it pulls away
F_OPEN_CAM = 20      # the opening camera has settled into the film's framing
F_LAND = 24          # the present, flown out of the lens, lands on Nala's blade
F_PASS = 44          # Nala passes (the present leaves her blade)
F_RECV = 56          # ...and meets Oliver's blade, 12 frames later across the ice
F_STOP = 100         # Oliver stops at the shooting spot (ice spray)
F_WIND = (104, 112)  # backswing (then a snappy 4-frame downswing)
F_SHOT = 116         # his blade meets the present: a 6-frame shot to the save, about as fast as the pass
F_HIT = bh.F_HIT     # 122: the chihuahua's stick turns it up and into the lens
F_LOOK = (72, 104)   # the chihuahua gives the camera a look (turned to it by 88, held to 96, back by 104)
# Nala's pass follow-through flicks her tongue forward and a little out (radians about its pivot's x and y), so it
# clears her raised stick paw (frames 46-51)
TSWING = (float(A.get('tswingx', '0.15')), float(A.get('tswingy', '0.10')))
# portrait: after the shot Oliver glides on along the shot line (no strides), so his face stays in the locked
# camera's frame as it pans to the present; GLIDE metres in all, easing out with GLIDE_TAU story frames
GLIDE = float(A.get('glide', '0.12' if bh.PORTRAIT else '0.0'))
GLIDE_TAU = 2.7
PAW_TOUCH = 0.036    # Oliver's bottom paw centre to the shaft axis when it holds the stick (its radius, about)
PROT_SPLIT = 0.5     # ...of what it lacks on the set and wind-up, this share his shoulder rolls in; the arm gives the rest

# ----------------------------------------------------------------------------------------------- layout
PZ = bh.PELVIS_Z
# Piper is the small one: her skull top at the spaniels' bandanas and her ear tips at about 57% of their height,
# as on the stairs in IMG_4515. Her whole rig scales from her root; her stance offsets scale with her (CHI_K) about
# the save point, which stays pinned where the locked film has the present meet her blade.
CHI_SCALE = float(A.get('chiscale', '0.53'))   # (0.53 with her raised ears; 0.56 suited the flatter first ears)
CHI_K = CHI_SCALE / 0.74
FACE_G = Vector((-0.80, -0.60))                # she faces between Oliver and the camera
RIGHT_G = Vector((FACE_G.y, -FACE_G.x))        # her right hand side (clockwise from facing)
GOALIE_V2 = Vector((0.32, 1.52))               # where she stood at scale 0.74; the locked camera framed this spot
SAVE_XY = GOALIE_V2 + FACE_G * 0.115 + RIGHT_G * 0.07          # pinned (0.186, 1.507)
GOALIE = SAVE_XY - (FACE_G * 0.115 + RIGHT_G * 0.07) * CHI_K
H_GOALIE = bh.heading_of(FACE_G, 0.0)
EARLY_STEP = 0.09                              # she waits this far toward her left post until about frame 50

# Nala skates in on the right and passes left across the ice to Oliver, about 1.1 m away, then stops and glides
# backward (still facing the play) to hang back behind the shot lane, well clear of Piper and the net; Oliver
# carries it in, stops side-on to the shot (his keys from 96 on are the v2 film's, which keeps the camera after
# F_HIT exactly)
G_KEYS = [(1, -0.34, 3.40), (14, -0.27, 3.04), (28, -0.20, 2.69), (44, -0.13, 2.38), (52, -0.12, 2.40),
          (64, -0.14, 2.55), (80, -0.18, 2.80), (96, -0.20, 2.98), (110, -0.20, 3.04), (126, -0.20, 3.05),
          (180, -0.20, 3.05)]
O_KEYS = [(1, -1.44, 3.18), (14, -1.36, 2.86), (28, -1.27, 2.56), (44, -1.18, 2.31), (52, -1.14, 2.23),
          (58, -1.10, 2.17), (66, -0.99, 2.05), (76, -0.78, 1.92), (88, -0.50, 1.79), (96, -0.50, 1.66),
          (100, -0.52, 1.62), (180, -0.52, 1.62)]

LID_OPEN, LID_WIDE, LID_SHUT = -1.15, -1.40, 1.25
CHI_LID = -1.08          # the chihuahua's resting look: a little hooded
LOOK_NOD = float(A.get('looknod', '-0.03'))   # her neck pitch in the camera look (negative: up, into the lens)


class Dog:
    pass


# ----------------------------------------------------------------------------------------------- materials
def mask_ellipsoid(nt, coord, centre, radii, soft):
    sub = nt.nodes.new('ShaderNodeVectorMath')
    sub.operation = 'SUBTRACT'
    nt.links.new(coord, sub.inputs[0])
    sub.inputs[1].default_value = tuple(centre)
    div = nt.nodes.new('ShaderNodeVectorMath')
    div.operation = 'DIVIDE'
    nt.links.new(sub.outputs['Vector'], div.inputs[0])
    div.inputs[1].default_value = tuple(radii)
    ln = nt.nodes.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    nt.links.new(div.outputs['Vector'], ln.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs['From Min'].default_value = 1 - soft
    mr.inputs['From Max'].default_value = 1 + soft
    mr.inputs['To Min'].default_value = 1.0
    mr.inputs['To Max'].default_value = 0.0
    nt.links.new(ln.outputs['Value'], mr.inputs['Value'])
    return mr.outputs['Result']


def speck_fac(nt, coord, scale, lo, hi):
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = 1.0
    nt.links.new(coord, nz.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs['From Min'].default_value = lo
    mr.inputs['From Max'].default_value = hi
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    return mr.outputs['Result']


def zone_fur(name, base, zones=(), curl='soft', speckle=None, sheen=0.7, rough=0.62, sss=0.45, curl_scale=1.0):
    """Plush fur with colour zones: (centre, radii, colour, softness) ellipsoids in object space, applied in order.
    A zone colour may be ('speck', colour_a, colour_b, scale, lo, hi) for salt-and-pepper fur. speckle =
    (colour, scale, lo, hi) sprinkles the base before the zones. curl: soft, curly (Oliver), wavy (long ear
    hair), sleek (the chihuahua's short glossy coat)."""
    m, nt, out = bh.new_material(name)
    p = bh.principled(nt, {'Roughness': rough, 'Subsurface Weight': sss, 'Subsurface Radius': (1.0, 0.75, 0.6),
                           'Subsurface Scale': 0.015, 'Sheen Weight': sheen, 'Sheen Roughness': 0.4,
                           'Specular IOR Level': 0.3})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    co = tc.outputs['Object']
    rgb = nt.nodes.new('ShaderNodeRGB')
    rgb.outputs[0].default_value = base
    col = rgb.outputs[0]
    if speckle:
        sc, scale, lo, hi = speckle
        col = bh.mix_color(nt, speck_fac(nt, co, scale, lo, hi), col, sc)
    for c, r, zc, soft in zones:
        if isinstance(zc, tuple) and zc and zc[0] == 'speck':
            _, ca, cb, scale, lo, hi = zc
            zc = bh.mix_color(nt, speck_fac(nt, co, scale, lo, hi), ca, cb)
        col = bh.mix_color(nt, mask_ellipsoid(nt, co, c, r, soft), col, zc)
    nt.links.new(col, p.inputs['Base Color'])
    if curl == 'curly':
        vor = nt.nodes.new('ShaderNodeTexVoronoi')
        vor.feature = 'F1'
        vor.inputs['Scale'].default_value = 85.0 * curl_scale
        nt.links.new(co, vor.inputs['Vector'])
        h = bh.math_node(nt, 'SUBTRACT', 1.0, vor.outputs['Distance'])
        h = bh.math_node(nt, 'ADD', h, bh.math_node(nt, 'MULTIPLY', bh.noise_node(nt, 30.0, 3.0).outputs['Fac'], 0.4))
        bp = bh.bump_from(nt, h, 0.6, 0.005)
    elif curl == 'wavy':
        wv = nt.nodes.new('ShaderNodeTexWave')
        wv.wave_type = 'BANDS'
        wv.bands_direction = 'Z'
        wv.inputs['Scale'].default_value = 9.0
        wv.inputs['Distortion'].default_value = 7.0
        wv.inputs['Detail'].default_value = 3.0
        nt.links.new(co, wv.inputs['Vector'])
        h = bh.math_node(nt, 'ADD', wv.outputs['Fac'],
                         bh.math_node(nt, 'MULTIPLY', bh.noise_node(nt, 200.0, 2.0).outputs['Fac'], 0.3))
        bp = bh.bump_from(nt, h, 0.45, 0.004)
    elif curl == 'sleek':
        bp = bh.bump_from(nt, bh.noise_node(nt, 380.0, 2.0).outputs['Fac'], 0.06, 0.0008)
    else:
        h = bh.math_node(nt, 'ADD', bh.noise_node(nt, 120.0, 2.0).outputs['Fac'],
                         bh.math_node(nt, 'MULTIPLY', bh.noise_node(nt, 26.0, 3.0).outputs['Fac'], 0.6))
        bp = bh.bump_from(nt, h, 0.35, 0.004)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_eye(name, iris):
    """A glossy dog eye: dark all round, a coloured iris and a black pupil facing local -Y."""
    m, nt, out = bh.new_material(name)
    p = bh.principled(nt, {'Roughness': 0.06, 'Coat Weight': 1.0, 'Coat Roughness': 0.02, 'Specular IOR Level': 0.6})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nrm = nt.nodes.new('ShaderNodeVectorMath')
    nrm.operation = 'NORMALIZE'
    nt.links.new(tc.outputs['Object'], nrm.inputs[0])
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(nrm.outputs['Vector'], sep.inputs['Vector'])
    front = bh.math_node(nt, 'MULTIPLY', sep.outputs['Y'], -1.0)

    def band(lo, hi):
        mr = nt.nodes.new('ShaderNodeMapRange')
        mr.interpolation_type = 'SMOOTHSTEP'
        mr.inputs['From Min'].default_value = lo
        mr.inputs['From Max'].default_value = hi
        nt.links.new(front, mr.inputs['Value'])
        return mr.outputs['Result']

    col = bh.mix_color(nt, band(0.74, 0.79), (0.010, 0.007, 0.006, 1), iris)
    lighter = tuple(min(1.0, c * 1.8) for c in iris[:3]) + (1.0,)
    col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', band(0.82, 0.90), 0.5), col, lighter)
    col = bh.mix_color(nt, band(0.925, 0.945), col, (0.002, 0.002, 0.002, 1))
    nt.links.new(col, p.inputs['Base Color'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_cloth(name, base, kind, accent=None, line=None):
    """Bandana and sweater fabrics: plaid, herringbone, polka, fairisle."""
    m, nt, out = bh.new_material(name)
    p = bh.principled(nt, {'Roughness': 0.78, 'Sheen Weight': 0.6, 'Sheen Roughness': 0.5, 'Specular IOR Level': 0.25})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    co = tc.outputs['Object']
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(co, sep.inputs['Vector'])
    col = base
    height = None
    if kind == 'plaid':
        for axis, scale in (('X', 16.0), ('Z', 16.0)):
            wv = nt.nodes.new('ShaderNodeTexWave')
            wv.wave_type = 'BANDS'
            wv.bands_direction = axis
            wv.inputs['Scale'].default_value = scale
            wv.inputs['Distortion'].default_value = 1.5
            nt.links.new(co, wv.inputs['Vector'])
            st = bh.math_node(nt, 'GREATER_THAN', wv.outputs['Fac'], 0.70)
            col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', st, 0.30), col, accent)
            ln = bh.math_node(nt, 'LESS_THAN', wv.outputs['Fac'], 0.05)
            col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', ln, 0.25), col, line)
    elif kind == 'solid':               # a soft cotton with faint mottling
        nz = bh.noise_node(nt, 18.0, 3.0)
        col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', nz.outputs['Fac'], 0.5), col, accent)
        height = bh.noise_node(nt, 140.0, 2.0).outputs['Fac']
    elif kind == 'herringbone':
        wv = nt.nodes.new('ShaderNodeTexWave')
        wv.wave_type = 'BANDS'
        wv.bands_direction = 'DIAGONAL'
        wv.inputs['Scale'].default_value = 160.0
        nt.links.new(co, wv.inputs['Vector'])
        col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', wv.outputs['Fac'], 0.35), col, accent)
        height = wv.outputs['Fac']
    elif kind == 'polka':
        vor = nt.nodes.new('ShaderNodeTexVoronoi')
        vor.inputs['Scale'].default_value = 70.0
        vor.inputs['Randomness'].default_value = 0.35
        nt.links.new(co, vor.inputs['Vector'])
        dot = bh.math_node(nt, 'LESS_THAN', vor.outputs['Distance'], 0.17)
        col = bh.mix_color(nt, dot, col, accent)
    elif kind == 'fairisle':
        # rows of small white motifs in bands around the body, on a ribbed knit
        band = bh.math_node(nt, 'FRACT', bh.math_node(nt, 'MULTIPLY', sep.outputs['Z'], 14.0))
        inband = bh.math_node(nt, 'MULTIPLY', bh.math_node(nt, 'GREATER_THAN', band, 0.30),
                              bh.math_node(nt, 'LESS_THAN', band, 0.62))
        vor = nt.nodes.new('ShaderNodeTexVoronoi')
        vor.inputs['Scale'].default_value = 110.0
        vor.inputs['Randomness'].default_value = 0.0
        nt.links.new(co, vor.inputs['Vector'])
        dot = bh.math_node(nt, 'LESS_THAN', vor.outputs['Distance'], 0.30)
        col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', inband, dot), col, accent)
        rib = nt.nodes.new('ShaderNodeTexWave')
        rib.wave_type = 'BANDS'
        rib.bands_direction = 'X'
        rib.inputs['Scale'].default_value = 26.0
        rib.inputs['Distortion'].default_value = 0.6
        nt.links.new(co, rib.inputs['Vector'])
        height = rib.outputs['Fac']
    nt.links.new(col if not isinstance(col, tuple) else _rgb(nt, col), p.inputs['Base Color'])
    if height is not None:
        bp = bh.bump_from(nt, height, 0.35, 0.002)
        nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def _rgb(nt, c):
    n = nt.nodes.new('ShaderNodeRGB')
    n.outputs[0].default_value = c
    return n.outputs[0]


def dog_materials(M):
    M['gold_body'] = zone_fur('GoldBody', srgb('#c47c3c'), [((0, -0.12, 0.10), (0.09, 0.06, 0.12), srgb('#d8a466'), 0.4)])
    M['gold_limb'] = zone_fur('GoldLimb', srgb('#c98546'))
    M['gold_ear'] = zone_fur('GoldEar', srgb('#e2b77c'), [((0, 0, 0.0), (0.05, 0.06, 0.05), srgb('#c98e52'), 0.5),
                                                          ((0, 0, -0.18), (0.08, 0.10, 0.10), srgb('#efd3a2'), 0.5)],
                             curl='wavy')
    M['gold_lid'] = zone_fur('GoldLid', srgb('#e2caa6'))
    M['gold_eye'] = mat_eye('GoldEye', (0.045, 0.024, 0.014, 1))
    M['gold_nose'] = bh.simple_mat('GoldNose', {'Base Color': srgb('#3a2621'), 'Roughness': 0.32, 'Coat Weight': 0.6,
                                                'Coat Roughness': 0.12})
    M['gold_band'] = mat_cloth('GoldBandana', srgb('#cf5b2c'), 'solid', accent=srgb('#e8834a'))

    # Oliver: a white chest and legs with fine grey roan ticking (a little more on the paws), black over his back
    # and down both flanks (behind the white front, as at his hips in IMG_4814 and his side in IMG_4515); the chest
    # under the bib stays white
    M['ol_body'] = zone_fur('OliverBody', srgb('#ece8e2'),
                            [((0, 0.12, 0.12), (0.16, 0.10, 0.16), srgb('#1d1c20'), 0.3),
                             ((0.12, 0.04, 0.10), (0.07, 0.10, 0.12), srgb('#2a292d'), 0.45),
                             ((-0.12, 0.04, 0.10), (0.07, 0.10, 0.12), srgb('#2a292d'), 0.45)],
                            curl='curly', speckle=(srgb('#a7a3a3'), 420.0, 0.72, 0.75))
    M['ol_limb'] = zone_fur('OliverLimb', srgb('#ebe7e1'), curl='curly', speckle=(srgb('#8f8b8b'), 480.0, 0.70, 0.735))
    M['ol_paw'] = zone_fur('OliverPaw', srgb('#e9e5df'), curl='curly', speckle=(srgb('#858186'), 420.0, 0.66, 0.70))
    M['ol_ear'] = zone_fur('OliverEar', srgb('#1b1a1e'), curl='curly', curl_scale=0.75)
    M['ol_lid'] = zone_fur('OliverLid', srgb('#1d1c20'), curl='curly')
    M['ol_eye'] = mat_eye('OliverEye', (0.30, 0.12, 0.035, 1))
    M['ol_nose'] = bh.simple_mat('OliverNose', {'Base Color': srgb('#131315'), 'Roughness': 0.3, 'Coat Weight': 0.7,
                                                'Coat Roughness': 0.1})
    M['ol_band'] = mat_cloth('OliverBandana', srgb('#1f5a3c'), 'herringbone', accent=srgb('#2c704c'))
    M['ol_text'] = bh.simple_mat('OliverText', {'Base Color': srgb('#efe3c8'), 'Roughness': 0.6, 'Sheen Weight': 0.5})

    M['chi_limb'] = zone_fur('ChiLimb', srgb('#f0ebe3'), curl='sleek', sheen=0.8, rough=0.5)
    M['chi_body'] = zone_fur('ChiBody', srgb('#5a3121'), [((0, -0.10, 0.18), (0.07, 0.05, 0.10), srgb('#f0ebe3'), 0.3)],
                             curl='sleek', sheen=0.9, rough=0.45)
    M['chi_ear'] = zone_fur('ChiEar', srgb('#5a3121'), curl='sleek', sheen=0.9, rough=0.45)
    M['chi_inner'] = zone_fur('ChiInnerEar', srgb('#dca28c'), [((0, 0, 0.0), (0.05, 0.05, 0.05), srgb('#c98a6e'), 0.5)],
                              curl='soft', sheen=0.5)
    M['chi_lid'] = zone_fur('ChiLid', srgb('#5a3121'), curl='sleek', sheen=0.9, rough=0.45)
    M['chi_eye'] = mat_eye('ChiEye', (0.24, 0.10, 0.045, 1))
    M['chi_nose'] = bh.simple_mat('ChiNose', {'Base Color': srgb('#9a685c'), 'Roughness': 0.35, 'Coat Weight': 0.5,
                                              'Coat Roughness': 0.15})
    M['chi_sweater'] = mat_cloth('ChiSweater', srgb('#e88b8d'), 'fairisle', accent=srgb('#fbf3ee'))
    M['chi_band'] = mat_cloth('ChiBandana', srgb('#c81f2b'), 'polka', accent=srgb('#fbf3ee'))
    M['glove'] = bh.simple_mat('Glove', {'Base Color': srgb('#c62c37'), 'Roughness': 0.38, 'Coat Weight': 0.3,
                                         'Coat Roughness': 0.2})
    M['nostril'] = bh.simple_mat('Nostril', {'Base Color': (0.004, 0.003, 0.003, 1), 'Roughness': 0.5})
    M['post'] = bh.simple_mat('GoalPost', {'Base Color': srgb('#c8202f'), 'Metallic': 0.3, 'Roughness': 0.25,
                                           'Coat Weight': 0.6, 'Coat Roughness': 0.08})
    M['net'] = bh.simple_mat('Net', {'Base Color': (0.86, 0.87, 0.88, 1), 'Roughness': 0.7})
    # sticks: carbon with a graphic band in each dog's colour, white cloth tape; Nala's name thread
    sp, gs = spaniel_spec(1), goalie_spec()
    M['gold_carbon'] = mat_carbon('CarbonNala', srgb('#b65a2a'), sp.band)
    M['ol_carbon'] = mat_carbon('CarbonOliver', srgb('#2c6e49'), sp.band)
    M['chi_carbon'] = mat_carbon('CarbonPiper', srgb('#b0283a'), gs.band)
    M['stick_tape'] = mat_tape('StickTape')
    M['gold_text'] = bh.simple_mat('NalaText', {'Base Color': srgb('#efe3c8'), 'Roughness': 0.6, 'Sheen Weight': 0.5})


# ----------------------------------------------------------------------------------------------- geometry helpers
def surface_fn(me, fallback=0.1):
    bvh = BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [p.vertices[:] for p in me.polygons])

    def surf(direction, origin=(0.0, 0.0, 0.0)):
        o = Vector(origin)
        d = Vector(direction).normalized()
        loc, nor, _, _ = bvh.ray_cast(o, d)
        if loc is None:
            return o + d * fallback, d
        if nor.dot(d) < 0:
            nor = -nor
        return loc, nor
    return surf


def wrapped_bib(name, mat, parent, body_surf, z_top, z_tip, half_ang, axis_y=0.0, lift=0.005, thick=0.004,
                rows=10, cols=16):
    """A bandana triangle draped on the chest: the top edge spans +-half_ang around the body axis at z_top and
    narrows to a point at z_tip; every vertex is cast from the axis onto the body and lifted off it."""
    bm = bmesh.new()
    grid = []
    for i in range(rows + 1):
        v = i / rows * 0.97
        z = lerp(z_top, z_tip, v)
        row = []
        for j in range(cols + 1):
            ang = (j / cols * 2 - 1) * half_ang * (1 - v)
            loc, nor = body_surf((math.sin(ang), -math.cos(ang), 0.0), (0.0, axis_y, z))
            row.append(bm.verts.new(loc + nor * lift))
        grid.append(row)
    for i in range(rows):
        for j in range(cols):
            bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = bh.mesh_obj(name, bh.bm_to_mesh(name, bm), mat, parent)
    mod = ob.modifiers.new('Solid', 'SOLIDIFY')
    mod.thickness = thick
    mod.offset = 0.0
    return ob


FONT_PATHS = ['/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf',
              '/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf',
              '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf',
              '/System/Library/Fonts/Supplemental/Times New Roman.ttf']


def wrapped_text(name, text, size, mat, parent, body_surf, ang0, z0, rot, axis_y=0.0, lift=0.0075, radius=0.12):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = text
    cu.size = size
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.extrude = 0.0004
    for fp in FONT_PATHS:
        if os.path.exists(fp):
            cu.font = bpy.data.fonts.load(fp, check_existing=True)
            break
    tmp = bh.link_obj(bpy.data.objects.new(name + 'Tmp', cu))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    c, s = math.cos(rot), math.sin(rot)
    for v in me.vertices:
        x, y, z = v.co
        xr, yr = x * c - y * s, x * s + y * c
        ang = ang0 + xr / radius
        loc, nor = body_surf((math.sin(ang), -math.cos(ang), 0.0), (0.0, axis_y, z0 + yr))
        v.co = loc + nor * (lift + z)
    me.name = name
    return bh.mesh_obj(name, me, mat, parent)


def eyelid(name, r, mat, parent):
    bm = bh.bm_sphere(32, 16)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context='VERTS')
    bmesh.ops.scale(bm, vec=(r, r, r), verts=bm.verts)
    ob = bh.mesh_obj(name, bh.bm_to_mesh(name, bm), mat, parent)
    mod = ob.modifiers.new('Solid', 'SOLIDIFY')
    mod.thickness = 0.0016
    mod.offset = -1.0
    ob.rotation_mode = 'XYZ'
    ob.rotation_euler = (LID_OPEN, 0.0, 0.0)
    return ob


def spaniel_ear(name, mat, parent, loc, sx, length=1.0, width=1.0, curls=0):
    """A long cocker ear: a full, flared lobe of hair hanging from the side of the head (local -Z), with lumps
    along its edges so the outline reads as waves or curls."""
    pts = [((0.006, 0.002, -0.010), (0.022, 0.040, 0.034)),
           ((0.018, -0.004, -0.055), (0.030, 0.052, 0.046)),
           ((0.026, -0.008, -0.105), (0.033, 0.060, 0.052)),
           ((0.030, -0.010, -0.155), (0.032, 0.062, 0.050)),
           ((0.030, -0.008, -0.200), (0.028, 0.056, 0.040)),
           ((0.026, -0.004, -0.232), (0.022, 0.044, 0.026))]
    elems = [('E', (x * sx, y * width, z * length), (r[0], r[1] * width, r[2] * length), 2.0) for (x, y, z), r in pts]
    for k in range(curls):                     # lumps around the edge and the fringe
        t = (k + 0.5) / curls
        z = -0.03 - 0.21 * t
        edge = -1 if k % 2 == 0 else 1
        y = edge * (0.050 + 0.012 * math.sin(k * 2.3)) * width
        r = 0.020 + 0.006 * math.sin(k * 1.7)
        elems.append(('B', ((0.030 + 0.006 * math.sin(k)) * sx, y, z * length), r, 2.0))
    for k in range(5 if curls else 0):
        y = (-0.040 + 0.020 * k) * width
        elems.append(('B', (0.026 * sx, y, (-0.236 - 0.008 * math.sin(k * 2.1)) * length), 0.017, 2.0))
    piv = bh.empty(name + 'Piv', parent, loc)
    piv.rotation_mode = 'XYZ'
    bh.mesh_obj(name, bh.metaball_mesh(name, elems, res=0.004), mat, piv)
    return piv


CHI_EAR_OUT = 0.88      # big bat ears, spread wide


def chi_ear(tag, sx, M, parent, loc):
    piv = bh.empty(f'{tag}_earpiv{sx}', parent, loc)
    piv.rotation_mode = 'XYZ'
    ear, _ = bh.bent_cone(f'{tag}_ear{sx}', 0.077, 0.142, 0.48, M['chi_ear'], piv, (0, 0, 0), Quaternion())
    ear.scale = (sx, 0.30, 1.0)            # flat, mirrored on the left so the tip droops outward on both
    inner, _ = bh.bent_cone(f'{tag}_inner{sx}', 0.062, 0.117, 0.48, M['chi_inner'], piv, (0, -0.012, 0.014),
                            Quaternion())
    inner.scale = (sx, 0.20, 1.0)
    return piv


# ----------------------------------------------------------------------------------------------- hockey sticks
# A stick's local frame: origin at the top hand on the shaft axis, the shaft along local -Z, the blade at the bottom
# pointing along +X (a left-handed shot: Nala, and Piper's goalie stick) or -X (right-handed: Oliver), its forehand
# face looking along local -Y. The blade leaves the shaft at the lie angle, so it sits flat on the ice with the shaft
# rising at (180 - lie) degrees, and the blade's bottom edge rides Z_BOT above the ice. Sticks live in world space.
Z_BOT = 0.0028
TAPE_T = 0.0006
WRAP = 0.0068                          # cloth tape: advance per turn along the blade
PUCK_OFF = 0.045 + 0.0016 + 0.0008     # the present's centre to the blade face: half the box, its ribbon, a hair
Z_PUCK = 0.0225 + 0.0016               # the present's centre height while it slides on the ice


def smax(a, b, k):
    """Polynomial smooth maximum: exactly max(a, b) once |a - b| >= k."""
    h = max(k - abs(a - b), 0.0) / k
    return max(a, b) + h * h * k * 0.25


class StickSpec:
    """Geometry of one stick (local units; the stick object is scaled by `scale`). Blade frame: u along the bottom
    edge from where the shaft axis meets it, v up the blade, both in the stick's XZ plane."""

    def __init__(self, hand, lie, top, lsh, blade_len, h_heel, h_toe, v_tip, r_top, r_bot, t_heel, t_toe, curve,
                 width, depth, rc, scale=1.0, paddle=None, u_c=None, tape_from=0.0, s_top=0.07, band=(-0.16, -0.125),
                 knob=0.017):
        self.hand, self.lie, self.top, self.lsh = hand, lie, top, lsh
        self.sl, self.cl = math.sin(lie), math.cos(lie)
        self.bl, self.h0, self.h1, self.v_tip, self.r_top, self.r_bot = blade_len, h_heel, h_toe, v_tip, r_top, r_bot
        self.t0, self.t1, self.curve = t_heel, t_toe, curve
        self.w, self.d, self.rc = width, depth, rc
        self.scale, self.paddle = scale, paddle         # paddle: (half width, taper start s, taper end s) or None
        self.u_c = blade_len * 0.47 if u_c is None else u_c
        self.tape_from, self.s_top, self.band, self.knob = tape_from, s_top, band, knob

    def half_w(self, s):
        if self.paddle is None:
            return self.w / 2
        pw, s0, s1 = self.paddle
        return lerp(pw, self.w / 2, smooth(s0, s1, s))

    def band_edge(self, u, side):
        """v of the shaft band's edge above blade coordinate u (side -1: heel side, +1: toe side)."""
        s = 0.0
        for _ in range(10):
            s = (u - side * self.half_w(s) * self.sl) / self.cl
        return s * self.sl - side * self.half_w(s) * self.cl

    def v_top_blade(self, u):
        a = self.bl - self.r_top
        h = lerp(self.h0, self.h1, smooth(0.0, a, u))
        if u <= a:
            return h
        x = min((u - a) / self.r_top, 1.0)
        return self.v_tip + (h - self.v_tip) * math.sqrt(max(0.0, 1 - x * x))

    def v_bot_blade(self, u):
        a = self.bl - self.r_bot
        if u <= a:
            return 0.0
        y = min((u - a) / self.r_bot, 1.0)
        return self.v_tip * (1 - math.sqrt(max(0.0, 1 - y * y)))

    def edges(self, u):
        return (smax(self.v_bot_blade(u), self.band_edge(u, -1), 0.010),
                smax(self.v_top_blade(u), self.band_edge(u, 1), 0.016))

    def thick(self, u):
        if u < 0.02:
            return lerp(self.d - 0.0006, self.t0, smooth(-0.018, 0.02, u))
        return lerp(self.t0, self.t1, (u - 0.02) / (self.bl - 0.02))

    def curve_at(self, u):
        return self.curve * max(0.0, u / self.bl) ** 2

    # stick-local directions of the blade frame
    def u_dir(self):
        return Vector((self.hand * self.sl, 0.0, self.cl))

    def v_dir(self):
        return Vector((-self.hand * self.cl, 0.0, self.sl))

    def blade_point(self, u, v, f):
        """Stick-local point (scaled) at blade coords (u, v), f along the forehand normal from the blade's mid plane."""
        p = Vector((0.0, 0.0, -self.lsh)) + self.u_dir() * u + self.v_dir() * v + Vector((0.0, -f, 0.0))
        return p * self.scale

    def face_local(self, closed):
        """Where the present touches the forehand face: on the top edge when the face is closed over it, near the
        bottom edge when it is open; its depth is the face's furthest reach across the present's width (the
        blade's curve wraps toward the present's toe-side edge)."""
        u = self.u_c
        lo, hi = self.edges(u)
        v = lo + (hi - lo) * 0.93 if closed else lo + 0.0025
        half = 0.046 / self.scale
        f = max(self.thick(x) / 2 + TAPE_T + self.curve_at(x)
                for x in (u - half + 2 * half * k / 12 for k in range(13)))
        return self.blade_point(u, v, f)


def rrect(cy, cv, hw, hh, r, n):
    """Rounded rectangle centred on (cy, cv): 4 (n + 1) points counter-clockwise from the bottom right corner arc,
    and each point's fraction of the perimeter."""
    r = min(r, hw, hh) * 0.999
    cs = ((hw - r, -hh + r, -90), (hw - r, hh - r, 0), (-hw + r, hh - r, 90), (-hw + r, -hh + r, 180))
    pts = []
    for ox, oy, a0 in cs:
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((cy + ox + r * math.cos(a), cv + oy + r * math.sin(a)))
    acc = [0.0]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = acc[-1] or 1.0
    return pts, [x / total for x in acc[:-1]]


def loft_mesh(name, rings, fracs, us, cap0='flat', cap1='flat', tips=(None, None)):
    """Quads between consecutive rings (lists of Vectors of equal length), UVs (us[i], perimeter fraction), and the
    ends closed by a fan to the ring's centre or to a given tip point."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for i in range(len(rings) - 1):
        for k in range(n):
            k1 = (k + 1) % n
            f = bm.faces.new((vr[i][k], vr[i][k1], vr[i + 1][k1], vr[i + 1][k]))
            fk1 = fracs[i][k1] if k1 else 1.0
            fk1b = fracs[i + 1][k1] if k1 else 1.0
            for loop, uv in zip(f.loops, ((us[i], fracs[i][k]), (us[i], fk1), (us[i + 1], fk1b),
                                          (us[i + 1], fracs[i + 1][k]))):
                loop[uvl].uv = uv
    for end, cap, tip in ((0, cap0, tips[0]), (-1, cap1, tips[1])):
        if cap is None:
            continue
        ring = vr[end]
        c = tip if tip is not None else sum((v.co for v in ring), Vector()) / n
        cv = bm.verts.new(c)
        for k in range(n):
            f = bm.faces.new((cv, ring[k], ring[(k + 1) % n]))
            for loop in f.loops:
                loop[uvl].uv = (us[end], 0.5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bh.bm_to_mesh(name, bm)


def plate_columns(spec):
    u_min = spec.s_top * spec.cl
    bl = spec.bl
    cols = []
    for a, b, n in ((u_min, -0.024, 6), (-0.024, 0.006, 15), (0.006, bl - 0.026, 14), (bl - 0.026, bl, 14)):
        cols += [a + (b - a) * k / n for k in range(n)]
    return cols + [bl]


def plate_mesh(name, spec, inflate=0.0, u_from=None, n_arc=4):
    """The hosel and blade (inflate = 0) or the tape sleeve around the blade (inflate = tape thickness), lofted
    across vertical cuts at constant u, in blade-frame object coordinates (X = u, Z = v, Y the other way)."""
    sgn = -spec.hand                       # the forehand is object -Y for a left shot, +Y for a right shot
    rings, fracs, us = [], [], []
    cols = [u for u in plate_columns(spec) if u_from is None or u >= u_from]
    if u_from is not None and cols[0] > u_from + 1e-6:
        cols = [u_from] + cols
    last = None
    for u in cols:
        lo, hi = spec.edges(u)
        hw = spec.thick(u) / 2 + inflate
        hh = max((hi - lo) / 2 + inflate, hw)
        pts, fr = rrect(sgn * spec.curve_at(u), (lo + hi) / 2, hw, hh, hw, n_arc)
        rings.append([Vector((u, y, v)) for y, v in pts])
        fracs.append(fr)
        us.append(u / WRAP)
        last = (u, sgn * spec.curve_at(u), (lo + hi) / 2, hw, hh)
    u, yc, vc, hw, hh = last                 # round the toe off with a small dome
    for du, c in ((0.45, 0.86), (0.78, 0.58), (0.95, 0.24)):
        pts, fr = rrect(yc, vc, hw * c, hh * c, hw * c, n_arc)
        rings.append([Vector((u + du * hw, y, v)) for y, v in pts])
        fracs.append(fr)
        us.append((u + du * hw) / WRAP)
    tip = Vector((u + hw, yc, vc))
    return loft_mesh(name, [[p * 1.0 for p in r] for r in rings], fracs, us, cap0='flat', cap1='tip', tips=(None, tip))


def shaft_mesh(name, spec):
    """The rounded-rectangle shaft from the knob end down into the hosel, slightly larger than the hosel band where
    they overlap and slightly smaller at its lower end, so the joint is seamless."""
    s_end = spec.s_top - 0.048 if spec.paddle else 0.022
    s_lo = spec.s_top - 0.030
    zs = [spec.top, spec.top - 0.004]
    z_lo = -spec.lsh + s_lo + 0.02
    k = 1
    while spec.top - 0.004 - 0.05 * k > z_lo:
        zs.append(spec.top - 0.004 - 0.05 * k)
        k += 1
    zs += [-spec.lsh + s for s in (s_lo + 0.02, s_lo + 0.008, s_lo, s_lo - 0.008, s_end + 0.004, s_end)]
    rings, fracs, us = [], [], []
    for z in zs:
        s = z + spec.lsh
        wx = spec.w / 2 + 0.0002 * clamp((s - (s_lo - 0.004)) / 0.008, -1.0, 1.0)
        dy = spec.d / 2 - 0.0006 * (1 - smooth(s_end + 0.002, s_lo, s))
        pts, fr = rrect(0.0, 0.0, wx, dy, spec.rc, 4)
        rings.append([Vector((x, y, z)) for x, y in pts])
        fracs.append(fr)
        us.append(z)
    return loft_mesh(name, rings, fracs, us)


def knob_mesh(name, spec):
    """A knob of tape wound over the top of the shaft."""
    rings, fracs, us = [], [], []
    t = spec.top
    kl = spec.knob
    for z, grow in ((t - kl, 1.0), (t - kl + 0.003, 1.6), (t - 0.008, 2.0), (t - 0.003, 3.4), (t + 0.0012, 3.8)):
        pts, fr = rrect(0.0, 0.0, spec.w / 2 + TAPE_T * grow, spec.d / 2 + TAPE_T * grow, spec.rc + TAPE_T * grow, 4)
        rings.append([Vector((x, y, z)) for x, y in pts])
        fracs.append(fr)
        us.append(z / (WRAP * 0.9))
    for dz, c in ((0.0018, 0.82), (0.0032, 0.50)):
        pts, fr = rrect(0.0, 0.0, (spec.w / 2 + TAPE_T * 3.8) * c, (spec.d / 2 + TAPE_T * 3.8) * c, spec.rc * c, 4)
        rings.append([Vector((x, y, t + 0.0012 + dz)) for x, y in pts])
        fracs.append(fr)
        us.append((t + dz) / (WRAP * 0.9))
    return loft_mesh(name, rings, fracs, us, cap0=None, cap1='tip', tips=(None, Vector((0, 0, t + 0.0052))))


def mat_carbon(name, accent, band):
    """Dark carbon composite under a clear coat with a faint twill weave, and one graphic band on the shaft between
    object z = band[0] and band[1] (stick-local, so it only lands on the shaft): a muted accent sleeve with a
    slanted chevron and fine silver pinstripes at its edges."""
    m, nt, out = bh.new_material(name)
    p = bh.principled(nt, {'Coat Weight': 1.0, 'Coat Roughness': 0.07, 'Specular IOR Level': 0.5})
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    x, z = sep.outputs['X'], sep.outputs['Z']
    tow = 0.0021
    a = bh.math_node(nt, 'SINE', bh.math_node(nt, 'MULTIPLY', bh.math_node(nt, 'ADD', z, x), 2 * math.pi / tow))
    b = bh.math_node(nt, 'SINE', bh.math_node(nt, 'MULTIPLY', bh.math_node(nt, 'SUBTRACT', z, x), 2 * math.pi / tow))
    weave = bh.math_node(nt, 'GREATER_THAN', bh.math_node(nt, 'MULTIPLY', a, b), 0.0)
    col = bh.mix_color(nt, weave, (0.0075, 0.0078, 0.0092, 1), (0.0165, 0.0168, 0.0190, 1))
    b0, b1 = band
    inb = bh.math_node(nt, 'MULTIPLY', bh.math_node(nt, 'GREATER_THAN', z, b0), bh.math_node(nt, 'LESS_THAN', z, b1))

    def near(v):
        return bh.math_node(nt, 'LESS_THAN', bh.math_node(nt, 'ABSOLUTE', bh.math_node(nt, 'SUBTRACT', z, v)), 0.0011)
    edge = bh.math_node(nt, 'MAXIMUM', near(b0), near(b1))
    slant = bh.math_node(nt, 'ADD', z, bh.math_node(nt, 'MULTIPLY', bh.math_node(nt, 'ABSOLUTE', x), 1.4))
    chev = bh.math_node(nt, 'LESS_THAN', bh.math_node(nt, 'FRACT', bh.math_node(nt, 'DIVIDE', slant, 0.0125)), 0.22)
    accent_hi = tuple(min(1.0, c * 1.6) for c in accent[:3]) + (1.0,)
    col = bh.mix_color(nt, inb, col, bh.mix_color(nt, chev, accent, accent_hi))
    col = bh.mix_color(nt, edge, col, (0.62, 0.63, 0.66, 1))
    nt.links.new(col, p.inputs['Base Color'])
    rough = bh.math_node(nt, 'ADD', bh.math_node(nt, 'MULTIPLY', weave, 0.12), 0.36)
    nt.links.new(bh.math_node(nt, 'ADD', rough, bh.math_node(nt, 'MULTIPLY', inb, 0.14)), p.inputs['Roughness'])
    nt.links.new(bh.math_node(nt, 'MULTIPLY', edge, 0.9), p.inputs['Metallic'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def mat_tape(name):
    """White cloth hockey tape: overlapping spiral wraps (from the UV map: u = turns along the blade, v = the way
    round), a shadow line and a small step at each wrap's edge, a fine weave, and a few grey puck marks."""
    m, nt, out = bh.new_material(name)
    p = bh.principled(nt, {'Roughness': 0.86, 'Sheen Weight': 0.45, 'Sheen Roughness': 0.55,
                           'Specular IOR Level': 0.35})
    uvn = nt.nodes.new('ShaderNodeUVMap')
    uvn.uv_map = 'UVMap'
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(uvn.outputs['UV'], sep.inputs['Vector'])
    phase = bh.math_node(nt, 'ADD', sep.outputs['X'], sep.outputs['Y'])
    saw = bh.math_node(nt, 'FRACT', phase)
    line = nt.nodes.new('ShaderNodeMapRange')
    line.interpolation_type = 'SMOOTHSTEP'
    line.inputs['From Min'].default_value = 0.86
    line.inputs['From Max'].default_value = 0.995
    nt.links.new(saw, line.inputs['Value'])
    base = bh.mix_color(nt, bh.noise_node(nt, 90.0, 2.0).outputs['Fac'], (0.66, 0.66, 0.63, 1), (0.74, 0.74, 0.71, 1))
    col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', line.outputs['Result'], 0.45), base, (0.36, 0.36, 0.35, 1))
    scuff = nt.nodes.new('ShaderNodeMapRange')
    scuff.inputs['From Min'].default_value = 0.60
    scuff.inputs['From Max'].default_value = 0.70
    nt.links.new(bh.noise_node(nt, 140.0, 3.0).outputs['Fac'], scuff.inputs['Value'])
    col = bh.mix_color(nt, bh.math_node(nt, 'MULTIPLY', scuff.outputs['Result'], 0.55), col, (0.30, 0.30, 0.31, 1))
    nt.links.new(col, p.inputs['Base Color'])
    h = bh.math_node(nt, 'ADD', bh.math_node(nt, 'MULTIPLY', saw, 0.7),
                     bh.math_node(nt, 'MULTIPLY', bh.noise_node(nt, 2600.0, 2.0).outputs['Fac'], 0.35))
    bp = bh.bump_from(nt, h, 0.32, 0.00035)
    nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    nt.links.new(p.outputs['BSDF'], out.inputs['Surface'])
    return m


def build_hockey_stick(tag, spec, carbon, tape):
    """A stick under a world-space root Empty `<tag>_stick` (origin at the top hand), scaled by spec.scale."""
    root = bh.empty(f'{tag}_stick')
    root.rotation_mode = 'QUATERNION'
    root.scale = (spec.scale,) * 3
    shaft = bh.mesh_obj(f'{tag}_shaft', shaft_mesh(f'{tag}_shaft', spec), carbon, root)
    bh.mesh_obj(f'{tag}_knob', knob_mesh(f'{tag}_knob', spec), tape, root)
    bf = bh.empty(f'{tag}_bladeframe', root, (0.0, 0.0, -spec.lsh))
    bf.rotation_mode = 'QUATERNION'
    bf.rotation_quaternion = Matrix((spec.u_dir(), spec.v_dir().cross(spec.u_dir()), spec.v_dir())).transposed() \
        .to_quaternion()
    bh.mesh_obj(f'{tag}_blade', plate_mesh(f'{tag}_blade', spec), carbon, bf)
    bh.mesh_obj(f'{tag}_tape', plate_mesh(f'{tag}_tape', spec, inflate=TAPE_T, u_from=spec.tape_from), tape, bf)
    root['spec'] = tag
    return root, shaft


def spaniel_spec(hand):
    """Proportioned to the spaniels: stood on its heel the stick reaches about chin height (0.36 m). The knob end
    sits just above the top paw, so it never pokes into the chest."""
    return StickSpec(hand, math.radians(136.0), top=0.010, lsh=0.341, blade_len=0.118, h_heel=0.0205, h_toe=0.0265,
                     v_tip=0.0085, r_top=0.021, r_bot=0.0085, t_heel=0.0054, t_toe=0.0040, curve=0.0042,
                     width=0.0125, depth=0.0085, rc=0.0028, u_c=0.056, tape_from=0.0, s_top=0.07,
                     band=(-0.168, -0.136))


def goalie_spec():
    """Piper's goalie stick (her local units, scaled by CHI_SCALE): a wide paddle and blade, the shaft long enough
    for her small frame to reach the pinned save point with her paw on it."""
    return StickSpec(1, math.radians(122.0), top=0.020, lsh=0.310, blade_len=0.140, h_heel=0.032, h_toe=0.036,
                     v_tip=0.012, r_top=0.025, r_bot=0.010, t_heel=0.0068, t_toe=0.0052, curve=0.0030,
                     width=0.0135, depth=0.0092, rc=0.0030, scale=CHI_SCALE, paddle=(0.0175, 0.105, 0.135),
                     u_c=0.066, tape_from=0.004, s_top=0.170, band=(-0.112, -0.088))


def stick_quat(spec, psi, lam):
    """Toe yawed to psi, the blade tilted about its own length by lam (+ closes the face over the puck), flat."""
    return (Quaternion((0, 0, 1), psi) @ Quaternion((1, 0, 0), lam) @
            Quaternion((0, 1, 0), spec.hand * (math.pi / 2 - spec.lie)))


def heel_local(spec):
    return Vector((0.0, 0.0, -spec.lsh * spec.scale))


def pose_on_ice(spec, C, n, lam):
    """Top hand and rotation that set the blade flat on the ice, the face point on C (xy) and facing n (xy)."""
    psi = math.atan2(n.x, -n.y)
    q = stick_quat(spec, psi, lam)
    pf = q @ spec.face_local(lam > 0)
    hb = q @ heel_local(spec)
    return Vector((C.x - pf.x, C.y - pf.y, Z_BOT - hb.z)), q


REACH = (0.095, 0.146)   # comfortable distances from the top paw's shoulder to the top hand


def ik_on_ice(spec, C, n, G_nom, lam0=None, span=0.5, shoulder=None, body=None, reach=REACH):
    """pose_on_ice with the face tilt lam chosen so the top hand lands nearest G_nom (searched near lam0, if given,
    so it never jumps between solutions), keeping it within the paw's reach of `shoulder` when one is given and the
    shaft clear of the dog's body when body(G, q) (a penalty) is given. Returns (G, q, lam, distance from G_nom)."""
    lo, hi = (-1.3, 1.3) if lam0 is None else (max(-1.3, lam0 - span), min(1.3, lam0 + span))
    best = None
    for _ in range(5):
        N = 20
        for k in range(N + 1):
            lam = lo + (hi - lo) * k / N
            G, q = pose_on_ice(spec, C, n, lam)
            e = (G - G_nom).length
            c = e + 0.15 * max(0.0, abs(lam) - 0.55)        # keep the face within ~30 degrees of upright
            if shoulder is not None:
                r = (G - shoulder).length
                c += 3.0 * (max(0.0, r - reach[1]) + max(0.0, reach[0] - r))
            if body is not None:
                c += body(G, q)
            if best is None or c < best[4]:
                best = (e, lam, G, q, c)
        step = (hi - lo) / N
        lo, hi = best[1] - step, best[1] + step
    return best[2], best[3], best[1], best[0]


FK_C0 = 0.88            # above this share of the stick's full rise the hand height is eased down, so the face tilt
                        # never reaches the singular upright pose (where it would swing wildly for tiny hand moves)


def fk_on_ice(spec, G, psi, sign):
    """The rotation for a top hand at G with the blade flat on the ice and the toe yawed by psi (sign: -1 open face,
    +1 closed). A hand too high for the stick is eased down smoothly."""
    rise = spec.sl * spec.lsh * spec.scale
    c = (G.z - Z_BOT) / rise
    if c > FK_C0:
        c = FK_C0 + (1 - FK_C0) * 0.85 * math.tanh((c - FK_C0) / ((1 - FK_C0) * 0.85))
        G = Vector((G.x, G.y, Z_BOT + rise * c))
    lam = sign * math.acos(max(-1.0, c))
    return G, stick_quat(spec, psi, lam), lam


def face_contact(spec, G, q, lam):
    """The face point the present touches (world) and the face's horizontal normal."""
    pf = G + q @ spec.face_local(lam > 0)
    n3 = q @ Vector((0.0, -1.0, 0.0))
    return pf, Vector((n3.x, n3.y)).normalized()


def puck_on_face(spec, G, q, lam):
    pf, n = face_contact(spec, G, q, lam)
    return Vector((pf.x, pf.y)) + n * PUCK_OFF, n


# ----------------------------------------------------------------------------------------------- characters
HEADS = {
    'gold': [('B', (0, 0.010, 0.0), 0.124, 2.0),
             ('E', (0, -0.100, -0.044), (0.056, 0.064, 0.048), 2.0),
             ('B', (0.030, -0.112, -0.046), 0.032, 2.0), ('B', (-0.030, -0.112, -0.046), 0.032, 2.0),
             ('B', (0.044, -0.084, -0.064), 0.036, 2.0), ('B', (-0.044, -0.084, -0.064), 0.036, 2.0),
             ('B', (0, -0.070, -0.086), 0.030, 2.0)],
    'chi': [('B', (0, 0.006, 0.0), 0.122, 2.0),
            ('E', (0, -0.098, -0.046), (0.040, 0.052, 0.034), 2.0),
            ('B', (0.035, -0.078, -0.054), 0.026, 2.0), ('B', (-0.035, -0.078, -0.054), 0.026, 2.0),
            ('B', (0, -0.070, -0.070), 0.022, 2.0)],
}
HEADS['oliver'] = HEADS['gold'] + [('B', (0.020, 0.012, 0.112), 0.046, 2.0), ('B', (-0.028, -0.004, 0.108), 0.040, 2.0),
                                   ('B', (0.000, -0.036, 0.110), 0.034, 2.0), ('B', (-0.004, 0.044, 0.100), 0.038, 2.0),
                                   ('B', (0.034, -0.018, 0.100), 0.030, 2.0)]


def cartoon_head(tag, kind, M, neck):
    """The film's plush head for kind 'gold' (Nala), 'oliver' or 'chi' (Piper), built as children of neck.
    Returns the HEAD INTERFACE dict (see build_dog). 'ear_rest' holds each ear pivot's built-in rest rotation, which
    ear_keys() adds its offsets to: (0, 0, 0) for the spaniels, the spread bat ears for the chihuahua."""
    chi = kind == 'chi'
    pre = {'gold': 'gold', 'oliver': 'ol', 'chi': 'chi'}[kind]
    head_me = bh.metaball_mesh(f'{tag}_head', HEADS[kind], res=0.004)
    head = bh.mesh_obj(f'{tag}_head', head_me, None, neck, (0, -0.010, 0.120) if chi else (0, -0.012, 0.114))
    surf = surface_fn(head_me)

    # ---- eyes with lids and catchlights
    er = 0.0245 if chi else 0.0255
    edir = (0.46, -0.86, 0.10) if chi else (0.42, -0.88, 0.16)
    eyes, lids, eye_locs = [], [], []
    for sx in (1, -1):
        eloc, enor = surf((edir[0] * sx, edir[1], edir[2]))
        eye_locs.append((eloc, enor))
        piv = bh.empty(f'{tag}_eyepiv{sx}', head, eloc - enor * 0.009)
        piv.rotation_mode = 'QUATERNION'
        piv.rotation_quaternion = enor.to_track_quat('-Y', 'Z')
        eye = bh.ellipsoid(f'{tag}_eye{sx}', (er, er, er), (0, 0, 0), M[f'{pre}_eye'], piv, seg=32, rings=16)
        for k, (gd, gr) in enumerate((((-0.35, -0.82, 0.45), 0.0050), ((0.32, -0.88, -0.30), 0.0026))):
            g = Vector(gd).normalized() * (er - 0.0012)
            bh.ellipsoid(f'{tag}_glint{sx}_{k}', (gr, gr, gr), g, M['glint'], eye, seg=12, rings=6)
        lids.append(eyelid(f'{tag}_lid{sx}', er * 1.18, M[f'{pre}_lid'], piv))
        eyes.append(eye)

    # ---- head fur, laid out from the face
    if kind == 'gold':
        zones = [((0, 0.02, 0.10), (0.10, 0.10, 0.06), srgb('#cd9150'), 0.4),
                 ((0, -0.11, 0.010), (0.055, 0.05, 0.035), srgb('#e2c49d'), 0.45),
                 ((0, -0.11, -0.050), (0.052, 0.062, 0.046), srgb('#ecdcc3'), 0.35)]
        for eloc, enor in eye_locs:          # faint tear stains under the inner corners
            c = Vector((eloc.x * 0.72, eloc.y - 0.004, eloc.z - 0.028))
            zones.append((c, (0.006, 0.012, 0.018), srgb('#8f6244'), 0.5))
        head.data.materials.append(zone_fur(f'{tag}_Head', srgb('#d29a5a'), zones))
    elif kind == 'oliver':
        white = srgb('#e8e4de')
        zones = [((0, -0.112, -0.052), (0.050, 0.062, 0.046),
                  ('speck', srgb('#3a3838'), srgb('#a8a39d'), 190.0, 0.56, 0.62), 0.35),
                 ((0, -0.114, 0.016), (0.006, 0.026, 0.020), white, 0.5),
                 ((0, -0.074, -0.092), (0.034, 0.030, 0.022), white, 0.3)]
        head.data.materials.append(zone_fur(f'{tag}_Head', srgb('#1d1c20'), zones, curl='curly'))
    else:
        cream, tan = srgb('#efe6da'), srgb('#d9af7e')
        zones = [((0, -0.10, -0.03), (0.030, 0.050, 0.020), srgb('#b98a68'), 0.4),
                 ((0, -0.11, -0.052), (0.045, 0.055, 0.036), cream, 0.25),
                 ((0, -0.075, -0.075), (0.035, 0.030, 0.025), cream, 0.3)]
        for sx in (1, -1):
            c, _ = surf((0.72 * sx, -0.50, -0.36))
            zones.append((c, (0.022, 0.024, 0.020), srgb('#e2c39b'), 0.4))
        for eloc, enor in eye_locs:          # the tan eyebrow dots
            zones.append((eloc + Vector((0, 0.002, 0.034)), (0.016, 0.012, 0.011), tan, 0.25))
        head.data.materials.append(zone_fur(f'{tag}_Head', srgb('#5a3121'), zones, curl='sleek', sheen=0.9, rough=0.45))

    # ---- nose with nostrils
    nloc, nnor = surf((0, -1, -0.34 if chi else -0.26))
    nr = (0.019, 0.014, 0.014) if chi else (0.026, 0.019, 0.018)
    nq = nnor.to_track_quat('-Y', 'Z')
    bh.ellipsoid(f'{tag}_nose', nr, nloc - nnor * 0.004, M[f'{pre}_nose'], head, rot=nq)
    tip = nloc - nnor * 0.004 + nnor * nr[1]
    side = Vector((1, 0, 0))
    up = nnor.cross(side).normalized()
    if up.z < 0:
        up = -up
    for sx in (1, -1):
        bh.ellipsoid(f'{tag}_nostril{sx}', (nr[0] * 0.22, nr[1] * 0.18, nr[2] * 0.20),
                     tip - nnor * 0.0025 + side * (nr[0] * 0.38 * sx) - up * (nr[2] * 0.15), M['nostril'], head, rot=nq,
                     seg=16, rings=8)

    # ---- mouth: a smile line; an open "o" (Oliver) or a little tongue tip (the chihuahua's blep), hidden
    mloc, mnor = surf((0, -1, -0.58 if chi else -0.55))
    pts = []
    w = 0.026 if chi else 0.034
    for k in range(13):
        t = k / 12
        x = (t - 0.5) * w
        dip = -0.004 * math.cos((t - 0.5) * math.pi * 1.6) + 0.004 * abs(t - 0.5) * 2
        if chi:
            dip = 0.0025 * math.cos((t - 0.5) * math.pi * 1.2) - 0.001     # a flat, slightly grumpy line
        pts.append(Vector((x, 0, dip)))
    smile = bh.tube_path(f'{tag}_mouth', pts, 0.0020, M['nose'], head, mloc - mnor * 0.0015,
                         mnor.to_track_quat('-Y', 'Z'))
    open_ = None
    if kind == 'oliver':
        oloc, onor = surf((0, -1, -0.66))
        open_ = bh.ellipsoid(f'{tag}_open', (0.0115, 0.008, 0.0135), oloc - onor * 0.0045, M['mouth'], head,
                             rot=onor.to_track_quat('-Y', 'Z'), seg=32, rings=16)
        open_.scale = (0, 0, 0)
    blep = None
    if chi:
        bloc, bnor = surf((0, -1, -0.62))
        blep = bh.ellipsoid(f'{tag}_blep', (0.0085, 0.0060, 0.0062), bloc + bnor * 0.002, M['tongue'], head,
                            rot=bnor.to_track_quat('-Y', 'Z'), seg=24, rings=12)
        blep.scale = (0, 0, 0)
    tongue = None
    if kind == 'gold':                       # her tongue, always out the side of her mouth
        tloc, tnor = surf((-0.30, -0.90, -0.60))
        tongue = bh.empty(f'{tag}_tonguepiv', head, tloc - tnor * 0.004)
        tongue.rotation_mode = 'XYZ'
        telems = [('E', (0.000, -0.004, -0.008), (0.0105, 0.0052, 0.012), 2.0),
                  ('E', (-0.002, -0.008, -0.026), (0.0120, 0.0048, 0.014), 2.0),
                  ('E', (-0.004, -0.010, -0.044), (0.0118, 0.0045, 0.013), 2.0),
                  ('E', (-0.005, -0.010, -0.058), (0.0100, 0.0042, 0.009), 2.0)]
        bh.mesh_obj(f'{tag}_tongue', bh.metaball_mesh(f'{tag}_tongue', telems, res=0.002), M['tongue'], tongue)

    # ---- ears
    ears, ear_rest = [], []
    for sx in (1, -1):
        if chi:
            aloc, anor = surf((0.70 * sx, 0.02, 0.66))
            piv = chi_ear(tag, sx, M, head, aloc - anor * 0.014)
            piv.rotation_euler = (0.10, sx * CHI_EAR_OUT, sx * 0.20)
        else:
            aloc, anor = surf((0.92 * sx, -0.02, 0.24))
            piv = spaniel_ear(f'{tag}_ear{sx}', M[f'{pre}_ear'], head, aloc - anor * 0.014, sx,
                              length=1.08 if kind == 'gold' else 0.98, width=1.05, curls=12 if kind == 'gold' else 14)
        ears.append(piv)
        ear_rest.append(tuple(piv.rotation_euler))
    return dict(head=head, eyes=eyes, lids=lids, ears=ears, smile=smile, open=open_, blep=blep, tongue=tongue,
                ear_rest=ear_rest)


HEAD_FILE_KEYS = {'gold': 'head-nala', 'oliver': 'head-oliver', 'chi': 'head-piper'}
HEAD_FILES = {'gold': 'heads/nala.py', 'oliver': 'heads/oliver.py', 'chi': 'heads/piper.py'}   # the photoreal heads
CARTOON = A.get('cartoon') == '1'
CHI_GOALIE = True        # Piper in goal (glove and goalie stick); dog_delivery.py sets False: she skates, no stick


def head_builder(kind):
    """The head builder for this dog: build_head(tag, M, neck, bh) from the module named by --bh-head-nala,
    --bh-head-oliver or --bh-head-piper (a .py path relative to this script), by default the photoreal head in
    heads/; None (the plush cartoon head) with --bh-cartoon 1 or a head path of 'cartoon'."""
    path = A.get(HEAD_FILE_KEYS[kind]) or (None if CARTOON else HEAD_FILES[kind])
    if not path or path == 'cartoon':
        return None
    import importlib.util
    path = path if os.path.isabs(path) else os.path.join(HERE, path)
    for p in (os.path.dirname(path), HERE):
        if p not in sys.path:
            sys.path.insert(0, p)
    spec = importlib.util.spec_from_file_location(f'dh_head_{kind}', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    print(f'[dh] {kind} head from {path}', flush=True)
    return mod.build_head


def build_dog(tag, kind, M, head_fn=None):
    """One dog. The head comes from head_fn(tag, M, neck, bh) (the HEAD INTERFACE) or, when head_fn is None, from
    cartoon_head(). The interface dict: head (Object, parent = neck), eyes [+X, -X], lids [+X, -X] (upper lids keyed
    as rotation_euler = (a, 0, 0): -1.15 open, -1.40 wide, ~0 half, +1.25 shut), ears [+X, -X] (pivots at the ear
    roots, (0, 0, 0) = natural rest unless 'ear_rest' says otherwise), smile, open, blep, tongue (each may be None)."""
    d = Dog()
    d.tag, d.kind = tag, kind
    chi = kind == 'chi'
    pre = {'gold': 'gold', 'oliver': 'ol', 'chi': 'chi'}[kind]
    d.root = bh.empty(f'{tag}_root')
    d.root.rotation_mode = 'XYZ'
    if chi:
        d.root.scale = (CHI_SCALE, CHI_SCALE, CHI_SCALE)
    d.pelvis = bh.empty(f'{tag}_pelvis', d.root, (0, 0, PZ))
    d.pelvis.rotation_mode = 'XYZ'
    z0 = PZ
    if chi:
        elems = [('E', (0, 0.0, 0.200 - z0), (0.112, 0.104, 0.140), 2.0),
                 ('B', (0, 0.010, 0.286 - z0), 0.086, 2.0),
                 ('E', (0, 0.010, 0.128 - z0), (0.098, 0.092, 0.070), 2.0)]
    else:
        elems = [('E', (0, 0.0, 0.205 - z0), (0.128, 0.122, 0.150), 2.0),
                 ('B', (0, 0.010, 0.296 - z0), 0.100, 2.0),
                 ('E', (0, 0.010, 0.126 - z0), (0.114, 0.104, 0.078), 2.0)]
    body_me = bh.metaball_mesh(f'{tag}_body', elems, res=0.005)
    d.body = bh.mesh_obj(f'{tag}_body', body_me, M[f'{pre}_body'] if not chi else M['chi_body'], d.pelvis)
    body_surf = surface_fn(body_me)

    d.neck = bh.empty(f'{tag}_neck', d.pelvis, (0, -0.010, 0.352 - z0))
    d.neck.rotation_mode = 'XYZ'
    hd = cartoon_head(tag, kind, M, d.neck) if head_fn is None else head_fn(tag, M, d.neck, bh)
    d.head, d.eyes, d.lids, d.ears = hd['head'], list(hd['eyes']), list(hd['lids']), list(hd['ears'])
    d.smile, d.open, d.blep, d.tongue = hd.get('smile'), hd.get('open'), hd.get('blep'), hd.get('tongue')
    d.ear_rest = [tuple(r) for r in hd.get('ear_rest') or [(0.0, 0.0, 0.0)] * len(d.ears)]
    d.real = head_fn is not None             # a photoreal head: long real ears and tongue move less than plush ones

    # ---- clothes
    if chi:
        bm = bmesh.new()
        bm.from_mesh(body_me)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.135 - z0], context='VERTS')
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * 0.008
        bh.mesh_obj(f'{tag}_sweater', bh.bm_to_mesh(f'{tag}_sweater', bm), M['chi_sweater'], d.pelvis)
        bh.torus(f'{tag}_collar', 0.068, 0.019, M['chi_sweater'], d.pelvis, (0, -0.002, 0.326 - z0), seg=48, ring=14)
        bh.torus(f'{tag}_hem', 0.100, 0.012, M['chi_sweater'], d.pelvis, (0, 0.006, 0.140 - z0), seg=48, ring=12)
        bh.torus(f'{tag}_band', 0.064, 0.012, M['chi_band'], d.pelvis, (0, -0.004, 0.348 - z0), seg=48, ring=12)
        wrapped_bib(f'{tag}_bib', M['chi_band'], d.pelvis, body_surf, 0.350 - z0, 0.300 - z0, 0.55, lift=0.020)
    else:
        band = M[f'{pre}_band']
        bh.torus(f'{tag}_band', 0.092, 0.014, band, d.pelvis, (0, -0.004, 0.340 - z0), seg=64, ring=14)
        wrapped_bib(f'{tag}_bib', band, d.pelvis, body_surf, 0.338 - z0, 0.215 - z0, 0.85)
        if kind == 'oliver':
            wrapped_text(f'{tag}_name', 'Oliver', 0.027, M['ol_text'], d.pelvis, body_surf, 0.20, 0.300 - z0,
                         math.radians(-14))
        else:                                # Nala's name, embroidered on her side of the bib like Oliver's
            wrapped_text(f'{tag}_name', 'Nala', 0.029, M['gold_text'], d.pelvis, body_surf, 0.19, 0.298 - z0,
                         math.radians(-15))

    # ---- arms, paws, legs, skates, tail
    limb = M[f'{pre}_limb']
    d.arms, d.arm_meshes, d.paws = [], [], []
    for sx in (1, -1):
        piv = bh.empty(f'{tag}_shoulder{sx}', d.pelvis, (bh.SHOULDER[0] * sx, bh.SHOULDER[1], bh.SHOULDER[2]))
        piv.rotation_mode = 'QUATERNION'
        ar = 0.027 if chi else 0.036
        arm = bh.capsule(f'{tag}_arm{sx}', ar, 0.104, limb, piv)
        paw = None
        if chi and sx == 1 and CHI_GOALIE:   # the goalie's catching glove, big enough to read on her smaller frame
            bh.ellipsoid(f'{tag}_glove', (0.0575, 0.0325, 0.065), (0, 0, -0.127), M['glove'], piv, seg=32, rings=16)
            bh.torus(f'{tag}_glovecuff', 0.040, 0.012, M['trim'], piv, (0, 0, -0.074), seg=32, ring=10)
        else:
            paw = bh.ellipsoid(f'{tag}_paw{sx}', (ar * 1.12, ar * 1.10, ar * 1.22), (0, 0, -0.112),
                               M.get(f'{pre}_paw', limb), piv, seg=24, rings=12)
        d.arm_meshes.append(arm)
        d.paws.append(paw)
        if chi:
            bh.capsule(f'{tag}_sleeve{sx}', 0.034, 0.036, M['chi_sweater'], piv)
        d.arms.append(piv)
    d.legs = []
    for sx in (1, -1):
        piv = bh.empty(f'{tag}_hip{sx}', d.pelvis, (bh.HIP[0] * sx, bh.HIP[1], bh.HIP[2]))
        piv.rotation_mode = 'XYZ'
        bh.capsule(f'{tag}_leg{sx}', 0.030 if chi else 0.045, 0.030, limb, piv)
        bh.ellipsoid(f'{tag}_boot{sx}', (0.046, 0.066, 0.034), (0, -0.012, -0.068), M['boot'], piv)
        bh.box(f'{tag}_holder{sx}', (0.012, 0.10, 0.012), M['boot'], piv, (0, -0.010, -0.092), bevel=0.003)
        bh.box(f'{tag}_blade{sx}', (0.008, 0.155, 0.021), M['blade'], piv, (0, -0.012, -0.100), bevel=0.003)
        d.legs.append(piv)
    d.tail = bh.empty(f'{tag}_tail', d.pelvis, (0, 0.120, 0.150 - z0))
    d.tail.rotation_mode = 'XYZ'
    if chi:
        t, _ = bh.bent_cone(f'{tag}_tailmesh', 0.016, 0.105, -1.4, M['chi_ear'], d.tail, (0, 0, 0),
                            Quaternion((1, 0, 0), -0.7) @ Quaternion((0, 0, 1), math.pi / 2))
    else:
        bh.ellipsoid(f'{tag}_tailmesh', (0.026, 0.028, 0.052), (0, 0.020, 0.040),
                     M[f'{pre}_limb'] if kind == 'gold' else M['ol_ear'], d.tail, rot=Quaternion((1, 0, 0), -0.6))

    # ---- stick: a world-space rig posed every frame (Nala shoots left, Oliver right; Piper's goalie stick, or no
    # stick at all when she skates as a player)
    if chi and not CHI_GOALIE:
        d.spec, d.stick = None, None
        return d
    d.spec = goalie_spec() if chi else spaniel_spec(-1 if kind == 'oliver' else 1)
    d.stick, _ = build_hockey_stick(tag, d.spec, M[f'{pre}_carbon'], M['stick_tape'])
    return d


def bake_fur(fur):
    """Apply fur_kit's generator on a fur object, so a per-frame modifier added after it never re-grows the hair."""
    try:
        with bpy.context.temp_override(object=fur, active_object=fur, selected_objects=[fur],
                                       selected_editable_objects=[fur]):
            for m in list(fur.modifiers):
                bpy.ops.object.modifier_apply(modifier=m.name)
        return True
    except Exception as e:                   # the push still works on the live generator, just slower
        print(f'[dh] could not apply the fur generator on {fur.name}: {e}', flush=True)
        return False


def _vmath(nt, op, a, b=None, scale=None):
    n = nt.nodes.new('ShaderNodeVectorMath')
    n.operation = op
    for k, v in ((0, a), (1, b)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, n.inputs[k])
        else:
            n.inputs[k].default_value = v
    if scale is not None:
        if isinstance(scale, bpy.types.NodeSocket):
            nt.links.new(scale, n.inputs['Scale'])
        else:
            n.inputs['Scale'].default_value = scale
    return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs['Vector']


def _fmath(nt, op, a, b=None):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    for k, v in ((0, a), (1, b)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, n.inputs[k])
        else:
            n.inputs[k].default_value = v
    return n.outputs['Value']


def _obinfo(nt, ob):
    n = nt.nodes.new('GeometryNodeObjectInfo')
    n.transform_space = 'RELATIVE'
    n.inputs['Object'].default_value = ob
    return n


def hair_collide(fur, capsules, tori=(), margin=0.0025, spheres=(), passes=2):
    """A geometry-nodes pass on a fur object (or an ear leather mesh) that pushes points out of moving solids, so
    ear hair drapes over the arms instead of passing through them: capsules (A, B, r_a, r_b) run from object A's
    origin to object B's, their radius going from r_a to r_b; tori (ob, major, minor) are rings round ob's local Z
    (a bandana band); spheres (ob, centre in ob's space, r) (the chest under the bib). Radii are in the solids' own
    units; Object Info (relative) carries the transforms in every frame. The pushes run sphere, torus, capsules,
    `passes` times over, so the arms (which move most) always get the last word."""
    nt = bpy.data.node_groups.new(f'{fur.name}_Collide', 'GeometryNodeTree')
    nt.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    nt.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gi = nt.nodes.new('NodeGroupInput')
    go = nt.nodes.new('NodeGroupOutput')

    def scale_of(io):
        sc_ = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(io.outputs['Scale'], sc_.inputs['Vector'])
        return sc_.outputs['X']                                # the solid's scale in the fur's space

    def push_out(P, v, r):
        push = _fmath(nt, 'MAXIMUM', _fmath(nt, 'SUBTRACT', r, _vmath(nt, 'LENGTH', v)), 0.0)
        return _vmath(nt, 'ADD', P, _vmath(nt, 'SCALE', _vmath(nt, 'NORMALIZE', v), scale=push))

    pushes = []
    for ob, centre, radius in spheres:
        io = _obinfo(nt, ob)
        s = scale_of(io)
        rot = nt.nodes.new('FunctionNodeRotateVector')
        nt.links.new(_vmath(nt, 'MULTIPLY', io.outputs['Scale'], tuple(centre)), rot.inputs['Vector'])
        nt.links.new(io.outputs['Rotation'], rot.inputs['Rotation'])
        c = _vmath(nt, 'ADD', io.outputs['Location'], rot.outputs['Vector'])
        r = _fmath(nt, 'MULTIPLY', s, radius + margin)
        pushes.append(lambda P, c=c, r=r: push_out(P, _vmath(nt, 'SUBTRACT', P, c), r))
    for ob, major, minor in tori:
        io = _obinfo(nt, ob)
        s = scale_of(io)
        rot = nt.nodes.new('FunctionNodeRotateVector')
        rot.inputs['Vector'].default_value = (0.0, 0.0, 1.0)
        nt.links.new(io.outputs['Rotation'], rot.inputs['Rotation'])
        o, axis = io.outputs['Location'], rot.outputs['Vector']
        R, r = _fmath(nt, 'MULTIPLY', s, major), _fmath(nt, 'MULTIPLY', s, minor + margin)

        def torus_push(P, o=o, axis=axis, R=R, r=r):
            w = _vmath(nt, 'SUBTRACT', P, o)
            q = _vmath(nt, 'SUBTRACT', w, _vmath(nt, 'SCALE', axis, scale=_vmath(nt, 'DOT_PRODUCT', w, axis)))
            core = _vmath(nt, 'ADD', o, _vmath(nt, 'SCALE', _vmath(nt, 'NORMALIZE', q), scale=R))
            return push_out(P, _vmath(nt, 'SUBTRACT', P, core), r)
        pushes.append(torus_push)
    for oa, ob, ra, rb in capsules:
        ia, ib = _obinfo(nt, oa), _obinfo(nt, ob)
        a, b = ia.outputs['Location'], ib.outputs['Location']
        s = scale_of(ia)
        # stretch_arm scales the arm capsule along its length (sz = (|AB| - (PAW_AT - ARM_LEN)) / ARM_LEN), which
        # lifts its top cap above the shoulder by ra * (sz - 1): start the capsule that much further back
        ab0 = _vmath(nt, 'SUBTRACT', b, a)
        sz = _fmath(nt, 'MAXIMUM', _fmath(nt, 'DIVIDE', _fmath(nt, 'SUBTRACT', _fmath(nt, 'DIVIDE', _vmath(
            nt, 'LENGTH', ab0), s), PAW_AT - ARM_LEN), ARM_LEN), 1.0)
        lift = _fmath(nt, 'MULTIPLY', _fmath(nt, 'MULTIPLY', _fmath(nt, 'SUBTRACT', sz, 1.0), ra), s)
        a = _vmath(nt, 'SUBTRACT', a, _vmath(nt, 'SCALE', _vmath(nt, 'NORMALIZE', ab0), scale=lift))
        ab = _vmath(nt, 'SUBTRACT', b, a)
        abab = _fmath(nt, 'MAXIMUM', _vmath(nt, 'DOT_PRODUCT', ab, ab), 1e-9)

        def capsule_push(P, a=a, ab=ab, abab=abab, s=s, ra=ra, rb=rb):
            t = _fmath(nt, 'DIVIDE', _vmath(nt, 'DOT_PRODUCT', _vmath(nt, 'SUBTRACT', P, a), ab), abab)
            t = _fmath(nt, 'MINIMUM', _fmath(nt, 'MAXIMUM', t, 0.0), 1.0)
            c = _vmath(nt, 'ADD', a, _vmath(nt, 'SCALE', ab, scale=t))
            r = _fmath(nt, 'MULTIPLY', _fmath(nt, 'ADD', _fmath(nt, 'MULTIPLY', t, rb - ra), ra + margin), s)
            return push_out(P, _vmath(nt, 'SUBTRACT', P, c), r)
        pushes.append(capsule_push)
    P = nt.nodes.new('GeometryNodeInputPosition').outputs['Position']
    for _ in range(passes):
        for fn in pushes:
            P = fn(P)
    sp = nt.nodes.new('GeometryNodeSetPosition')
    nt.links.new(gi.outputs[0], sp.inputs['Geometry'])
    nt.links.new(P, sp.inputs['Position'])
    nt.links.new(sp.outputs['Geometry'], go.inputs[0])
    mod = fur.modifiers.new('Collide', 'NODES')
    mod.node_group = nt
    return mod


def collide_ear_hair(d):
    """Ear hair (and the head's long coat) drapes over this spaniel's arms and paws, and over its bandana band."""
    if not d.real or d.kind == 'chi':
        return []
    arm_r, paw_r = 0.036, 0.046
    caps = [(piv, paw, arm_r, paw_r) for piv, paw in zip(d.arms, d.paws) if paw is not None]
    band = bpy.data.objects.get(f'{d.tag}_band')
    tori = [(band, 0.092, 0.014)] if band is not None else []
    # the chest under the bib: the body's upper ball (true radius 0.100) plus the bib's lift and thickness
    chest = [(d.body, (0.0, 0.010, 0.296 - PZ), 0.110)]
    ear_obs = [o for e in d.ears for o in e.children_recursive]
    furs = []
    for ob in [d.head] + list(d.head.children_recursive):
        low = ob.name.lower()
        if ob.type != 'CURVES' or ob.name.endswith('Src') or any(k in low for k in ('lid', 'lash', 'whisk')):
            continue
        bake_fur(ob)
        hair_collide(ob, caps, tori, spheres=chest if ob in ear_obs else ())
        furs.append(ob.name)
    for ob in ear_obs:                       # the ear leathers under the hair bend the same way
        if ob.type == 'MESH':
            hair_collide(ob, caps, tori, spheres=chest)
            furs.append(ob.name)
    print(f'[dh] {d.tag}: hair collides with arms/paws on {furs}', flush=True)
    return furs


def build_goal(M):
    """A small hockey goal behind the chihuahua: red frame, white net (a wireframed surface)."""
    g = bh.empty('Goal')
    centre = GOALIE - FACE_G * 0.17 * CHI_K
    g.location = (centre.x, centre.y, 0.0)
    g.rotation_euler = (0, 0, H_GOALIE)
    W, H, D = 0.60 * CHI_K, 0.31 * CHI_K, 0.26 * CHI_K       # sized to her, so she still fills the goal mouth
    for sx in (1, -1):
        bh.capsule(f'GoalPost{sx}', 0.012, H, M['post'], g, (sx * W / 2, 0, H))
    bar = bh.capsule('GoalBar', 0.012, W, M['post'], g, (-W / 2, 0, H))     # rotated to run along +X
    bar.rotation_euler = (0, math.radians(-90), 0)
    frame = []
    for k in range(25):
        a = math.pi * k / 24
        frame.append(Vector((W / 2 * math.cos(a), D * math.sin(a) ** 0.6, 0.008)))
    bh.tube_path('GoalBase', frame, 0.007, M['net'], g, (0, 0, 0), Quaternion())
    # the net: top slopes from the crossbar to the back, the back drops to the base frame
    bm = bmesh.new()
    nu, nv = 24, 9

    def sheet(fn):
        rows = [[bm.verts.new(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
        for j in range(nv):
            for i in range(nu):
                bm.faces.new((rows[j][i], rows[j][i + 1], rows[j + 1][i + 1], rows[j + 1][i]))

    def back(u, v):
        a = math.pi * u
        base = Vector((W / 2 * math.cos(a), D * math.sin(a) ** 0.6, 0.0))
        top = Vector((W / 2 * math.cos(a) * 0.92, D * 0.45 * math.sin(a) ** 0.6, H * 0.80))
        return base.lerp(top, v)

    def roof(u, v):
        x = (u * 2 - 1) * W / 2
        a = math.acos(clamp(x / (W / 2), -1, 1))
        top = Vector((x * 0.92, D * 0.45 * math.sin(a) ** 0.6, H * 0.80))
        return Vector((x, 0.0, H)).lerp(top, v)
    sheet(back)
    sheet(roof)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    net = bh.mesh_obj('Net', bh.bm_to_mesh('Net', bm), M['net'], g, smooth_shade=False)
    mod = net.modifiers.new('Wire', 'WIREFRAME')
    mod.thickness = 0.0018
    mod.use_replace = True
    return g


# ----------------------------------------------------------------------------------------------- choreography
def ear_keys(d, f, skate, stride, turn, flare=0.0, perk=0.0):
    """Ear motion as offsets from each pivot's rest rotation (d.ear_rest). Pivot axes: +x swings a hanging ear back
    (tips an upright one forward), y spreads it (-y outward for the +X ear), z turns it."""
    for k, piv in enumerate(d.ears):
        sx = 1 if k == 0 else -1
        r0 = d.ear_rest[k]
        if d.kind == 'chi' and d.real:
            # Piper's big upright ears at their natural spread: a twitch, forward and a little more upright when she
            # gets ready for the shot, a touch wider when she is pleased with herself
            wig = 0.035 * math.sin(f * 0.37 + k) + 0.02 * math.sin(f * 0.91 + 2.0 * k)
            off = (wig + 0.10 * perk, sx * (0.22 * flare - 0.16 * perk), sx * (-0.10 * perk))
        elif d.kind == 'chi':
            wig = 0.05 * math.sin(f * 0.37 + k)
            off = (-0.25 * perk + wig, sx * (-0.25 * perk + 0.30 * flare), sx * (-0.1 * perk))
        elif d.real:
            # long real cocker ears hanging at rest: they trail back a little and bounce with the stride when
            # skating, the ear on the outside of a turn swings out a little (the turn rate lagged and softened, so
            # the swing never snaps from one ear to the other), and surprise lifts them out gently (soft-capped, so
            # they never fly up toward horizontal)
            if k == 0:
                d.turn_s = turn if f <= 1 or not hasattr(d, 'turn_s') else d.turn_s + (turn - d.turn_s) * 0.15
            swing = 0.12 * math.tanh(d.turn_s * 2.5 / 0.12)
            bounce = 0.06 * math.sin(2 * stride - 0.9 + k * 0.4) * skate
            out = 0.02 + 0.03 * math.sin(stride + k) * skate + smax(0.0, -sx * swing, 0.04) - 0.01 + \
                0.25 * math.tanh(flare / 0.6)
            off = (0.08 * skate + bounce - 0.10 * flare, -sx * out, 0.0)
        else:
            bounce = 0.12 * math.sin(2 * stride - 0.9 + k * 0.4) * skate
            swing = clamp(turn * 4.0, -0.35, 0.35)
            out = 0.10 + 0.05 * math.sin(stride + k) * skate + max(0.0, sx * swing) + 1.1 * flare
            off = (-0.12 + 0.30 * skate + bounce - 0.6 * flare, -sx * out, 0.0)
        piv.rotation_euler = (r0[0] + off[0], r0[1] + off[1], r0[2] + off[2])
        key(piv, f, 'rotation_euler')


def tail_keys(d, f, amp, period):
    d.tail.rotation_euler = (0.25, 0.0, amp * math.sin(2 * math.pi * f / period))
    key(d.tail, f, 'rotation_euler')


def look_yaw(d_root_heading, from_xy, to_xy, limit=0.9):
    v = Vector(to_xy) - Vector(from_xy)
    return clamp(bh.unwrap(0.0, bh.heading_of(v, d_root_heading) - d_root_heading), -limit, limit)


# the top hand rides 3 cm in front of the belly (which is at about y -0.122), so the shaft clears the body
GRIP_REL = Vector((0.078, -0.150, 0.147))      # natural top-hand spot, pelvis space (x mirrored for the hand)
GRIP_HIT = Vector((0.090, -0.160, 0.132))      # Oliver's top hand at address and through the shot (mirrored)
SHOT_DIR = Vector((0.9949409915850708, 0.10046192315908804)).normalized()   # the v2 film's shot line (pinned)
HIT_XY = SAVE_XY - SHOT_DIR * 0.052            # where the present meets Piper's blade at F_HIT (pinned)
HIT_YAW = 0.6349246669036784                   # the present's yaw at F_HIT (pinned)
H_SHOOT = 0.40       # Oliver's heading for the shot: facing the camera, side-on to Piper on his left (a right shot)
LT_HOLD = {'portrait': 0.017008305549621572, 'landscape': 0.016989565849304188}   # Piper's held side step
F_SETTLE = 103       # Oliver has set the present on the shot line
F_TOP = 112          # top of his backswing
S_SWEEP = 7          # frames of Nala's passing sweep up to the release
FT_PASS = 3          # her follow-through along the pass line
K_CUSH = 5           # frames Oliver's blade gives with the pass (then 10 more bring it round to his forehand)
CUSH = 0.085         # how far the blade gives
S_SET = 12           # frames he takes to set the present on the shot line (a calm pull, no hook)
PASS_KEEP = 0.72     # the pass arrives at this fraction of its release speed
SHOT_KEEP = 0.90     # ...and the shot
VERIFY = A.get('verify') == '1'
NAT_SIGN = 1         # carry with the face closed over the present (the blade rides close in front)


def hermite(p0, m0, p1, m1, s):
    s2, s3 = s * s, s * s * s
    return (2 * s3 - 3 * s2 + 1) * p0 + (s3 - 2 * s2 + s) * m0 + (-2 * s3 + 3 * s2) * p1 + (s3 - s2) * m1


def ang(v):
    return math.atan2(v.y, v.x)


def unit(a):
    return Vector((math.cos(a), math.sin(a)))


def wrap_pi(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def lerp_angle(a, b, w):
    return a + wrap_pi(b - a) * w


def psi_of(n):
    """Toe yaw that turns a stick's forehand face toward n."""
    return math.atan2(n.x, -n.y)


def xy(v):
    return Vector((v.x, v.y))


def spaniel_body(d, f, pos, h, dh, phase, extra):
    """Skating, legs, neck, ears, tail and tongue for a spaniel at frame f (the stick and arms come later).
    Returns the pelvis matrix."""
    vel = extra['speed']
    skate = clamp(vel / 0.9)
    stride = 2 * math.pi * f / 26.0 + phase
    bob = 0.007 * math.sin(2 * stride) * skate + extra.get('zhop', 0.0)
    pitch = 0.20 * skate + 0.06 + extra.get('pitch', 0.0)
    roll = 0.07 * math.sin(stride) * skate + clamp(dh * 6.0, -0.25, 0.25)
    twist = extra.get('twist', 0.0)
    squash = extra.get('squash', 1.0)
    root_m, pel_m = bh.pelvis_matrix(pos, h, bob, pitch, roll, twist, squash)
    d.root.location = (pos.x, pos.y, 0)
    d.root.rotation_euler = (0, 0, h)
    d.pelvis.location = (0, 0, PZ + bob)
    d.pelvis.rotation_euler = (pitch, roll, twist)
    d.pelvis.scale = (1 / math.sqrt(squash), 1 / math.sqrt(squash), squash)
    key(d.root, f, 'location', 'rotation_euler')
    key(d.pelvis, f, 'location', 'rotation_euler', 'scale')
    stance = extra.get('stance', 1.0)
    for k, leg in enumerate(d.legs):
        sx = 1 if k == 0 else -1
        push = max(0.0, math.sin(stride + (0 if k == 0 else math.pi))) * 0.42 * skate * stance
        plant = 0.12 * (1 - stance)
        leg.rotation_euler = (-pitch * 0.85 + 0.15 * push, -sx * (push + plant), 0)
        key(leg, f, 'rotation_euler')
    yaw = extra.get('look', 0.0)
    d.neck.rotation_euler = (-pitch * 0.7 + 0.05 * math.sin(stride * 2) * skate + extra.get('nod', 0.0),
                             extra.get('tilt', 0.0), clamp(-twist * 0.65 + yaw, -1.0, 1.0))
    key(d.neck, f, 'rotation_euler')
    ear_keys(d, f, skate, stride, dh, extra.get('flare', 0.0))
    tail_keys(d, f, 0.55, 5.0)
    if d.tongue is not None and d.real:      # Nala's real tongue: it swings and flaps a little from its built hang
        sw = extra.get('tswing', 0.0)        # (and flicks forward and out on her pass follow-through)
        d.tongue.rotation_euler = (0.07 * math.sin(2 * stride + 0.5) * skate - 0.03 * skate - TSWING[0] * sw,
                                   0.06 * math.sin(stride + 0.3) * skate + TSWING[1] * sw,
                                   0.10 * math.sin(stride) * skate)
        key(d.tongue, f, 'rotation_euler')
    elif d.tongue is not None:
        d.tongue.rotation_euler = (0.18 * math.sin(2 * stride + 0.5) * skate + 0.1, 0.0,
                                   0.25 * math.sin(stride) * skate - 0.15)
        key(d.tongue, f, 'rotation_euler')
    return pel_m


ARM_LEN, PAW_AT = 0.104, 0.112


def stretch_arm(d, k, f, target, ext_max=0.09):
    """Lengthen (or shorten) arm k a little so its paw sits on target (pelvis space), keyed at frame f."""
    if d.paws[k] is None:
        return 0.0
    ext = clamp((Vector(target) - d.arms[k].location).length - PAW_AT, -0.03, ext_max)
    d.arm_meshes[k].scale = (1.0, 1.0, 1.0 + ext / ARM_LEN)
    d.paws[k].location = (0.0, 0.0, -PAW_AT - ext)
    key(d.arm_meshes[k], f, 'scale')
    key(d.paws[k], f, 'location')
    return ext


def hands_on_stick(d, f, pel_m, G, q, low_ext=0.0):
    """Aim the top paw at the top hand and the other paw at the point of the shaft it reaches most easily (its arm
    may stretch low_ext further than usual). Returns both targets in pelvis space."""
    inv = pel_m.inverted()
    sc = d.spec.scale
    top = inv @ (G + q @ Vector((0.0, 0.0, -0.006 * sc)))
    lower = d.arms[0] if d.spec.hand == 1 else d.arms[1]          # left paw low on a left shot, right on a right
    best = None
    for k in range(15):                      # it may slide up the shaft toward the top paw to stay on the stick
        s = 0.02 + 0.0137 * k
        p = inv @ (G + q @ Vector((0.0, 0.0, -s * sc)))
        e = abs((p - lower.location).length - 0.122) + 0.04 * abs(s - 0.11)
        if best is None or e < best[0]:
            best = (e, p)
    low = best[1]
    # on Nala's pass follow-through, where the shaft swings out of her bottom paw's reach even at full stretch, the
    # paw comes off and swings free, forward and a little out (a one-handed follow-through), rather than hovering
    # short of the stick
    excess = (low - lower.location).length - (PAW_AT + 0.09 + 0.05)
    if d.kind == 'gold' and F_PASS <= f <= F_PASS + 14 and excess > 0.0:
        sx = 1 if lower is d.arms[0] else -1
        low = low.lerp(lower.location + Vector((0.05 * sx, -0.07, -0.08)), smooth(0.0, 0.03, excess))
    free = [low, top] if d.spec.hand == 1 else [top, low]
    bh.aim_arms(d, pel_m, Matrix.Identity(4), f, free=free)
    for k in (0, 1):
        stretch_arm(d, k, f, free[k], 0.09 + (low_ext if d.arms[k] is lower else 0.0))
    return top, low


class StickTrack:
    """Keys a world-space stick with quaternion signs kept continuous (no flips for motion blur to smear)."""

    def __init__(self, d):
        self.d, self.prev = d, None
        self.rows = []

    def put(self, f, G, q):
        q = q.copy()
        if self.prev is not None and q.dot(self.prev) < 0:
            q.negate()
        self.prev = q
        self.d.stick.location = G
        self.d.stick.rotation_quaternion = q
        key(self.d.stick, f, 'location', 'rotation_quaternion')
        return q


def natural_pose(d, f, pel_m, yaw, mode, amp=1.0):
    """The relaxed stick: top hand near its natural spot, blade flat on the ice in front, face open. 'dribble'
    rocks the toe and the hands to stickhandle (scaled by amp); 'glide' just sways. Returns the pose, the face
    contact (xy), the face normal and where a present on the face would sit."""
    h = d.spec.hand
    if mode == 'dribble':
        ph = 2 * math.pi * f / 18.0 + (0.0 if h == 1 else 1.7)
        psi_rel = h * (lerp(-0.42, -0.55, amp) + 0.08 * amp * math.sin(ph))
        g = Vector((-h * GRIP_REL.x + 0.005 * amp * math.sin(ph + 0.5), GRIP_REL.y,
                    GRIP_REL.z + 0.003 * amp * math.cos(ph)))
    else:
        ph = 2 * math.pi * warp(f) / 44.0 + (0.6 if h == 1 else 2.2)
        psi_rel = h * (-0.42 + 0.07 * math.sin(ph))
        g = GRIP_REL * 1.0
        g.x = -h * GRIP_REL.x
    Gn = pel_m @ g
    G, q, lam = fk_on_ice(d.spec, Gn, yaw + psi_rel, NAT_SIGN)
    pf, n = face_contact(d.spec, G, q, lam)
    return dict(G=G, q=q, lam=lam, Gn=Gn, C=xy(pf), n=n, P=xy(pf) + n * PUCK_OFF)


def top_shoulder(d, pel_m):
    return pel_m @ (d.arms[1] if d.spec.hand == 1 else d.arms[0]).location


BODY_E = (Vector((0.0, 0.0, 0.205 - PZ)), Vector((0.128, 0.122, 0.150)))     # the spaniel body, pelvis space
CHEST_B = (Vector((0.0, 0.010, 0.296 - PZ)), 0.100 + 0.010)                 # its chest ball, plus the bib


def body_cost(d, pel_m):
    """A penalty for stick poses whose knob or upper shaft (from the knob to 0.12 m below the top hand) comes within
    16 mm of the spaniel's body or the bib on its chest, so the solver keeps the shaft out of the belly."""
    if d.kind == 'chi':
        return None
    inv = pel_m.inverted()
    sc = d.spec.scale
    ce, re = BODY_E
    cb, rb = CHEST_B
    pts = [Vector((0.0, 0.0, d.spec.top * sc))] + [Vector((0.0, 0.0, -0.02 * k * sc)) for k in range(7)]

    def cost(G, q):
        clr = 1.0
        for p0 in pts:
            p = inv @ (G + q @ p0)
            v = p - ce
            r = Vector((v.x / re.x, v.y / re.y, v.z / re.z)).length
            clr = min(clr, v.length * (1.0 - 1.0 / max(r, 1e-6)), (p - cb).length - rb)
        return 4.0 * max(0.0, 0.016 - clr)          # (the metaball body bulges a few mm past its elements)
    return cost


def solve(d, C, n, Gn, lam_prev, pel_m=None):
    G, q, lam, err = ik_on_ice(d.spec, C, n, Gn, lam_prev, shoulder=None if pel_m is None else top_shoulder(d, pel_m),
                               body=None if pel_m is None else body_cost(d, pel_m))
    pf, nn = face_contact(d.spec, G, q, lam)
    return dict(G=G, q=q, lam=lam, Gn=Gn, C=xy(pf), n=nn, P=xy(pf) + nn * PUCK_OFF, err=err)


def solve_lagging(d, P, n_pref, Gn, lam_prev, pel_m, slack):
    """Like solve() for a present at P, but the face may turn up to `slack` radians off n_pref (lightly penalised)
    when that keeps the top hand comfortable; the present stays on the face either way."""
    sh = top_shoulder(d, pel_m)
    bc = body_cost(d, pel_m)
    a0 = ang(n_pref)
    best = None
    for k in range(-6, 7):
        da = slack * k / 6.0
        n = unit(a0 + da)
        G, q, lam, err = ik_on_ice(d.spec, P - n * PUCK_OFF, n, Gn, lam_prev, shoulder=sh, body=bc)
        r = (G - sh).length
        c = err + 3.0 * (max(0.0, r - REACH[1]) + max(0.0, REACH[0] - r)) + 0.04 * da * da + bc(G, q)
        if best is None or c < best[0]:
            best = (c, G, q, lam, err)
    _, G, q, lam, err = best
    pf, nn = face_contact(d.spec, G, q, lam)
    return dict(G=G, q=q, lam=lam, Gn=Gn, C=xy(pf), n=nn, P=xy(pf) + nn * PUCK_OFF, err=err)


def blade_low_z(spec, G, q):
    """Lowest z of the blade's bottom edge and toe (sampled), for ice checks."""
    zs = []
    for u in (-0.006, 0.0, spec.u_c, spec.bl - 0.012, spec.bl):
        lo, hi = spec.edges(u)
        for v, side in ((lo, 1), (lo, -1), (hi, 1), (hi, -1)):
            p = G + q @ spec.blade_point(u, v, side * spec.thick(u) / 2)
            zs.append(p.z)
    return min(zs)


def animate(gd, ol, chi, gift, cam_info):
    n = F_END
    pg = [bh.catmull(G_KEYS, f) for f in range(1, n + 1)]
    po = [bh.catmull(O_KEYS, f) for f in range(1, n + 1)]

    def vel(path, i):
        a, c = path[max(i - 2, 0)], path[min(i + 2, n - 1)]
        return (c - a) / (min(i + 2, n - 1) - max(i - 2, 0))

    # headings: along travel; from the pass on Nala faces the play (between Oliver and the goal) while she stops and
    # glides backward to hang back, so her travel heading is held from the pass on and she never turns her back;
    # Oliver squares up to the camera as he stops, side-on to Piper for a right-handed shot; after the save both
    # follow the present (in story time)
    h_shot = H_SHOOT
    hg, ho = [], []
    prev_g = prev_o = 0.2
    for i in range(n):
        f = i + 1
        tw = warp(f)
        h = bh.unwrap(prev_g, bh.heading_of(vel(pg, min(i, F_PASS - 1)), prev_g))
        play = (po[i] + GOALIE) * 0.5
        h = lerp(h, bh.unwrap(h, bh.heading_of(play - pg[i], h)), smooth(F_PASS - 2, F_PASS + 8, f))
        h = lerp(h, bh.unwrap(h, 0.35), smooth(F_HIT + 2, F_HIT + 12, tw))
        hg.append(h)
        prev_g = h
        h = bh.unwrap(prev_o, bh.heading_of(vel(po, min(i, 79)), prev_o))
        h = lerp(h, bh.unwrap(h, h_shot), smoother(80, F_STOP - 1, f))
        h = lerp(h, bh.unwrap(h, -0.20), smooth(F_HIT + 2, F_HIT + 16, tw))
        ho.append(h)
        prev_o = h
    hg = bh.gaussian(hg, 3.0)
    ho = bh.gaussian(ho, 3.0)

    # Oliver's body path: his keyed path, plus (portrait) the glide his follow-through carries him on along the shot
    # line, from the frame after the contact (so his blade still trails the present as before), in story time so it
    # eases into the slow motion. His skating cycle, the camera and the focus still follow the keyed path, so the
    # glide has no strides and the locked camera stays exactly as it was.
    glide_xy = [Vector((0.0, 0.0)) for _ in range(n)]
    for i in range(n):
        t = warp(i + 1) - (F_SHOT + 1)
        if GLIDE > 0.0 and t > 0.0:
            glide_xy[i] = SHOT_DIR * (GLIDE * (1.0 - (1.0 + t / GLIDE_TAU) * math.exp(-t / GLIDE_TAU)))
    po_b = [po[i] + glide_xy[i] for i in range(n)]

    # ---------------- bodies
    pel_g, pel_o, yaw_g, yaw_o = [], [], [], []
    w0 = F_WIND[0]
    # where each spaniel looks (neck yaw), smoothed over a couple of frames so the photoreal heads never snap. Nala
    # watches Oliver, then the goal (the target glides from him to the save spot around F_STOP); Oliver looks for
    # the pass, watches his shot all the way to the save, then the deflected present takes his eyes with it
    look_g, look_o = [], []
    for i in range(n):
        f = i + 1
        tw = warp(f)
        look_at = po[i].lerp(SAVE_XY, smoother(F_STOP - 10, F_STOP + 2, f))
        look = look_yaw(hg[i], pg[i], look_at, 0.7) * smooth(F_PASS - 12, F_PASS - 3, f)
        look_g.append(lerp(look, 0.0, smooth(F_HIT + 2, F_HIT + 10, tw)))
        reach = smooth(F_PASS - 10, F_RECV - 4, f) * (1 - smooth(F_RECV + 2, F_RECV + 10, f))
        so = smooth(F_HIT + 2, F_HIT + 10, tw)
        look_o.append(look_yaw(ho[i], po_b[i], pg[i], 0.6) * reach +
                      look_yaw(ho[i], po_b[i], SAVE_XY, 0.9) * smooth(F_SHOT - 3, F_SHOT + 9, f) * (1 - so))
    look_g = bh.gaussian(look_g, 1.5)
    look_o = bh.gaussian(look_o, 1.5)
    for i in range(n):
        f = i + 1
        tw = warp(f)
        dh = (hg[min(i + 1, n - 1)] - hg[max(i - 1, 0)]) * 0.5
        look = look_g[i]
        sg = smooth(F_HIT + 1, F_HIT + 5, tw)
        # her skating cycle runs at about half her speed while she glides backward
        vg = vel(pg, i)
        fwd = Vector((math.sin(hg[i]), -math.cos(hg[i])))
        cosv = vg.normalized().dot(fwd) if vg.length > 1e-6 else 1.0
        pel_g.append(spaniel_body(gd, f, pg[i], hg[i], dh, 0.0, {'speed': vg.length * FPS * (0.75 + 0.25 * cosv),
                                                                 'look': look, 'flare': 0.25 * sg, 'nod': -0.10 * sg,
                                                                 'tswing': smooth(42, 46, f) * (1 - smooth(51, 55, f))}))
        yaw_g.append(hg[i])
        dh = (ho[min(i + 1, n - 1)] - ho[max(i - 1, 0)]) * 0.5
        wu = smoother(w0, F_TOP, f)
        sw = smoother(F_TOP + 1, F_SHOT + 0.5, f)
        ft = smoother(F_SHOT, F_SHOT + 8, f)
        calm = 1 - smooth(F_HIT + 4, F_HIT + 18, tw)
        twist = (-0.24 * wu * (1 - sw) + 0.20 * ft) * calm
        so = smooth(F_HIT + 2, F_HIT + 10, tw)
        extra = {'speed': vel(po, i).length * FPS, 'stance': 1 - smooth(w0 - 6, w0, f), 'twist': twist,
                 'pitch': (lerp(0.0, -0.10, wu) + 0.15 * sw * (1 - 0.5 * ft)) * calm,
                 'squash': 1 - (0.05 * wu - 0.06 * sw * (1 - ft)) * calm,
                 'look': look_o[i],
                 'flare': 1.0 * so * (1 - 0.5 * smooth(F_HIT + 14, F_HIT + 24, tw)),
                 'nod': -0.12 * so - 0.16 * smooth(w0 - 6, w0, f) * (1 - smooth(F_SHOT, F_SHOT + 4, f))}
        pel_o.append(spaniel_body(ol, f, po_b[i], ho[i], dh, 1.3, extra))
        yaw_o.append(ho[i] + twist)

    nat_g = [natural_pose(gd, i + 1, pel_g[i], yaw_g[i], 'dribble' if i + 1 <= F_PASS else 'glide') for i in range(n)]
    nat_o = [natural_pose(ol, i + 1, pel_o[i], yaw_o[i], 'glide' if i + 1 <= F_RECV else 'dribble',
                          smooth(F_RECV + 2, F_RECV + 16, i + 1)) for i in range(n)]

    # ---------------- the pass line: from Nala's release pose to where Oliver's blade waits, solved together
    ip, ir = F_PASS - 1, F_RECV - 1
    d = (po[ir] - pg[ip]).normalized()
    for _ in range(8):
        G1, q1, l1 = fk_on_ice(gd.spec, nat_g[ip]['Gn'], psi_of(d), NAT_SIGN)
        P_rel, _ = puck_on_face(gd.spec, G1, q1, l1)
        G2, q2, l2 = fk_on_ice(ol.spec, nat_o[ir]['Gn'], psi_of(-d), NAT_SIGN)
        c2, _ = face_contact(ol.spec, G2, q2, l2)
        P_recv = xy(c2) - d * PUCK_OFF
        d = (P_recv - P_rel).normalized()
    L_pass = (P_recv - P_rel).length
    T_pass = F_RECV - F_PASS
    v0 = 2 * L_pass / (T_pass * (1 + PASS_KEEP))
    acc = (1 - PASS_KEEP) * v0 / T_pass
    v_arr = v0 - acc * T_pass

    def pass_at(tau):
        return P_rel + d * (v0 * tau - 0.5 * acc * tau * tau)

    def rate(seq, i, key_):
        return (seq[i + 1][key_] - seq[i - 1][key_]) * 0.5

    def ang_rate(seq, i):
        return wrap_pi(ang(seq[i + 1]['n']) - ang(seq[i - 1]['n'])) * 0.5

    # ---------------- Nala: dribble, sweep through the pass, follow through, relax
    pose_g = [None] * n
    lam = None
    fa = F_PASS - S_SWEEP
    Pa, Va = nat_g[fa - 1]['P'], rate(nat_g, fa - 1, 'P')
    th_a, om_a = ang(nat_g[fa - 1]['n']), ang_rate(nat_g, fa - 1)
    th_d = bh.unwrap(th_a, ang(d))
    c_rel = P_rel - d * PUCK_OFF
    for i in range(n):
        f = i + 1
        nat = nat_g[i]
        if f <= fa:
            pose_g[i] = dict(nat, err=(nat['G'] - nat['Gn']).length)
            lam = nat['lam']
            continue
        if f <= F_PASS:
            s = (f - fa) / S_SWEEP
            P = hermite(Pa, Va * S_SWEEP, P_rel, d * v0 * S_SWEEP, s)
            N = unit(hermite(th_a, om_a * S_SWEEP, th_d, 0.0, s))
            pose_g[i] = solve_lagging(gd, P, N, nat['G'], lam, pel_g[i], 0.5 * (1 - s) ** 0.5)
        elif f <= F_PASS + 14:
            tau = f - F_PASS                      # follow-through: the hands push on along the pass line and come
            push = 0.034 * math.sin(math.pi * min(tau / 9.0, 1.0)) * (1 - smooth(9, 14, tau))   # back; the toe
            w = smoother(F_PASS + 1, F_PASS + 13, f)                                             # swings home
            psi = lerp_angle(psi_of(d), psi_of(nat['n']), w)
            Gp = nat['Gn'] + Vector((d.x, d.y, 0.0)) * push
            G, q, l1 = fk_on_ice(gd.spec, Gp, psi, NAT_SIGN)
            pf, nn = face_contact(gd.spec, G, q, l1)
            pose_g[i] = dict(G=G, q=q, lam=l1, Gn=nat['Gn'], C=xy(pf), n=nn, P=xy(pf) + nn * PUCK_OFF,
                             err=(G - nat['Gn']).length)
        else:
            pose_g[i] = dict(nat, err=(nat['G'] - nat['Gn']).length)
        lam = pose_g[i]['lam']

    # ---------------- Oliver: glide, meet the pass on its line, cushion it, carry, set it on the shot line
    gh = Vector((-ol.spec.hand * GRIP_HIT.x, GRIP_HIT.y, GRIP_HIT.z))
    best = None                 # where in front of him to set the present: his address grip lands most comfortably
    left = unit(H_SHOOT)        # with the shot line (from there to the pinned hit point) close to his left
    for ix in range(51):
        for iy in range(41):
            P = Vector((-0.62 + 0.01 * ix, 1.08 + 0.01 * iy))
            ds = (HIT_XY - P).normalized()
            dist = (HIT_XY - P).length
            Gb = pose_on_ice(ol.spec, P - ds * PUCK_OFF, ds, 0.0)[0]
            cost = 0.3 * (math.acos(clamp(ds.dot(left), -1.0, 1.0)) ** 2) + 0.5 * (dist - 0.55) ** 2
            for fr in (F_SETTLE, F_TOP, F_SHOT):
                r = (Gb - top_shoulder(ol, pel_o[fr - 1])).length
                cost += (Gb - pel_o[fr - 1] @ gh).length + 3.0 * (max(0.0, r - REACH[1]) + max(0.0, REACH[0] - r))
            if best is None or cost < best[0]:
                best = (cost, P)
    rest = best[1]
    d_s = (HIT_XY - rest).normalized()            # the shot line: straight from the set point to Piper's blade
    s_shot = (HIT_XY - rest).length
    c_rest = rest - d_s * PUCK_OFF
    G_adr, q_adr = pose_on_ice(ol.spec, c_rest, d_s, 0.0)           # address: face upright, hands on the swing axis
    pose_o = [None] * n
    lam = None
    fb = F_RECV + K_CUSH
    v_ol = (po[fb] - po[fb - 2]) * 0.5
    P_c = P_recv + d * CUSH
    th_r = ang(-d)
    fs = F_SETTLE - S_SET
    Ps, Vs = nat_o[fs - 1]['P'], rate(nat_o, fs - 1, 'P')
    th_s, om_s = ang(nat_o[fs - 1]['n']), ang_rate(nat_o, fs - 1)
    th_e = bh.unwrap(th_s, ang(d_s))
    for i in range(n):
        f = i + 1
        nat = nat_o[i]
        if f < F_RECV - 10:
            pose_o[i] = dict(nat, err=(nat['G'] - nat['Gn']).length)
        elif f <= F_RECV:
            th = lerp_angle(ang(nat['n']), th_r, smoother(F_RECV - 10, F_RECV - 4, f))
            G1, q1, l1 = fk_on_ice(ol.spec, nat['Gn'], psi_of(unit(th)), NAT_SIGN)
            c1 = xy(face_contact(ol.spec, G1, q1, l1)[0])
            on_line = P_rel + d * (c1 - P_rel).dot(d)
            C = c1.lerp(on_line, smoother(F_RECV - 7, F_RECV - 1, f))
            pose_o[i] = solve(ol, C, unit(th), nat['G'], lam, pel_o[i])
        elif f <= fb:
            # the blade gives with the pass; once it has the present the face may turn a little off square (up to
            # 0.45 rad) where that keeps the shaft out of his belly and the top paw comfortable
            s = (f - F_RECV) / K_CUSH
            P = hermite(P_recv, d * v_arr * K_CUSH, P_c, v_ol * K_CUSH, s)
            pose_o[i] = solve_lagging(ol, P, -d, nat['G'], lam, pel_o[i], 0.45 * smooth(0.0, 1.0, s))
            if f == fb:
                hold = pel_o[i].inverted() @ Vector((P.x, P.y, Z_PUCK))
                th_hold = ang(pose_o[i]['n'])
        elif f <= fb + 10:
            w = smoother(fb, fb + 10, f)
            P = xy(pel_o[i] @ hold).lerp(nat['P'], w)
            N = unit(lerp_angle(th_hold, ang(nat['n']), w))
            pose_o[i] = solve_lagging(ol, P, N, nat['G'], lam, pel_o[i], 0.45 * (1 - w))
        elif f <= fs:
            pose_o[i] = dict(nat, err=(nat['G'] - nat['Gn']).length)
        elif f <= F_SETTLE:
            s = (f - fs) / S_SET
            P = hermite(Ps, Vs * S_SET, rest, Vector((0.0, 0.0)), s)
            N = unit(hermite(th_s, om_s * S_SET, th_e, 0.0, s))
            Gn = nat['G'].lerp(G_adr, smooth(fs, F_SETTLE, f))
            pose_o[i] = solve(ol, P - N * PUCK_OFF, N, Gn, lam, pel_o[i] if f < F_SETTLE - 1 else None)
        else:
            pf, nn = face_contact(ol.spec, G_adr, q_adr, 0.0)                # address pose (swung below)
            pose_o[i] = dict(G=G_adr.copy(), q=q_adr.copy(), lam=0.0, Gn=G_adr, C=xy(pf), n=nn, P=xy(pf) + nn * PUCK_OFF,
                             err=0.0)
        lam = pose_o[i]['lam']

    # the shot: a snap shot swung like a pendulum about a pivot level with the hands, above the contact point,
    # so the blade lifts behind on the backswing, meets the present exactly at F_SHOT moving along the shot line
    # at the present's launch speed, and rises after it on the follow-through
    T_shot = F_HIT - F_SHOT
    v0s = 2 * s_shot / (T_shot * (1 + SHOT_KEEP))
    acc_s = (1 - SHOT_KEEP) * v0s / T_shot
    z_piv = G_adr.z - Z_BOT                      # the blade's bottom edge circles the hands' axis at this radius
    om_c = v0s / z_piv
    t_dn = F_SHOT - F_TOP
    th_bk = 0.5 * om_c * t_dn                    # a downswing accelerating evenly reaches om_c at the contact
    th_ft = 0.75
    t_up = 2 * th_ft / om_c                      # ...and the follow-through decelerates evenly from it
    axis = Vector((-d_s.y, d_s.x, 0.0))
    piv = G_adr.copy()

    def theta(f):
        if f <= w0:
            return 0.0
        if f <= F_TOP:
            return th_bk * smoother(w0, F_TOP, f)
        if f <= F_SHOT:
            s = (f - F_TOP) / t_dn
            return th_bk * (1 - s * s)
        if f <= F_SHOT + t_up:
            s = (f - F_SHOT) / t_up
            return -th_ft * (1 - (1 - s) ** 2)
        return -th_ft

    for i in range(F_SETTLE, F_HIT + 1):
        f = i + 1
        rq = Quaternion(axis, theta(f))
        p = pose_o[i]
        pose_o[i] = dict(p, G=piv + rq @ (p['G'] - piv), q=rq @ p['q'], swing=theta(f))
    for i in range(F_SHOT, F_HIT + 1):           # his follow-through glide carries the stick with him
        pose_o[i] = dict(pose_o[i], G=pose_o[i]['G'] + Vector((glide_xy[i].x, glide_xy[i].y, 0.0)))
    ih = F_HIT                                   # after the save the stick stays put in his paws as he turns
    inv_h = pel_o[ih].inverted()
    g_rel = inv_h @ pose_o[ih]['G']
    q_rel = pel_o[ih].to_3x3().normalized().to_quaternion().inverted() @ pose_o[ih]['q']
    for i in range(ih + 1, n):
        pose_o[i] = dict(pose_o[ih], G=pel_o[i] @ g_rel,
                         q=pel_o[i].to_3x3().normalized().to_quaternion() @ q_rel, held=True)

    # Oliver's bottom paw on the set and the wind-up: where even its full stretch leaves it short of the shaft, his
    # shoulder rolls in toward the stick by PROT_SPLIT of the shortfall and the arm gives the rest, smoothed over the
    # neighbouring frames (frames 90-124 only; elsewhere he holds the stick as before)
    low_arm = ol.arms[0] if ol.spec.hand == 1 else ol.arms[1]
    sh0 = low_arm.location.copy()
    sc_o = ol.spec.scale
    near, short = [], []
    for i in range(n):
        inv = pel_o[i].inverted()
        G, q = pose_o[i]['G'], pose_o[i]['q']
        pts = [inv @ (G + q @ Vector((0.0, 0.0, -(0.02 + 0.0137 * k) * sc_o))) for k in range(15)]   # (as searched
        p = min(pts, key=lambda v: (v - sh0).length)                                                 # in hands_on_stick)
        near.append(p)
        f = i + 1
        win = smooth(89, 92, f) * (1 - smooth(121, 124, f))
        short.append(max(0.0, (p - sh0).length - (PAW_AT + 0.09 + PAW_TOUCH)) * win)
    short = bh.gaussian([max(short[max(i - 1, 0):i + 2]) for i in range(n)], 1.2)

    # ---------------- key the sticks and the paws
    tg, to = StickTrack(gd), StickTrack(ol)
    for i in range(n):
        f = i + 1
        pose_g[i]['q'] = tg.put(f, pose_g[i]['G'], pose_g[i]['q'])
        pose_g[i]['hands'] = hands_on_stick(gd, f, pel_g[i], pose_g[i]['G'], pose_g[i]['q'])
        pose_o[i]['q'] = to.put(f, pose_o[i]['G'], pose_o[i]['q'])
        low_arm.location = sh0 + (near[i] - sh0).normalized() * (PROT_SPLIT * short[i])
        key(low_arm, f, 'location')
        pose_o[i]['hands'] = hands_on_stick(ol, f, pel_o[i], pose_o[i]['G'], pose_o[i]['q'],
                                            (1 - PROT_SPLIT) * short[i])

    # ---------------- the present: carried on Nala's face, passed, cushioned and carried on Oliver's, set on the
    # shot line, shot along it to Piper's blade at F_HIT (pinned to the v2 film), then the v2 film's flight
    puck, owner, face = [], [], []
    for i in range(F_HIT):
        f = i + 1
        if f <= F_PASS:
            puck.append(pose_g[i]['P'])
            owner.append('nala')
            face.append(pose_g[i]['n'])
        elif f < F_RECV:
            puck.append(pass_at(f - F_PASS))
            owner.append('pass')
            face.append(None)
        elif f <= F_SETTLE:
            puck.append(pose_o[i]['P'])
            owner.append('oliver')
            face.append(pose_o[i]['n'])
        elif f <= F_SHOT:
            puck.append(rest.copy())
            owner.append('rest' if f < F_SHOT else 'shot')
            face.append(d_s if f == F_SHOT else None)
        else:
            tau = f - F_SHOT
            puck.append(rest + d_s * (v0s * tau - 0.5 * acc_s * tau * tau))
            owner.append('flight')
            face.append(None)
    puck[F_HIT - 1] = HIT_XY.copy()
    # yaw: flush with whichever face holds it (a square box: any quarter turn), a quarter turn of spin on the pass,
    # about a turn on the shot, arriving at the pinned yaw with the quaternion sign the flight keys continue from
    yaws = []
    g = ang(face[0])
    for i in range(F_HIT):
        f = i + 1
        if face[i] is not None and owner[i] in ('nala', 'oliver'):
            a = ang(face[i])
            g = a + round((g - a) / (math.pi / 2)) * (math.pi / 2)
        elif owner[i] == 'pass':
            tau = f - F_PASS
            g = g_rel + (math.pi / 2) * (v0 * tau - 0.5 * acc * tau * tau) / L_pass
        yaws.append(g)
        if f == F_PASS:
            g_rel = g
    # the shot's spin: the turn (about half a turn, at most 1.4 pi either way) that arrives at the pinned yaw, eased
    # in with the distance covered so the box clears the following blade before it turns
    g113 = yaws[F_SHOT - 1]
    base = wrap_pi(HIT_YAW - g113)
    spin = min((base + 2 * math.pi * k for k in (-1, 0, 1) if abs(base + 2 * math.pi * k) <= 1.4 * math.pi),
               key=lambda s_: abs(abs(s_) - math.pi))
    for i in range(F_SHOT, F_HIT):
        tau = i + 1 - F_SHOT
        u_ = (v0s * tau - 0.5 * acc_s * tau * tau) / s_shot
        yaws[i] = g113 + spin * u_ * u_
    if round((yaws[F_HIT - 1] - HIT_YAW) / (2 * math.pi)) % 2:
        yaws = [y + 2 * math.pi for y in yaws]

    C, Fv, U, R, d_end, off = cam_info['C'], cam_info['F_end'], cam_info['U_end'], cam_info['R_end'], \
        cam_info['d_end'], cam_info['off']
    half = 0.045
    p_end = C + Fv * (d_end + half) + R * off[0] + U * off[1]
    q_end = Matrix((R, Fv, U)).transposed().to_quaternion()
    hit_pos, hit_yaw = Vector((HIT_XY.x, HIT_XY.y, Z_PUCK)), HIT_YAW

    # the opening: the present starts exactly where the film ends (its paper filling the end camera's frame, lit by
    # a twin of the end light), recedes out of the lens along the end flight's curve run the other way, tumbling,
    # and settles onto Nala's blade at F_LAND, where her carry takes over
    open_pos, open_q = {}, {}
    if OPEN:
        land = Vector((puck[F_LAND - 1].x, puck[F_LAND - 1].y, Z_PUCK))
        a0, b0 = p_end, p_end + Fv * 0.30 - U * 0.04
        c0 = land + Vector((0.0, -0.25, 0.30))
        y2 = yaws[F_LAND - 1] * 0.5
        q_land = Quaternion((math.cos(y2), 0.0, 0.0, math.sin(y2)))
        prev = q_land
        for f in range(F_LAND - 1, 0, -1):            # backward from the landing, so the quaternion signs run on
            i = f - 1
            u = smoother(float(F_OPEN_HOLD), float(F_LAND), f)
            pos = (1 - u) ** 3 * a0 + 3 * (1 - u) ** 2 * u * b0 + 3 * (1 - u) * u ** 2 * c0 + u ** 3 * land
            pos = pos + (Vector((puck[i].x, puck[i].y, Z_PUCK)) - land) * smoother(F_LAND - 8, F_LAND, f)
            r = 1.0 - u
            x = smoother(0.0, 1.0, r)
            tumble = Quaternion(R, (1 - x) * math.pi * 1.25) @ Quaternion(U, (1 - x) * math.pi * 0.4)
            q = q_land.slerp(tumble @ q_end, smoother(0.0, 0.35, r))
            if q.dot(prev) < 0:
                q.negate()
            prev = q
            open_pos[f], open_q[f] = pos, q
            owner[i] = 'open'
    gift_pos = []
    for i in range(n):
        f = i + 1
        tw = warp(f)
        if f in open_pos:
            pos, q = open_pos[f], open_q[f]
        elif f <= F_HIT:
            pos = Vector((puck[i].x, puck[i].y, Z_PUCK))
            y2 = yaws[i] * 0.5
            q = Quaternion((math.cos(y2), 0.0, 0.0, math.sin(y2)))
        else:
            s = clamp((warp(f) - F_HIT) / (warp(bh.F_ARRIVE) - F_HIT))
            u = 1 - (1 - s) ** 2.4
            a, dd = hit_pos, p_end
            b_ = a + Vector((0, -0.25, 0.30))
            c_ = dd + Fv * 0.30 - U * 0.04
            pos = (1 - u) ** 3 * a + 3 * (1 - u) ** 2 * u * b_ + 3 * (1 - u) * u ** 2 * c_ + u ** 3 * dd
            ue = smoother(0.0, 1.0, u)
            q_start = Quaternion((0, 0, 1), hit_yaw)
            tumble = Quaternion(R, (1 - ue) * 2 * math.pi * 1.25) @ Quaternion(U, (1 - ue) * math.pi * 0.6)
            q = q_start.slerp(tumble @ q_end, smoother(0.0, 0.35, u))
        gift.location = pos
        gift.rotation_quaternion = q
        dt = tw - F_HIT
        sq = 1 - 0.28 * math.exp(-dt / 1.6) * math.cos(dt * 1.9) if 0 <= dt < 9 else 1.0
        dl = f - F_LAND
        if OPEN and 0 <= dl < 7:                      # a little settle as it lands on Nala's blade
            sq = 1 - 0.07 * math.exp(-dl / 1.5) * math.cos(dl * 2.0)
        gift.scale = (1 / math.sqrt(sq), 1 / math.sqrt(sq), sq)
        key(gift, f, 'location', 'rotation_quaternion', 'scale')
        gift_pos.append(pos.copy())

    animate_goalie(chi, gift_pos, HIT_XY.copy(), d_s.copy())
    if VERIFY:
        print('[verify] shot spin %.2f rad (%.2f pi) from yaw %.3f to the pinned %.3f' % (spin, spin / math.pi, g113,
                                                                                       HIT_YAW), flush=True)
        report(gd, ol, pg, po, pel_g, pel_o, pose_g, pose_o, puck, owner, dict(
            d=d, P_rel=P_rel, P_recv=P_recv, L_pass=L_pass, v0=v0, v_arr=v_arr, rest=rest, s_shot=s_shot, v0s=v0s, d_s=d_s,
            om_c=om_c, th_bk=th_bk, z_piv=z_piv, yaws=yaws))
    return pg, po, gift_pos


def report(gd, ol, pg, po, pel_g, pel_o, pose_g, pose_o, puck, owner, info):
    """Per-frame numbers for the stick and puck work (--bh-verify 1)."""
    print('[verify] pass dir %s  release %s  receive %s  length %.3f m  v0 %.4f m/f (%.2f m/s)  arrive %.4f m/f'
          % (tuple(round(v, 3) for v in info['d']), tuple(round(v, 3) for v in info['P_rel']),
             tuple(round(v, 3) for v in info['P_recv']), info['L_pass'], info['v0'], info['v0'] * FPS, info['v_arr']))
    print('[verify] shot from %s dir %s  length %.3f m  v0 %.4f m/f (%.2f m/s)  pivot %.3f  om %.3f rad/f  backswing %.2f rad'
          % (tuple(round(v, 4) for v in info['rest']), tuple(round(v, 3) for v in info['d_s']), info['s_shot'], info['v0s'], info['v0s'] * FPS, info['z_piv'],
             info['om_c'], info['th_bk']))
    print('[verify] f owner     puck_x  puck_y   speed  dspd  face_gap  along   gripN  gripO  reachN reachO  '
          'lowN    lowO    sepNO  fwd    lat')
    prev_v = None
    for i in range(F_HIT):
        f = i + 1
        sp = (puck[i] - puck[i - 1]).length if i else 0.0
        dsp = sp - prev_v if prev_v is not None else 0.0
        prev_v = sp
        gap = along = float('nan')
        holder = {'nala': (gd, pose_g[i]), 'oliver': (ol, pose_o[i]), 'shot': (ol, pose_o[i])}.get(owner[i])
        if holder:
            dog, pz = holder
            pf, nn = face_contact(dog.spec, pz['G'], pz['q'], pz['lam'])
            gap = (puck[i] - xy(pf)).dot(nn) - PUCK_OFF
            t3 = pz['q'] @ dog.spec.u_dir()
            along = (puck[i] - xy(pf)).dot(xy(t3).normalized())
        rn = (pose_g[i]['hands'][0] - (gd.arms[1].location)).length
        ro = (pose_o[i]['hands'][0] - (ol.arms[0].location)).length
        lowg = blade_low_z(gd.spec, pose_g[i]['G'], pose_g[i]['q'])
        lowo = blade_low_z(ol.spec, pose_o[i]['G'], pose_o[i]['q'])
        pm, base = (pel_g[i], pg[i]) if f <= (F_PASS + F_RECV) // 2 else (pel_o[i], po[i])
        fw = -xy(pm.col[1]).normalized()
        lf = xy(pm.col[0]).normalized()
        rel = puck[i] - base
        print('[verify] %3d %-7s %7.4f %7.4f %7.4f %+.4f %8.5f %7.4f %6.3f %6.3f %6.3f %6.3f %7.4f %7.4f %6.3f %6.3f %6.3f'
              % (f, owner[i], puck[i].x, puck[i].y, sp, dsp, gap, along, pose_g[i].get('err', 0.0),
                 pose_o[i].get('err', 0.0), rn, ro, lowg, lowo, (pg[i] - po[i]).length, rel.dot(fw), rel.dot(lf)))
    lows = [blade_low_z(ol.spec, pose_o[i]['G'], pose_o[i]['q']) for i in range(F_HIT, F_END)]
    print('[verify] oliver blade lowest after F_HIT %.4f' % min(lows))


def goalie_mats(pos, heading, bob, pitch, roll, twist):
    root = Matrix.Translation((pos.x, pos.y, 0)) @ Matrix.Rotation(heading, 4, 'Z') @ \
        Matrix.Diagonal((CHI_SCALE, CHI_SCALE, CHI_SCALE, 1))
    rot = Matrix.Rotation(twist, 4, 'Z') @ Matrix.Rotation(roll, 4, 'Y') @ Matrix.Rotation(pitch, 4, 'X')
    return root, root @ Matrix.Translation((0, 0, PZ + bob)) @ rot


def animate_goalie(d, gift_pos, save_pos, shot_dir):
    """She shuffles with the play, gives the camera a look, crouches, turns the shot away with her stick, then
    hops and looks pleased with herself."""
    n = F_END
    cam_xy = Vector((0.02, -0.70))
    lat_raw = []
    for i in range(n):                       # (she ignores the present while it flies in out of the lens)
        gp = gift_pos[max(i, F_LAND - 1) if OPEN else i]
        g = Vector((gp.x, gp.y))
        lat_raw.append(clamp((g - GOALIE).dot(RIGHT_G) * 0.10, -0.035, 0.035) * CHI_K)
    lat = bh.gaussian(lat_raw, 6.0)
    held = LT_HOLD[bh.ASPECT] * CHI_K if bh.ASPECT in LT_HOLD else lat[F_SHOT - 5]
    # the camera look (an unhurried turn to the lens, a held look, then a quick snap back as Oliver winds up) and the
    # smug finish (which plays at once after the save, before the flying present covers her face from about 128)
    look_w = [smooth(F_LOOK[0], F_LOOK[0] + 16, i + 1) * (1 - smooth(F_LOOK[1] - 8, F_LOOK[1], i + 1))
              for i in range(n)]
    smug_w = [smooth(F_HIT + 1, F_HIT + 5, warp(i + 1)) for i in range(n)]
    # her head yaw: watching the present, a look at the camera, then smug; smoothed over a couple of frames so the
    # whip after the save (0.53 rad in one frame as the present leaves her blade) eases instead of snapping
    yaws = []
    for i in range(n):
        f = i + 1
        pos = GOALIE + RIGHT_G * (lerp(lat[i], held, smooth(F_SHOT - 4, F_SHOT, f)) - EARLY_STEP * (1 - smooth(36, 64, f)))
        head_xy = Vector((pos.x, pos.y))
        gp = gift_pos[max(i, F_LAND - 1) if OPEN else i]
        yaw = look_yaw(H_GOALIE, head_xy, (gp.x, gp.y), 0.8)
        yaws.append(lerp(yaw, look_yaw(H_GOALIE, head_xy, cam_xy, 0.9), max(look_w[i], smug_w[i])))
    yaws = bh.gaussian(yaws, 1.6)
    track = StickTrack(d)
    lam = None
    errs = []
    for i in range(n):
        f = i + 1
        tw = warp(f)
        hold = smooth(F_SHOT - 4, F_SHOT, f)
        lt = lerp(lat[i], held, hold)
        # early on she waits relaxed a step toward her left post, stick paw in, and shuffles out to her stance as
        # the play comes (which also keeps her out of the edge of the portrait frame until the pan reveals her)
        relax = 1 - smooth(36, 64, f)
        pos = GOALIE + RIGHT_G * (lt - EARLY_STEP * relax)
        ready = smooth(F_SHOT - 8, F_SHOT - 2, f) * (1 - smooth(F_HIT + 2, F_HIT + 8, tw))
        hop_t = (tw - (F_HIT + 3)) / 7.0
        hop = 0.024 * math.sin(math.pi * hop_t) if 0 <= hop_t < 1 else 0.0
        shuffle = 0.004 * math.sin(f * 0.5)
        bob = -0.022 - 0.012 * ready + hop / CHI_SCALE + shuffle
        save = smooth(F_HIT - 5, F_HIT, f) * (1 - smooth(F_HIT + 2, F_HIT + 10, tw))
        twist = 0.28 * save
        smug = smug_w[i]
        shimmy = 0.07 * math.sin((tw - F_HIT) * 0.9) * smug
        pitch = 0.22 + 0.08 * ready - 0.20 * smug
        roll = shimmy
        root_m, pel_m = goalie_mats(pos, H_GOALIE, bob, pitch, roll, twist)
        d.root.location = (pos.x, pos.y, 0)
        d.root.rotation_euler = (0, 0, H_GOALIE)
        d.pelvis.location = (0, 0, PZ + bob)
        d.pelvis.rotation_euler = (pitch, roll, twist)
        key(d.root, f, 'location', 'rotation_euler')
        key(d.pelvis, f, 'location', 'rotation_euler')
        for k, leg in enumerate(d.legs):
            sx = 1 if k == 0 else -1
            step = 0.10 * max(0.0, math.sin(f * 0.5 + k * math.pi)) * (1 - ready)
            leg.rotation_euler = (-pitch * 0.9 + step, -sx * (0.30 + 0.12 * ready), 0)
            key(leg, f, 'rotation_euler')
        # the stick: blade flat on the ice in front, its face to the play, swept across to meet the shot face on at
        # the save (the present arrives touching it at F_HIT); lifted after the save, then raised blade-up
        rest_c = pos + (FACE_G * 0.090 - RIGHT_G * 0.040) * CHI_K
        C = rest_c.lerp(save_pos + shot_dir * PUCK_OFF, save)
        nf = unit(lerp_angle(ang(FACE_G), ang(-shot_dir), save))
        Gn = pel_m @ Vector((lerp(-0.15, -0.11, relax), -0.12, 0.12)).lerp(Vector((-0.24, -0.04, 0.14)), save)
        # (the top hand kept within her stick paw's reach, so the paw stays on the shaft through the save)
        G, q, lam, err = ik_on_ice(d.spec, C, nf, Gn, lam, shoulder=pel_m @ d.arms[1].location,
                                   reach=(0.090 * CHI_SCALE, 0.185 * CHI_SCALE))
        errs.append(err)
        lift = smooth(F_HIT, F_HIT + 4, tw) * (1 - smooth(F_HIT + 6, F_HIT + 12, tw))
        G = G + Vector((0.0, 0.0, 0.05 * lift))
        cheer = smooth(F_HIT + 8, F_HIT + 14, tw)
        if cheer > 0:                          # stick up, blade to the sky
            up_grip = pel_m @ Vector((-0.17, -0.02, 0.26))
            q_up = (pel_m.to_3x3() @ Vector((-0.30, 0.05, 1.0))).normalized().to_track_quat('-Z', 'Y')
            if q_up.dot(q) < 0:
                q_up.negate()
            G = G.lerp(up_grip, cheer)
            q = q.slerp(q_up, cheer)
        track.put(f, G, q)
        inv = pel_m.inverted()
        glove = Vector((0.20, -0.12, 0.17 + 0.04 * ready + 0.06 * smug))
        paw_t = inv @ (G + q @ Vector((0, 0, -0.005)))
        bh.aim_arms(d, pel_m, Matrix.Identity(4), f, free=[glove, paw_t])
        stretch_arm(d, 1, f, paw_t)
        # head: watches the present, looks at the camera for a moment (up into the lens, which is above her), then up
        # and smug (yaw precomputed above)
        look = look_w[i]
        yaw = yaws[i]
        d.neck.rotation_euler = (-pitch * 0.8 + LOOK_NOD * look - 0.18 * smug, 0.12 * smug + 0.04 * look,
                                 yaw - twist * 0.6)
        key(d.neck, f, 'rotation_euler')
        perk = smooth(F_SHOT - 6, F_SHOT - 2, f) * (1 - smooth(F_HIT + 2, F_HIT + 8, tw))
        ear_keys(d, f, 0.0, 0.0, 0.0, flare=0.4 * smug, perk=perk)
        tail_keys(d, f, 0.35 + 0.3 * smug, 7.0 - 3.0 * smug)
    if VERIFY:
        print('[verify] piper grip error max %.3f (frames to F_HIT) %.3f' % (max(errs), max(errs[:F_HIT])))


def animate_faces(gd, ol, chi):
    real = bh.real_frame
    # golden: blinks; wide eyes when the present flies
    fw = float(round(real(F_HIT + 2)))
    lin_keys_all(gd.lids, [(1, LID_OPEN)] + blink(18) + blink(64) + blink(98) +
                 [(fw, LID_OPEN), (fw + 2, LID_WIDE), (F_END, LID_WIDE)])
    # Oliver: blinks, a focused squint on the shot, then wide eyes and an "o" as it's saved
    fo = float(round(real(F_HIT + 3)))
    lin_keys_all(ol.lids, [(1, LID_OPEN)] + blink(30) + blink(80) +
                 [(F_WIND[0], LID_OPEN), (F_WIND[0] + 3, -0.55), (F_SHOT + 2, -0.55), (F_SHOT + 5, LID_OPEN),
                  (fo, LID_OPEN), (fo + 2, LID_WIDE), (F_END, LID_WIDE)])
    if ol.open is not None:
        lin_keys(ol.open, 'scale', [(1, bh.ZERO), (fo + 0.3, bh.ZERO), (fo + 2.0, (1.15, 1.15, 1.15)),
                                    (fo + 3.5, bh.ONE), (F_END, bh.ONE)])
    if ol.smile is not None:
        lin_keys(ol.smile, 'scale', [(1, bh.ONE), (fo + 0.3, bh.ONE), (fo + 0.7, bh.ZERO), (F_END, bh.ZERO)])
    # the chihuahua: hooded eyes, a squint for the camera, wide for the shot, then smug, with a blep, both right
    # after the save while her face is still clear of the flying present
    a, b = F_LOOK
    fs = float(round(real(F_HIT + 1.5)))
    # (the camera squint holds from a + 14 to b - 8, once she faces the lens; her blink comes after it, at 107, so
    # its open keys never pull the squint open early)
    lin_keys_all(chi.lids, [(1, CHI_LID)] + blink(40, CHI_LID) +
                 [(a + 10, CHI_LID), (a + 14, -0.12), (b - 8, -0.12), (b - 4, CHI_LID)] + blink(107, CHI_LID) +
                 [(F_SHOT - 4, CHI_LID), (F_SHOT - 1, LID_WIDE), (fs - 1, LID_WIDE), (fs + 2, 0.02), (F_END, 0.02)])
    fb = float(round(real(F_HIT + 2.5)))
    if chi.blep is not None:
        lin_keys(chi.blep, 'scale', [(1, bh.ZERO), (fb + 0.3, bh.ZERO), (fb + 2.5, (1.1, 1.1, 1.25)),
                                     (fb + 4.0, bh.ONE), (F_END, bh.ONE)])


def blink(f0, open_=LID_OPEN):
    return [(f0 - 1.6, open_), (f0 - 0.2, LID_SHUT), (f0 + 0.6, LID_SHUT), (f0 + 2.2, open_)]


def lin_keys_all(lids, keys):
    for lid in lids:
        lin_keys(lid, 'rotation_euler', [(f, (v, 0.0, 0.0)) for f, v in keys])


# ----------------------------------------------------------------------------------------------- camera
def build_camera(info, pg, po):
    cam_data = bpy.data.cameras.new('Cam')
    cam = bh.link_obj(bpy.data.objects.new('Cam', cam_data))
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
    end = Vector((0.08, 1.40))
    # the approved (locked) camera: wider while the two spaniels are spread across the ice (portrait), the v2 film's
    # lens from frame 112 on, easing back to the bear film's lens for the close-up; its aim follows the two spaniels,
    # then Oliver and the goal mouth where Piper stood at full size (GOALIE_V2), then the end target. From about
    # frame 113 on it depends on nothing that changed, so the end of the film stays exactly as approved.
    wide = 35.0 if bh.PORTRAIT else 36.0
    early_lens = float(A.get('earlylens', '33.0' if bh.PORTRAIT else '36.0'))
    lens_locked = [lerp(lerp(early_lens, wide, smoother(92, 112, f)), info['lens'], smoother(126, 162, f))
                   for f in range(1, n + 1)]

    def aim(early_off, landscape_group):
        xs_, ys_ = [], []
        for i in range(n):
            f = i + 1
            if landscape_group:                  # all three dogs centred
                t = (pg[i] + po[i]) * 0.25 + GOALIE * 0.5
                xs_.append(t.x)
            else:
                early = (pg[i] + po[i]) * 0.5 + Vector((early_off, 0.0))
                mid = po[i] * 0.5 + GOALIE_V2 * 0.5
                t = early.lerp(mid, smooth(36, 92, f)).lerp(end, smooth(108, 150, f))
                xs_.append(t.x * (1.0 if bh.PORTRAIT else 0.85))
            ys_.append(t.y)
        return bh.gaussian(xs_, 7.0), bh.gaussian(ys_, 7.0)
    xs, ys = aim(0.10 if bh.PORTRAIT else 0.0, False)
    # the framing before the shot: in portrait Piper stays out of frame until the pan reveals her (rather than a
    # sliver of her at the edge); in landscape a longer lens on all three dogs, so they read bigger. It hands over
    # to the locked camera over frames 88-112, so from 112 on the camera is exactly the approved one.
    if bh.PORTRAIT:
        xn, yn = aim(-0.05, False)
        lens_new = lens_locked
    else:
        xn, yn = aim(0.0, True)
        lens_new = [float(A.get('landlens', '46.0'))] * n
    final_T = Vector((xs[-1], ys[-1], 0.22))
    C0 = info['C']
    C_end = C0 + Vector((0, 0.06, 0))
    F_end, R_end, U_end = bh.look_basis(C_end, final_T)
    info.update(F_end=F_end, R_end=R_end, U_end=U_end, C=C_end)
    frames = []
    for i in range(n):
        f = i + 1
        w = smoother(88, 112, f)
        lens = lerp(lens_new[i], lens_locked[i], w)
        C = C0 + Vector((0, 0.06 * smooth(1, 120, f), 0.0))
        T = Vector((lerp(xn[i], xs[i], w), lerp(yn[i], ys[i], w), 0.22))
        if OPEN:                                 # the opening starts on the end camera (the paper full frame)
            wo = smoother(F_OPEN_HOLD, F_OPEN_CAM, f)
            lens, C, T = lerp(info['lens'], lens, wo), C_end.lerp(C, wo), final_T.lerp(T, wo)
        cam_data.lens = lens
        cam_data.keyframe_insert('lens', frame=f)
        Fv, Rv, Uv = bh.look_basis(C, T)
        q = Matrix((Rv, Uv, -Fv)).transposed().to_quaternion()
        shake = f - (bh.F_ARRIVE - 1)
        if 0 <= shake < 9:
            amp = 0.006 * math.exp(-shake / 2.5)
            q = q @ Quaternion((1, 0, 0), amp * math.sin(shake * 2.7)) @ Quaternion((0, 1, 0), amp * math.cos(shake * 3.1))
        cam.location = C
        cam.rotation_quaternion = q
        key(cam, f, 'location', 'rotation_quaternion')
        frames.append((C, Fv))
    return cam, frames


def focus_keys(cam, frames, pg, po, gift_pos, info):
    """Focus on the dog with the present, then the goal mouth, then racked to the present for the close-up (the
    goal mouth as the locked film had it, so the end is unchanged). The opening starts on the end's focus and
    stop (the paper, f/11) and follows the present out until it lands on Nala's blade."""
    n = F_END
    for i in range(n):
        f = i + 1
        C, Fv = frames[i]
        carrier = pg[i].lerp(po[i], smooth(F_PASS, F_RECV, f))
        hero = carrier.lerp(GOALIE_V2 * 0.5 + po[i] * 0.5, smooth(F_SHOT - 10, F_SHOT, f)).lerp(
            GOALIE_V2, smooth(F_SHOT, F_HIT, f))
        hero3 = Vector((hero.x, hero.y, 0.30))
        d_hero = (hero3 - C).dot(Fv)
        d_gift = max((gift_pos[i] - C).dot(Fv) - 0.045, 0.01)
        rack = smooth(F_HIT + 10, F_HIT + 26, f)
        if OPEN and f < F_LAND + 4:
            rack = 1.0 - smoother(F_LAND - 4, F_LAND + 4, f)
        cam.data.dof.focus_distance = math.exp(lerp(math.log(max(d_hero, 0.05)), math.log(d_gift), rack))
        cam.data.dof.aperture_fstop = lerp(info['fstop'], 11.0, smooth(150, bh.F_ARRIVE, f))
        if OPEN and f < 10:
            cam.data.dof.aperture_fstop = lerp(11.0, info['fstop'], smoother(F_OPEN_HOLD, 10, f))
        cam.data.dof.keyframe_insert('focus_distance', frame=f)
        cam.data.dof.keyframe_insert('aperture_fstop', frame=f)


# ----------------------------------------------------------------------------------------------- lineup still
def lineup(gd, ol, chi, M):
    """All three facing the camera on the ice, for checking likeness."""
    f = 1
    for d, x in ((gd, -0.36), (ol, 0.02), (chi, 0.31)):
        pos = Vector((x, 1.0))
        if d.kind == 'chi':
            root_m, pel_m = goalie_mats(pos, 0.0, -0.022, 0.20, 0.0, 0.0)
            d.root.location = (pos.x, pos.y, 0)
            d.pelvis.location = (0, 0, PZ - 0.022)
            d.pelvis.rotation_euler = (0.20, 0, 0)
            face = Vector((0.0, -1.0))
            G, q, lam, err = ik_on_ice(d.spec, Vector((pos.x + 0.03 * CHI_K, pos.y - 0.09 * CHI_K)), face,
                                       pel_m @ Vector((-0.15, -0.12, 0.12)), shoulder=pel_m @ d.arms[1].location,
                                       reach=(0.090 * CHI_SCALE, 0.185 * CHI_SCALE))
            d.stick.location, d.stick.rotation_quaternion = G, q
            held = pel_m.inverted() @ (G + q @ Vector((0, 0, -0.005)))
            bh.aim_arms(d, pel_m, Matrix.Identity(4), f, free=[Vector((0.20, -0.12, 0.19)), held])
            stretch_arm(d, 1, f, held)
            for k, leg in enumerate(d.legs):
                leg.rotation_euler = (-0.18, -(1 if k == 0 else -1) * 0.30, 0)
            for lid in d.lids:
                lid.rotation_euler = (CHI_LID, 0, 0)
        else:
            root_m, pel_m = bh.pelvis_matrix(pos, 0.0, 0.0, 0.06, 0.0, 0.0, 1.0)
            d.root.location = (pos.x, pos.y, 0)
            d.pelvis.rotation_euler = (0.06, 0, 0)
            h = d.spec.hand                  # toes turned forward so the two blades sit in front of their dogs
            G, q, lam = fk_on_ice(d.spec, pel_m @ Vector((-h * GRIP_REL.x, GRIP_REL.y, GRIP_REL.z)),
                                  -h * (math.pi / 2 - 0.25), NAT_SIGN)
            d.stick.location, d.stick.rotation_quaternion = G, q
            hands_on_stick(d, f, pel_m, G, q)
            for k, piv in enumerate(d.ears):     # real ears hang at their natural rest
                piv.rotation_euler = (0, 0, 0) if d.real else (0.05, -(1 if k == 0 else -1) * 0.06, 0)
    cam_data = bpy.data.cameras.new('Cam')
    cam = bh.link_obj(bpy.data.objects.new('Cam', cam_data))
    bpy.context.scene.camera = cam
    cam_data.lens = 38.0 if bh.PORTRAIT else 30.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = 1.35
    cam_data.dof.aperture_fstop = 4.0
    C, T = Vector((0.0, -0.36, 0.30)), Vector((0.0, 1.0, 0.25))
    Fv, Rv, Uv = bh.look_basis(C, T)
    cam.location = C
    cam.rotation_mode = 'QUATERNION'
    cam.rotation_quaternion = Matrix((Rv, Uv, -Fv)).transposed().to_quaternion()
    build_goal(M)
    info = bh.cam_setup()
    info.update(F_end=Fv, R_end=Rv, U_end=Uv)
    bh.build_lights(info)


# ----------------------------------------------------------------------------------------------- main
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M = bh.make_materials()
    dog_materials(M)
    bh.build_environment(M)
    gd = build_dog('Goldie', 'gold', M, head_builder('gold'))
    ol = build_dog('Oliver', 'oliver', M, head_builder('oliver'))
    chi = build_dog('Chi', 'chi', M, head_builder('chi'))
    if A.get('collide', '1') == '1':         # head and ear hair drape over the arms, paws and bandana band
        for d in (gd, ol):
            collide_ear_hair(d)
    if LINEUP:
        lineup(gd, ol, chi, M)
        snow_mod, snow_id = bh.build_snowfall(M)
        getattr(snow_mod.properties.inputs, snow_id).value = 4.0
    else:
        build_goal(M)
        gift = bh.build_gift(M)
        info = bh.cam_setup()
        pg = [bh.catmull(G_KEYS, f) for f in range(1, F_END + 1)]
        po = [bh.catmull(O_KEYS, f) for f in range(1, F_END + 1)]
        cam, frames = build_camera(info, pg, po)
        pg, po, gift_pos = animate(gd, ol, chi, gift, info)
        animate_faces(gd, ol, chi)
        focus_keys(cam, frames, pg, po, gift_pos, info)
        bh.build_lights(info)
        if OPEN:                             # the end light's twin lights the opening paper exactly as the end does
            C, Fe, Ue = info['C'], info['F_end'], info['U_end']
            ol_ = bh.area_light('OpenLight', C - Fe * 0.35 + Ue * 0.12, C + Fe * 0.2, bh.END_LIGHT,
                                (1.0, 0.93, 0.82), 0.6)
            for f, e in ((1, bh.END_LIGHT), (3, bh.END_LIGHT), (10, 0.0)):
                ol_.data.energy = e
                ol_.data.keyframe_insert('energy', frame=f)
            for fc in bh.fcurves_of(ol_.data):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'
        snow_mod, snow_id = bh.build_snowfall(M)
        spray_ob, spray_mod, spray_id = bh.build_spray(M, None)
        stop = po[F_STOP - 1]
        spray_ob.location = (stop.x + 0.03, stop.y - 0.04, 0.01)
        snow_in = getattr(snow_mod.properties.inputs, snow_id)
        spray_in = getattr(spray_mod.properties.inputs, spray_id)
        for f in range(1, F_END + 1):
            snow_in.value = 4.0 + warp(f) / FPS
            snow_in.keyframe_insert('value', frame=f)
            spray_in.value = (f - (F_STOP - 3)) / FPS if f >= F_STOP - 3 else -1.0
            spray_in.keyframe_insert('value', frame=f)
    bh.setup_render()
    sc = bpy.context.scene
    if 'fur_kit' in sys.modules:             # photoreal heads with fur: twins of the film's lights that reach the hair
        sys.modules['fur_kit'].setup_render(sc)
    if bh.SAVE_BLEND:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, bh.SAVE_BLEND))
    if bh.NO_RENDER:
        return
    if bh.FRAMES == 'all':
        frames_list = list(range(1, F_END + 1))
    else:
        frames_list = []
        for part in bh.FRAMES.split(','):
            if not part.strip():
                continue
            if '-' in part:
                a, b = part.split('-')
                frames_list += list(range(int(a), int(b) + 1))
            else:
                frames_list.append(int(part))
    os.makedirs(bh.OUT, exist_ok=True)
    for f in frames_list:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(bh.OUT, f'f{f:04d}.png')
        bpy.ops.render.render(write_still=True)
        print(f'[dh] wrote frame {f}', flush=True)


if __name__ == '__main__':      # dog_delivery.py imports this file for its dogs, sticks and pose helpers
    main()
