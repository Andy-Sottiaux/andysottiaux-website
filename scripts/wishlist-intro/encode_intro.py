"""encode_intro.py -- the intro's PNG frames to web video with Blender's own ffmpeg, plus a JPEG poster.

    blender -b --factory-startup -P encode_intro.py -- <png_dir> <out_base> [crf_mp4] [crf_webm]

Writes <out_base>.mp4 (H.264, yuv420p, no audio), <out_base>.webm (VP9) and <out_base>.jpg (first frame).
The frames are display-referred already (AgX at render), so the sequencer runs in sRGB, Standard view.
"""
import glob
import os
import sys

import bpy

argv = sys.argv[sys.argv.index('--') + 1:]
src, base = os.path.abspath(argv[0]), os.path.abspath(argv[1])
crf_mp4 = int(argv[2]) if len(argv) > 2 else 23
crf_webm = int(argv[3]) if len(argv) > 3 else 34
files = sorted(glob.glob(os.path.join(src, 'f*.png')))
if not files:
    raise SystemExit('encode_intro: no frames in %s' % src)

sc = bpy.context.scene
img = bpy.data.images.load(files[0])
sc.render.resolution_x, sc.render.resolution_y = img.size
sc.render.resolution_percentage = 100
sc.render.fps, sc.render.fps_base = 30, 1.0
sc.display_settings.display_device = 'sRGB'
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look = 'None'
sc.sequencer_colorspace_settings.name = 'sRGB'
se = sc.sequence_editor_create()
strips = se.strips if hasattr(se, 'strips') else se.sequences
s = strips.new_image(name='seq', filepath=files[0], channel=1, frame_start=1, fit_method='FIT')
for f in files[1:]:
    s.elements.append(os.path.basename(f))
sc.frame_start, sc.frame_end = 1, len(files)
sc.render.use_sequencer = True
sc.render.use_compositing = False
im = sc.render.image_settings
im.media_type = 'VIDEO'
im.file_format = 'FFMPEG'
im.color_mode = 'RGB'
ff = sc.render.ffmpeg
print('[enc] codecs:', [e.identifier for e in ff.bl_rna.properties['codec'].enum_items])
print('[enc] formats:', [e.identifier for e in ff.bl_rna.properties['format'].enum_items])


def encode(fmt, codec, crf, out):
    ff.format, ff.codec = fmt, codec
    ff.constant_rate_factor = 'CUSTOM'
    ff.custom_constant_rate_factor = crf
    ff.ffmpeg_preset = 'BEST'
    ff.gopsize = 30
    ff.use_max_b_frames = True
    ff.max_b_frames = 2
    ff.audio_codec = 'NONE'
    sc.render.filepath = out
    bpy.ops.render.render(animation=True)
    print('[enc] %s %d frames -> %s (%.2f MB)' % (codec, len(files), out, os.path.getsize(out) / 1e6))


encode('MPEG4', 'H264', crf_mp4, base + '.mp4')
encode('WEBM', 'WEBM', crf_webm, base + '.webm')

import OpenImageIO as oiio
buf = oiio.ImageBuf(files[0])
spec = buf.spec()
out = oiio.ImageOutput.create(base + '.jpg')
jspec = oiio.ImageSpec(spec.width, spec.height, 3, oiio.UINT8)
jspec.attribute('Compression', 'jpeg:82')
out.open(base + '.jpg', jspec)
out.write_image(buf.get_pixels(oiio.UINT8)[:, :, :3])
out.close()
print('[enc] poster', base + '.jpg', '%.0f KB' % (os.path.getsize(base + '.jpg') / 1e3))
