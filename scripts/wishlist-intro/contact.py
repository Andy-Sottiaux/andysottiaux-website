"""contact.py <dir> <out.png> [cols] -- tile every f####.png in <dir> into one labelled sheet (Blender's Python: numpy + OIIO)."""
import glob, os, sys
import numpy as np
import OpenImageIO as oiio
src, out = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 7
files = sorted(glob.glob(os.path.join(src, 'f*.png')))
imgs = []
for f in files:
    buf = oiio.ImageBuf(f)
    a = buf.get_pixels(oiio.UINT8)[:, :, :3]
    imgs.append((os.path.basename(f)[1:5].lstrip('0'), a))
h, w = imgs[0][1].shape[:2]
rows = (len(imgs) + cols - 1) // cols
pad = 4
sheet = np.full((rows * (h + pad) + pad, cols * (w + pad) + pad, 3), 30, np.uint8)
for i, (label, a) in enumerate(imgs):
    r, c = divmod(i, cols)
    y, x = pad + r * (h + pad), pad + c * (w + pad)
    sheet[y:y + h, x:x + w] = a
    # frame number as a small block of digits drawn with rectangles (no font dependency)
    digits = {'0': '111101101101111', '1': '010110010010111', '2': '111001111100111', '3': '111001111001111',
              '4': '101101111001001', '5': '111100111001111', '6': '111100111101111', '7': '111001001001001',
              '8': '111101111101111', '9': '111101111001111'}
    s = 4
    for k, ch in enumerate(label):
        pat = digits[ch]
        for j, bit in enumerate(pat):
            if bit == '1':
                yy, xx = y + 6 + (j // 3) * s, x + 6 + k * 4 * s + (j % 3) * s
                sheet[yy:yy + s, xx:xx + s] = (255, 215, 0)
spec = oiio.ImageSpec(sheet.shape[1], sheet.shape[0], 3, oiio.UINT8)
o = oiio.ImageOutput.create(out)
o.open(out, spec)
o.write_image(sheet)
o.close()
print('sheet', out, sheet.shape)
