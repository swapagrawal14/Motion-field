# How Portfolio 3D was made

<p align="center"><a href="../../templates/portfolio-3d/media/promo_16x9.mp4"><img src="../../templates/portfolio-3d/media/promo-preview.gif" alt="Portfolio 3D promo preview: the PORTFOLIO letters rise, Dr. Swapnil Agrawal's 3D character waves from the giant molar, a horror book opens its room" width="720"></a><br>
<sub><b>▶ <a href="../../templates/portfolio-3d/media/promo_16x9.mp4">Watch the 22 s promo with sound</a></b> · live page: <a href="../../templates/portfolio-3d/">templates/portfolio-3d/</a></sub></p>

This is the full story of [`templates/portfolio-3d/`](../../templates/portfolio-3d/): one flat 3D cover render of
Dr. Swapnil Agrawal turned into a page you can touch (springy letters, a character who blinks and waves, floating
props that open rooms) and then into a promo video, using only Motion Field's own tools. The last section shows
how to do the same with **any** image through `tools/animate_image.py`, with Ming-Image as an optional layer
splitter.

Everything is raster: WebP cutouts, CSS lines and dots, a PNG favicon. No SVG anywhere (her house rule).

**Contents**

1. [The source: a cover, then a 3D render](#1-the-source-a-cover-then-a-3d-render)
2. [The layer plan](#2-the-layer-plan)
3. [Generating her and the props on chroma green](#3-generating-her-and-the-props-on-chroma-green)
4. [Keying with cast_cut](#4-keying-with-cast_cut)
5. [Rigging the blink and the wave](#5-rigging-the-blink-and-the-wave)
6. [The HTML letters and their extruded red](#6-the-html-letters-and-their-extruded-red)
7. [Parallax, bob and the hover/click interactions](#7-parallax-bob-and-the-hoverclick-interactions)
8. [The room sheets](#8-the-room-sheets)
9. [The QA gates](#9-the-qa-gates)
10. [The promo: promo-shots.json and promo.py](#10-the-promo-promo-shotsjson-and-promopy)
11. [Do the same with ANY image](#11-do-the-same-with-any-image)

---

## 1. The source: a cover, then a 3D render

It started as a print-style portfolio cover: huge condensed red **PORTFOLIO** letters with a character in front.
From her photo, that became a 3D render in a Pixar-like style: Dr. Swapnil Agrawal sitting on a giant white molar
(she is a dentist), sketching in a notebook, with paper planes, two laptops and two horror books (she writes
horror) floating around the letters. Cream background `#ECE8DE`, red `#D61E24`.

![The source render: Dr. Swapnil Agrawal on a giant molar in front of red PORTFOLIO letters, with paper planes, laptops and horror books](img/pf3d-source.webp)

A render like this is one flat picture. To make it move, every thing that should move has to become its own
layer, and the big type has to become real text.

## 2. The layer plan

`animate_image.py plan` reads the image (size, background colour from the border, a 6-colour palette, the accent)
and writes the plan, the prompt pack and a checklist:

```bash
python3 tools/animate_image.py plan /path/to/port3d.png --name swapnil-cover --out work/pf3d/itm \
  --title PORTFOLIO --style "3D Pixar-style render, soft studio light" \
  --likeness /path/to/her-photo.jpg \
  --layer "her|character|the young woman sitting on the giant white molar tooth, sketching" \
  --layer "plane|prop|one white paper plane" \
  --layer "laptop|prop|one small open laptop" \
  --layer "book|prop|the horror book with the skull"
python3 tools/animate_image.py grid /path/to/port3d.png --out work/pf3d/itm/grid.png
```

`grid.png` draws a labelled 10 % grid over the render so every layer's box can be read off as % of the stage.
The final plan, one entry per layer, became this (the full file is
[`recipes/image-to-motion/layers.json`](../../recipes/image-to-motion/layers.json)):

| Layer | Role | Depth | Effects | Click opens |
|---|---|---|---|---|
| PORTFOLIO | HTML title | 0 (z 1) | spring letters, boing on click | — |
| her on the tooth | rigged character | 0.25 | breathe, blink, wave | tooth zone → Dental Tools |
| plane ×2 | prop | 0.9 / 0.6 | bob, spin-hover / sway | Say hello |
| horror book (skull) | prop | 0.7 | bob, glow (red) | Books & Horror |
| laptop ×2 | prop | 0.5 / 1.1 | bob, tilt / pop-hover | AI Builds |
| horror book (eye) | prop | 1.2 | bob, pop-hover, squash-click | Books & Horror |

Depth is the parallax strength: small numbers sit behind (her, close to the letters), big numbers float in front.

## 3. Generating her and the props on chroma green

Image models do not reliably return transparent PNGs, but they reliably return an object on a flat colour. So
every layer was **regenerated alone on pure chroma green `#00FF00`**, with the source render attached as the FIRST
reference (so the look matches) and, for her, the real photo as an extra reference for likeness. The prompts come
straight from `work/pf3d/itm/prompts.md`; for her:

```text
Recreate ONLY the young woman sitting on the giant white molar tooth, sketching from the FIRST reference image,
exactly as it appears there: same 3D Pixar-style render, soft studio light, same pose, same proportions, same
colours, same face and identity (the extra reference photos are the real person: keep the likeness). Full
figure, centred, generous margin, nothing touching the image edges. Background: perfectly flat solid pure chroma
green #00FF00 everywhere, no floor, no ground shadow, no text, no other objects from the scene.
```

and for each prop:

```text
Recreate ONLY the horror book with the skull from the FIRST reference image, exactly as it appears there: same
3D Pixar-style render, soft studio light, same angle, materials and colours. One object, centred, wide margins,
nothing touching the edges. Background: perfectly flat solid pure chroma green #00FF00, no shadow, no other
objects, no text, no green on the object itself.
```

| Her, neutral, on green | A prop on green |
|---|---|
| ![Her neutral generation on chroma green](img/pf3d-her-green.webp) | ![The skull horror book on chroma green](img/pf3d-book-green.webp) |

Check the set side by side and regenerate any outlier (wrong angle, a colour shift, an object touching the edge).

## 4. Keying with cast_cut

`tools/cast_cut.py` keys the green out, unmixes the anti-aliased edge so there is no green fringe, crops to the
alpha box and writes a WebP at about 2× display size:

```bash
# props: crop + key + WebP
python3 tools/cast_cut.py work/pf3d/raw/mf_plane.png work/pf3d/raw/mf_laptop.png work/pf3d/raw/mf_book.png \
  work/pf3d/raw/mf_book_eye.png --key auto --despill all --max 440 --out templates/portfolio-3d/assets/props
# her frames: keep the full canvas so rig.py can register them onto each other
python3 tools/cast_cut.py work/pf3d/rig_src/swapnil-*.png --key auto --despill all --keep-canvas --out work/pf3d/keyed
```

- `--key auto` reads the key colour off the image border (the green the model actually painted).
- `--despill all` removes green spill from **every** pixel, not just the edge, and hands half of it back as
  neutral light. Without it the glossy white tooth, the white planes and the laptop screens pick up a green cast.
- `--keep-canvas` writes a transparent PNG on the original canvas instead of cropping: every frame of the rig must
  keep the same canvas for alignment.

`animate_image.py cut work/pf3d/itm/layers.json --site <site>` runs both of these for every layer in the plan.

## 5. Rigging the blink and the wave

A frame-set rig is **one neutral drawing plus edits of that same drawing**, so her body never moves between
frames and a swap reads as acting. Three edits of the neutral were generated (never an edit of an edit):

```text
Edit this exact image. Keep everything identical: the same character, body, pose, size, position in the frame,
framing and canvas, same 3D Pixar-style render, soft studio light, same solid pure chroma green #00FF00
background. Change ONLY the eyes: both eyes gently CLOSED in a natural blink, eyelids matching the skin. Smile
unchanged. Everything else stays pixel-identical. No text, no shadow, no motion lines, no new objects.
```

`waveUp` raises the viewer's-right arm beside the head, palm out; `waveDown` holds it at shoulder height mid-wave.
Then `rig.py align` keys and registers every frame onto the neutral and writes the player's manifest:

```bash
python3 tools/rig.py align work/pf3d/keyed/swapnil-neutral-green.png work/pf3d/keyed/swapnil-blink.png \
  work/pf3d/keyed/swapnil-waveUp.png work/pf3d/keyed/swapnil-waveDown.png \
  --name swapnil --out templates/portfolio-3d/assets/rigs/swapnil --max 1100
```

![Rig frames: neutral, blink, waveUp, waveDown](img/pf3d-rig-frames.webp)

The alignment report in `manifest.json` gave body IoU 0.996 (blink) and 0.992 (wave): one crisp drawing in
`check.png`. On the page, `assets/rig-player.js` plays it:

```html
<div class="rig" data-rig="assets/rigs/swapnil/manifest.json" data-rig-hover="off" data-rig-bob="3"
     role="img" aria-label="Dr. Swapnil Agrawal as a 3D character on a giant molar"></div>
<script src="assets/rig-player.js" defer></script>
```

Idle: a 3 px breathing bob and random blinks. She waves once on arrival, and again on hover or tap
(`player.wave(ms)` alternates waveUp/waveDown).

## 6. The HTML letters and their extruded red

PORTFOLIO is real text (Oswald 700, self-hosted), split into one span per letter so each can spring. The 3D
extrusion is CSS only:

```css
.l { position: relative; display: inline-block; color: transparent; transform-origin: 50% 100%;
  transition: transform .55s cubic-bezier(.34,1.56,.64,1); }
.l::before, .l::after { content: attr(data-l); position: absolute; left: 0; top: 0; }
.l::before { z-index: -1; color: #8E0F14;                      /* the side: stacked shadows = depth */
  text-shadow: -.006em .003em 0 #8E0F14, -.012em .006em 0 #8E0F14, -.018em .009em 0 #8E0F14,
               -.024em .012em 0 #8E0F14, -.030em .015em 0 #8E0F14, -.04em .06em .06em rgba(0,0,0,.22); }
.l::after { background-image: linear-gradient(176deg, #EE3E43, #D61E24 30%, #AD131A);  /* the lit face */
  -webkit-background-clip: text; background-clip: text; color: transparent; }
.l:hover { transform: translateY(-.07em) rotate(-3deg) scale(1.05); }
```

Set `background-clip` **after** the gradient: the `background` shorthand resets the clip and paints solid red
blocks instead of letters. Letters rise in with a 55 ms stagger; a click plays a squash-and-stretch boing.

## 7. Parallax, bob and the hover/click interactions

- **Parallax:** every layer with `data-depth` follows the pointer (`depth × 26 px` across, `× 18 px` down) and
  drifts on scroll, eased with a lerp in **one** `requestAnimationFrame` loop that stops when the hero is offscreen
  or the tab is hidden. It moves the `translate` property, so CSS animations on `transform` keep running.
- **Bob:** props float with a CSS keyframe (`translate3d` + a 2° rotation), each with its own period and phase
  (`--bob-s`, `--bob-d`) so nothing moves in lockstep.
- **Hover/click:** each prop is a `<button>` with an `aria-label` and a tooltip: `pop-hover` scales and tilts,
  `spin-hover` turns the plane, `tilt` follows the pointer in 3D, `glow` adds a drop-shadow halo in the layer's own
  colour (the skull book glows red, `--glow: rgba(214,30,36,.7)`), `squash-click` squashes on press. Her upper half
  waves; the tooth below her is a hit zone that opens Dental Tools.
- **Touch:** no pointer parallax and no hover-only meaning. **Reduced motion:** no parallax, bob, entrance or
  idle wave.
- UI sounds (`assets/ui-sound.js`) are procedural and **muted by default**, with a toggle in the bar.

## 8. The room sheets

Every prop opens a "room" in a bottom sheet: a `<dialog>` that slides up, closes on Esc, the backdrop or Close,
and returns focus to the prop that opened it. Its cards deal in one by one with a small tilt. The same rooms are
ordinary sections further down the page, so it works with JS off and for search.

![The Books & Horror room open in its bottom sheet](img/pf3d-sheet-books.webp)

Rooms: **Dental Tools** (her browser tools for dental students), **AI Builds** (her open-source repos),
**Books & Horror** (her four Notion Press books) and **Say hello** (LinkedIn, YouTube, X, GitHub). Real content
only, no placeholders.

## 9. The QA gates

Every page runs three gates before anyone sees it:

```bash
python3 tools/qa.py templates/portfolio-3d/          # console, failed requests, overflow at 390 + 1440, reduced motion, LCP, weight
python3 tools/design_lint.py templates/portfolio-3d/ # accent budget, pinned sections, layout animation, durations, will-change
python3 tools/taste_lint.py templates/portfolio-3d/  # type, tokens, motion, grids, depth, copy
```

| Desktop (1440) | Mobile (390) |
|---|---|
| ![QA desktop screenshot](img/pf3d-qa-desktop.webp) | ![QA mobile screenshot](img/pf3d-qa-mobile.webp) |

![qa.py contact sheet: desktop and mobile, scrolled and reduced-motion passes](img/pf3d-qa-contact-sheet.webp)

The tight one is the accent budget: the red letters *are* the cover, so red must stay under 10 % of the first
screen. It passes at about 9.8 %; make the letters bigger and `design_lint.py` says so.

## 10. The promo: promo-shots.json and promo.py

The video is directed, not screen-recorded: [`promo-shots.json`](../../templates/portfolio-3d/promo-shots.json)
lists beats (wait, hover a letter, click letters, click her so she waves, open each room and close it, scroll to
the CTA) with captions and sounds. `promo.py` replays them in a real browser at 16:9 and at the true 9:16 phone
layout, opens cold (the page's own entrance from frame 0), scores sfx on every beat and shows a cursor that
glides to each target and pulses on click:

```bash
python3 tools/promo.py templates/portfolio-3d/ --script templates/portfolio-3d/promo-shots.json \
  --both --sfx --cursor --out promo.mp4         # writes promo_16x9.mp4 + promo_9x16.mp4
ffmpeg -ss 5 -i promo_16x9.mp4 -frames:v 1 f.jpg   # check frames before sending
```

| 16:9 frames | 9:16 frames |
|---|---|
| ![16:9 promo contact sheet](img/pf3d-promo-sheet-16x9.webp) | ![9:16 promo contact sheet](img/pf3d-promo-sheet-9x16.webp) |

The repo's preview GIF was cut from the 16:9 file with ffmpeg:

```bash
ffmpeg -ss 0.4 -t 7.6 -i promo_16x9.mp4 -vf "fps=10,scale=720:-1:flags=lanczos,split[a][b];\
[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" \
  -loop 0 promo-preview.gif
```

## 11. Do the same with ANY image

`tools/animate_image.py` packages this whole pipeline for any image, on the engine in
[`recipes/image-to-motion/`](../../recipes/image-to-motion/):

```bash
# one command: split into layers -> build the page (-> --reel renders the promo)
python3 tools/animate_image.py auto my-cover.png --backend ming-space --mode design --layers 6 --out sites/mine --reel
```

Step by step, when you want control:

```bash
python3 tools/animate_image.py plan    my-cover.png --name mine --out work/mine --title "MY TITLE"
python3 tools/animate_image.py grid    my-cover.png --out work/mine/grid.png
python3 tools/animate_image.py extract my-cover.png --backend ming-space --mode rig --out work/mine --site sites/mine
python3 tools/animate_image.py build   work/mine/layers.json --out sites/mine
python3 tools/qa.py sites/mine/ && python3 tools/design_lint.py sites/mine/ && python3 tools/taste_lint.py sites/mine/
python3 tools/animate_image.py promo   work/mine/layers.json --site sites/mine --run
```

**Ming as the optional layer splitter.** Instead of regenerating every layer on green (sections 3 and 4),
`extract` can ask [Ming-Image-0.2-Design-Layer](https://huggingface.co/inclusionAI/Ming-Image-0.2-Design-Layer)
(inclusionAI, MIT licence, 6B DiT, released 1 December 2026) to split the image into ordered RGBA layers with the
input's aspect ratio:

| `--mode` | What Ming returns | Motion `extract` gives it |
|---|---|---|
| `design` (`--layers 1-12`) | the design's own layers (type, objects, background) | front-to-back parallax; small layers bob and pop |
| `rig` (`--parts` optional) | a character's front hair, eyes, brows, mouth, head, topwear, arms, bottomwear, legs, back hair, background | one shared depth and `group`; `hair-sway`, `blink`, `breathe`, `arm-wave` on hover/click |
| `bbox` (`--boxes "id:x0,y0,x1,y1"`, 0-1) | each boxed object, then the remaining background | parallax, bob, pop |

Backends: `ming-space` (the free Hugging Face Space through `gradio_client`; set `HF_TOKEN` for more ZeroGPU
quota), `sglang --server http://host:30000` (your own `sglang serve`), `local --ming-repo ~/Ming-Image` (the
official `infer.py`, one 80 GB GPU), or `chroma --box id=x,y,w,h` (the offline fallback: crop and key a flat
background, then paint the cuts out of the background layer). Raw layers are kept in `work/mine/ming/` with
`ming.json` (prompt, order, boxes). If a backend fails, nothing is faked: `extract` stops with the error.

When splitting is not enough (a character that should blink with closed eyelids, or wave a real hand), go back to
sections 3 to 5: regenerate the neutral on green and rig the frames. The two paths combine: a Ming split for the
scene, a rig for the star.

---

Crafted by Dr. Swapnil Agrawal, BDS. Made with Motion Field.
