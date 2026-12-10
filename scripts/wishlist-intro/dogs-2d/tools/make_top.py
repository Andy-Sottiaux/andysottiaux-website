"""make_top.py <assets>: the present's square top-face texture per aspect (1920 x 1920). The last frame (end_<aspect>)
sits where the final shot frames it: portrait, the full depth of the face and its middle 1080 px; landscape, the full
width and the far (top) 1080 px, the ribbon band running along the far edge. The rest is the page's paper (and the
band) mirrored outward from captures without the bow, twine or tag, so every seam is continuous."""
import json
import os
import sys

from PIL import Image

d = sys.argv[1]
S = 1920
info = {}
# portrait: page capture 887 x 1920 at x = 516, mirrored paper+band on both sides
hdr = Image.open(os.path.join(d, 'page_header_portrait.png')).convert('RGB')
pb = Image.open(os.path.join(d, 'page_paperband_portrait.png')).convert('RGB')
w, h = hdr.size
x0 = (S - w) // 2
top = Image.new('RGB', (S, S))
top.paste(pb.crop((0, 0, x0, h)).transpose(Image.FLIP_LEFT_RIGHT), (0, 0))
top.paste(pb.crop((w - (S - x0 - w), 0, w, h)).transpose(Image.FLIP_LEFT_RIGHT), (x0 + w, 0))
top.paste(hdr, (x0, 0))
top.save(os.path.join(d, 'top_portrait.png'))
end = Image.open(os.path.join(d, 'end_portrait.png')).convert('RGB')
fx = x0 - (1080 - w) // 2
assert top.crop((fx, 0, fx + 1080, 1920)).tobytes() == end.tobytes(), 'portrait frame rect does not match end frame'
info['portrait'] = {'frame': [fx, 0, 1080, 1920]}
# landscape: the end frame (1920 x 1080, already with mirrored side margins) at the top; below it, paper mirrored
# from a full-width paper+band strip (the band is near the top, so the mirrored rows are paper only)
end = Image.open(os.path.join(d, 'end_landscape.png')).convert('RGB')
pb = Image.open(os.path.join(d, 'page_paperband_landscape.png')).convert('RGB')
pw, ph = pb.size
m = (S - pw) // 2
pbw = Image.new('RGB', (S, ph))
pbw.paste(pb.crop((0, 0, m, ph)).transpose(Image.FLIP_LEFT_RIGHT), (0, 0))
pbw.paste(pb.crop((pw - (S - m - pw), 0, pw, ph)).transpose(Image.FLIP_LEFT_RIGHT), (m + pw, 0))
pbw.paste(pb, (m, 0))
top = Image.new('RGB', (S, S))
top.paste(end, (0, 0))
rest = S - 1080
top.paste(pbw.crop((0, ph - rest, S, ph)).transpose(Image.FLIP_TOP_BOTTOM), (0, 1080))
top.save(os.path.join(d, 'top_landscape.png'))
info['landscape'] = {'frame': [0, 0, 1920, 1080]}
json.dump(info, open(os.path.join(d, 'top_frames.json'), 'w'), indent=1)
print(info)
