"""Scene-linear calibration of the end frame: region medians of the render's EXR against the radiance the page's
colours need under AgX (tex/targets.json). Prints the irradiance a white card gets (white.exr) and, per material,
target / measured, the factor to multiply that material's CAL gain by. Run with Blender's own Python:

    <blender>/5.2/python/bin/python3.13 calib.py <render_dir> <portrait|landscape> <page_dir> <tex_dir>
"""
import json
import os
import sys

import numpy as np
import OpenImageIO as oiio

rdir, aspect, page_dir, tex_dir = sys.argv[1:5]
g = json.load(open(os.path.join(page_dir, 'page_geometry.json')))
T = json.load(open(os.path.join(tex_dir, 'targets.json')))
r = g[f'{aspect}_rot0']
vw, vh = (390, 844) if aspect == 'portrait' else (1440, 900)
FW, FH = (1080, 1920) if aspect == 'portrait' else (1920, 1080)


def load(name):
    p = os.path.join(rdir, name)
    if not os.path.exists(p):
        return None
    return oiio.ImageBuf(p).get_pixels(oiio.FLOAT)[..., :3]


def mapper(img):
    h, w = img.shape[:2]
    k = w / FW                                     # render scale
    s = max(vw / FW, vh / FH)
    cx = (FW * s - vw) / 2

    def f(X, Y):
        return (X + cx) / s * k, Y / s * k
    return f


def rect(img, f, x0, y0, x1, y1):
    a0, b0 = f(x0, y0)
    a1, b1 = f(x1, y1)
    return img[int(b0):int(b1), int(a0):int(a1)].reshape(-1, 3)


def med(px):
    return np.median(px, axis=0) if len(px) else np.full(3, np.nan)


out = {}
wht = load('white.exr')
if wht is not None:
    f = mapper(wht)
    out['white'] = med(rect(wht, f, 40, 200, vw - 40, vh - 40))
    out['white_top'] = med(rect(wht, f, 40, 5, vw - 40, 60))
    out['white_bottom'] = med(rect(wht, f, 40, vh - 90, vw - 40, vh - 10))
img = load('end.exr')
if img is not None:
    f = mapper(img)
    bt, bh_ = r['ribbon']['y'], r['ribbon']['h']
    bow, tag = r['bow'], r['tag']
    if aspect == 'portrait':
        low = [(2, 430, 17, 640), (vw - 17, 430, vw - 2, 640), (60, 470, 330, 820)]
        top = [(4, bt + bh_ + 8, bow['x'] - 8, 108), (bow['x'] + bow['w'] + 8, bt + bh_ + 8, vw - 4, 108)]
    else:
        low = [(20, 520, 280, 880), (1160, 520, 1420, 880), (300, 700, 1140, 880)]
        top = [(20, bt + bh_ + 10, bow['x'] - 20, 140), (bow['x'] + bow['w'] + 20, bt + bh_ + 10, vw - 20, 140)]
    paper_low = np.concatenate([rect(img, f, *q) for q in low])
    paper_top = np.concatenate([rect(img, f, *q) for q in top])
    # paper vs sparkles: the page tile's stars land where the film's tile should put them; split by brightness
    Lp = paper_low @ np.array([0.2126, 0.7152, 0.0722])
    out['paper_low'] = med(paper_low[Lp <= np.percentile(Lp, 80)])
    out['sparkle'] = med(paper_low[Lp >= np.percentile(Lp, 99.3)])
    Lt = paper_top @ np.array([0.2126, 0.7152, 0.0722])
    out['paper_top'] = med(paper_top[Lt <= np.percentile(Lt, 80)])
    band = np.concatenate([rect(img, f, 4, bt + 3, bow['x'] - 8, bt + bh_ - 3),
                           rect(img, f, bow['x'] + bow['w'] + 8, bt + 3, vw - 4, bt + bh_ - 3)])
    out['band'] = med(band)
    # bow: red pixels in its box, off the band rows
    bx = rect(img, f, bow['x'], bow['y'], bow['x'] + bow['w'], bt)
    red = bx[(bx[:, 0] > 4 * bx[:, 1]) & (bx[:, 0] > 0.05)]
    out['bow'] = med(red)
    # the tag body (kraft) and its title ink, in the tag's middle
    tb = rect(img, f, tag['x'] + 30, tag['y'] + 55, tag['x'] + tag['w'] - 30, tag['y'] + tag['h'] - 25)
    lum = tb @ np.array([0.2126, 0.7152, 0.0722])
    out['kraft'] = med(tb[lum > np.percentile(lum, 40)])
    out['ink'] = med(tb[lum < np.percentile(lum, 1.5)])

tgt = {'paper_low': T['pine'][0], 'paper_top': T['paper_top_p' if aspect == 'portrait' else 'paper_top_l'][0],
       'sparkle': T['sparkle'][0], 'band': None, 'bow': T['bow_med'][0],
       'kraft': T[f'tag_{aspect}_kraft_median_radiance'], 'ink': T['ink'][0]}
# the band's page median (183, 41, 52) portrait / (181, 40, 51) landscape: invert here
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agx  # noqa: E402
bc = (183, 41, 52) if aspect == 'portrait' else (181, 40, 51)
tgt['band'] = list(agx.Finv(np.array(bc) / 255.0)[0][0])
print(f'== {aspect}  {rdir}')
for k, v in out.items():
    t = tgt.get(k)
    disp = np.round(agx.F(np.maximum(v, 0)) * 255, 1) if not np.isnan(v).any() else v
    line = f'{k:12s} measured {np.round(v, 5)} display {disp}'
    if t is not None:
        ratio = np.array(t) / np.maximum(v, 1e-9)
        line += f'   target {np.round(t, 5)}  ratio {np.round(ratio, 3)}'
    print(line)
