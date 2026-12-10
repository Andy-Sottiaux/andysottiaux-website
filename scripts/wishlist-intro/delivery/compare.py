"""Compare the film's last frame with the wish list page at the reference viewport.

The film plays object-fit: cover, so the frame is scaled by max(vw/W, vh/H) and centred; this crops and scales the
render to the viewport (portrait 390 x 844, landscape 1440 x 900), then measures the same features on both images
with the same code: the ribbon band's centre line, the bow's width just above the band, the kraft tag's box, the
title's ink box, and colour medians of the paper, sparkles, band, bow, kraft and ink. It writes a side-by-side
sheet, a 50 % blend sheet and a JSON of the numbers.

    python3 compare.py <render.png> <portrait|landscape> <page_dir> <out_dir>
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

VIEW = {'portrait': (390, 844), 'landscape': (1440, 900)}


def cover(film, vw, vh):
    W, H = film.size
    s = max(vw / W, vh / H)
    sw, sh = W * s, H * s
    ox, oy = (sw - vw) / 2, (sh - vh) / 2
    # crop in film pixels, then resize to the viewport (what the browser does, give or take its filter)
    box = (ox / s, oy / s, (ox + vw) / s, (oy + vh) / s)
    return film.resize((vw, vh), Image.LANCZOS, box=box)


def lum(a):
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def med(px):
    return [round(float(v), 1) for v in np.median(px.reshape(-1, 3), axis=0)] if px.size else None


def regions(aspect, g):
    """Rectangles (x0, y0, x1, y1) in viewport px, from the page geometry, for the colour medians."""
    r = g[f'{aspect}_rot0']
    vw, vh = VIEW[aspect]
    bt, bh_ = r['ribbon']['y'], r['ribbon']['h']
    bow = r['bow']
    tag = r['tag']
    out = {}
    if aspect == 'portrait':
        out['paper_top'] = [(4, bt + bh_ + 8, bow['x'] - 8, 108), (bow['x'] + bow['w'] + 8, bt + bh_ + 8, vw - 4, 108)]
        out['paper_low'] = [(2, 430, 17, 640), (vw - 17, 430, vw - 2, 640)]
    else:
        out['paper_top'] = [(20, bt + bh_ + 10, bow['x'] - 20, 140), (bow['x'] + bow['w'] + 20, bt + bh_ + 10, vw - 20, 140)]
        out['paper_low'] = [(20, 160, tag['x'] - 40, 480), (tag['x'] + tag['w'] + 40, 160, vw - 20, 480)]
    out['paper_above'] = [(4, 2, bow['x'] - 8, bt - 3), (bow['x'] + bow['w'] + 8, 2, vw - 4, bt - 3)]
    out['band'] = [(4, bt + 3, bow['x'] - 8, bt + bh_ - 3), (bow['x'] + bow['w'] + 8, bt + 3, vw - 4, bt + bh_ - 3)]
    out['bow_box'] = [(bow['x'], bow['y'], bow['x'] + bow['w'], bow['y'] + bow['h'])]
    return out


def crop(a, rects):
    parts = []
    for x0, y0, x1, y1 in rects:
        parts.append(a[int(round(y0)):int(round(y1)), int(round(x0)):int(round(x1))].reshape(-1, 3))
    return np.concatenate(parts) if parts else np.zeros((0, 3))


def red_mask(a):
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    return (R > 70) & (R > 1.7 * G) & (R > 1.35 * B)


def kraft_mask(a):
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    return (R > 120) & (R >= G) & (G > B) & (R - B > 30) & (R < 255) & (G > 0.72 * R) & (B > 0.5 * R)


def pine_mask(a):
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    return (G > R + 15) & (lum(a) < 110)


def measure(img, aspect, g, open_mask=None):
    a = np.asarray(img.convert('RGB')).astype(float)
    vw, vh = VIEW[aspect]
    r = g[f'{aspect}_rot0']
    bt, bh_ = r['ribbon']['y'], r['ribbon']['h']
    bow = r['bow']
    tag = r['tag']
    lead_top = r['lead']['y']
    m = {}
    rg = regions(aspect, g)
    for k in ('paper_top', 'paper_low', 'paper_above', 'band'):
        m[f'med_{k}'] = med(crop(a, rg[k]))
    # sparkles: the page tiles its sparkle SVG every 168 px from the page's top-left corner; take the cores of the
    # three big four-point stars wherever they fall on open paper (the page draws them 20 % gold over pine)
    paper = np.concatenate([crop(a, rg['paper_top']), crop(a, rg['paper_low'])])
    m['med_paper_all'] = med(paper)
    if open_mask is None:
        open_mask = pine_mask(a)
    core, offs = [], []
    Lall = lum(a)
    for i in range(0, vw // 168 + 2):
        for j in range(0, vh // 168 + 2):
            for sx, sy in ((30, 30), (118, 80), (64, 128)):
                cx, cy = sx + 168 * i, sy + 168 * j
                if not (14 <= cx < vw - 14 and 14 <= cy < vh - 14) or not open_mask[cy - 13:cy + 14, cx - 13:cx + 14].all():
                    continue
                core.append(a[cy - 1:cy + 2, cx - 1:cx + 2].reshape(-1, 3))
                win = Lall[cy - 13:cy + 14, cx - 13:cx + 14]
                wgt = np.clip(win - np.percentile(win, 50) - 6, 0, None)
                if wgt.sum() > 0:
                    yy, xx = np.mgrid[-13:14, -13:14]
                    offs.append((float((wgt * xx).sum() / wgt.sum()), float((wgt * yy).sum() / wgt.sum())))
    if core:
        m['med_sparkle'] = med(np.concatenate(core))
        if offs:
            m['sparkle_centroid_offset'] = [round(float(np.median([o[0] for o in offs])), 2),
                                            round(float(np.median([o[1] for o in offs])), 2)]
        m['sparkle_n'] = len(core)
    # the band: red rows, in columns clear of the bow
    red = red_mask(a)
    cols = [c for c in range(4, vw - 4) if c < bow['x'] - 10 or c > bow['x'] + bow['w'] + 10]
    tops, bots = [], []
    y_lo, y_hi = int(max(0, bt - 30)), int(min(vh, bt + bh_ + 30))
    for c in cols[::2]:
        ys = np.nonzero(red[y_lo:y_hi, c])[0]
        if len(ys) > 5:
            tops.append(y_lo + ys.min())
            bots.append(y_lo + ys.max() + 1)
    if tops:
        m['band_top'] = round(float(np.median(tops)), 2)
        m['band_bottom'] = round(float(np.median(bots)), 2)
        m['band_centre'] = round((m['band_top'] + m['band_bottom']) / 2, 2)
        m['band_h'] = round(m['band_bottom'] - m['band_top'], 2)
    # band profile: median colour per row across the clear columns
    prof = []
    for y in range(int(bt) - 4, int(bt + bh_) + 5):
        prof.append(med(a[y, cols]))
    m['band_profile'] = prof
    # the bow: red pixels above the band (the loops) and below it near the centre (the tails)
    x0, x1 = int(bow['x'] - 20), int(bow['x'] + bow['w'] + 20)
    above = red[0:int(bt) - 2, x0:x1]
    ys, xs = np.nonzero(above)
    if len(xs):
        m['bow_top'] = int(ys.min())
        m['bow_left'] = x0 + int(xs.min())
        m['bow_right'] = x0 + int(xs.max()) + 1
        m['bow_width_above_band'] = m['bow_right'] - m['bow_left']
        rows = red[int(bt) - 6:int(bt) - 1, x0:x1]
        yy, xx = np.nonzero(rows)
        if len(xx):
            m['bow_width_at_band_top'] = int(xx.max() - xx.min() + 1)
    below = red[int(bt + bh_) + 2:int(tag['y']), x0:x1]
    ys, xs = np.nonzero(below)
    if len(xs):
        m['tails_bottom'] = int(bt + bh_) + 2 + int(ys.max()) + 1
        m['tails_left'] = x0 + int(xs.min())
        m['tails_right'] = x0 + int(xs.max()) + 1
    bx = a[int(bow['y']):int(bow['y'] + bow['h']), int(bow['x']):int(bow['x'] + bow['w'])]
    bm = red_mask(bx)
    bm[int(bt - bow['y']):int(bt + bh_ - bow['y'])] = False      # leave the band rows out
    m['med_bow'] = med(bx[bm])
    m['bow_px'] = int(bm.sum())
    # the kraft tag (the hero one: above the shopper section)
    y_cut = int(r['shopper']['y']) - 6
    k = kraft_mask(a[:y_cut])
    rows = np.nonzero(k.sum(axis=1) >= 12)[0]
    cols_ = np.nonzero(k.sum(axis=0) >= 12)[0]
    if len(rows) and len(cols_):
        # the tag is one big blob: keep the longest runs of rows and columns that hold kraft
        def run(idx):
            best, cur = (idx[0], idx[0]), [idx[0], idx[0]]
            for v in idx[1:]:
                if v <= cur[1] + 3:
                    cur[1] = v
                else:
                    cur = [v, v]
                if cur[1] - cur[0] > best[1] - best[0]:
                    best = tuple(cur)
            return best
        ry, rx = run(rows), run(cols_)
        m['tag_box'] = [int(rx[0]), int(ry[0]), int(rx[1]) + 1, int(ry[1]) + 1]
        kp = a[:y_cut][k]
        m['med_kraft'] = med(kp[lum(kp) > 150])
    # title ink: dark pixels inside the tag, above the lead text
    if 'tag_box' in m:
        tx0, ty0, tx1, ty1 = m['tag_box']
        # ink is brown (R >= G), the paper showing through the hole or past the corners is green (G > R)
        hy = int(r['hole']['cy'] + r['hole']['r'] + 14)
        ix0, ix1 = tx0 + 40, tx1 - 40                     # inside the tag: not its slanted edges or their shadow
        sub = a[hy:int(lead_top) - 4, ix0:ix1]
        # the title's ink (#2b1c10, luminance 31), not the lead's ink-soft (#5a4230, luminance 70) below it
        ink = (lum(sub) < 58) & (sub[..., 0] > 0.9 * sub[..., 1])
        ys, xs = np.nonzero(ink)
        if len(xs):
            m['title_box'] = [ix0 + int(xs.min()), hy + int(ys.min()), ix0 + int(xs.max()) + 1, hy + int(ys.max()) + 1]
            core = (lum(sub) < 55) & (sub[..., 0] > 0.9 * sub[..., 1])
            m['med_ink'] = med(sub[core])
        lx0, lx1 = tx0 + 14, tx1 - 14
        sub2 = a[int(lead_top) - 4:min(ty1, y_cut) - 10, lx0:lx1]
        ink2 = (lum(sub2) < 120) & (sub2[..., 0] > 0.9 * sub2[..., 1])
        ys, xs = np.nonzero(ink2)
        if len(xs):
            m['lead_box'] = [lx0 + int(xs.min()), int(lead_top) - 4 + int(ys.min()), lx0 + int(xs.max()) + 1,
                             int(lead_top) - 4 + int(ys.max()) + 1]
    return m


def label(img, text, xy=(8, 6)):
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 16)
    except Exception:
        f = ImageFont.load_default()
    x, y = xy
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        d.text((x + dx, y + dy), text, fill=(0, 0, 0), font=f)
    d.text(xy, text, fill=(255, 255, 255), font=f)


def main():
    render, aspect, page_dir, out = sys.argv[1:5]
    os.makedirs(out, exist_ok=True)
    g = json.load(open(os.path.join(page_dir, 'page_geometry.json')))
    vw, vh = VIEW[aspect]
    film = cover(Image.open(render).convert('RGB'), vw, vh)
    page = Image.open(os.path.join(page_dir, f'page_{aspect}_rot5.png')).convert('RGB')
    pm = pine_mask(np.asarray(page).astype(float))
    mf, mp = measure(film, aspect, g, pm), measure(page, aspect, g, pm)
    diff = {}
    for key in ('band_top', 'band_bottom', 'band_centre', 'band_h', 'bow_top', 'bow_left', 'bow_right',
                'bow_width_above_band', 'bow_width_at_band_top', 'tails_bottom', 'tails_left', 'tails_right'):
        if key in mf and key in mp:
            diff[key] = round(mf[key] - mp[key], 2)
    for key in ('tag_box', 'title_box', 'lead_box'):
        if key in mf and key in mp:
            diff[key] = [round(u - v, 1) for u, v in zip(mf[key], mp[key])]
    worst = 0.0
    for key, v in diff.items():
        vals = v if isinstance(v, list) else [v]
        for i, d in enumerate(vals):
            ref = vw if (isinstance(v, list) and i % 2 == 0) or key in ('bow_left', 'bow_right', 'bow_width_above_band',
                                                                       'bow_width_at_band_top', 'tails_left',
                                                                       'tails_right') else vh
            worst = max(worst, abs(d) / ref * 100)
    cols = {}
    for key in ('med_paper_top', 'med_paper_low', 'med_paper_above', 'med_paper_all', 'med_sparkle', 'med_band',
                'med_bow', 'med_kraft', 'med_ink'):
        if mf.get(key) and mp.get(key):
            cols[key] = {'film': mf[key], 'page': mp[key],
                         'delta': [round(u - v, 1) for u, v in zip(mf[key], mp[key])]}
    res = {'aspect': aspect, 'render': render, 'viewport': [vw, vh], 'film': mf, 'page': mp, 'diff_px': diff,
           'worst_pct_of_viewport': round(worst, 2), 'colours': cols}
    json.dump(res, open(os.path.join(out, f'compare_{aspect}.json'), 'w'), indent=1)
    film.save(os.path.join(out, f'film_cover_{aspect}.png'))
    # sheets
    sbs = Image.new('RGB', (vw * 2 + 12, vh), (255, 255, 255))
    sbs.paste(film, (0, 0))
    sbs.paste(page, (vw + 12, 0))
    label(sbs, 'film (object-fit: cover)')
    label(sbs, 'page', (vw + 20, 6))
    sbs.save(os.path.join(out, f'sheet_side_{aspect}.png'))
    blend = Image.blend(film, page, 0.5)
    label(blend, '50% blend: film + page')
    blend.save(os.path.join(out, f'sheet_blend_{aspect}.png'))
    # a zoom of the header (band, bow, twine, top of the tag), side by side and blended, at 2x
    zh = int(r_top(g, aspect))
    z0 = film.crop((0, 0, vw, zh))
    z1 = page.crop((0, 0, vw, zh))
    zb = Image.blend(z0, z1, 0.5)
    sc = 2 if aspect == 'portrait' else 1
    zs = Image.new('RGB', (vw * sc, zh * sc * 3 + 16), (255, 255, 255))
    for i, im in enumerate((z0, z1, zb)):
        zs.paste(im.resize((vw * sc, zh * sc), Image.LANCZOS), (0, i * (zh * sc + 8)))
    label(zs, 'film')
    label(zs, 'page', (8, zh * sc + 14))
    label(zs, 'blend', (8, 2 * (zh * sc + 8) + 6))
    zs.save(os.path.join(out, f'sheet_header_{aspect}.png'))
    print(json.dumps({'diff_px': diff, 'worst_pct': res['worst_pct_of_viewport'], 'colours': cols}, indent=1))


def r_top(g, aspect):
    r = g[f'{aspect}_rot0']
    return min(VIEW[aspect][1], r['tag']['y'] + r['tag']['h'] + 40)


if __name__ == '__main__':
    main()
