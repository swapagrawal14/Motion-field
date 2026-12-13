# Image to motion

![Image to motion demo: Dr. Swapnil Agrawal's 3D portfolio cover rebuilt as live layers](preview.webp)

Turn **any flat image** (a cover, a poster, a 3D render, a drawing, a character sheet) into a **layered, interactive
page**: springy HTML title letters, cutout layers with pointer and scroll parallax, an effects menu per layer, a
blinking and waving character rig, particles, rooms that open in a bottom sheet, and a promo reel rendered from the
same page. Raster only, no SVG, no dependencies.

The demo is Dr. Swapnil Agrawal's 3D portfolio cover (`templates/portfolio-3d/`), rebuilt from `layers.json` by
`tools/animate_image.py build`. Serve the repo root (the demo loads its art from `../../templates/portfolio-3d/`):

```bash
python3 -m http.server 8080   # then open http://localhost:8080/recipes/image-to-motion/
```

## When to use it

- Someone hands you an image they made and says "make it move": a portfolio cover, a book cover, an event poster,
  a product hero, a mascot sheet.
- You want the page and its launch video from the same source.

Keep one stage per page. The layers are the show; the rooms below hold the real content.

## How it works

| Piece | What it does |
|---|---|
| `layers.json` | the plan: palette, title, one entry per layer (position as % of the stage, depth, effects, what it opens), particles, rooms, CTA |
| `stage.css` | stage, extruded title letters, layer positions (desktop + `mobile` overrides), the effects menu, entrance, bottom sheet |
| `stage.js` | one rAF loop for parallax (pauses offscreen and in hidden tabs), tilt, squash, rig wave, split-layer groups, room sheet, magnetic CTA, canvas particles |
| `../../assets/rig-player.js` | plays the character rig (`tools/rig.py align` frames: blink, waveUp, waveDown) |
| `../../assets/ui-sound.js` | muted-by-default UI sounds (`data-sfx`) |

## The layer contract

```html
<section class="itm-stage" data-itm-stage>
  <h1 class="itm-title itm-title--extrude" data-itm-title data-effect="spring" style="--x:50%;--y:52%;--fs:min(19.6vw,42svh)">PORTFOLIO</h1>
  <div class="itm-layer" data-effect="bob glow" data-depth="0.7" style="--x:66%;--y:11%;--w:10%;--z:2;--glow:rgba(214,30,36,.7)">
    <button class="itm-hit" type="button" data-open="books" aria-label="Horror book: Books & Horror"><img src="book.webp" alt=""></button>
  </div>
  <canvas class="itm-particles" data-itm-particles="sparkle" data-count="34"></canvas>
</section>
<section class="itm-room" id="books" data-room>…</section>
```

## Knobs (per layer in `layers.json`)

| Key | Meaning |
|---|---|
| `x`, `y`, `w`, `z` | top-left and width in % of the stage, stacking order; `mobile: {x, y, w}` for portrait phones |
| `depth` | parallax strength, 0 (still) to ~1.4 (front); split parts of one figure share one depth |
| `effects` | any of `bob` · `sway` · `pop-hover` · `spin-hover` · `glow` · `tilt` · `squash-click` · `hair-sway` · `blink` · `breathe` · `arm-wave` |
| `glow` | the glow colour for the `glow` effect (any CSS colour, e.g. `rgba(214,30,36,.7)`); default warm gold |
| `origin` | transform-origin for the part presets (`hair-sway`, `blink`, `breathe`, `arm-wave`), e.g. `"50% 8%"` |
| `group` | split parts of one figure (a Ming rig): hover or click any part and the group's `arm-wave` parts wave |
| `bob_s`, `bob_d` | bob / sway period and phase in seconds, so props never move in lockstep |
| `fly` | entrance offset in px `[x, y]` |
| `open` / `href` / `tip` / `sfx` | what a click opens (a room id) or links to, its hover label and sound |
| `rig`, `wave`, `zones` | a `rig-player.js` character: wave on hover/click, plus hit zones that open rooms |

Title: `text`, `x`, `y`, `size`, `extrude` (3D red side + gradient face), `effect: "spring"`, `color`, `mobile`.
Particles: `sparkle` · `dust` · `embers` · `snow` · `petals` · `bubbles`, with `count` and `color`.

## Reduced motion

No parallax, particles, idle bob, blink, sway, wave or entrance; the sheet appears without sliding. Every room and
link still works. Hover tips are hidden on touch (labels live in `aria-label`).

## Performance

One rAF loop for every parallax layer, stopped offscreen and when the tab is hidden; particles on one canvas
(max 160) with the same pausing. Only `transform`, `translate`, `opacity` and `filter` animate. The demo weighs
~330 KB with fonts (LCP 2.4 s on throttled mobile in `tools/qa.py`).

## Make one from your own image

```bash
# one command: split into layers, build the page (and with --reel, render the promo)
python3 tools/animate_image.py auto cover.png --backend ming-space --mode rig --out sites/mine --title PORTFOLIO

# or step by step
python3 tools/animate_image.py plan    cover.png --name mine --out work/mine --title PORTFOLIO
python3 tools/animate_image.py extract cover.png --backend ming-space --mode design --layers 6 --out work/mine --site sites/mine
python3 tools/animate_image.py build   work/mine/layers.json --out sites/mine
python3 tools/animate_image.py promo   work/mine/layers.json --site sites/mine --run
```

Layer backends: `ming-space` (the public Hugging Face Space, ZeroGPU), `sglang` (your own SGLang server), `local`
(the official `infer.py` on an 80 GB GPU) or `chroma` (offline: crop + key a flat background). See
[`docs/guides/portfolio-3d-how-it-was-made.md`](../../docs/guides/portfolio-3d-how-it-was-made.md) for the full story.

Crafted by Dr. Swapnil Agrawal, BDS.
