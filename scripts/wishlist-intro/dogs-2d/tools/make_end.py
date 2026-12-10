"""make_end.py <assets>: the film's last frame per aspect. The page capture (header) sits where the page lands
when the film is shown object-fit: cover on the reference viewport; the film's edges beyond it are the paper and
ribbon mirrored outward (continuous at the seam)."""
import os
import sys

from PIL import Image

d = sys.argv[1]
for aspect, (W, H) in (('portrait', (1080, 1920)), ('landscape', (1920, 1080))):
    hdr = Image.open(os.path.join(d, f'page_header_{aspect}.png')).convert('RGB')
    pb = Image.open(os.path.join(d, f'page_paperband_{aspect}.png')).convert('RGB')
    w, h = hdr.size
    assert h == H, (aspect, hdr.size)
    left = (W - w) // 2
    right = W - left - w
    out = Image.new('RGB', (W, H))
    out.paste(pb.crop((0, 0, left, H)).transpose(Image.FLIP_LEFT_RIGHT), (0, 0))
    out.paste(pb.crop((w - right, 0, w, H)).transpose(Image.FLIP_LEFT_RIGHT), (left + w, 0))
    out.paste(hdr, (left, 0))
    out.save(os.path.join(d, f'end_{aspect}.png'))
    print(aspect, 'page at x', left, 'width', w, '->', out.size)
