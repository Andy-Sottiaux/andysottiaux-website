# Wish list intro film

The six-second film that plays before the list at `/wishlist`: two plush polar bears in mittens play
hockey on a frozen pond at night, with candy-cane sticks and a tiny present for a puck. The shooter fakes
out the defender, who spins, lands on its bottom with its beanie over its eyes, and sees stars. The
shooter's slapshot sends the present into the lens in slow motion while the shooter cheers. The
present's wrapping paper (the page's own pine and gold sparkles) fills the frame, and the page fades in
from there. `components/wishlist/WishlistIntro.tsx` plays it.

Everything is built by code in Blender 5.2 (Cycles): no downloaded models or textures. The paper
texture is rendered from the page's CSS pattern by `make-texture.mjs`.

## Files

- `bear_hockey.py`: the whole scene, the choreography and the render. Two framings: `portrait`
  (1080 x 1920, phones) and `landscape` (1920 x 1080). The paper's pine is tuned so the last frame
  matches the page's `#143d2c` after the AgX view transform; the pattern scale follows each camera so
  the stars match the page's 168 px tile on a typical phone and desktop.
- `encode_intro.py`: PNG frames to H.264 MP4, VP9 WebM and a JPEG poster, using Blender's own ffmpeg.
- `faststart.py`: moves the MP4's index ahead of the media data so playback starts early.
- `contact.py`: tiles rendered frames into one numbered contact sheet for checking the action.
- `tex/sparkle_mask.png`: the page's sparkle tile, white on black.

## Render

On a machine with an NVIDIA GPU and Blender 5.2 (OptiX):

```sh
blender -b --factory-startup -P bear_hockey.py -- --bh-aspect portrait --bh-scale 100 \
    --bh-samples 192 --bh-frames all --bh-out renders/final_portrait
blender -b --factory-startup -P bear_hockey.py -- --bh-aspect landscape --bh-scale 100 \
    --bh-samples 192 --bh-frames all --bh-out renders/final_landscape
```

About 7 to 9 seconds a frame on an RTX 5070 Ti, 180 frames each. Quick checks: `--bh-scale 25
--bh-samples 24 --bh-frames 1,40,80,122,170`, then `python contact.py <dir> sheet.png 7` with
Blender's Python (it needs numpy and OpenImageIO).

## Encode

```sh
blender -b --factory-startup -P encode_intro.py -- renders/final_portrait out/bear-hockey-portrait 23 34
python faststart.py out/bear-hockey-portrait.mp4 public/wishlist/intro/bear-hockey-portrait.mp4
```

Copy the `.webm` and `.jpg` next to it, and do the same for `landscape`. The page picks portrait or
landscape by the screen's shape and MP4 or WebM by what the browser can play.
