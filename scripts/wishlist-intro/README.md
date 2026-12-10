# Wish list intro films

A short film plays before the list at `/wishlist`. `components/wishlist/WishlistIntro.tsx` plays the
one that `components/wishlist/introBoot.ts` picks, and the page fades in from its last frame.

- `dog-hockey` (the list's film): "Special delivery", about 10 seconds with Andy's dogs on a frozen
  pond at night.
  - Snow drifts down and the string lights switch on tree by tree as Nala (the golden cocker spaniel),
    Oliver (the black-and-white one) and Piper (the chihuahua) skate in, passing the present between
    them.
  - Oliver's pass to Piper is a little too hard, so she chases it on her little legs and dives into a
    belly slide to trap it under her chin.
  - Nala and Oliver skate up beside her to cheer the catch.
  - A snowflake drifts down, and all three tilt their heads to watch it land on Piper's nose. She
    goes cross-eyed and sneezes, the spaniels laugh, and she bleps.
  - Nala lines the present up and sends it to the viewer, and the three wave it off. It glides to the
    lens in slow motion while its tag flips over to read "Andy's Christmas list".
  - The camera rises over the present until its top fills the frame exactly as the top of the list
    page does (the page's paper, ribbon band, bow, twine and name tag), so the dissolve into the page
    reads as one picture.

  Since 10 Dec 2026 it is a flat 2D cartoon in the style of a TV Christmas special, drawn on an HTML
  canvas (`dogs-2d/`). It replaced a 3D version rendered in Blender (`dog_delivery.py`), whose
  close-ups of fur heads read as creepy.

  The dogs look at each other, the snowflake and the present, not into the lens. The first 2D cut
  had all three staring out at the viewer through the second half, which also read as creepy. Their
  eyes have no whites, so where a dog looks shows only through its head turn, head tilt and the
  highlights in its eyes. Piper's blep is the one look at the camera, and it comes in and out on a
  happy squint.
- `bear-hockey`: two plush polar bears in mittens play hockey on the same pond, with candy-cane sticks
  and a tiny present for a puck. The shooter fakes out the defender, who spins, lands on its bottom
  with its beanie over its eyes and sees stars. The slapshot sends the present into the lens in slow
  motion, and its wrapping paper fills the frame.

Everything is built by code, with no downloaded models or art. The bear film and the 3D dog film are
made in Blender 5.2 (Cycles). Their paper texture is rendered from the page's CSS pattern by
`make-texture.mjs`, and the 3D present's tag is a capture of the page's own name tag
(`delivery/tex/`).

## Which film plays

`INTRO_FILM_CHOICE` in `components/wishlist/introBoot.ts` can be:
- `'dog-hockey'`: the list's film since 10 Dec 2026;
- `'bear-hockey'`;
- `'random'`: picks one per visit and keeps it for the visit.

Adding `?film=bear-hockey` or `?film=dog-hockey` to the list's address overrides it, which is handy
for checking one, and `?intro=1` plays the intro again.

## Files

- `dogs-2d/`: the dog film. Plain ES modules draw each frame on a canvas from its frame number alone,
  and `tools/render.mjs` renders them to PNGs in headless Chromium.
  - `CONTRACT.md` has the module APIs, units and camera. `STYLE.md` has the look, the motion rules
    and the storyboard.
  - `timeline.js` is the choreography and the camera. `world.js` is the pond, and `present.js` is
    the present. The dogs are in `dogs/`.
  - The last frame is a capture of the top of the list page (`assets/end_<aspect>.png`), and the
    lid's art (`assets/top_<aspect>.png`) is built around it, so the film lands on the page exactly.
  - If the top of the page changes, run `node tools/capture_end.mjs assets`, then
    `python3 tools/make_end.py assets` and `python3 tools/make_top.py assets` (they need Pillow).
- `bear_hockey.py`: the bear film, and the set both Blender films share: the pond, trees, lights,
  snow, paper and render setup.
  - It renders in two framings: `portrait` (1080 x 1920, phones) and `landscape` (1920 x 1080).
  - Its `main()` only runs when it is the script itself, so the dog films can import it.
- `dog_delivery.py`: the 3D version of the dog film. It holds the timeline, the blocking, the passes,
  the camera and the slow motion.
  - It builds on `bear_hockey.py`, plus `dog_hockey.py` for the dogs and the stick solver.
  - Its header lists the options.
- `delivery/cute.py`: Piper's skating, her belly slide, the snowflake, the cross-eyes, the sneeze and
  the blep, and the string lights switching on.
- `delivery/ending.py`: the present (box, satin band, bow, twine and the kraft tag) and the last
  shot, matched to the top of the list page at a 390 x 844 phone and a 1440 x 900 laptop.
  - It also holds the end light, and the bloom eased off at the end.
  - `delivery/tex/` holds the tag's textures, captured from the page.
- If the top of the list page changes, the 3D film's last shot has to be matched to it again:
  1. `delivery/page_measure.mjs` measures the page and captures its name tag.
  2. Copy the new measurements into `PAGE` in `delivery/ending.py`, and turn the capture into the
     tag's textures with `delivery/tools/make_targets.py`.
  3. `delivery/test_ending.py` renders the last frame on its own, and `delivery/compare.py` checks it
     against the page. `delivery/tools/calib.py` fine-tunes the colours.
- `dog_hockey.py`: the dogs' first film (Piper in goal), kept for its dogs, sticks and stick solver.
  The sticks are carbon with taped blades, kept flat on the ice every frame.
- `heads/nala.py`, `heads/oliver.py`, `heads/piper.py`: each dog's head (skull, eyes, nose, mouth
  and fur), matched to photos of them.
  - The last 3D pass (marked r8) made the eyes rounder, darker and wider open.
  - It also added a sparkle that follows the camera (`add_catchlights` in `dog_delivery.py`).
  - It was rendered, but never went on the site.
- `fur_kit.py`: the hair the heads share.
  - Cycles hair curves from geometry nodes.
  - Hair colours calibrated to render as picked.
  - Twins of the film's lights that reach the fur.
- `encode_intro.py`: PNG frames to H.264 MP4, VP9 WebM and a JPEG poster, using Blender's own ffmpeg.
- `faststart.py`: moves the MP4's index ahead of the media data so playback starts early.
- `contact.py`: tiles rendered frames into one numbered contact sheet for checking the action.
- `tex/sparkle_mask.png`: the page's sparkle tile, white on black.

## Render

The dog film renders on any machine with Node 22, after `npm install` at the repo root:

```sh
cd dogs-2d
node tools/render.mjs film portrait out/portrait
node tools/render.mjs film landscape out/landscape
```

- Each framing takes under a minute on a laptop.
- `node tools/render.mjs film portrait out/test 1,150,280-285` renders chosen frames.
- `python3 tools/sheet.py out/portrait sheet.png 12 150` makes a contact sheet.

The Blender films need a machine with an NVIDIA GPU and Blender 5.2 (OptiX):

```sh
blender -b --factory-startup -P dog_delivery.py -- --bh-aspect portrait --bh-scale 100 \
    --bh-samples 192 --bh-frames all --bh-out renders/dogs_portrait
blender -b --factory-startup -P dog_delivery.py -- --bh-aspect landscape --bh-scale 100 \
    --bh-samples 192 --bh-frames all --bh-out renders/dogs_landscape

blender -b --factory-startup -P bear_hockey.py -- --bh-aspect portrait --bh-scale 100 \
    --bh-samples 192 --bh-frames all --bh-out renders/bears_portrait
```

- The dog films have 300 frames per framing, the bears 180.
- On an RTX 5070 Ti the 3D dog film took 37 minutes in portrait and 57 in landscape, where the
  dogs fill more of the frame.
- Quick checks: add `--bh-scale 25 --bh-samples 16 --bh-frames 1,62,110,150,203,250,300`. Then run
  `python contact.py <dir> sheet.png 7` with Blender's Python (it needs numpy and OpenImageIO).

## Encode

```sh
blender -b --factory-startup -P encode_intro.py -- dogs-2d/out/portrait out/dog-hockey-portrait 23 34
python faststart.py out/dog-hockey-portrait.mp4 public/wishlist/intro/dog-hockey-portrait.mp4
```

1. Copy the `.webm` and `.jpg` next to it.
2. Do the same for `landscape`. The bears are the same with `bear-hockey` and their renders.

`encode_intro.py` uses the ffmpeg that ships inside Blender, so any Blender 5.2 can encode, with or
without a GPU.

The page picks portrait or landscape by the screen's shape, and MP4 or WebM by what the browser can
play.
