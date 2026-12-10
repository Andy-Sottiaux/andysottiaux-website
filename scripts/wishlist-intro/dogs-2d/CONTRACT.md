# Special delivery, 2D: how the pieces fit

A 10-second cartoon (300 frames at 30 fps) that plays before Andy's Christmas wish list at andysottiaux.com/wishlist.
It is drawn with the HTML canvas 2D API and rendered frame by frame in headless Chromium. Two framings: `portrait`
(1080 x 1920, phones) and `landscape` (1920 x 1080). The look and the storyboard are in `STYLE.md`; follow it.

Plain ES modules, no build step and no network fetches from the page. Code style: single quotes, no semicolons, 2-space indent.

## Render and look

Run from this folder with Node 22. It uses the site's own Playwright (`npm install` at the repo root).

```sh
node tools/render.mjs sheet dogs/nala.js out/nala.png 1600 1000     # your module's sheet() on a plain backdrop
node tools/render.mjs film portrait out/p 1,40,90,150,200,250,290   # chosen frames of the film
node tools/render.mjs film landscape out/l all                      # every frame
```

Page errors fail the run and are printed. Rendering is fast, well under a second per frame. For a contact sheet
(it needs Pillow): `python3 tools/sheet.py out/p out/p_sheet.png 7 300`.

## Files

| File | What |
| --- | --- |
| `lib/kit.js` | math, easing, `keys()`, `project()`, palette `P`, `drawEye`, `drawCheek`, `drawSkate`, `drawBandana`, `drawStick`, `scallopPath`, `glow`, `contactShadow` |
| `world.js` | sky, moon, trees, string lights, snowbanks, the ice, snowfall |
| `dogs/nala.js`, `dogs/oliver.js`, `dogs/piper.js` | the three characters |
| `present.js` | the present, its tag flip, the move to the page's look |
| `timeline.js` | the choreography and camera; composes every frame |
| `main.js`, `index.html` | the film page that `tools/render.mjs` drives |
| `sheet.html`, `tools/cast.js` | pose sheets on a plain backdrop |
| `tools/capture_end.mjs`, `tools/make_end.py`, `tools/make_top.py` | the last frame and the lid's art, from the live page |

## Units and camera

- World units: a spaniel standing on its skates is 1.0 tall; Piper is 0.58. The ice is the ground plane y = 0, +x is
  screen right, +z goes away from the camera.
- `project(view, x, y, z)` in the kit maps a world point to `{ sx, sy, s, d }`: screen pixels, the scale `s` (pixels
  per world unit at that depth) and the depth. `view = { W, H, camX, camY, camZ, F, horizonY }`: a pinhole camera at
  (camX, camY, camZ) looking along +z, focal length F px, the horizon at screen y = horizonY. The timeline animates
  `view`; everyone else just receives it.
- Characters and the present are drawn at a screen point with a scale, so they work at any depth and in both
  framings.

## Module APIs

### dogs/nala.js, dogs/oliver.js, dogs/piper.js

```js
export const HEIGHT            // 1.0 (Nala, Oliver) or 0.58 (Piper), in world units
export function drawNala(ctx, pose)   // drawOliver / drawPiper
export function noseTip(pose)         // { x, y } screen px of the nose tip (the snowflake lands here)
export function chinPoint(pose)       // { x, y } screen px under the chin (Piper traps the present here)
export function bladePoint(pose)      // { x, y } screen px of the stick blade's middle on the ice (Nala, Oliver)
export function sheet(ctx, W, H)      // a pose sheet: neutral, skating, head tilt, blink, happy, cheer and the
                                      // character's special moves, labelled
```

The draw function draws the dog's own soft contact shadow on the ice first, then the dog. `pose` fields (all optional
except x, y, s; defaults in brackets):

- `x, y` screen px of the point on the ice between the skates; `s` px per world unit.
- `dir` [0] travel direction -1..1: skates angle and the body leans toward it. `lean` [0] extra lean in radians
  (+ leans right).
- `turn` [0] -1..1: three-quarter turn of head and body toward screen left or right (face features shift that way).
- `stride` [0] skating phase in cycles (one cycle = a push with each foot); `strideAmt` [0] 0 = gliding with feet
  together, 1 = full pushes.
- `bob` [0] lift in world units (hops); `squash` [1] squash and stretch, volume kept (width scales by 1/sqrt).
- `headTilt` [0] radians, + tilts toward screen right. `ear` [0] extra ear swing in radians (follow-through, + swings
  right); `earUp` [0] -1..1 ears drop or lift.
- `blink` [0] 0..1; `happy` [0] 0..1 happy squint; `lookX`, `lookY` [0] -1..1; `sparkle` [1] eye highlight scale.
- `mouth` ['smile'] 'smile' | 'open' | 'o' | 'grin'.
- `tail` [0] wag phase in radians (the module turns it into a wag).
- `arms` ['stick' for Nala and Oliver, 'down' for Piper] 'stick' | 'down' | 'up' (cheer) | 'wave' | 'forward'.
- `stickAngle` [0] the stick's swing in radians about the paws (0 = blade on the ice in front; - wind-up, +
  follow-through); `stickSide` [1] which side the blade is on (+1 right, -1 left).
- Nala only: `tongue` [1] her tongue hangs out on the viewer's left; always out unless set lower.
- Piper only: `blep` [0] 0..1 tongue tip out; `cross` [0] 0..1 cross-eyed at her nose; `slide` [0] 0..1 blend into
  the belly slide (body flat on the ice, paws forward, legs back, head up, sliding toward `dir`); `sneeze` [0] 0..1:
  0-0.55 build-up (head tips back, eyes squeeze, ears rise, nose wrinkles), 0.55-0.7 the "choo" (head snaps forward,
  eyes shut, ears fly, body squashes), 0.7-1 recovery (bounce back, a happy wiggle); `snowNose` [0] 0..1 a snowflake
  sitting on her nose (she draws it; the timeline flies it in); `lidCurve` [0] 0..1 rounds her upper lid, so a
  partial blink reads soft rather than flat and grumpy.
- Gaze: the eyes have no whites, so `lookX` alone barely shows where a dog looks. In all three modules `lookY` moves
  the eye highlights further, and past a three-quarter `turn` the highlights carry round with the head. Turn the
  head 0.7 to 0.8 toward whatever a dog is looking at.

### world.js

```js
export function lightsOn(f, i, n)                 // 0..1, how lit tree i of n is at frame f (pop on tree by tree)
export function drawBackground(ctx, f, view, env) // sky, moon, stars, trees with string lights, snowbanks, the ice
                                                  // and its reflections; works for any view and both framings
export function drawForeground(ctx, f, view, env) // the snow falling in front of everything
export function sheet(ctx, W, H)
```

`env = { W, H, aspect, assets }`. The string lights pop on between frames 8 and 40 (`lightsOn` decides each tree's
timing); before that only the moon and stars light the scene.

### present.js

```js
export const SIZE                  // the box's width and depth in world units (about 0.3)
export async function preload()    // optional: load images it needs (assets/top_<aspect>.png is the page's look)
export function drawPresent(ctx, p)
export function endPose(W, H, aspect)  // the p (x, y, s, tilt 1, spin 0) at which the lid's frame rectangle (below)
                                       // exactly fills the W x H screen, seen straight down
export function sheet(ctx, W, H)
```

`p = { x, y, s, aspect, spin, tilt, tagFlip, squash, endBlend, topImage }`: (x, y) the screen point under the box's
centre on the ice; `s` px per world unit; `spin` the yaw on the ice in radians; `tilt` 0.3 = seen from a dog's eye
level, 1 = seen from straight above (the top face fills more as it rises); `tagFlip` 0 = the kraft tag lying face down
on the lid, 1 = flipped face up reading "Andy's Christmas list"; `endBlend` 0..1 crossfades the lid's art into
`topImage`.

The ending: `assets/top_<aspect>.png` is a 1920 x 1920 picture of the present's lid as the page shows it (pine paper,
red ribbon band along the far edge, bow, twine and the tag). `assets/top_frames.json` gives the rectangle inside it
that the last frame shows: portrait x 420, y 0, 1080 x 1920; landscape x 0, y 0, 1920 x 1080. In the last shot the
camera looks straight down and that rectangle fills the screen, so the film's last frame is exactly
`assets/end_<aspect>.png`, the top of the real page. The cartoon lid must use the same layout as that picture (band
along the far edge with the bow in the middle of it, twine running toward the viewer to the tag) so the crossfade
reads as one object.

### timeline.js

```js
export async function preload(assets, aspect)   // e.g. assets.top = await assets.loadImage(`assets/top_${aspect}.png`)
export function drawFrame(ctx, f, env)          // f = 1..300; env = { W, H, aspect, assets }
```

It decides the camera, every pose and the present each frame, draws the background, then the dogs and the present
back to front, then the foreground. Frames 286-300 must draw `env.assets.end` full frame and nothing else (the page
fades in over that hold).

## The dogs (truth from photos)

Drawn from photos of them.

- Nala: senior golden cocker spaniel, warm apricot-gold, long wavy feathered ears, her tongue always hanging out on
  the viewer's left. Orange bandana with "Nala".
- Oliver: black-and-white curly cocker spaniel: black curly head and long curly ears, white blaze and muzzle with grey
  freckles, white chest. Green bandana with "Oliver".
- Piper: small senior chocolate chihuahua, big upright pointed ears, tan dots above the eyes, cream muzzle and chest,
  pink knit sweater, red bandana with white snowflakes. 55-60% of the spaniels' height. Her signature is the "blep".
