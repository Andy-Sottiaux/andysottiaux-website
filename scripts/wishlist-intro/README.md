# Wish list intro films

Two six-second films can play before the list at `/wishlist`. Both end the same way: the present flies
into the lens in slow motion, its wrapping paper (the page's own pine and gold sparkles) fills the frame,
and the page fades in from there. `components/wishlist/WishlistIntro.tsx` plays the one that
`components/wishlist/introBoot.ts` picks.

- `bear-hockey`: two plush polar bears in mittens play hockey on a frozen pond at night, with candy-cane
  sticks and a tiny present for a puck. The shooter fakes out the defender, who spins, lands on its bottom
  with its beanie over its eyes, and sees stars. The shooter's slapshot sends the present into the lens
  while the shooter cheers.
- `dog-hockey`: Andy's dogs on the same pond. It opens on the same paper it ends on, and the present
  pulls back out of the lens onto Nala's blade. Nala, the golden cocker
  spaniel, passes to Oliver, the black-and-white one, while Piper, the chihuahua in goal, looks straight
  at the camera. Oliver shoots, Piper makes the save with a smug look and a blep, and the deflection flies
  into the lens. The heads are near-photoreal fur on the plush animation bodies.

Everything is built by code in Blender 5.2 (Cycles): no downloaded models or textures. The paper
texture is rendered from the page's CSS pattern by `make-texture.mjs`.

## Which film plays

`INTRO_FILM_CHOICE` in `components/wishlist/introBoot.ts`: `'dog-hockey'` (the list's film since
10 Dec 2026), `'bear-hockey'`, or `'random'`, which picks one per visit and keeps it for the visit.
Adding `?film=bear-hockey` or `?film=dog-hockey` to the list's address overrides it, which is handy
for checking one, and `?intro=1` plays the intro again.

## Files

- `bear_hockey.py`: the bear film and the set both films share: the pond, lights, cameras, present,
  paper and render setup. Two framings: `portrait` (1080 x 1920, phones) and `landscape`
  (1920 x 1080). The paper's pine is tuned so the last frame matches the page's `#143d2c` after the AgX
  view transform; the pattern scale follows each camera so the stars match the page's 168 px tile on a
  typical phone and desktop. Its `main()` only runs when it is the script itself, so `dog_hockey.py`
  can import it.
- `dog_hockey.py`: the dog film, built on `bear_hockey.py`. From the save on (the deflection, slow
  motion, flight and paper close-up) it follows the bear film. The sticks are carbon with taped blades,
  kept flat on the ice every frame. Its header lists the options.
- `heads/nala.py`, `heads/oliver.py`, `heads/piper.py`: each dog's head (skull, eyes, nose, mouth
  and fur), matched to photos of them. `--bh-cartoon 1` brings back plush heads.
- `fur_kit.py`: the hair the heads share: Cycles hair curves from geometry nodes, hair colours
  calibrated to render as picked, and twins of the film's lights that reach the fur.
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

blender -b --factory-startup -P dog_hockey.py -- --bh-aspect portrait --bh-scale 100 \
    --bh-samples 192 --bh-frames all --bh-out renders/dogs_portrait
blender -b --factory-startup -P dog_hockey.py -- --bh-aspect landscape --bh-scale 100 \
    --bh-samples 192 --bh-frames all --bh-out renders/dogs_landscape
```

180 frames each. On an RTX 5070 Ti the bears take about 7 to 9 seconds a frame; the dogs take about 7
in portrait and 10 in landscape for the fur. Quick checks: `--bh-scale 25 --bh-samples 24 --bh-frames
1,40,80,122,170`, then `python contact.py <dir> sheet.png 7` with Blender's Python (it needs numpy and
OpenImageIO).

## Encode

```sh
blender -b --factory-startup -P encode_intro.py -- renders/final_portrait out/bear-hockey-portrait 23 34
python faststart.py out/bear-hockey-portrait.mp4 public/wishlist/intro/bear-hockey-portrait.mp4
```

Copy the `.webm` and `.jpg` next to it, and do the same for `landscape`. The dogs are the same with
`dog-hockey`. The page picks portrait or landscape by the screen's shape and MP4 or WebM by what the
browser can play.
