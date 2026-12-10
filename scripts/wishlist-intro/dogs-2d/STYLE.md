# Special delivery (2D): style guide and storyboard

The look, the characters, the motion and the storyboard. Read it with `CONTRACT.md`,
which has the APIs, units and camera. Frames are numbered 1 to 300 at 30 fps, as `drawFrame` receives them. A spaniel
on skates is 1.0 world unit tall and Piper is 0.58. Sizes below are in world units or as fractions of `s` (pixels per
world unit), never fixed pixels, so the same code works in both framings.

The brief in one line: TV-commercial cute, like a Coca-Cola Christmas spot. Andy's three real dogs are drawn as soft,
round, flat cartoon shapes on a moonlit pond under warm string lights. They play a little game of hockey with Andy's
present and send it to the viewer. No words, warm, and nothing scary or painful.

What we borrow, and from where (principles only, never the look):

- Bambi and Thumper on ice: the small, low dog is the hero skater and the long-legged ones wobble.
- Coca-Cola's "Catch" polar bears: a fumble, a scramble, a stop still clutching the prize, then the others react.
- A Charlie Brown Christmas: calm, flat, side-on staging, gentle falling snow, and the dog gets all the bounce.
- Peanuts Movie rules: flat-on camera, pose to pose, motion lines instead of blur, and nothing realistic in the set.
- Bluey and Hey Duggee: no black lines, chunky rounded shapes, colourful shadows and no grey.
- The Snowman and the Snowdog: procedural snow and glow layered over simple characters.
- John Lewis's "Excitable Edgar": the character's signature trait is the payoff. Ours are Piper's blep and Nala's tongue.

## 1. Look

1. Build everything from circles, ellipses, rounded rectangles and smooth blobs (kit `ellipsePath`, `blobPath`,
   `roundRect`, `scallopPath`). Round every corner, including bandana tips, Piper's ear tips, stick blades and the
   present's box. The only true points in the film are the snowflakes' arms and the star on the tallest tree.
2. No black outlines. A silhouette separates from the night by its value and a warm rim light. Interior lines
   (mouth, ear and leg overlaps, knit ribs) are 0.006 s to 0.008 s wide (about 2 to 4 px) with round caps, in a darker,
   more saturated version of the fill they sit on.
3. Use at most three tones per material: a base, one shadow, and one highlight or rim. Shadows on upward-facing,
   sky-lit planes shift cool (toward blue-violet). Vertical faces near the lights stay warm. Never use neutral grey or
   black.
4. Light comes from two places. The key is a soft cool light from the upper left, on the moon's side. The rim is a
   warm light from behind, from the string lights. Each body mass (head, body, each ear) gets one radial gradient with
   its light centre toward the upper left and about a 10 to 15 percent change in value. That is the only gradient on a
   character.
5. Rim recipe: after filling a head, ear, back or sweater, clip to that shape and stroke its own path at 0.012 s wide,
   using a vertical gradient from the rim colour at the top to transparent 40 percent of the way down. Rim alpha is
   0.5 to 0.7.
6. Use gradients elsewhere only where they mean something: the sky, the ice, the light pools, the glows and the
   reflections. Everything else is a flat fill.
7. Glow is additive (kit `glow()`, `'lighter'`) and is used for bulbs, the moon, sparkles and the hero snowflake. A
   bulb is a solid core plus a halo 6 to 8 times its radius. Never put a glow on a dog or the present: their warmth
   comes from the rim.
8. Texture comes from silhouette only, with no fur strands, noise, grain or image textures. Nala's waves are 3 to 5
   bumps on each ear edge plus 2 interior wave lines. Oliver's curls are a scalloped edge plus 3 to 6 C-shaped curl
   marks per mass. Piper's knit is 3 or 4 rib lines, a scalloped collar band and a scalloped hem. The present's paper
   is a sparse grid of small gold 4-point twinkles and dots, as on the page.
9. Eyes are kit `drawEye` only: a big dark oval with a warm glow at the bottom, a big highlight upper left, a small
   one lower right, and no white. The moon is placed upper left in both framings so the highlights agree with the
   scene. Keep `sparkle` at 1 or more in every shot. When a dog is under 300 px tall, raise it to 1.3 to 1.5 so the big
   highlight stays at least 4 px across.
10. Every dog and the present sit on the ice. Each gets a soft contact shadow (kit `contactShadow`) and a reflection:
    a copy flipped vertically about its skate line at 20 to 25 percent opacity, fading to nothing over half its height.
11. Everything is deterministic. Use seeded random numbers only (kit `rng`), never `Math.random`. Keep no state between
    `drawFrame` calls, because frames are rendered out of order. Every wobble or spring is a function of `f`: use kit
    `wobble()`, or re-simulate the spring from a rest frame on every call (300 small steps cost nothing).
12. If a long curve looks machine-perfect, give it a slight hand-made wobble, seeded per shape and identical in every
    frame. Never re-randomise a line from frame to frame (no "boil").
13. Keep one level of realism everywhere: the dogs, snow, ice, trees, lights and present are all equally simple. The
    one raster image in the film is the page's lid art (`assets/top_<aspect>.png`) in the final crossfade, and the
    cartoon present is drawn to match it.
14. The only words are the names on the two spaniel bandanas, which are on the real bandanas, and "Andy's Christmas
    list" on the tag. No signs, logos, captions or speech bubbles.
15. Colour budget: the accents are the three bandanas, Piper's sweater and the present's red ribbon. The string
    lights are mostly warm white, about 8 warm bulbs to 1 red and 1 green. Sticks and skates stay neutral (wood, cream
    and silver).

## 2. Palette

Where the kit's `P` already has a colour, the same hex is repeated here, so use `P` for it. Glow colours are given as
`'r, g, b'` strings for kit `glow()`.

### Sky, moon and stars

| Item | Colour |
| --- | --- |
| Sky gradient, top to horizon | `#0e1a2a` at 0 (the site's intro colour, so frame 1 is seamless), `#15233f` at 0.4, `#22385c` at 0.75, `#35587c` at 1 |
| Horizon haze (a soft band just above the far trees) | `#4a7193` at alpha 0.3 |
| Stars (30 to 50, 0.002 to 0.004 of frame height, twinkling) | `#fff4d6` at alpha 0.35 to 0.9 |
| Moon disc (upper left, about 96 px across in both framings) | `#fff3d6` |
| Moon's one shade tone (a soft inner crescent) | `#efdcae` |
| Moon glow (halo radius 4 times the disc's) | `'255, 236, 196'` |

### Trees

The trees are rounded "popcorn" firs: 3 or 4 stacked tiers with scalloped bottoms and snow along each tier.

| Item | Far row | Near row |
| --- | --- | --- |
| Base | `#1c3a4a` | `#123038` |
| Lit side (toward the lights) | `#24485a` | `#1b4148` |
| Snow on tiers, lit | `#c9d8ea` | `#e3ecf6` |
| Snow on tiers, shade | `#9fb4cf` | `#a9bdd8` |
| Trunk (mostly hidden) | `#2a2433` | `#2a2433` |
| Star on the tallest tree | core `#ffd76a`, glow `'255, 214, 120'` | |

### Snow, ice and reflections

| Item | Colour |
| --- | --- |
| Snowbank, lit top | `#eef3fa` |
| Snowbank, body | `#d3dfee` |
| Snowbank, blue shadow | `#a9bcd8` |
| Snowbank, deep shadow and crevices | `#8299bf` |
| Warm light pool on snow and ice (additive radial) | `'255, 217, 160'` at alpha 0.25 |
| Ice gradient: far edge, middle, near | `#6f93b6`, `#9dbcd6`, `#cfe0ee` |
| Ice sheen (2 or 3 broad diagonal bands) | `#ffffff` at alpha 0.14 to 0.22 |
| Skate trails and scratch arcs | `#f2f8ff` at alpha 0.35 to 0.55 |
| Bulb reflections (tall vertical streaks, additive) | `'255, 210, 150'` at alpha 0.35 |
| Moon reflection (one soft streak) | `'230, 240, 255'` at alpha 0.25 |
| Contact shadow | `rgba(8, 20, 40, 0.35)` (kit) |
| Falling snow | `#f4f8ff`: far tier alpha 0.45, mid tier 0.8, near tier 0.55 with soft edges |
| Hero snowflake | `#ffffff` with a pale blue edge `#cfe2ff`, glint glow `'220, 236, 255'` |

### String lights

| Item | Core | Glow |
| --- | --- | --- |
| Warm white (most bulbs) | `#fff4d8` | `'255, 200, 120'` |
| Warm amber (about 1 in 5 of the warm ones) | `#ffd27a` | `'255, 180, 90'` |
| Red (about 1 in 10) | `#ff5b52` | `'255, 90, 80'` |
| Green (about 1 in 10) | `#63d68e` | `'95, 210, 140'` |
| Unlit bulb glass (before the lights pop on) | `#3b4658` | none |
| Wire | `#182430` | none |

### Shared character colours

| Item | Colour |
| --- | --- |
| Eye, eye glow, highlights | `#1f1512`, `#4a2c1e`, `#fffaf2` (kit `P.eye`, `P.eyeWarm`, `P.white`) |
| Nose, nose shine (one small dot upper left) | `#2b1d1a`, `#6b5450` |
| Tongue, tongue edge and centre groove | `#f07a8a`, `#d55a6c` (kit) |
| Inside of an open mouth | `#8a3d3f` |
| Cheeks (spaniels) | `#ff8f8f` at alpha 0.30 to 0.40 (kit `drawCheek`) |
| Skate boot, laces, blade, blade shine | `#fbf6ee`, `#d9cfc2`, `#cfd8e3`, `#ffffff` (kit) |
| Stick shaft, shaft shade, blade tape | `#c9893f`, `#a86d2f`, `#fbf6ee` |
| Bandana lettering | `#fff7ea` |

### Nala

| Item | Colour |
| --- | --- |
| Fur base (warm apricot gold) | `#e2a463` |
| Fur light | `#f3c78e` |
| Fur shadow (rose-brown, never grey) | `#b8764d` |
| Ears base | `#d4914f` |
| Ear wave lines | `#a9693c` |
| Muzzle and brow (her senior cream) | `#f7deb3` |
| Rim | `#ffd9a0` |
| Bandana orange, shade | `#e8662c`, `#b9471b` |
| Bandana cream stripe (a plaid line, separates it from her coat) | `#f8dcb8` |

### Oliver

| Item | Colour |
| --- | --- |
| Black fur (blue-charcoal, never pure black) | `#2b2e3f` |
| Black fur sheen | `#474d66` |
| Black fur shadow | `#1d2030` |
| Curl marks on black | `#555c78` |
| Eye ring (a soft ring so his eyes don't sink into the black) | `#3d4360` |
| White fur | `#f3f0ea` |
| White fur shadow (cool) | `#c3cbdb` |
| Curl marks on white | `#b5bfd1` |
| Muzzle | `#ece7e0` |
| Freckles on the muzzle (6 to 8 dots) | `#8c93a6` |
| Rim on black fur (lower alpha, 0.4) | `#e0b980` |
| Rim on white fur | `#ffe7c4` |
| Nose | `#241a1d` |
| Bandana green, shade (brighter than the present's pine) | `#2f7a4c`, `#1f5636` |

### Piper

| Item | Colour |
| --- | --- |
| Chocolate fur | `#6e4029` |
| Chocolate light | `#8d5a3d` |
| Chocolate shadow | `#4a2a20` |
| Tan eyebrow dots and leg points | `#c58f5a` |
| Cream muzzle and chest | `#f2dcc0` |
| Senior frosting on the chin | `#fbeedd` |
| Inner ear, inner ear shade | `#e5a49c`, `#c47f7a` |
| Cheeks (deeper pink, lower alpha on dark fur) | `#ff6f8f` at alpha 0.25 |
| Rim | `#ffcf9a` |
| Sweater base, rib lines, highlight | `#f49cb9`, `#d97898`, `#ffc6d8` |
| Sweater collar and hem bands | `#e98aab` |
| Bandana red, shade | `#d8343f`, `#a5222c` |
| Bandana snowflakes (3 small ones) | `#fff7ea` |

### The present

These match the wish-list page. The page draws the lid's paper darker than its nominal pine, so the top face uses the
page's rendered colours. The crossfade to the real lid art at the end then has nothing to correct.

| Item | Colour |
| --- | --- |
| Top face, the lid (as the page renders it) | `#143d2c` |
| Lighter strip along the lid's far edge, beyond the band (as on the page) | `#274b37` |
| Front face (the page's pine, warmed by the lights) | `#1e4d38` (kit `P.pine`) |
| Side faces in shade | `#0f3022` |
| Gold twinkles and dots | `#c9a84a` (kit `P.sparkle`) at alpha 0.45 |
| Ribbon base, lit, satin highlight, dark | `#b4283a`, `#c93741`, `#e04a5c`, `#7d141d` |
| Bow knot centre | `#a51f2a` |
| Twine stripes | `#b4283a` and `#fbf6ee` |
| Kraft tag front | `#d5bb93` (kit `P.kraft`) |
| Kraft tag back (a touch darker, so the flip reads) | `#c9ad82` |
| Tag edge and the hole's ring | `#c6a572` |
| Tag ink | `#2b1c10` (kit `P.inkBrown`) |

## 3. Character sheets

### What all three share

- **Stance and view.** All three stand upright on their hind legs on skates, like penguins or Snoopy on the ice. They
  always face the viewer in a front-facing three-quarter view, including while they travel sideways. Travel shows in
  the body lean (`dir`, `lean`), the skates angled toward the travel direction, and the ears and tail trailing behind.
  The face never goes beyond three-quarter (`turn` within plus or minus 0.5): no profiles and no backs. Design the face
  once, front-on. `turn` slides the features up to 12 percent of the head's width toward the turn side and narrows
  the far half, while the head's outline stays round.
- **Front legs.** Short, thick sausages ending in round mitten paws with no fingers or thumbs. Nala and Oliver hold a
  kid-size stick with both paws together near the top of the shaft. Piper has no stick: her front paws are held in
  front of her chest like a penguin's flippers, or out to the sides for balance.
- **Hind legs.** Very short and thick, each ending in one skate (kit `drawSkate`: white boot, silver blade, toe along
  the travel direction).
- **Proportions follow the baby schema.** Each dog has a big head, a high forehead, large eyes set low and wide, a
  short muzzle, round cheeks and short limbs. Do not push the heads any bigger than given below. Big eyes and
  roundness do the work.
- **Eyes.** Use kit `drawEye`. The height radius `r` is given per dog below. No whites, no iris ring, and identical
  highlights in both eyes. A blink closes to the kit's soft arc. `happy` is the upturned squint, used for joy and pride.
- **Senior cues.** Show age only as a lighter muzzle. No wrinkles, sagging brows or grey patches beyond the muzzle.
- **Mouths.** Small and tucked under the nose. When closed, a soft "w". When open, a rounded D with a pink tongue and
  upturned corners. No teeth ever, and no talking.

### Spaniel build (Nala and Oliver)

World units, measured up from the ice between the skates. `HEIGHT` 1.0 is the top of the skull.

| Part | Size and position |
| --- | --- |
| Skates | boot 0.16 long (kit `drawSkate` `w`), blade on y = 0, boot top at about 0.09 |
| Hind legs | 0.09 wide, about 0.05 visible between the boot and the body |
| Body | a bean 0.40 wide by 0.44 tall, from 0.10 to 0.54, rounder at the belly |
| Front legs | 0.08 wide, 0.20 long from the shoulders at about 0.48, with round paws 0.10 across |
| Head | 0.50 wide by 0.43 tall, centred at 0.785 (top 1.00, chin 0.57), so the head is 43 percent of the height |
| Eyes | 0.10 wide by 0.115 tall (`drawEye` r = 0.0575 s), centres at 0.76 (56 percent down the head), 0.21 apart centre to centre |
| Muzzle pad | 0.24 wide by 0.15 tall, centred at 0.655, its top just under the eye line |
| Nose | a rounded oval 0.09 wide by 0.06 tall, centred at 0.665 |
| Mouth | a "w" 0.16 wide at 0.625 |
| Cheeks | ovals of radius 0.05 at 0.70, below and outside each eye (kit `drawCheek`) |
| Ears | attach at the head's sides near 0.93 and hang to about 0.50 (chest level), so the head reads about 0.78 wide |
| Bandana | knot line at 0.575, 0.36 wide, 0.18 deep (kit `drawBandana` `w`, `h`) |
| Stick | shaft 0.62 long, blade 0.19 long, held with both paws at about 0.40 |

### Piper build

`HEIGHT` 0.58 is the top of her skull. Her ear tips reach about 0.70. Keep the ear tips below the spaniels' eyes
(0.76) so she always reads as the small one.

| Part | Size and position |
| --- | --- |
| Skates | boot 0.11 long |
| Hind legs | 0.06 wide, about 0.03 visible |
| Body (in the sweater) | a bean 0.25 wide by 0.25 tall, from 0.06 to 0.31 |
| Front legs | 0.055 wide, 0.12 long, with paws 0.065 across, coming out of short ribbed sleeves |
| Head | 0.38 wide by 0.31 tall, centred at 0.425 (top 0.58, chin 0.27), so the head is 53 percent of her height and 76 percent of a spaniel's head width |
| Eyes | 0.091 wide by 0.105 tall (`drawEye` r = 0.0525 s, about 90 percent of the spaniels' eyes), centres at 0.41 (55 percent down the head), 0.185 apart |
| Eyebrow dots | tan ovals 0.035 by 0.025, 0.03 above each eye, a little toward the middle |
| Muzzle pad | 0.15 wide by 0.09 tall, centred at 0.335 |
| Nose | 0.06 wide by 0.04 tall, centred at 0.345 |
| Mouth | a "w" 0.11 wide at 0.315 |
| Blep | 0.045 wide by 0.025 out (12 percent of head width, 8 percent of head height) |
| Ears | 0.155 long from the top corners of the head, 0.12 wide at the base, tilted out 22 degrees, tips rounded to a radius of 0.025, inner ear inset 25 percent |
| Bandana | knot line at 0.285, 0.26 wide, 0.12 deep |
| Tail | a thin sickle 0.16 long with a slight curl |

### Nala (senior golden cocker spaniel)

- **Head and body.** A wide, soft dome with chubby cheeks and a little three-bump topknot on the crown (the cocker
  topknot). The body is a warm gold bean, a touch lighter on the chest. The bottom of the body and her legs carry two or
  three soft wave bumps for feathering.
- **Eyes.** Standard spaniel eyes (`r` = 0.0575 s). A faint cream patch above each eye works as a brow: it lifts for
  surprise and tips in for "oops".
- **Ears.** These are the widest ears in the cast and her richest follow-through. They are long and wavy, flare
  slightly at the bottom like a bell, and have 4 bumps on each outer edge with 2 wave lines inside. They swing as heavy
  pendulums on a spring (2.5 Hz, damping 0.45), lag 3 to 5 frames behind the head and overshoot once or twice. When
  she is alert they lift slightly at the base (`earUp`).
- **Muzzle, nose and mouth.** A big round cream muzzle, the senior cream fading up between the eyes onto the brow.
  Dark rounded nose. Her mouth is always a small open D, because the tongue is always out.
- **Tongue.** Her signature. It hangs from the corner of her mouth on the viewer's left, 0.07 wide by 0.06 long below
  the lip, with a rounded tip and a centre groove. It stays on the viewer's left in every pose, tilt and turn. It
  rides a spring (4 Hz, damping 0.4), lags the head 1 or 2 frames and flutters on landings. It never drips and never
  grows longer.
- **Outfit.** An orange bandana with one cream plaid stripe and "Nala" in cream rounded lettering.
- **Skates and stick.** White skates and a wood stick with cream tape on the blade.
- **Tail.** A gold feathered plume.
- **Personality through motion.**
  1. Eager and bouncy. She skates march-march-glide, like a kid at a first lesson, and every stop ends in a two-bounce
     settle with a tongue flap.
  2. A touch unsteady. After a big move she wobbles twice with her paws out, then gives a relieved blink.
  3. Warm and proud. She has the biggest happy squints and a slow, trusting blink to camera, and she is the one who
     gives the present, gently.

### Oliver (black-and-white curly cocker spaniel)

- **Head and body.** A round dome with a curly crown drawn with `scallopPath` (14 to 16 bumps, depth about 0.07).
  The bumps run across the top and sides only, never over the face. He has a black head with a white blaze: a soft
  hourglass from the forehead down to the white muzzle, widening over the brows so it touches the inner edge of both
  eyes. His chest, belly and legs are white with curl marks. The black saddle shows at the outer edges of the body,
  and the black meets the white in a scalloped edge at the shoulders.
- **Eyes.** Standard spaniel eyes. Each sits on a soft ring (`#3d4360`, 1.15 times the eye's size) so it doesn't sink
  into the black, with highlights at full size.
- **Ears.** Long curly clusters that hang a little lower than Nala's, to about 0.48. Draw them as a column of 5 or 6
  scallops on each edge with 3 or 4 lighter C-curls inside. They use a heavier spring (2.2 Hz, damping 0.45). On every
  landing and stop, the curls jiggle as well: a quick `wobble()` on the scallop phase.
- **Muzzle, nose and mouth.** A white muzzle with 6 to 8 grey freckles (his senior salt-and-pepper), and cheeks on the
  white at alpha 0.30. Dark nose. His mouth is a closed smile by default, a `'grin'` when he shows off and an `'o'`
  for "oops". His tongue shows only in an open D when he cheers.
- **Outfit.** A green bandana with "Oliver" in cream rounded lettering.
- **Skates and stick.** The same as Nala's.
- **Tail.** A small curly pom, black with a white tip.
- **Personality through motion.**
  1. A smooth show-off. He skates in long S-shaped carves where one push takes him far, leans 10 to 12 degrees into
     curves and holds his stick low like a pro.
  2. He overdoes it. The big wind-up becomes a pass that's too hard, then comes the "oops" take: ears up, mouth `'o'`,
     head sunk into his shoulders, then a sheepish squint.
  3. Bouncy curls. Every stop shakes his curls and ears.

### Piper (small senior chocolate chihuahua)

- **Head and body.** An apple-dome head, the roundest in the cast, with a wide forehead and a short muzzle. The body
  is a small bean entirely inside the sweater.
- **Eyes.** The biggest eyes for her head (eye width 0.24 of the face, `r` = 0.0525 s), slightly rounder than the
  spaniels' (1.1 times taller than wide), with `sparkle` 1.1 by default. Her tan eyebrow dots do the acting: both up
  for surprise, one up and one down for "really?", both down and in for the smug squint.
- **Ears.** Huge and upright, flared 20 to 25 degrees out from vertical, with pink-tan insides and rounded tips. They
  are the closest thing to a point on any dog, so keep the tips round. They are stiff, on a fast spring (5 Hz, damping
  0.6), lagging 1 or 2 frames with a 4 to 6 frame tip wobble. They swivel to act:
  - both forward means curious;
  - in the slide they are swept back by the wind, never more than 30 degrees and never flat to the skull;
  - when she stops they flip forward like brakes;
  - in the sneeze they fly up and wide.
- **Muzzle, nose and mouth.** A short cream muzzle with white frosting on the chin (her senior cue). A small dark
  nose. A tiny "w" mouth.
- **Blep.** Her signature: just the pink tip of the tongue, sitting slightly right of centre on the viewer's right so
  it never mirrors Nala's. It is never a long tongue.
- **Markings.** Chocolate fur, tan eyebrow dots, a cream muzzle, cream showing at the throat above the collar, and tan
  points on the lower legs.
- **Outfit.** A pink knit sweater with a ribbed collar band, 3 or 4 rib lines that curve with the body, a scalloped hem
  and short ribbed sleeves. Over the collar is a red bandana with three small white snowflakes and no name.
- **Skates.** Smaller white skates. No stick.
- **Tail.** A thin chocolate sickle with a curl, and the fastest wag in the cast.
- **Personality through motion.**
  1. A busy little motor. She skates in quick swizzles (feet out and in, with a hip wiggle of plus or minus 6 degrees)
     at twice the spaniels' cadence.
  2. Fearless. She dives chin-first into the belly slide without hesitating.
  3. Deadpan sass. She gives a smug, slow half-blink after the save, and then there is the blep.

### What each `sheet()` shows

Each sheet is labelled and shows: neutral, mid-push, glide, head tilt, blink, happy squint and cheer (`arms: 'up'`,
mouth `'open'`). Then the dog's own moves:

- **Nala:** pass wind-up, wobble, the gentle final putt.
- **Oliver:** big wind-up, "oops".
- **Piper:** belly slide, cross-eyed with the snowflake on her nose, sneeze build-up, the "choo", blep, smug
  half-blink.

Check every sheet as a solid black silhouette at 120 px tall. Each dog must still be recognisable from its outline:

- Nala: bell ears and her tongue on the viewer's left.
- Oliver: the scalloped curly outline.
- Piper: small, with two big upright ears.

## 4. Motion rules

Everything is animated on ones: a new pose every frame, at 30 fps, for a smooth commercial look. Pose field names
are the ones in `CONTRACT.md`.

### Squash and stretch

`squash` is the vertical factor, and the kit keeps the area constant by scaling width by 1/sqrt. Stretch always runs
along the path of motion.

| Moment | `squash` |
| --- | --- |
| Breathing in holds | 1.015 to 1.02, one breath every 40 to 60 frames, offset per dog |
| Small landings and stops | 0.88 to 0.92 for 2 or 3 frames, then a 1.04 rebound |
| Crouch before a hop or dive | 0.82 to 0.85 |
| Launch | 1.12 to 1.18 |
| Piper's "choo" | 0.82 |
| The present when hit or trapped | 0.92 for 2 frames, then a 1.06 rebound |

### Easing

| Kind of move | Ease |
| --- | --- |
| Glides, slides and passes (constant friction) | `ease.out` |
| Moves between poses | `ease.inOut` |
| Pops, takes and landing recoveries | `ease.outBack` (about a 10 percent overshoot) |
| A wind-up | `ease.inOut` over 5 frames or more, then a 1 or 2 frame snap with `ease.out` |

- Never use `linear` on anything that moves a body.
- Every action gets an anticipation of at least 5 frames, in the opposite direction.
- Key poses hold for at least 12 frames, always as moving holds (see below).

### Follow-through and secondary motion

Loose parts run on damped springs driven by the head or body. Each level of the hierarchy (body, then head, then
ears, then ear tips) lags the one before by 3 to 5 frames. After a stop, ears keep moving for 8 to 12 frames with one
or two overshoots.

| Part | Frequency | Damping | `wobble()` decay |
| --- | --- | --- | --- |
| Nala's ears | 2.5 Hz | 0.45 | 7 |
| Oliver's ears and curls | 2.2 Hz | 0.45 | 6 |
| Piper's ears | 5 Hz | 0.6 | 19 |
| Tails (on top of the wag) | 3.5 Hz | 0.5 | 11 |
| Nala's tongue | 4 Hz | 0.4 | 10 |
| Bandana tips | 3 Hz | 0.5 | 9 |
| Piper's sweater hem | 4 Hz | 0.6 | 15 |
| The present's ribbon tails | 2.5 Hz | 0.4 | 6 |
| The tag's twine | 3 Hz | 0.5 | 9 |

Spring: x'' = k (target - x) - c x', with k = (2 pi Hz) squared, c = 2 x damping x (2 pi Hz) and dt = 1/30. Re-simulate
it from the shot's first frame on every call. For a one-off kick after an event at frame f0, kit
`wobble(f, f0, amp, Hz, decay)` with the decay above is enough.

### Skating stride

`stride` counts cycles, and one cycle is a push with each foot. `strideAmt` is 1 when pushing and 0 when gliding with
the feet together.

- **The basic spaniel stroke** is 28 frames: a 7-frame push and a 21-frame glide. That is 56 frames per cycle, so
  `stride = (f - f0) / 56`.
  - On the push: lean 0.15 to 0.2 rad toward travel, the pushing skate kicks out and back, and the body dips 2 percent.
  - On the glide: lean 0.05 rad, with the free foot lifted behind.
  - Sway plus or minus 5 degrees from side to side, foot to foot. The head counter-tilts to stay nearly level
    (`headTilt` about -0.6 times the lean).
  - Speed builds during the push and decays with `ease.out` during the glide, never quite reaching zero between
    strokes.
- **Nala** skates march-march-glide: two 8-frame stepping pushes, then a 14 to 20 frame glide on both feet.
- **Oliver** gives one 7-frame push, then a long carve of 30 to 40 frames. For an S-carve, take the lean from -0.15 to
  +0.12 rad.
- **Piper** swizzles: an 18-frame stroke, feet out for 9 frames and back in for 9, so `stride = (f - f0) / 36`. Her
  hips wiggle plus or minus 0.1 rad. Her chase is a scramble of 6-frame strokes with motion lines at her feet.
- **Skate trails.** Each skate leaves a thin white curve built from its last 24 frames of positions, fading to
  nothing. Compute it from the choreography functions, not from stored history.
- **Snowplow stop.** The toes turn in and the body leans back 0.12 rad over 6 frames. A fan of 10 to 14 snow bits
  sprays from the blades in the travel direction, arcing and fading over 10 to 12 frames. Finish with a two-bounce
  settle (`bob` 0.02, then 0.008).

### Eyes

- **Blinks.** Each dog blinks every 60 to 150 frames. Two dogs never blink within 4 frames of each other unless they
  react to the same event, and then they are 2 or 3 frames apart. Lids close fast and open slowly:

  | Blink | Frames | Close, closed, open |
  | --- | --- | --- |
  | Regular | 8 | 2, 1, 5 (opening with `ease.out`) |
  | Quick | 6 | 2, 0, 4 |
  | Slow, trusting | 15 | 4, 5, 6 |

  Blink on every head turn of 0.3 or more and after every stop. Must-have blinks: Nala's relieved blink after her
  wobble, Piper's smug half-blink after the save (blink to 0.55, hold 6 frames, reopen over 6 with `happy` 0.4), and
  Piper's blink after the sneeze.
- **Darts and gaze.** An eye dart takes 3 or 4 frames and a new look target takes 4 or 5. On any look, the eyes lead
  the head by 2 or 3 frames.

### Head tilt (`headTilt`)

1. A 3 or 4 frame dip the other way (0.05 rad).
2. 10 to 12 frames to the full angle with `ease.outBack`. The ears lag 3 to 5 frames and settle over 8 to 12.
3. Hold for 20 to 30 frames as a moving hold.
4. Return over 8 to 10 frames.

Each dog keeps its own side for the whole film, like real dogs do:

| Dog | Angle | Direction |
| --- | --- | --- |
| Nala | +0.30 rad (17 degrees) | toward screen right |
| Oliver | -0.33 rad (19 degrees) | toward screen left |
| Piper | +0.42 rad (24 degrees) | toward screen right, last and biggest |

Start them 5 frames apart, in that order.

### Piper's specials

- **Cross-eyed.** `cross` goes from 0 to 1 over 6 frames with `ease.inOut`, her eyebrow dots go up, and her ears rise
  slowly (`earUp` 0 to 0.4 over 10 frames).
- **Sneeze.** 32 frames. `sneeze` 0 to 0.55 is the build-up, 0.55 to 0.7 the "choo" and 0.7 to 1 the recovery.

  | Step | `sneeze` | Frames |
  | --- | --- | --- |
  | First "ah" | 0 to 0.28 | 6, then hold 2 |
  | Relax | 0.28 to 0.22 | 2 |
  | Second "ah" | 0.22 to 0.55 | 7, then a 3-frame tremble hold (a seeded jitter of 0.003 s on the head only) |
  | "Choo" | 0.55 to 0.70 | 2 |
  | Recovery | 0.70 to 1 | 10, with `ease.out` (3-frame recoil stretch, 3-frame dip, 4-frame settle with a small happy wiggle) |

  On the "choo" her head snaps forward, her eyes shut, her ears fly up and her body squashes to 0.82. The snowflake
  bursts into 6 to 8 sparkly bits with a little white puff. The recoil slides her back 0.15 units across the ice over
  8 frames with `ease.out`.
- **Blep.** `blep` goes from 0 to 1 over 4 frames with `ease.outBack`, starting 4 to 6 frames after the sneeze settles,
  and then holds. A "mlem" (in 3 frames, hold 4, out 3) is allowed only if a beat has room for it.
- **Belly slide** (`slide` 0 to 1).
  1. Crouch: 5 frames, `squash` 0.82, ears dip.
  2. Launch: 2 frames, `squash` 1.15, `bob` 0.05.
  3. Flop: 4 frames, `slide` 0 to 1 with `ease.in`.
  4. Slide: 20 to 25 frames, position on `ease.out`. Her chin is up, front paws forward and legs back, ears swept
     back no more than 30 degrees, mouth in a happy open D. A small fan of snow sprays from her chest, and she leaves
     a trail.
  5. The catch: as her chin lands on the lid, the present squashes to 0.92 for 2 frames, and the two slide on together
     for 8 to 10 frames.
  6. Bump-stop: 3 frames at 0.85, then a 6-frame rebound. Her ears flip forward like brakes (a spring kick) and settle
     over 8 frames.

### Passes and shots

- **Wind-up.** 6 to 8 frames. `stickAngle` goes to -0.45 for a normal pass and -0.8 for Oliver's too-hard pass. The
  head pulls back and the eyes squint about 0.3.
- **Release.** 2 frames to +0.35, or +0.6 for the too-hard pass.
- **Follow-through.** 8 to 10 frames with `ease.out`, while the ears and tongue lag.
- **Receiving.** The blade gives back for 4 frames, a cushion, then returns.
- **The present on a normal pass** covers 1.0 to 1.3 units in about 12 frames with `ease.out` and spins about 0.5 rad.
- **The too-hard pass** covers about 2.4 units over 30 frames or more. It gets 3 motion lines for its first 6 frames
  and spins 1.5 rad, slowing down.

### Cheer, tails and holds

- **Cheer.** A 5-frame crouch (0.85), then 12 to 14 frames airborne (`bob` up to 0.12, `arms: 'up'`, mouth `'open'`,
  `happy` 1). Land with a 3-frame squash (0.85), then settle over 8 frames with `ease.outBack`.
- **Tail wag** (`tail` is a phase in radians). Calm is 22 to 26 frames per cycle, happy 10 to 12, and excited or
  applauding 6 to 8. Piper always wags 30 percent faster than the spaniels.
- **Moving holds.** Never freeze a dog. Keep breathing going, add an eye dart about every 40 frames (`lookX` plus or
  minus 0.3, 3 or 4 frames), let the ears settle and the tails wag.

### General rules

- **No blur.** Motion lines replace blur: 2 or 3 short curved strokes in `#f2f8ff`, 0.01 s wide, fading from 0.5 to 0
  over 4 to 6 frames, behind fast things (the too-hard pass, Piper's scramble, the "choo"). No motion blur or smears.
- **No twins.** Offset the dogs from each other by 3 to 8 frames, with different gaits, different amplitudes and
  asymmetric poses (one ear higher, head tilted).
- **Slow motion** (frames 268 to 285). The timeline passes a slowed clock, `fs = 268 + 0.3 (f - 268)`, to the
  snowfall, the dogs' secondary motion and the ribbon tails. So the world functions must accept a fractional frame
  number. The present's approach follows its own curve (section 5e).

## 5. Storyboard

This is the first cut's storyboard. In the second cut (10 Dec 2026), sections (c) to (e) were re-staged in
`timeline.js`, because three dogs staring wide-eyed into the lens read as creepy:
- Nala and Oliver turn to Piper and the present instead of the camera.
- The head tilts follow the falling snowflake.
- The spaniels flinch at the sneeze and then laugh.
- All three wave the present off with happy squints.

Piper's blep is the one look at the camera. The push-in is 1.12 times in portrait and 1.08 times in landscape, not
1.3 and 1.2. The eyes have no whites, so a look has to read through a turn of 0.7 to 0.8, the head tilt and the
highlights.

### The shot

The film is one continuous shot from a flat-on camera at the dogs' eye level (`camY` about 0.55). It never orbits,
turns or tilts. It does three things only:

- trucks sideways after the action;
- eases in for the line-up and the sneeze;
- at the end, seems to look down at the present. The timeline fakes this by raising `horizonY` while the present's
  `tilt` goes to 1.

### The set

- **Ice.** A smooth frozen pond ringed by soft, rounded snowbanks. No cracks, no open water and no edges to fall off.
- **Trees.** Behind the far bank stands a far row of small firs and a near row of six bigger ones. The tallest of the
  six is near the middle and has a star.
- **Lights.** String lights spiral loosely round each near tree and hang in swags between them.
- **Width.** Build the set wide enough for the camera to truck from `camX` -0.5 to +3.0 in both framings.

### Where the dogs stand

| Who | Where |
| --- | --- |
| Spaniels' skating lane | z = 2.2 |
| Piper while the others pass | z = 1.85 |
| Line-up centre | x = +2.4 |
| Piper in the line-up | z = 1.85 |
| The present at her paws | z = 1.6 |
| Nala and Oliver in the line-up | x = 1.85 and x = 2.95, at z = 2.2 |

### Safe areas

- **Landscape:** keep all key action inside the centre 1080 px.
- **Portrait:** keep it between about 35 and 75 percent of the frame height. No eye ever comes within 80 px of a frame
  edge.

### (a) Lights on: frames 1 to 40

1. **Frames 1 to 7.** A dark, moonlit pond. The top of the frame is exactly `#0e1a2a`, the colour of the page behind
   the intro, so there is no flash when the film starts. The moon and the stars give the only light. Unlit bulbs show
   as small dark glass dots. Snow is already falling on all three tiers:
   - the far tier, drawn in `drawBackground` behind the dogs;
   - the mid and near tiers, drawn in `drawForeground`.
2. **Frames 8 to 40.** The near trees pop on one by one, from right to left. They start at about frames 8, 14, 21,
   27, 34 and 40, so the wave of light runs toward the side where Nala will come in. Each pop takes 4 frames
   (brightness 0, then 1.15, then 1, with `ease.outBack`). As each tree lights:
   - its halo blooms;
   - a warm pool spreads on the snow below it;
   - its reflections streak down the ice;
   - the swag between it and the last lit tree lights with it.

   When the tallest tree lights, its star pings on with a 4-point glint (scale 0, then 1.3, then 1, over 6 frames).
3. **Frames 26 to 40.** The present's bow pokes in at the left edge, then Nala follows. The leftmost tree pops just as
   she crosses the left third of the frame, which hands the eye from the lights to her.
4. **Camera, both framings.** A slow truck right, `camX` from -0.25 to 0 over frames 1 to 60 with `ease.out`. The three
   planes slide at different speeds: the trees slowly, the dogs' lane at medium speed and the near snow fast.

| Framing | Horizon | Trees and lights | Moon (x, y) | Dogs' lane (skate line) | Spaniels when they enter |
| --- | --- | --- | --- | --- | --- |
| Portrait | 48 percent down | 22 to 52 percent | 18 percent, 11 percent | 59 percent | about 20 percent of frame height (380 px) |
| Landscape | 52 percent | 20 to 60 percent | 13 percent, 15 percent | 69 percent | about 30 percent (325 px) |

In portrait there is a lot of ice below the dogs, with long reflections.

### (b) Pass it round: frames 26 to 140

The present is the puck, and everything flows left to right.

1. **Frames 26 to 50.** Nala skates in from the left, march-march-glide, steering the present just ahead of her blade
   with taps on frames 32 and 44. Her tongue flaps and her ears stream behind her.
2. **Frames 30 to 54.** Oliver comes in from the right on one long S-shaped carve and stops at x = 0.2, facing Nala.
   He taps his stick on the ice on frames 48 and 52 to ask for the pass.
3. **Frames 38 to 62.** Piper swizzles in from the right behind Oliver and stops at x = 1.2 with a little hop-stop
   (frames 58 to 62), ears up and tail going.
4. **Pass one.**
   - Frames 50 to 56: Nala winds up. Frames 56 to 58: she releases.
   - Frames 58 to 70: she follows through, overbalances and wobbles twice (frames 60 to 74), front paws out.
   - Frame 74: her relieved blink.
   - Frames 58 to 70: the present slides right to Oliver with `ease.out`, spinning a little.
   - Frame 70: Oliver cushions it on his blade for 4 frames, with a cool little happy squint.
5. **Pass two, a bit too hard.**
   - Frames 72 to 78: Oliver's eyes go to Piper first, then his head (`turn` +0.3), with a `'grin'`.
   - Frames 76 to 84: a big show-off wind-up (`stickAngle` -0.8, body coiled to 0.9). Frames 84 to 86: the slap.
   - Frames 86 to 116: the present zips right with 3 motion lines for its first 6 frames.
   - Frames 88 to 93: Piper reaches with both front paws (`arms: 'forward'`, eyebrow dots up). It slides right past
     her paws on frame 91.
   - It keeps going and stops at about x = 2.25 on frame 116.
6. **Frames 88 to 106.** Oliver's "oops" take: ears up, mouth `'o'`, head sunk into his shoulders. A sheepish squint
   follows on frames 100 to 106.
7. **The chase and the save.**
   - Frames 92 to 96: Piper spins to chase.
   - Frames 96 to 106: two scrambling strokes with motion lines at her feet.
   - Frames 106 to 111: crouch. Frames 111 to 113: launch. Frames 113 to 117: flop.
   - From frame 117 she belly-slides on her sweater: chin up, paws forward, ears swept back by the wind, a happy open
     mouth, a little fan of snow spray.
   - Frame 124: her chin lands on the lid and her paws hug the box, and the present squashes for 2 frames.
   - They slide on together and bump-stop at x = 2.4 on frame 134 (a 3-frame squash). Her ears flip forward like brakes and
     settle by frame 144.
8. **Camera.** From frame 88 the camera trucks right after the present, with about a 10-frame lag, and is centred on
   the line-up spot (x = 2.4) by frame 140. It never moves faster than the action.

| Framing | Spaniels | Skate line | What's in frame |
| --- | --- | --- | --- |
| Portrait | about 22 percent of frame height (430 px) | about 59 percent | The frame is about 2.5 world units wide, so it holds two dogs at a time: Nala and Oliver for pass one, Oliver and Piper for pass two, then Piper and the present alone for the chase and the slide. |
| Landscape | about 32 percent (350 px) | about 68 percent | All three dogs for both passes, inside the centre 1080 px. The truck brings the slide to a stop in the centre. |

### (c) The line-up: frames 134 to 196

1. **Frames 136 to 148.** Piper's moment. Still on her tummy with her chin on the present, she looks straight into the
   camera and gives a smug, slow half-blink. Her tail wags fast.
2. **Frames 134 to 156.** The spaniels skate over with their tails wagging fast, which is the applause.
   - Oliver carves round behind Piper and snowplow-stops on her right on frame 150, with a spray of snow.
   - Nala march-glides over and snowplow-stops on her left on frame 156, with a spray of snow and a two-bounce settle.
3. **Frames 146 to 164.** Piper gets up (`slide` 1 to 0 over 10 frames). She gives a quick full-body shake (frames 154
   to 160) with her ears flapping and her sweater jiggling. Then she pats the present square in front of her paws with
   one front paw (frames 160 to 164).
4. **Frames 164 to 170.** They notice the camera. This is a small take: `sparkle` 1 to 1.3 with `ease.outBack` over
   4 frames, ears lifting and a tiny bob. Piper reacts on frame 164, Nala on 166 and Oliver on 168.
5. **The head tilts.**
   - Nala starts on frame 168: a 3-frame dip, then full by frame 182. She holds until frame 204.
   - Oliver starts on 173, is full by 187 and holds until 208.
   - Piper starts on 178 with the biggest tilt, is full by 192 and holds until 200.
   - All three are moving holds: breathing, ears settling, and one blink each (Nala on 190, Oliver on 197).
6. **Camera.** It eases in to the line-up framing over frames 136 to 166 with `ease.inOut`, so the tilts play on a
   steady frame.

The arrangement is the same in both framings: a shallow triangle with Piper in front at the centre, the spaniels
0.55 units to either side and slightly behind her, overlapping her a little, and the present at her paws.

| Framing | Spaniels | Piper | Skate lines | Present at her paws | Group width |
| --- | --- | --- | --- | --- | --- |
| Portrait | about 27 percent of frame height (520 px) | about 18 percent (340 px) | spaniels about 60 percent, Piper 62 percent | about 64 percent | about 830 px, centred |
| Landscape | about 50 percent (540 px) | about 33 percent | about 75 to 79 percent | | the centre 1000 px |

In portrait the lights are above the group and its reflections below.

### (d) The snowflake, the sneeze and the blep: frames 184 to 252

1. **Frame 184.** The hero snowflake drifts in at the top of the frame, above Piper and a little to the left, while
   the dogs are still holding their tilts.
   - **Design:** six arms with a small V-branch on each and rounded ends, about 0.05 world units across (2.5 times a
     mid-tier flake), white with a pale blue edge and a soft glow. A 4-point glint flashes every 12 frames.
   - **Fall:** slow, about 2.5 times slower than the mid tier, in two lazy S-shaped swings, staying inside the middle
     60 percent of the frame's width.
   - **Who draws it:** the timeline draws it until it lands, then Piper draws it with `snowNose`.
2. **Frames 186 to 206.** All six eyes follow it down (`lookY` from -0.8 to +0.2). Nala starts first, Oliver 3 frames
   later and Piper 3 frames after him.
3. **Frames 200 to 206.** Piper's head comes back level to meet it, her eyes still on it.
4. **Frame 206.** It lands on her nose (`snowNose` 0 to 1 over 2 frames, with a little squash of the flake and a
   glint). She freezes for 2 frames.
5. **Frames 208 to 214.** She goes cross-eyed (`cross` 0 to 1), her eyebrow dots go up, and her ears rise through
   frame 218.
6. **Frames 204 to 216.** The spaniels come out of their tilts and lean in toward her (`lean` plus or minus 0.06 rad),
   curious.
7. **Frames 212 to 244.** The sneeze, using the 32-frame timing in section 4.

   | Step | Frames |
   | --- | --- |
   | First "ah" | 212 to 218, hold to 220 |
   | Relax | 220 to 222 |
   | Second "ah" | 222 to 229 |
   | Tremble | 229 to 232 |
   | "Choo" | 232 to 234 |
   | Recovery | 234 to 244 |

   On the "choo" the flake bursts into sparkly bits with a tiny white puff. The recoil slides her back 0.15 units
   across the ice (frames 234 to 242).
8. **Frames 233 to 237.** The spaniels blink quickly at the puff (Nala on 233, Oliver on 236) with an ear flick.
9. **Frames 242 to 250.** Piper settles with a regular blink.
10. **Frames 248 to 252.** The blep pops out with `ease.outBack`. This is the punchline. Nothing else starts until it
    has landed, and she keeps the blep for the rest of the film.
11. **Camera.** The frame tightens on Piper over frames 190 to 208 with `ease.inOut`.

| Framing | Tighten | Result |
| --- | --- | --- |
| Portrait | 1.0 to 1.35 times, centred on Piper's head | Her head is about 245 px tall and her eyes about 70 px wide. The spaniels' outer ears may crop at the frame edges, never their eyes. |
| Landscape | 1.0 to 1.2 times, centred on her head | The spaniels' heads stay fully in frame, their tops about 20 percent from the top edge. |

### (e) Special delivery: frames 250 to 285

1. **Frames 250 to 262.** The frame eases back a little (portrait 1.35 to 1.2 times, landscape 1.2 to 1.1 times) so
   Nala's head, paws and stick are in frame.
2. **Frames 252 to 258.** Nala glides half a step in toward the present and lowers her head (the anticipation),
   setting her blade against the present's far side.
3. **Frames 256 and 259.** Two small lining-up taps. The present squares up to the camera (`spin` to 0), with a 1-frame
   squash on each tap.
4. **Frames 259 to 266.** A 5-frame wind-up (`stickAngle` -0.3), then on frames 264 to 266 the gentle push: a putt,
   not a shot. Her follow-through (frames 266 to 276) has a big happy squint, a tongue flap and a two-bounce settle.
5. **Frames 264 to 285.** The present comes to the viewer.
   - **Size.** Grow its scale in log space (s = s0 times (s1 / s0) to the power t). Move quickly for the first 4
     frames, ease through the slow-motion middle and settle into `endPose` on frame 285. It must never grow
     explosively, the way a real approach to a camera would.
   - **Slow motion.** From frame 268 the slowed clock runs, `fs = 268 + 0.3 (f - 268)`. The snow hangs, the ribbon
     tails stream back slowly and the bow loops shiver.
   - **The tag flip, frames 271 to 281.** `tagFlip` goes from 0 to 1 as a card flip about the tag's long axis, in the
     lid's plane. Scale the tag's width by |cos(pi x tagFlip)|, showing the plain kraft back until 0.5 and the front
     after that. Lift it a little off the lid with a soft shadow, and land it with a 2-frame settle. Face up, it reads
     "Andy's Christmas list" and lies where the page's tag lies.
     - The best source for the front face is the page's own art. Crop the tag from `assets/top_<aspect>.png` in
       `preload` and use it as the face, so the lettering is exactly the page's.
     - If you draw the lettering instead, use a system old-style serif (`'Hoefler Text'`, `'Iowan Old Style'`,
       Georgia) in `#2b1c10`, sized and placed as on the page, so the crossfade doesn't show the words twice.
   - **The look down, frames 266 to 284.** `tilt` goes from 0.3 to 1 with `ease.inOut`. `horizonY` rises by about
     45 percent of the frame height, so the dogs and lights drift up and out of the top of the frame. The present's
     screen point eases from its projected spot to the `(x, y)` of `endPose`.
   - **The crossfade, frames 277 to 285.** `endBlend` goes from 0 to 1, crossfading the cartoon lid into `topImage`.
     The foreground snow fades out by frame 283.
   - **Frame 285.** `drawPresent` at exactly `endPose(W, H, aspect)` with `endBlend` 1, so this frame is
     pixel-identical to `assets/end_<aspect>.png`.
6. **The dogs.** Behind the present, until it covers them, they hold a slow-motion tableau: Nala's happy squint,
   Oliver's slow wag and grin, and Piper's blep with a slow, contented blink starting on frame 270.

**The lid must already have the page's layout while it flies,** so the crossfade reads as one object:

- the ribbon band runs along the far edge, with the two-loop bow and its two tails in the middle;
- red-and-white twine runs from the knot toward the viewer to the tag's punched hole;
- the tag is turned about 4.5 degrees clockwise and has both top corners clipped.

In the end frames:

| Framing | Ribbon band | Tag |
| --- | --- | --- |
| Portrait | rows 64 to 119 | about x 100 to 936, y 260 to 884 |
| Landscape | rows 48 to 86 | about x 586 to 1304, y 160 to 584 |

From the dogs' eye level the bow stands up over the box's far edge like a crown, the band wraps down the two side
faces near the back, and the front face is plain paper with gold twinkles.

| Framing | What fills the frame on frame 285 |
| --- | --- |
| Portrait | The middle 1080 px of the lid's width and its full depth. The band runs along the top edge with the bow at top centre, and the twine runs down to the tag in the upper half. |
| Landscape | The lid's full width and its far 1080 px. The band runs along the top edge, with the tag just below the bow. |

### (f) The hold: frames 286 to 300

`env.assets.end`, full frame, and nothing else, for 15 frames. The page fades in over it. Frame 285 already matches
it, so the cut to the still image is invisible.

## 6. Avoid

### Creepy

- Anything realistic: fur strands, wet or detailed eyes (iris rings, whites, wet highlights), real-looking noses,
  teeth or gums. This is what sank the 3D version.
- Mixed realism, such as a textured or photographic background behind flat dogs, or the reverse.
- Eyes without highlights, highlights that differ between the eyes or between dogs, small eyes in a big head, or an
  unblinking stare.
- Talking mouths, human hands with fingers, or clothes beyond the bandanas and the sweater.
- Ears pinned flat while smiling, a tucked tail or a stiff, high wag. Those read as fear.

### Cheap

- Black outlines, grey shadows or pure black (Oliver is blue-charcoal).
- A glossy pseudo-3D sheen, gradients on everything, or glow on the dogs.
- Linear tweens, frozen holds, or mirrored "twin" motion: all three blinking, tilting or wagging in sync.
- Boiling lines, jitter, motion blur or smears.
- Multicoloured bulbs everywhere, or extra accents such as coloured sticks or skates.
- `Math.random` (renders stop matching), snow over the final hold, or any jump between frames 285 and 286.

### Off-model

- Nala's tongue on the viewer's right, longer than specified, or drooling. Piper's blep bigger than a tip.
- Piper over 0.58 to the top of her skull, or her ear tips above the spaniels' eyes. Heads bigger than the builds
  above, or legs longer than a third of the height.
- Profile or back views, or a dog dropping to all fours (except Piper's belly slide).
- Peril or pain: cracking ice, open water, hard crashes, a dog flung or squashed flat, or the present hitting the lens.
  It arrives. It doesn't smash.
- Any readable text besides the two bandana names and the tag.
- Borrowed signatures: Snoopy's design or poses, Coca-Cola's bears or bottle, Peppa's profile head, Bluey's palette,
  or lines from Frozen.
