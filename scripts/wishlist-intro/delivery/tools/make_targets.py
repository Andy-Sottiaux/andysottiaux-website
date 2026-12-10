"""Colour targets for the end frame, in scene-linear Rec.709: the radiance each page colour needs so that Blender's
AgX view shows exactly that colour. Also writes the name tag's face texture as scene-linear radiance (EXR), so the
tag material can use it as albedo = radiance / irradiance. Run with Blender's own Python (it has numpy and
OpenImageIO), from this folder:

    <blender>/5.2/python/bin/python3.13 make_targets.py ../page ../tex
"""
import json
import os
import sys

import numpy as np
import OpenImageIO as oiio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agx  # noqa: E402

page_dir, tex_dir = sys.argv[1], sys.argv[2]
os.makedirs(tex_dir, exist_ok=True)


def lin(c):
    t = agx.hexrgb(c) if isinstance(c, str) else np.asarray(c, float) / 255
    x, res = agx.Finv(t)
    return [round(float(v), 5) for v in x[0]], round(float(res[0]) * 255, 2)


out = {}
for name, c in {'pine': '#143d2c', 'paper_top_p': (32, 70, 51), 'paper_above_p': (37, 74, 55),
                'paper_top_l': (26, 65, 47), 'paper_above_l': (30, 69, 50), 'sparkle': (59, 84, 52),
                'kraft': (212, 186, 147), 'kraft_css': '#dcc29a', 'ink': '#2b1c10', 'bow_med': (153, 31, 39),
                'satin_b3': '#b3242f', 'knot': '#a51f2a', 'twine_cream': '#f4ece0', 'twine_red': '#b3242f',
                'ring': '#c4a16c'}.items():
    out[name] = lin(c)

# the band: the page's CSS gradient, interpolated in sRGB as the browser does, sampled at 17 stops
stops = [(0.0, '#7d141d'), (0.22, '#b3242f'), (0.46, '#d9444e'), (0.58, '#c02f3a'), (0.80, '#9b1c27'), (1.0, '#6f1018')]
band = []
for t in np.linspace(0, 1, 17):
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t0 <= t <= t1 + 1e-9:
            u = (t - t0) / (t1 - t0)
            c = (1 - u) * agx.hexrgb(c0) + u * agx.hexrgb(c1)
            break
    x, res = agx.Finv(c)
    band.append([round(float(t), 4)] + [round(float(v), 5) for v in x[0]])
out['band_stops'] = band

# the page's top glow, radial-gradient(70rem 36rem at 50% -8rem, rgba(255,236,190,0.12), transparent 70%), over the
# pine and over the sparkles (20 % #d9ad55 on pine): radiance for f = alpha / 0.12 in 0..1
pine_d = agx.hexrgb('#143d2c')
spark_d = 0.8 * pine_d + 0.2 * agx.hexrgb('#d9ad55')
glow_d = np.array([255, 236, 190]) / 255.0
for name, base in (('glow_pine', pine_d), ('glow_sparkle', spark_d)):
    rows = []
    for f in np.linspace(0, 1, 9):
        a = 0.12 * f
        x, res = agx.Finv(base * (1 - a) + glow_d * a)
        rows.append([round(float(f), 4)] + [round(float(v), 5) for v in x[0]])
    out[name] = rows

# the name tag's face, as radiance: invert AgX per pixel (unique colours), keep the page's alpha
for aspect in ('portrait', 'landscape'):
    src = oiio.ImageBuf(os.path.join(page_dir, f'tag_{aspect}.png'))
    a = src.get_pixels(oiio.FLOAT)              # H x W x 4, 0..1, sRGB-encoded colour, straight alpha
    h, w = a.shape[:2]
    alpha = a[..., 3].copy()
    # the element is 246.89 / 306.83 CSS px tall: the last row is a partial pixel, make it solid
    last = np.nonzero(alpha.max(axis=1) > 0.2)[0].max()
    alpha[last] = np.where(alpha[last - 1] > 0.5, 1.0, alpha[last])
    rgb = a[..., :3].copy()
    # bleed colour into the transparent pixels (hole, clipped corners) so filtering never pulls in black
    known = alpha > 0.98
    for _ in range(40):
        if known.all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros(alpha.shape)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            sk = np.roll(np.roll(known, dy, 0), dx, 1)
            sc = np.roll(np.roll(rgb, dy, 0), dx, 1)
            acc += sc * sk[..., None]
            cnt += sk
        new = (~known) & (cnt > 0)
        rgb[new] = acc[new] / cnt[new][:, None]
        known = known | new
    q = np.round(rgb * 255).astype(np.int32)
    key = (q[..., 0] << 16) | (q[..., 1] << 8) | q[..., 2]
    uniq, inv = np.unique(key.ravel(), return_inverse=True)
    cols = np.stack([(uniq >> 16) & 255, (uniq >> 8) & 255, uniq & 255], 1) / 255.0
    x, res = agx.Finv(cols)
    print(aspect, 'unique colours', len(uniq), 'max residual /255', round(float(res.max()) * 255, 2),
          'radiance max', np.round(x.max(axis=0), 3))
    L = x[inv].reshape(h, w, 3).astype(np.float32)
    spec = oiio.ImageSpec(w, h, 3, oiio.HALF)
    spec.attribute('compression', 'zip')
    buf = oiio.ImageBuf(spec)
    buf.set_pixels(oiio.ROI(), L)
    buf.write(os.path.join(tex_dir, f'tag_{aspect}_radiance.exr'))
    aspec = oiio.ImageSpec(w, h, 1, oiio.UINT8)
    abuf = oiio.ImageBuf(aspec)
    abuf.set_pixels(oiio.ROI(), alpha[..., None].astype(np.float32))
    abuf.write(os.path.join(tex_dir, f'tag_{aspect}_alpha.png'))
    # the kraft body's radiance (for the plain back): median over opaque, light pixels
    body = (alpha > 0.99) & (q.sum(axis=2) > 450)
    out[f'tag_{aspect}_kraft_median_radiance'] = [round(float(v), 5) for v in np.median(L[body], axis=0)]

json.dump(out, open(os.path.join(tex_dir, 'targets.json'), 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k not in ('band_stops', 'glow_pine', 'glow_sparkle')}))
print('glow_pine', out['glow_pine'])
print('glow_sparkle', out['glow_sparkle'])
print('band', out['band_stops'])
