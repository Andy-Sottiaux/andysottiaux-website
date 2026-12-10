"""Special delivery: the dogs' second intro film for andysottiaux.com/wishlist (about 10 s).

Night on the pond. Snow drifts down and the string lights switch on tree by tree as Nala, Oliver and Piper skate in,
passing the present between them: Nala to Oliver, then Oliver on toward Piper, a little too hard. Piper has no stick,
so she chases it on her little legs and dives into a belly slide to trap it under her chin. The three stop side by
side, spot the camera and tilt their heads. A snowflake lands on Piper's nose: she goes cross-eyed, sneezes, and
bleps. Nala lines the present up and sends it to the viewer. It glides to the lens in slow motion while its tag flips
over to read "Andy's Christmas list", and the camera rises over it until its top fills the frame the way the top of
the list page does, so the website's dissolve into the page reads as one picture.

Built on bear_hockey.py (the pond, trees, lights, snow and render setup) and dog_hockey.py (the dogs, their sticks
and the stick solver). delivery/cute.py has Piper's skating, belly slide, snowflake, cross-eyes and sneeze, and the
lights switching on; delivery/ending.py has the present and the last shot. Without either the film still builds
(plain skating, the old present, a simple overhead end) for choreography checks; --bh-cute 0 / --bh-ending 0 force
that.

    blender -b --factory-startup -P dog_delivery.py -- --bh-aspect portrait --bh-scale 50 \\
        --bh-samples 48 --bh-frames 1,60,110,150,200,250,300 --bh-out renders/delivery_proof

--bh-cartoon 1 swaps in the plush heads (fast checks); --bh-verify 1 prints the passes and the present's path.
"""
import importlib.util
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bear_hockey as bh  # noqa: E402

A = bh.A
FPS = bh.FPS
F_END = 300

# ----------------------------------------------------------------------------------------------- story clock
# Real time, easing into slow motion as the present glides to the lens and back out of it as it settles, so the last
# shot holds still. bear_hockey's warp (and dog_hockey's copy of it) is swapped for this one before dog_hockey loads.
SLOW = (240, 250, 264, 276)     # the rate eases from 1 to SLOW_RATE over SLOW[0]-[1], holds, eases back over [2]-[3]
SLOW_RATE = 0.35


def _rate(f):
    a, b, c, d = SLOW
    if f <= a or f >= d:
        return 1.0
    if f < b:
        return 1.0 - (1.0 - SLOW_RATE) * bh.smooth(a, b, f)
    if f <= c:
        return SLOW_RATE
    return SLOW_RATE + (1.0 - SLOW_RATE) * bh.smooth(c, d, f)


_STEP = 0.25
_TAB = [0.0]
for _k in range(1, int((F_END + 60) / _STEP) + 1):
    _TAB.append(_TAB[-1] + 0.5 * (_rate((_k - 1) * _STEP) + _rate(_k * _STEP)) * _STEP)


def warp(f):
    """Story time at real frame f."""
    if f <= 0:
        return float(f)
    x = f / _STEP
    k = min(int(x), len(_TAB) - 2)
    return _TAB[k] + (_TAB[k + 1] - _TAB[k]) * (x - k)


def real_frame(story):
    """The (fractional) real frame at which story time reaches `story`."""
    lo, hi = 0.0, F_END + 50.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if warp(mid) < story:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


bh.F_END = F_END
bh.warp, bh.real_frame = warp, real_frame
import dog_hockey as dh  # noqa: E402  (its main() only runs when it is the script itself)

dh.CHI_GOALIE = False            # Piper skates with the others, no stick
dh.CHI_LID = -1.27               # Piper's open lid for her rounder, wide-open eyes (heads/piper.py r8; was -1.08)


def _load(name, rel):
    path = os.path.join(HERE, rel)
    if A.get(name, '1') == '0' or not os.path.exists(path):
        print(f'[dd] {rel}: not used, falling back', flush=True)
        return None
    d = os.path.dirname(path)
    if d not in sys.path:
        sys.path.insert(0, d)
    spec = importlib.util.spec_from_file_location(f'dd_{name}', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    print(f'[dd] {rel} loaded', flush=True)
    return mod


cute = _load('cute', 'delivery/cute.py')
ending = _load('ending', 'delivery/ending.py')
if cute is not None:
    cute.LID_OPEN = dh.CHI_LID   # the sneeze's lid keys open to the same wide-open look

smooth, smoother, lerp, clamp, key = bh.smooth, bh.smoother, bh.lerp, bh.clamp, bh.key
xy, ang, unit, hermite, wrap_pi, lerp_angle = dh.xy, dh.ang, dh.unit, dh.hermite, dh.wrap_pi, dh.lerp_angle
VERIFY = A.get('verify') == '1'

# ----------------------------------------------------------------------------------------------- timeline
F_LIGHTS = (8, 40)            # the string lights switch on, tree by tree
F_P1, F_R1 = 62, 74           # Nala passes to Oliver (12 frames across the ice)
F_P2 = 94                     # Oliver passes on toward Piper, a little too hard
F_DIVE, F_TRAP, F_SLID, F_UP = 101, 110, 119, 128    # Piper dives, traps it under her chin, stops sliding, gets up
F_STOP_G, F_STOP_O = 134, 138 # Nala and Oliver skid to a stop beside her
F_SPOT = 144                  # all three notice the camera
F_TILT = (148, 174)           # ...and tilt their heads at it (staggered)
F_FLAKE = (162, 178)          # a snowflake drifts down and lands on Piper's nose
F_CROSS = (180, 196)          # she goes cross-eyed looking at it
F_SNEEZE = 203                # the sneeze (its burst frame)
F_BLEP = 212
F_LINE = (214, 228)           # Nala glides over and sets her blade behind the present
F_NOD = 231                   # a look and a nod to the camera
F_P3 = 238                    # ...and she sends it to the viewer
F_FLIP = (246, 266)           # its tag flips over on the way
F_REST = 276                  # the present comes to rest in front of the lens
F_CRANE = (264, 286)          # the camera rises over it; the last shot holds from F_CRANE[1]

S_SWEEP = 7                   # frames of a passing sweep up to the release
PASS_KEEP = 0.72              # a pass arrives at this fraction of its release speed
K_CUSH, CUSH = 5, 0.085       # frames and distance the receiving blade gives with a pass
CAM_XY = Vector((-0.12, 0.50))   # where the dogs look when they look at "the camera" (the viewer)
CLOSE_XY = Vector((0.34, 1.42))  # the camera for Piper's close-up (her slide ends at x 0.22)


def cam_look(f):
    """Where 'the camera' is for the dogs' looks at frame f: the group camera, then Piper's close-up camera."""
    return CAM_XY.lerp(CLOSE_XY, smooth(170, 178, f) * (1 - smooth(212, 222, f)))

# ----------------------------------------------------------------------------------------------- blocking
# World: the camera starts south of the pond looking north at the tree line; heading 0 faces the camera (-y).
# Forehands decide the order: Nala (a left shot) passes to her right, Oliver (a right shot) to his left. So Oliver
# comes down the left, Nala the middle (a little behind, so Oliver's pass crosses in front of her) and Piper the
# right; they stop as Oliver, Nala, Piper, with the present in front of Piper and Nala just left of it to line up.
G_KEYS = [(1, 0.12, 5.75), (20, 0.10, 5.16), (40, 0.06, 4.52), (62, 0.00, 3.86), (80, -0.03, 3.38),
          (100, -0.08, 2.96), (118, -0.14, 2.42), (134, -0.18, 2.03), (150, -0.18, 2.03), (214, -0.18, 2.03)]
O_KEYS = [(1, -0.95, 5.55), (20, -0.88, 5.00), (40, -0.76, 4.42), (62, -0.62, 3.84), (74, -0.57, 3.52),
          (94, -0.48, 2.98), (110, -0.50, 2.50), (126, -0.56, 2.14), (138, -0.60, 1.98), (154, -0.60, 1.98), (300, -0.60, 1.98)]
C_KEYS = [(1, 0.95, 6.05), (20, 0.86, 5.45), (40, 0.74, 4.82), (62, 0.60, 4.08), (80, 0.46, 3.44),
          (94, 0.38, 3.00), (101, 0.34, 2.70)]
SLIDE_END = Vector((0.22, 2.10))      # where Piper's belly slide ends (and she gets up)
REST2 = Vector((0.10, 0.72))          # where the present comes to rest, in front of the lens
H_GROUP = 0.0                         # the three face the camera when they stop


def path(keys):
    return [bh.catmull(keys, f) for f in range(1, F_END + 1)]


def vel(p, i):
    n = len(p)
    a, c = p[max(i - 2, 0)], p[min(i + 2, n - 1)]
    return (c - a) / max(min(i + 2, n - 1) - max(i - 2, 0), 1)


def ease_out(s):
    s = clamp(s)
    return 1 - (1 - s) * (1 - s)


def piper_path():
    """Piper's xy each frame: her keyed skate up to the dive, the slide (fast, easing out), then standing."""
    p = path(C_KEYS)
    dive = p[F_DIVE - 1].copy()
    for i in range(F_DIVE - 1, F_END):
        f = i + 1
        p[i] = dive.lerp(SLIDE_END, ease_out((f - F_DIVE) / (F_SLID - F_DIVE)))
    return p


def headings(p, face_after, face_h, settle, prev=0.0, sigma=3.0):
    """Travel heading (toward where it skates), blending to face_h over `settle` frames from face_after on."""
    hs = []
    for i in range(F_END):
        f = i + 1
        v = vel(p, i)
        h = bh.unwrap(prev, bh.heading_of(v, prev)) if v.length > 0.004 else prev
        h = lerp(h, bh.unwrap(h, face_h), smoother(face_after, face_after + settle, f))
        hs.append(h)
        prev = h
    return bh.gaussian(hs, sigma)


# ----------------------------------------------------------------------------------------------- stick work
def rate(seq, i, k):
    return (seq[i + 1][k] - seq[i - 1][k]) * 0.5


def ang_rate(seq, i):
    return wrap_pi(ang(seq[i + 1]['n']) - ang(seq[i - 1]['n'])) * 0.5


def as_pose(nat):
    return dict(nat, err=(nat['G'] - nat['Gn']).length)


def pass_line(pa, nat_a, ia, pb, nat_b, ib):
    """The pass line from the passer's release pose to where the receiver's blade waits, solved together."""
    d = (xy(nat_b[ib]['C']) - nat_a[ia]['P']).normalized()
    for _ in range(8):
        G1, q1, l1 = dh.fk_on_ice(pa.spec, nat_a[ia]['Gn'], dh.psi_of(d), dh.NAT_SIGN)
        P_rel, _ = dh.puck_on_face(pa.spec, G1, q1, l1)
        G2, q2, l2 = dh.fk_on_ice(pb.spec, nat_b[ib]['Gn'], dh.psi_of(-d), dh.NAT_SIGN)
        c2, _ = dh.face_contact(pb.spec, G2, q2, l2)
        P_recv = xy(c2) - d * dh.PUCK_OFF
        d = (P_recv - P_rel).normalized()
    return d, P_rel, P_recv


def pass_to(pa, nat_a, ia, target):
    d = (target - nat_a[ia]['P']).normalized()
    for _ in range(8):
        G1, q1, l1 = dh.fk_on_ice(pa.spec, nat_a[ia]['Gn'], dh.psi_of(d), dh.NAT_SIGN)
        P_rel, _ = dh.puck_on_face(pa.spec, G1, q1, l1)
        d = (target - P_rel).normalized()
    return d, P_rel


def sweep(dg, pose, nat, pel, fa, fp, P_a, V_a, th_a, om_a, P_rel, d, v0, lam):
    """The passing sweep from frame fa (present at P_a moving V_a, face angle th_a turning om_a) to the release at
    fp, where the present leaves the face at P_rel moving along d at v0 (per frame)."""
    S = fp - fa
    th_d = bh.unwrap(th_a, ang(d))
    for f in range(fa + 1, fp + 1):
        i = f - 1
        s = (f - fa) / S
        P = hermite(P_a, V_a * S, P_rel, d * v0 * S, s)
        N = unit(hermite(th_a, om_a * S, th_d, 0.0, s))
        pose[i] = dh.solve_lagging(dg, P, N, nat[i]['G'], lam, pel[i], 0.5 * (1 - s) ** 0.5)
        lam = pose[i]['lam']
    return lam


def follow_through(dg, pose, nat, fp, d, until):
    """The hands push on along the pass line and come back while the toe swings home (from the v2 film)."""
    for f in range(fp + 1, min(fp + 14, until) + 1):
        i = f - 1
        tau = f - fp
        push = 0.034 * math.sin(math.pi * min(tau / 9.0, 1.0)) * (1 - smooth(9, 14, tau))
        w = smoother(fp + 1, fp + 13, f)
        psi = lerp_angle(dh.psi_of(d), dh.psi_of(nat[i]['n']), w)
        Gp = nat[i]['Gn'] + Vector((d.x, d.y, 0.0)) * push
        G, q, l1 = dh.fk_on_ice(dg.spec, Gp, psi, dh.NAT_SIGN)
        pf, nn = dh.face_contact(dg.spec, G, q, l1)
        pose[i] = dict(G=G, q=q, lam=l1, Gn=nat[i]['Gn'], C=xy(pf), n=nn, P=xy(pf) + nn * dh.PUCK_OFF,
                       err=(G - nat[i]['Gn']).length)


def receive(dg, pose, nat, pel, fr, d, P_rel, P_recv, v_arr, v_body, lam):
    """Meet a pass on its line, give with it (K_CUSH frames), then bring it round onto the carry over 10 frames.
    Returns the last frame it touches and the lam to carry on with."""
    th_r = ang(-d)
    P_c = P_recv + d * CUSH
    fb = fr + K_CUSH
    hold = th_hold = None
    for f in range(fr - 10, fb + 11):
        i = f - 1
        n_ = nat[i]
        if f <= fr:
            th = lerp_angle(ang(n_['n']), th_r, smoother(fr - 10, fr - 4, f))
            G1, q1, l1 = dh.fk_on_ice(dg.spec, n_['Gn'], dh.psi_of(unit(th)), dh.NAT_SIGN)
            c1 = xy(dh.face_contact(dg.spec, G1, q1, l1)[0])
            on_line = P_rel + d * (c1 - P_rel).dot(d)
            C = c1.lerp(on_line, smoother(fr - 7, fr - 1, f))
            pose[i] = dh.solve(dg, C, unit(th), n_['G'], lam, pel[i])
        elif f <= fb:
            s = (f - fr) / K_CUSH
            P = hermite(P_recv, d * v_arr * K_CUSH, P_c, v_body * K_CUSH, s)
            pose[i] = dh.solve_lagging(dg, P, -d, n_['G'], lam, pel[i], 0.45 * smooth(0.0, 1.0, s))
            if f == fb:
                hold = pel[i].inverted() @ Vector((P.x, P.y, dh.Z_PUCK))
                th_hold = ang(pose[i]['n'])
        else:
            w = smoother(fb, fb + 10, f)
            P = xy(pel[i] @ hold).lerp(n_['P'], w)
            N = unit(lerp_angle(th_hold, ang(n_['n']), w))
            pose[i] = dh.solve_lagging(dg, P, N, n_['G'], lam, pel[i], 0.45 * (1 - w))
        lam = pose[i]['lam']
    return lam


def hands_on(dg, f, pel_m, G, q, one_hand=()):
    """dog_hockey.hands_on_stick, with this film's one-handed follow-through windows (frame ranges)."""
    inv = pel_m.inverted()
    sc = dg.spec.scale
    top = inv @ (G + q @ Vector((0.0, 0.0, -0.006 * sc)))
    lower = dg.arms[0] if dg.spec.hand == 1 else dg.arms[1]
    best = None
    for k in range(15):
        s = 0.02 + 0.0137 * k
        p = inv @ (G + q @ Vector((0.0, 0.0, -s * sc)))
        e = abs((p - lower.location).length - 0.122) + 0.04 * abs(s - 0.11)
        if best is None or e < best[0]:
            best = (e, p)
    low = best[1]
    excess = (low - lower.location).length - (dh.PAW_AT + 0.09 + 0.05)
    if any(a <= f <= b for a, b in one_hand) and excess > 0.0:
        sx = 1 if lower is dg.arms[0] else -1
        low = low.lerp(lower.location + Vector((0.05 * sx, -0.07, -0.08)), smooth(0.0, 0.03, excess))
    free = [low, top] if dg.spec.hand == 1 else [top, low]
    bh.aim_arms(dg, pel_m, Matrix.Identity(4), f, free=free)
    for k in (0, 1):
        dh.stretch_arm(dg, k, f, free[k], 0.09)


# ----------------------------------------------------------------------------------------------- Piper
SN = None      # cute.sneeze(...) handle: Piper's sneeze offsets, lid keys and puff (set in main before animate)


def chi_pose(chi, f, pos, h, dh_rate, speed, extra, scramble=0.0):
    """Piper skating: cute.chi_skate when it is there, else the spaniel skate with her arms hanging."""
    if cute is not None:
        ex = cute.merge(extra, SN.extra(f)) if SN is not None else extra
        return cute.chi_skate(chi, f, pos, h, dh_rate, speed, lerp(cute.CALM, cute.SCRAMBLE, scramble), ex)
    ex = dict(extra, speed=speed)
    pel = dh.spaniel_body(chi, f, pos, h, dh_rate, 2.1, ex)
    bh.aim_arms(chi, pel, Matrix.Identity(4), f, free=[Vector((0.11, -0.07, 0.06)), Vector((-0.11, -0.07, 0.06))])
    return pel


def chi_slide(chi, f, pos, h, s, look):
    """Piper's belly slide (s 0..1); returns where a trapped present sits (xy)."""
    if cute is not None:
        p = cute.belly_slide(chi, f, pos, h, s, look)
        extra = 0.010 if ending is not None else 0.0     # cute sized her trap for a 9 cm box; this one is 11 cm
        return Vector((p.x, p.y)) + Vector((math.sin(h), -math.cos(h))) * extra
    fwd = Vector((math.sin(h), -math.cos(h)))
    chi_pose(chi, f, pos, h, 0.0, 0.0, {'pitch': 0.5 * math.sin(math.pi * clamp(s / 0.9)), 'look': look})
    return pos + fwd * 0.135


# ----------------------------------------------------------------------------------------------- animation
def animate(gd, ol, chi, gift, gift_info):
    n = F_END
    pg, po, pc = path(G_KEYS), path(O_KEYS), piper_path()
    F_LINE0, F_LINE1 = F_LINE

    # ---- headings: along the skate, facing the camera once each stops; Nala turns to the pass line to line up
    hg = headings(pg, F_STOP_G - 10, H_GROUP, 12)
    ho = headings(po, F_STOP_O - 10, H_GROUP, 12)
    hc = headings(pc, F_SLID + 2, H_GROUP, 12)

    # ---- Piper's slide, posed once looking straight ahead, gives where the present is trapped and where it stops
    # (she is keyed again below with her real looks; the keys overwrite these)
    def fwd_of(h):
        return Vector((math.sin(h), -math.cos(h)))

    chin = [None] * n
    for i in range(n):                           # every frame in order (her stride is integrated frame to frame)
        f = i + 1
        if F_DIVE <= f <= F_UP:
            chin[i] = chi_slide(chi, f, pc[i], hc[i], (f - F_DIVE) / (F_UP - F_DIVE), 0.0)
        else:
            v = vel(pc, i)
            chi_pose(chi, f, pc[i], hc[i], (hc[min(i + 1, n - 1)] - hc[max(i - 1, 0)]) * 0.5, v.length * FPS, {})

    def chin_at(i):
        return chin[i] if chin[i] is not None else pc[i] + fwd_of(hc[i]) * 0.135

    def standing_pel(pos, h):
        return bh.pelvis_matrix(pos, h, 0.0, 0.06, 0.0, 0.0, 1.0)[1]

    # ---- Nala's line-up spot: she stands where her relaxed blade lands behind the present, facing the pass line
    REST1 = chin_at(F_SLID - 1).copy()
    d3 = (REST2 - REST1).normalized()
    h3 = bh.heading_of(d3, 0.0)
    nat0 = dh.natural_pose(gd, 1, standing_pel(Vector((0.0, 0.0)), h3), h3, 'glide', 0.0)
    c_target = REST1 - d3 * dh.PUCK_OFF
    LINEUP = c_target - nat0['C']
    for i in range(F_LINE0 - 1, n):              # she glides over to it and stays
        f = i + 1
        pg[i] = pg[F_LINE0 - 2].lerp(LINEUP, smoother(F_LINE0, F_LINE1 - 2, f))
    for i in range(n):
        f = i + 1
        hg[i] = lerp(hg[i], bh.unwrap(hg[i], h3), smoother(F_LINE0, F_LINE1 - 3, f))

    # ---- looks (neck yaw targets) and the face beats that move heads
    def tilt_curve(f, start, amt):
        return amt * smoother(start, start + 6, f) * (1 - smoother(F_TILT[1] - 4, F_TILT[1] + 4, f))

    # head tilts (+ toward the dog's own left, screen right as they face the camera): Oliver one way, Nala and Piper
    # the other, staggered
    tv = cute.TILT if cute is not None and hasattr(cute, 'TILT') else {'gold': 0.30, 'oliver': 0.34, 'chi': 0.38}
    TILT_G, TILT_O, TILT_C = tv['gold'], -tv['oliver'], tv['chi']

    def hang(dg, f, tilt):                       # long cocker ears keep hanging as the head tips
        if cute is not None and hasattr(cute, 'hang_ears'):
            cute.hang_ears(dg, f, tilt)

    # ---- bodies: Nala and Oliver (their present-dependent looks use the planned passes below, so the present's
    # path is planned first from their relaxed poses)
    def body_g(i, look, extra=None):
        f = i + 1
        dhr = (hg[min(i + 1, n - 1)] - hg[max(i - 1, 0)]) * 0.5
        v = vel(pg, i)
        ex = {'speed': v.length * FPS, 'look': look, 'tilt': tilt_curve(f, F_TILT[0] + 2, TILT_G),
              'flare': 0.35 * smooth(F_SPOT - 2, F_SPOT + 4, f) * (1 - smooth(F_SPOT + 14, F_SPOT + 30, f)),
              'nod': 0.12 * math.sin(math.pi * clamp((f - F_NOD + 3) / 9.0)),     # a nod to the camera: down, up
              'tswing': smooth(F_P1 - 2, F_P1 + 2, f) * (1 - smooth(F_P1 + 7, F_P1 + 11, f))}
        if extra:
            ex['nod'] += extra.get('nod_add', 0.0)
        ex['zhop'] = 0.011                       # spaniel_body's standing pose has the blades 11.7 mm into the ice
        pel = dh.spaniel_body(gd, f, pg[i], hg[i], dhr, 0.0, ex)
        hang(gd, f, ex['tilt'])
        return pel

    def body_o(i, look):
        f = i + 1
        dhr = (ho[min(i + 1, n - 1)] - ho[max(i - 1, 0)]) * 0.5
        v = vel(po, i)
        ex = {'speed': v.length * FPS, 'look': look, 'tilt': tilt_curve(f, F_TILT[0] + 5, TILT_O), 'zhop': 0.011,
              'flare': 0.35 * smooth(F_SPOT - 1, F_SPOT + 5, f) * (1 - smooth(F_SPOT + 14, F_SPOT + 30, f))}
        pel = dh.spaniel_body(ol, f, po[i], ho[i], dhr, 1.3, ex)
        hang(ol, f, ex['tilt'])
        return pel

    # first pass of the bodies with simple looks (the camera, each other), to plan the stick work and the present
    def look_simple_g(i):
        f = i + 1
        if f < F_P1 + 6:
            return dh.look_yaw(hg[i], pg[i], po[i], 0.7) * smooth(F_P1 - 14, F_P1 - 4, f)
        if f < F_SPOT - 4:
            return dh.look_yaw(hg[i], pg[i], pc[i], 0.7)
        return dh.look_yaw(hg[i], pg[i], CAM_XY, 0.8)

    def look_simple_o(i):
        f = i + 1
        if f < F_R1 + 4:
            return dh.look_yaw(ho[i], po[i], pg[i], 0.6) * smooth(F_P1 - 10, F_R1 - 4, f)
        if f < F_SPOT - 4:
            return dh.look_yaw(ho[i], po[i], pc[i], 0.7)
        return dh.look_yaw(ho[i], po[i], CAM_XY, 0.8)

    pel_g = [body_g(i, look_simple_g(i)) for i in range(n)]
    pel_o = [body_o(i, look_simple_o(i)) for i in range(n)]
    yaw_g, yaw_o = list(hg), list(ho)

    mode_g = lambda f: 'dribble' if f <= F_P1 else 'glide'                        # noqa: E731
    mode_o = lambda f: 'dribble' if F_R1 < f <= F_P2 else 'glide'                 # noqa: E731
    nat_g = [dh.natural_pose(gd, i + 1, pel_g[i], yaw_g[i], mode_g(i + 1)) for i in range(n)]
    nat_o = [dh.natural_pose(ol, i + 1, pel_o[i], yaw_o[i], mode_o(i + 1),
                             smooth(F_R1 + 2, F_R1 + 16, i + 1)) for i in range(n)]

    # ---- pass 1: Nala to Oliver
    d1, P_rel1, P_recv1 = pass_line(gd, nat_g, F_P1 - 1, ol, nat_o, F_R1 - 1)
    L1, T1 = (P_recv1 - P_rel1).length, F_R1 - F_P1
    v01 = 2 * L1 / (T1 * (1 + PASS_KEEP))
    acc1 = (1 - PASS_KEEP) * v01 / T1
    v_arr1 = v01 - acc1 * T1

    # ---- pass 2: Oliver on toward Piper, to where her chin will be at F_TRAP
    trap = chin_at(F_TRAP - 1)
    d2, P_rel2 = pass_to(ol, nat_o, F_P2 - 1, trap)
    L2, T2 = (trap - P_rel2).length, F_TRAP - F_P2
    v_chin = (chin_at(F_TRAP) - chin_at(F_TRAP - 2)) * 0.5
    v02 = max(2 * L2 / T2 - v_chin.dot(d2), L2 / T2 * 1.05)

    # ---- pass 3: Nala to the viewer (story time, so it eases into the slow motion and comes to rest at F_REST)
    sweep3 = 0.07
    P_rel3 = REST1 + d3 * sweep3
    L3 = (REST2 - P_rel3).length
    T3 = warp(F_REST) - F_P3
    v03 = 2 * L3 / T3
    acc3 = v03 / T3

    # ---- Nala's stick: carry, sweep, pass, follow through, glide, line up, hold, sweep, pass, follow through
    pose_g = [None] * n
    lam = None
    fa = F_P1 - S_SWEEP
    for i in range(n):
        f = i + 1
        if f <= fa:
            pose_g[i] = as_pose(nat_g[i])
            lam = pose_g[i]['lam']
    lam = sweep(gd, pose_g, nat_g, pel_g, fa, F_P1, nat_g[fa - 1]['P'], rate(nat_g, fa - 1, 'P'),
                ang(nat_g[fa - 1]['n']), ang_rate(nat_g, fa - 1), P_rel1, d1, v01, lam)
    follow_through(gd, pose_g, nat_g, F_P1, d1, F_LINE0 - 1)
    for i in range(F_P1 + 14, F_LINE0 - 1):
        pose_g[i] = as_pose(nat_g[i])
    lam = pose_g[F_LINE0 - 2]['lam']
    fs3 = F_P3 - S_SWEEP
    for f in range(F_LINE0, fs3 + 1):            # the blade comes round behind the present and waits there
        i = f - 1
        w = smoother(F_LINE0, F_LINE1, f)
        th = lerp_angle(ang(nat_g[i]['n']), ang(d3), w)
        C = nat_g[i]['C'].lerp(REST1 - d3 * dh.PUCK_OFF, w)
        pose_g[i] = dh.solve(gd, C, unit(th), nat_g[i]['G'], lam, pel_g[i])
        lam = pose_g[i]['lam']
    lam = sweep(gd, pose_g, nat_g, pel_g, fs3, F_P3, REST1, Vector((0.0, 0.0)), ang(d3), 0.0, P_rel3, d3,
                v03, lam)
    follow_through(gd, pose_g, nat_g, F_P3, d3, n)
    for i in range(F_P3 + 14, n):
        pose_g[i] = as_pose(nat_g[i])

    # ---- Oliver's stick: glide, receive pass 1, carry, sweep, pass 2, follow through, glide
    pose_o = [None] * n
    lam = None
    for i in range(F_R1 - 11):
        pose_o[i] = as_pose(nat_o[i])
        lam = pose_o[i]['lam']
    v_body = (po[F_R1 + K_CUSH] - po[F_R1 + K_CUSH - 2]) * 0.5
    lam = receive(ol, pose_o, nat_o, pel_o, F_R1, d1, P_rel1, P_recv1, v_arr1, v_body, lam)
    fa2 = F_P2 - S_SWEEP
    for i in range(F_R1 + K_CUSH + 10, fa2):
        pose_o[i] = as_pose(nat_o[i])
        lam = pose_o[i]['lam']
    lam = sweep(ol, pose_o, nat_o, pel_o, fa2, F_P2, nat_o[fa2 - 1]['P'], rate(nat_o, fa2 - 1, 'P'),
                ang(nat_o[fa2 - 1]['n']), ang_rate(nat_o, fa2 - 1), P_rel2, d2, v02, lam)
    follow_through(ol, pose_o, nat_o, F_P2, d2, n)
    for i in range(F_P2 + 14, n):
        pose_o[i] = as_pose(nat_o[i])

    # ---- the present's path and owner each frame
    puck, owner, face = [None] * n, [None] * n, [None] * n
    for i in range(n):
        f = i + 1
        if f <= F_P1:
            puck[i], owner[i], face[i] = pose_g[i]['P'], 'nala', pose_g[i]['n']
        elif f < F_R1:
            tau = f - F_P1
            puck[i], owner[i] = P_rel1 + d1 * (v01 * tau - 0.5 * acc1 * tau * tau), 'pass1'
        elif f <= F_P2:
            puck[i], owner[i], face[i] = pose_o[i]['P'], 'oliver', pose_o[i]['n']
        elif f < F_TRAP:
            s = (f - F_P2) / T2
            puck[i], owner[i] = hermite(P_rel2, d2 * v02 * T2, trap, v_chin * T2, s), 'pass2'
        elif f <= F_SLID:
            puck[i], owner[i] = None, 'piper'                    # under her chin: set once she is keyed
        elif f < fs3:
            puck[i], owner[i] = REST1.copy(), 'rest'
        elif f <= F_P3:
            puck[i], owner[i], face[i] = pose_g[i]['P'] if f > fs3 else REST1.copy(), 'nala3', d3
        else:
            tau = min(warp(f) - F_P3, T3)
            puck[i], owner[i] = P_rel3 + d3 * (v03 * tau - 0.5 * acc3 * tau * tau), 'pass3'

    for i in range(F_TRAP - 1, F_SLID):
        puck[i] = chin_at(i).copy()

    # ---- Piper's body, keyed for real (she watches the present until she has it, then the camera; Nala as she
    # lines up; the present as it goes; head tilt; sneeze)
    look_c = []
    for i in range(n):
        f = i + 1
        if f < F_P2 - 4:
            tgt = po[i] if f > F_P1 + 4 else pg[i]
        elif f <= F_SLID + 4:
            tgt = puck[i] if puck[i] is not None else chin_at(i) + fwd_of(hc[i]) * 0.3
        elif f < F_LINE0 + 6:
            tgt = cam_look(f)
        elif f <= F_P3 + 2:
            tgt = pg[i]
        else:
            tgt = puck[i]
        look_c.append(dh.look_yaw(hc[i], pc[i], tgt, 0.8) * (0.0 if F_DIVE + 2 <= f <= F_UP - 2 else 1.0))
    look_c = bh.gaussian(look_c, 1.5)
    for i in range(n):
        f = i + 1
        dhr = (hc[min(i + 1, n - 1)] - hc[max(i - 1, 0)]) * 0.5
        ex = {'look': look_c[i], 'tilt': tilt_curve(f, F_TILT[0], TILT_C),
              'flare': 0.4 * smooth(F_SPOT - 3, F_SPOT + 3, f) * (1 - smooth(F_SPOT + 14, F_SPOT + 30, f))}
        if F_DIVE <= f <= F_UP:
            chi_slide(chi, f, pc[i], hc[i], (f - F_DIVE) / (F_UP - F_DIVE), look_c[i])
        else:
            v = vel(pc, i)
            scramble = smooth(F_P2 - 4, F_P2 + 2, f) * (1 - smooth(F_DIVE - 1, F_DIVE, f))
            chi_pose(chi, f, pc[i], hc[i], dhr, v.length * FPS * (1 + 0.6 * scramble), ex, scramble)

    # ---- now the real looks for Nala and Oliver (the present, the camera, Piper's sneeze), re-keyed
    def look_g(i):
        f = i + 1
        if f <= F_P1 + 6:
            return dh.look_yaw(hg[i], pg[i], po[i], 0.7) * smooth(F_P1 - 14, F_P1 - 4, f)
        if f < F_SPOT - 4:
            return dh.look_yaw(hg[i], pg[i], puck[i] if puck[i] is not None else pc[i], 0.8)
        if F_SNEEZE - 3 <= f <= F_SNEEZE + 10:
            return dh.look_yaw(hg[i], pg[i], pc[i], 0.8)
        if F_LINE0 <= f < F_NOD - 4 or f > F_P3 + 1:
            return dh.look_yaw(hg[i], pg[i], puck[i] if puck[i] is not None else REST1, 0.8)
        return dh.look_yaw(hg[i], pg[i], cam_look(f), 0.8)

    def look_o(i):
        f = i + 1
        if f < F_R1 + 4:
            return dh.look_yaw(ho[i], po[i], pg[i], 0.6) * smooth(F_P1 - 10, F_R1 - 4, f)
        if f < F_SPOT - 4:
            return dh.look_yaw(ho[i], po[i], puck[i] if puck[i] is not None else pc[i], 0.8)
        if F_SNEEZE - 2 <= f <= F_SNEEZE + 11:
            return dh.look_yaw(ho[i], po[i], pc[i], 0.8)
        if f > F_P3 + 1:
            return dh.look_yaw(ho[i], po[i], puck[i], 0.8)
        return dh.look_yaw(ho[i], po[i], cam_look(f), 0.8)

    lg = bh.gaussian([look_g(i) for i in range(n)], 1.5)
    lo_ = bh.gaussian([look_o(i) for i in range(n)], 1.5)
    def excited(f):                              # tails go: when they spot the camera, after the blep, as it goes
        return F_SPOT <= f <= F_SPOT + 34 or F_BLEP <= f <= F_BLEP + 14 or f >= F_P3 + 4

    for i in range(n):
        f = i + 1
        flinch = -0.10 * smooth(F_SNEEZE, F_SNEEZE + 2, f) * (1 - smooth(F_SNEEZE + 3, F_SNEEZE + 9, f))
        pel_g[i] = body_g(i, lg[i], {'nod_add': flinch})
        pel_o[i] = body_o(i, lo_[i])
        if excited(f):
            dh.tail_keys(gd, f, 0.85, 4.0)
            dh.tail_keys(ol, f, 0.85, 4.6)

    # ---- key the sticks and the paws (the stick poses were solved against the first-pass pelvis; the looks only
    # moved the neck, so the pelvis is unchanged)
    tg, to = dh.StickTrack(gd), dh.StickTrack(ol)
    for i in range(n):
        f = i + 1
        pose_g[i]['q'] = tg.put(f, pose_g[i]['G'], pose_g[i]['q'])
        hands_on(gd, f, pel_g[i], pose_g[i]['G'], pose_g[i]['q'], ((F_P1, F_P1 + 14), (F_P3, F_P3 + 14)))
        pose_o[i]['q'] = to.put(f, pose_o[i]['G'], pose_o[i]['q'])
        hands_on(ol, f, pel_o[i], pose_o[i]['G'], pose_o[i]['q'], ((F_P2, F_P2 + 14),))

    # ---- the present's yaw: flush with the blade that holds it (a square box: any quarter turn), a quarter turn of
    # spin on each pass, turning with Piper while she has it, and on the last pass turning to the yaw the ending
    # needs (its band toward the far side, so the last shot looks down on it the right way up)
    yaws = []
    g = ang(face[0])
    g_rel = None
    for i in range(n):
        f = i + 1
        o = owner[i]
        if face[i] is not None and o in ('nala', 'oliver', 'nala3'):
            a = ang(face[i])
            g = a + round((g - a) / (math.pi / 2)) * (math.pi / 2)
        elif o == 'pass1':
            tau = f - F_P1
            g = g_rel + (math.pi / 2) * (v01 * tau - 0.5 * acc1 * tau * tau) / L1
        elif o == 'pass2':
            s = (f - F_P2) / T2
            g = g_rel - (math.pi / 2) * s * (2 - s)
        elif o == 'piper':
            g = g_rel + (hc[i] - hc[F_TRAP - 1]) * smooth(F_TRAP, F_TRAP + 4, f)
        yaws.append(g)
        if f in (F_P1, F_P2, F_TRAP - 1):
            g_rel = g
    # Nala's blade squares the resting present up to the pass line as it arrives behind it
    g_rest = yaws[F_SLID - 1]
    g_al = ang(d3) + round((g_rest - ang(d3)) / (math.pi / 2)) * (math.pi / 2)
    for i in range(F_LINE[1] - 5, F_P3):
        yaws[i] = lerp(g_rest, g_al, smoother(F_LINE[1] - 5, F_LINE[1] + 1, i + 1))
    # last pass: from the yaw at release to the end yaw (0 + 2 pi k, the nearest at least a quarter turn away)
    g_rel3 = yaws[F_P3 - 1]
    cands = [2 * math.pi * k for k in range(-3, 4)]
    end_yaw = min(cands, key=lambda c: abs(abs(c - g_rel3) - math.pi * 0.75))
    for i in range(F_P3, n):
        f = i + 1
        u = clamp((warp(f) - F_P3) / T3)
        yaws[i] = g_rel3 + (end_yaw - g_rel3) * smoother(0.0, 1.0, ease_out(u))

    gift_pos = []
    zc = gift_info['zc']
    for i in range(n):
        f = i + 1
        p = puck[i]
        pos = Vector((p.x, p.y, zc))
        y2 = yaws[i] * 0.5
        gift.location = pos
        gift.rotation_quaternion = Quaternion((math.cos(y2), 0.0, 0.0, math.sin(y2)))
        key(gift, f, 'location', 'rotation_quaternion')
        gift_pos.append(pos.copy())
    if VERIFY:
        print('[verify] pass1 L %.3f v0 %.3f m/f arr %.3f; pass2 L %.3f v0 %.3f; pass3 L %.3f v0 %.3f T %.1f' %
              (L1, v01, v_arr1, L2, v02, L3, v03, T3), flush=True)
        print('[verify] REST1', tuple(round(c, 3) for c in REST1), 'lineup', tuple(round(c, 3) for c in LINEUP),
              'end yaw', round(end_yaw, 3), flush=True)
        for f in (1, 30, 62, 74, 94, 101, 110, 119, 134, 150, 214, 228, 238, 250, 266, 276, 300):
            i = f - 1
            print(f'[verify] f{f} G({pg[i].x:.2f},{pg[i].y:.2f}) O({po[i].x:.2f},{po[i].y:.2f}) '
                  f'P({pc[i].x:.2f},{pc[i].y:.2f}) present({puck[i].x:.3f},{puck[i].y:.3f}) {owner[i]} '
                  f'err_g {pose_g[i]["err"]:.3f} err_o {pose_o[i]["err"]:.3f}', flush=True)
    return dict(pg=pg, po=po, pc=pc, hg=hg, ho=ho, hc=hc, gift_pos=gift_pos, puck=puck, yaws=yaws, rest1=REST1,
                d3=d3)


def animate_faces(gd, ol, chi):
    lin_keys_all, blink = dh.lin_keys_all, dh.blink
    LO, LW, CL = dh.LID_OPEN, dh.LID_WIDE, dh.CHI_LID
    sp = F_SPOT
    lin_keys_all(gd.lids, [(1, LO)] + blink(22) + blink(70) + blink(118) +
                 [(sp - 1, LO), (sp + 2, LW), (sp + 16, LW), (sp + 20, LO)] + blink(186) +
                 [(F_SNEEZE - 1, LO), (F_SNEEZE + 0.5, dh.LID_SHUT), (F_SNEEZE + 3, LO)] + blink(222) +
                 [(F_P3 + 2, LO), (F_P3 + 5, LW), (F_END, LW)])
    lin_keys_all(ol.lids, [(1, LO)] + blink(34) + blink(88) + blink(128) +
                 [(sp, LO), (sp + 3, LW), (sp + 17, LW), (sp + 21, LO)] + blink(192) +
                 [(F_SNEEZE - 1, LO), (F_SNEEZE + 0.6, dh.LID_SHUT), (F_SNEEZE + 3.5, LO)] + blink(226) +
                 [(F_P3 + 3, LO), (F_P3 + 6, LW), (F_END, LW)])
    keys = [(1, CL)] + blink(46, CL) + [(F_P2 - 2, CL), (F_P2 + 1, LW), (F_UP + 2, LW), (F_UP + 6, CL)] + \
        [(sp - 2, CL), (sp + 1, LW), (sp + 16, LW), (sp + 20, CL)]
    if SN is not None:
        # the sneeze owns her lids from F_SNEEZE - 9 to F_SNEEZE + 11; after it, bright and wide open again (the old
        # pleased half-closed look read as droopy on her face), with one blink
        w0, w1 = SN.window
        keys = [k for k in keys if not (w0 <= k[0] <= w1)]
        keys += [(F_CROSS[0] - 1, CL), (w0 - 1, CL)] + list(SN.lid_keys) + [(w1 + 3, CL)] + blink(240, CL) + \
            [(F_END, CL)]
    else:
        keys += [(F_SNEEZE - 6, CL), (F_SNEEZE - 1, dh.LID_SHUT), (F_SNEEZE + 4, dh.LID_SHUT),
                 (F_SNEEZE + 8, CL), (F_END, CL)]
    lin_keys_all(chi.lids, sorted(keys))
    if chi.blep is not None:
        if cute is not None:
            cute.blep_keys(chi, F_BLEP)
        else:
            dh.lin_keys(chi.blep, 'scale', [(1, bh.ZERO), (F_BLEP - 0.5, bh.ZERO), (F_BLEP + 2, (1.1, 1.1, 1.25)),
                                            (F_BLEP + 3.5, bh.ONE), (F_END, bh.ONE)])
    if cute is not None:
        cute.cross_eyes(chi, cute.cross_keys(F_CROSS[0], F_CROSS[1]), inward=math.radians(15.0),
                        down=math.radians(11.0))      # gentler than cute.py's 21 / 13 deg: a peek at the flake


# ----------------------------------------------------------------------------------------------- camera
T_OFF = Vector((0.0, 0.08, 0.035))      # where the camera aims past the present as it comes in
# lens per beat: establishing, chase, group, Piper's moment (r8: wider, head to skates, not a tight face shot), act 5
CAM_L = dict(lens=(28.0, 33.0, 34.0, 38.0, 30.0), fstop=3.2)
CAM_P = dict(lens=(20.0, 24.0, 21.0, 30.0, 22.0), fstop=2.8)


def look_quat(C, T, up=Vector((0, 0, 1))):
    F = (T - C).normalized()
    R = F.cross(up).normalized()
    U = R.cross(F).normalized()
    return Matrix((R, U, -F)).transposed().to_quaternion()


def build_camera(plan, gift, gift_info):
    cfg = CAM_P if bh.PORTRAIT else CAM_L
    cam_data = bpy.data.cameras.new('Cam')
    cam = bh.link_obj(bpy.data.objects.new('Cam', cam_data))
    bpy.context.scene.camera = cam
    cam_data.sensor_width = 36.0
    cam_data.sensor_fit = 'AUTO'
    cam_data.clip_start = 0.002
    cam_data.clip_end = 300
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_blades = 0
    cam.rotation_mode = 'QUATERNION'
    n = F_END
    pg, po, pc, gp = plan['pg'], plan['po'], plan['pc'], plan['gift_pos']

    def action(f):
        i = f - 1
        c = (pg[i] + po[i] + pc[i] + 2 * xy(gp[i])) / 5.0
        return Vector((c.x, c.y, 0.22))

    L = cfg['lens']
    P = bh.PORTRAIT
    piper_head = Vector((pc[F_SNEEZE - 1].x, pc[F_SNEEZE - 1].y, 0.215))
    group = Vector((-0.20 if P else -0.16, 2.03, 0.44 if P else 0.25))

    def chase(f, dist, z, side=0.0):
        a = action(f)
        return Vector((a.x * 0.6 + side, a.y - dist, z - (0.04 if P else 0.0))), a + Vector((0.0, 0.0, 0.24 if P else 0.0))

    keys = [(1, Vector((0.0, -1.30, 1.00 if P else 0.95)), Vector((0.0, 7.5, 2.6 if P else 2.1)), L[0])]
    for f, dist, z in ((44, 2.9, 0.46), (62, 2.3, 0.36), (84, 1.95, 0.31), (104, 1.70, 0.28), (124, 1.55, 0.27)):
        C, T = chase(f, dist, z)
        keys.append((f, C, T, L[1] if f < 124 else L[2]))
    keys += [
        (150, Vector((group.x + 0.02, 0.50, 0.24 if P else 0.27)), group, L[2]),
        (166, Vector((group.x + 0.02, 0.60, 0.24 if P else 0.26)), group, L[2]),
        (174, Vector((group.x + 0.12, 0.80, 0.25)), piper_head, lerp(L[2], L[3], 0.4)),   # pan to Piper,
        (184, Vector((CLOSE_XY.x, CLOSE_XY.y, 0.22)), piper_head, L[3]),                     # then push in
        (210, Vector((CLOSE_XY.x, CLOSE_XY.y + 0.03, 0.215)), piper_head, L[3]),
        (226, Vector((REST2.x, REST2.y - 0.14, 0.10)),
         Vector((plan['rest1'].x - 0.10, plan['rest1'].y + 0.14, 0.16 if P else 0.11)), L[4]),
        (246, Vector((REST2.x - 0.01, REST2.y - 0.26, 0.08)), gp[245] + T_OFF, L[4]),
    ]
    end_f = F_CRANE[1]
    bpy.context.scene.frame_set(end_f)
    gift_m = gift.matrix_world.copy()
    if ending is not None:
        e_loc, e_q, e_lens = ending.end_camera(gift_m, bh.PORTRAIT)
    else:
        e_loc = gift_m.translation + Vector((0.0, 0.0, 0.16 if bh.PORTRAIT else 0.13))
        e_q = Quaternion((1, 0, 0), 0.0)        # straight down, frame up = +y
        e_lens = 35.0
    pre = keys[-1]
    top_z = gift_info['zc'] + gift_info['size'][2] / 2
    T_end = Vector((e_loc.x, e_loc.y, top_z))           # the end camera looks straight down at this point
    end_focus = ending.end_focus_distance(bh.PORTRAIT) if ending is not None else e_loc.z - top_z
    end_fstop = ending.END_FSTOP if ending is not None else 22.0
    for i in range(n):
        f = i + 1
        if f <= pre[0]:
            C = catmull3([(k[0], k[1]) for k in keys], f)
            T = catmull3([(k[0], k[2]) for k in keys], f)
            lens = catmull1([(k[0], k[3]) for k in keys], f)
            q = look_quat(C, T)
        else:
            # follow the present in, then rise over it (up first, then forward) into the end framing, aimed at it
            # all the way, the frame's up turning from the sky to the far side of the present (the page's top),
            # the lens easing to the end lens (log scale, so the push in reads evenly)
            g = gp[i]
            C_follow = Vector((pre[1].x, pre[1].y, pre[1].z))
            w = smoother(F_CRANE[0], F_CRANE[1], f)
            up_w = smoother(F_CRANE[0], F_CRANE[0] + 0.6 * (F_CRANE[1] - F_CRANE[0]), f)
            C = C_follow.lerp(e_loc, w)
            C.z = lerp(C_follow.z, e_loc.z, up_w)
            T = (g + T_OFF).lerp(T_end, smoother(F_CRANE[0], F_CRANE[1] - 3, f))
            up = Vector((0.0, math.sin(0.5 * math.pi * w), math.cos(0.5 * math.pi * w)))
            q = look_quat(C, T, up)
            if f >= F_CRANE[1]:
                C, q = e_loc.copy(), e_q.copy()
            else:
                q = q.slerp(e_q, smoother(F_CRANE[1] - 6, F_CRANE[1], f))
            lens = math.exp(lerp(math.log(pre[3]), math.log(e_lens), w))
        cam.location = C
        cam.rotation_quaternion = q
        cam_data.lens = lens
        key(cam, f, 'location', 'rotation_quaternion')
        cam_data.keyframe_insert('lens', frame=f)
        # focus: the subject at the centre of the frame, held on the present from the last pass on
        Fv = q @ Vector((0, 0, -1))
        if f < 140:
            subj = action(f)
        elif f < 178:
            subj = group
        elif f < 214:
            subj = piper_head
        elif f < F_P3:
            subj = Vector((pg[i].x, pg[i].y, 0.30)).lerp(gp[i], smooth(F_P3 - 12, F_P3 - 2, f))
        else:
            subj = gp[i] + Vector((0, 0, gift_info['size'][2] / 2))
        dist = max((subj - C).dot(Fv), 0.03)
        if f >= F_CRANE[1] - 2:
            dist = end_focus
        cam_data.dof.focus_distance = dist
        cam_data.dof.aperture_fstop = math.exp(lerp(math.log(cfg['fstop']), math.log(end_fstop),
                                                    smooth(F_CRANE[0] + 4, F_CRANE[1] - 2, f)))
        cam_data.dof.keyframe_insert('focus_distance', frame=f)
        cam_data.dof.keyframe_insert('aperture_fstop', frame=f)
    return cam


def catmull3(keys, f):
    xs = bh.catmull([(k, v.x, v.y) for k, v in keys], f)
    zs = bh.catmull([(k, v.z, 0.0) for k, v in keys], f)
    return Vector((xs.x, xs.y, zs.x))


def catmull1(keys, f):
    return bh.catmull([(k, v, 0.0) for k, v in keys], f).x


# ----------------------------------------------------------------------------------------------- lights and fx
def build_lights():
    """bear_hockey's rig without its EndLight (the ending's colours are measured under exactly this), the moon kept
    out of the ice's reflections, the warm lights coming up with the string lights."""
    lights = [bh.area_light('Key', (1.9, -0.7, 2.5), (0, 1.4, 0.3), 140.0, (1.0, 0.80, 0.60), 1.4),
              bh.area_light('Fill', (-2.4, -0.9, 1.3), (0, 1.4, 0.3), 40.0, (0.70, 0.82, 1.0), 2.2),
              bh.area_light('Kicker', (-1.2, 3.6, 0.9), (0, 1.2, 0.3), 70.0, (0.62, 0.74, 1.0), 1.5),
              bh.area_light('Rim', (1.5, 3.6, 1.0), (0.1, 1.7, 0.35), float(A.get('rim', '95')), (1.0, 0.70, 0.42),
                            1.2)]
    sd = bpy.data.lights.new('Moon', 'SUN')
    sd.energy = 1.1
    sd.color = (0.62, 0.74, 1.0)
    sd.angle = math.radians(1.5)
    sun = bh.link_obj(bpy.data.objects.new('Moon', sd))
    sun.rotation_euler = (math.radians(-62), math.radians(14), 0)
    sun.visible_glossy = False            # it lights the scene but leaves no glare on the ice (low cameras)
    if cute is not None:
        cute.glow_up(*F_LIGHTS)
    return lights


def build_end_light(gift):
    """The ending's soft light over the present where it rests, faded in over the crane."""
    if ending is None:
        return
    bpy.context.scene.frame_set(F_CRANE[1])
    el = ending.end_light(gift.matrix_world.copy(), bh.PORTRAIT)
    for f, e in ((1, 0.0), (F_CRANE[0], 0.0), (F_CRANE[1] - 2, ending.END_ENERGY), (F_END, ending.END_ENERGY)):
        el.data.energy = e
        el.data.keyframe_insert('energy', frame=f)


def ease_bloom():
    """The page's kraft needs a bright radiance through AgX, which the film's bloom (threshold 1) would halo; the
    threshold rises to 8 over the crane."""
    ng = bpy.context.scene.compositing_node_group
    gl = next((nd for nd in ng.nodes if nd.bl_idname == 'CompositorNodeGlare'), None)
    if gl is None or ending is None:
        return
    thr = gl.inputs['Threshold']
    for f, v in ((1, 1.0), (F_CRANE[0], 1.0), (F_CRANE[1] - 2, 8.0), (F_END, 8.0)):
        thr.default_value = v
        thr.keyframe_insert('default_value', frame=f)


def build_fx(M, plan):
    snow_mod, snow_id = bh.build_snowfall(M)
    snow_in = getattr(snow_mod.properties.inputs, snow_id)
    sprays = []
    for f0, pos in ((F_STOP_G, plan['pg'][F_STOP_G - 1]), (F_STOP_O, plan['po'][F_STOP_O - 1]),
                    (F_DIVE + 2, plan['pc'][F_DIVE + 1])):
        ob, mod, sid = bh.build_spray(M, None)
        ob.location = (pos.x + 0.02, pos.y - 0.04, 0.01)
        sprays.append((f0, getattr(mod.properties.inputs, sid)))
    for f in range(1, F_END + 1):
        snow_in.value = 4.0 + warp(f) / FPS
        snow_in.keyframe_insert('value', frame=f)
        for f0, inp in sprays:
            inp.value = (warp(f) - (f0 - 3)) / FPS if f >= f0 - 3 else -1.0
            inp.keyframe_insert('value', frame=f)


def build_present(M):
    if ending is not None:
        info = ending.build_present(M, bh.PORTRAIT)
        W, D, H = info['size']
        info['zc'] = H / 2 + ending.BAND_T             # it rests on the band that runs under it
        dh.PUCK_OFF = info['puck_off']
        dh.Z_PUCK = info['zc']
        return info['gift'], info
    g = bh.build_gift(M)
    return g, dict(gift=g, size=(0.09, 0.09, 0.045), zc=dh.Z_PUCK)


# ----------------------------------------------------------------------------------------------- main
# ----------------------------------------------------------------------------------------------- catchlights
# The commercial look: every cornea gets two soft highlights, as if a light sat just above and left of the lens (and a
# small one low right), so the eyes sparkle whichever way a dog faces the camera. Built from the direction back to the
# camera and world up (no shot with dogs in it looks straight down), for camera rays only, so nothing else is lit.
SPARKLE = ((0.46, -0.34, 13.0, 7.0, 1.0),        # (up, right, outer deg, inner deg, weight), in reflection space
           (-0.24, 0.30, 5.0, 2.4, 0.6))
SPARKLE_GAIN = 7.0


def add_catchlights():
    done = []
    for m in bpy.data.materials:
        if not m.use_nodes or 'cornea' not in m.name.lower():
            continue
        nt = m.node_tree
        outs = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL']
        out = next((n for n in outs if n.is_active_output), outs[0] if outs else None)
        if out is None or not out.inputs['Surface'].is_linked:
            continue
        src = out.inputs['Surface'].links[0].from_socket
        new, link = nt.nodes.new, nt.links.new

        def vm(op, a, b=None, scale=None):
            n = new('ShaderNodeVectorMath')
            n.operation = op
            for i, s in enumerate((a, b)):
                if s is None:
                    continue
                if isinstance(s, tuple):
                    n.inputs[i].default_value = s
                else:
                    link(s, n.inputs[i])
            if scale is not None:
                if isinstance(scale, float):
                    n.inputs['Scale'].default_value = scale
                else:
                    link(scale, n.inputs['Scale'])
            return n.outputs['Value'] if op == 'DOT_PRODUCT' else n.outputs['Vector']

        def fm(op, a, b):
            n = new('ShaderNodeMath')
            n.operation = op
            for i, s in enumerate((a, b)):
                if isinstance(s, float):
                    n.inputs[i].default_value = s
                else:
                    link(s, n.inputs[i])
            return n.outputs[0]

        geo = new('ShaderNodeNewGeometry')
        N, I = geo.outputs['Normal'], geo.outputs['Incoming']           # I: toward the camera
        R = vm('SUBTRACT', vm('SCALE', N, scale=fm('MULTIPLY', vm('DOT_PRODUCT', N, I), 2.0)), I)
        up = (0.0, 0.0, 1.0)
        U = vm('NORMALIZE', vm('SUBTRACT', up, vm('SCALE', I, scale=vm('DOT_PRODUCT', I, up))))
        RT = vm('NORMALIZE', vm('CROSS_PRODUCT', up, I))                  # the camera's right, seen from the eye
        total = None
        for a, b, outer, inner, w in SPARKLE:
            L = vm('NORMALIZE', vm('ADD', vm('ADD', I, vm('SCALE', U, scale=a)), vm('SCALE', RT, scale=b)))
            mr = new('ShaderNodeMapRange')
            mr.interpolation_type = 'SMOOTHSTEP'
            mr.inputs['From Min'].default_value = math.cos(math.radians(outer))
            mr.inputs['From Max'].default_value = math.cos(math.radians(inner))
            mr.inputs['To Max'].default_value = w
            link(vm('DOT_PRODUCT', R, L), mr.inputs['Value'])
            total = mr.outputs['Result'] if total is None else fm('ADD', total, mr.outputs['Result'])
        cam = new('ShaderNodeLightPath').outputs['Is Camera Ray']
        em = new('ShaderNodeEmission')
        em.inputs['Color'].default_value = (1.0, 0.97, 0.92, 1.0)
        link(fm('MULTIPLY', fm('MULTIPLY', total, cam), SPARKLE_GAIN), em.inputs['Strength'])
        add = new('ShaderNodeAddShader')
        link(src, add.inputs[0])
        link(em.outputs[0], add.inputs[1])
        link(add.outputs[0], out.inputs['Surface'])
        done.append(m.name)
    print(f'[dd] catchlights in {done}', flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M = bh.make_materials()
    dh.dog_materials(M)
    bh.build_environment(M)
    gd = dh.build_dog('Goldie', 'gold', M, dh.head_builder('gold'))
    ol = dh.build_dog('Oliver', 'oliver', M, dh.head_builder('oliver'))
    chi = dh.build_dog('Chi', 'chi', M, dh.head_builder('chi'))
    if A.get('collide', '1') == '1':
        for d in (gd, ol):
            dh.collide_ear_hair(d)
    if A.get('sparkle', '1') == '1':
        add_catchlights()
    gift, gift_info = build_present(M)
    global SN
    if cute is not None:                 # before Piper's frames: the sneeze's offsets and lids, and the snowflake
        cute.lights_on(M, *F_LIGHTS, order='center_out' if bh.PORTRAIT else 'left_to_right')
        SN = cute.sneeze(chi, F_SNEEZE)
        cute.snowflake(M, chi, F_FLAKE[0], F_FLAKE[1], F_SNEEZE + 1)
    plan = animate(gd, ol, chi, gift, gift_info)
    animate_faces(gd, ol, chi)
    if ending is not None:               # the tag flips over on the glide, its face turned to the camera in front
        ending.tag_flip_keys(gift_info, F_FLIP[0], F_FLIP[1], twist=math.radians(-60))
    build_camera(plan, gift, gift_info)
    build_lights()
    build_end_light(gift)
    build_fx(M, plan)
    if cute is not None:                 # last, after every key on Piper: the flake's ride and the sneeze puff
        cute.finalize(chi)
    bh.setup_render()
    ease_bloom()
    sc = bpy.context.scene
    if 'fur_kit' in sys.modules:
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
        print(f'[dd] wrote frame {f}', flush=True)


if __name__ == '__main__':
    main()
