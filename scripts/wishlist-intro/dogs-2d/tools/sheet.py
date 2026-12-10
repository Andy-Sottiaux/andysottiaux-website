"""sheet.py <dir> <out.png> <cols> <thumb_width> [frame,frame,...]: a labelled contact sheet of f####.png frames."""
import os
import sys

from PIL import Image, ImageDraw

d, out, cols, w = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
names = sorted(n for n in os.listdir(d) if n.startswith('f') and n.endswith('.png'))
if len(sys.argv) > 5:
    want = {f'f{int(x):04d}.png' for x in sys.argv[5].split(',')}
    names = [n for n in names if n in want]
ims = [Image.open(os.path.join(d, n)).convert('RGB') for n in names]
W, H = ims[0].size
h = round(w * H / W)
rows = -(-len(ims) // cols)
s = Image.new('RGB', (cols * (w + 4) + 4, rows * (h + 18) + 4), (30, 30, 30))
dr = ImageDraw.Draw(s)
for k, (n, im) in enumerate(zip(names, ims)):
    x, y = 4 + (k % cols) * (w + 4), 4 + (k // cols) * (h + 18)
    s.paste(im.resize((w, h), Image.LANCZOS), (x, y + 14))
    dr.text((x + 2, y + 1), n[1:5].lstrip('0'), fill=(255, 255, 255))
s.save(out)
print(out, s.size, len(ims))
