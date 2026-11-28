# Ingredient ballet (Masala Chai)

A pinned scroll story built from photoreal cutouts. A dark hero shows the finished product (chai pouring into a kulhad). As you scroll, cream opens out of the cup like a spotlight, the chai **unravels into a spiral ribbon** and its seven spices burst out around it, each with a thin leader-line label. Keep scrolling and everything **falls back into the cup**, which settles on a brass plate under one headline and one CTA pill ("Order a flask").

It follows the "ROSSO / love at first twirl" Pinterest pattern: one hero object that comes apart and goes back together, editorial serif type, a small nav, lots of calm space. The art is photoreal and the type is serif, never flat clipart.

Demo: [`index.html`](index.html). It works from `file://`: no build, no CDN, fonts self-hosted. About 500 KB in total.

## When to use it

- Food, drink, skincare, perfume, supplements: any product whose **ingredients are the story** ("what's inside").
- A single-product landing page or a launch microsite where one big scroll moment carries the page.
- When you have (or can generate) a photoreal hero shot plus 5–8 ingredient cutouts with matching light.

Don't use it for a page that needs several big moments, or when you only have flat illustrations. A spiral of clipart around a vector cup is the exact look this recipe exists to replace. Never stack it straight after another pinned section.

## How it works

1. **One canvas, one number.** The stage is `560vh` tall with a `position: sticky` 100vh pin. Scroll gives `p = clamp(-rect.top / (height - innerHeight))`, eased toward the target with a lerp (`0.14`) so the scrub glides. `frame(p)` is a **pure function of p**: the same p always draws the same picture. Scrolling back up rewinds it, and the reduced-motion path and the QA screenshots reuse it.
2. **Timeline** (`T` in the script):
   | p | beat |
   |---|---|
   | 0 – .10 | hero: dark chai-brown, warm glow, cup bobbing slightly, headline + "Explore the blend" |
   | .08 – .26 | cream opens as a growing circle out of the cup (no muddy colour mix); hero copy lifts away |
   | .10 – .34 | the cup drifts to centre and dissolves; the ribbon is revealed from the bottom up (clip rect); ingredients burst out of the rim along quadratic arcs, staggered, spinning to rest |
   | .31 – .61 | **the ballet**: slow orbit wobble, leader lines draw on (dot → kink → run), DOM labels slide in |
   | .65 – .88 | the plate rises in; the spiral shrinks onto the kulhad and drains into it (clipped at the rim); every ingredient drops into the cup mouth and fades |
   | .82 – 1 | "Your cup is waiting." + the outlined CTA pill |
3. **Depth.** Each ingredient has a `z`. Items with `z < 0` are drawn behind the ribbon, the rest in front. Four unlabelled props add camera depth: two **near** ones are big and pre-blurred (blurred once into offscreen canvases at load, because `ctx.filter` per frame is too slow), and two **far** ones are small and sharp.
4. **Labels** are real DOM text (crisp, selectable, translatable), positioned each frame with `transform`. The leader lines are drawn on the canvas. On mobile each label hangs under its item on a short drop line (above it for the top item) and the notes are hidden.
5. **Cost control.** The hero background (dark fill + radial glow) is cached per size, every bitmap is force-decoded once at load (no first-scroll hitch), and the rAF loop runs only while `p` is still settling and the stage is on screen (IntersectionObserver). The canvas DPR is capped at 2. Measured in headless Chromium while scrubbing: median and p95 frame time 16.7 ms at 1280×800 and 390×844.

## Knobs

| Knob | Where | Default | Effect |
|---|---|---|---|
| `--stage` | CSS `:root` | `560vh` | scroll length of the whole story; shorter = snappier |
| `T` | JS | burst `.10–.32`, labels `.31–.44`, hold `.61`, gather `.65–.88`, serve `.82–.94` | when each beat happens |
| `ITEMS[]` | JS | 7 spices | `k` (file in `art/`), `name`, `note`, `x`,`y` (offset from ribbon centre in ribbon-heights), `s` (width), `z` (depth), `rot`, `side` (`l`/`r` label) |
| `PROPS[]` | JS | 4 | unlabelled depth props; `blur > 0` = near (pre-blurred, drawn last), `0` = far |
| `BG_DARK`, `BG_GLOW`, `BG_CREAM` | JS | chai-brown / warm glow / cream | hero and story backgrounds (mirror `--dark` / `--cream` in CSS) |
| `L` in `resize()` | JS | hero right, ribbon at 56 % x | layout per breakpoint (`M` = under 720 px) |
| lerp | JS `tick()` | `.14` | lower = floatier scrub, higher = tighter |
| `--accent` | CSS | `#c98a3d` | saffron rules and focus ring only (3.4 % of the viewport) |
| copy | HTML | Chai Sutra | brand, headlines, CTA text and target |

## Swapping in your own product (for agents)

1. **Generate the art** with an image model that accepts a reference image. Pass your hero shot as the reference every time so the light matches. Use the prompt pattern "*photoreal studio product photography, warm soft key light from upper left, [object], floating, no shadow, solid flat pure chroma green #00FF00 background, no text*". You need:
   - `hero.webp`: the product in its "moment" (pour, splash, twirl), portrait-ish.
   - `ribbon.webp`: the product as one continuous **spiral** (liquid ribbon, noodle twist, cream swirl, a peel of fabric). Generators output landscape, so ask for a *horizontal* corkscrew and transpose it to vertical. A transpose (rotate + mirror) keeps an upper-left light source upper-left.
   - `served.webp`: the finished, plated or served product, three-quarter view, tightly framed.
   - 5–8 ingredient cutouts. Several can share one sheet ("in one row with generous space between them") and be split by column.
   - **Green ingredients** (basil, mint, tulsi, matcha) cannot be keyed off chroma green, because the leaves get eaten. Generate those on solid **magenta #FF00FF** instead and key the magenta.
2. **Key and compress**: remove the green spill, despill the edges, erode the alpha by 1 px, trim, then export WebP (`quality 82`, `alpha_quality 90`). Keep ingredients ≤ 560 px and heroes ≤ 1100 px. The whole recipe should stay under ~1.5 MB.
3. Replace the files in `art/`, then edit `ITEMS` (names, notes, positions) and the copy. If your served image has the cup or bowl somewhere other than slightly left of centre, adjust `cupX` and `rimY` in `frame()` so the spiral drains into the right spot.
4. Check it: `python3 tools/qa.py recipes/ingredient-ballet/`, plus `window.__ballet(p)` in the console to freeze any moment for screenshots (`window.__balletReady()` tells you the art has decoded).

## Reduced motion

With `prefers-reduced-motion: reduce` there is no scrub and no lerp. The stage shows **three still frames**: the hero (p 0), the labelled ingredient spiral (p .5) and the served cup with the CTA (p 1), switching at the scroll thirds with no transition. The scroll cue stops and every CSS transition is off. All text stays readable in every still.

## Performance

- ~485 KB transferred: 10 WebP cutouts (~310 KB) + 4 font files (~167 KB, Playfair Display + Archivo variable, OFL). LCP is about 0.5 s on the throttled QA load.
- One canvas and no WebGL. Only `transform` and `opacity` move in the DOM. The loop stops when idle and when the stage is off screen.
- The nav slides away (`transform`) once the story has scrolled past, so it never sits on top of the footer.

## Files

- `index.html`: self-contained demo (inline CSS + JS).
- `art/*.webp`: photoreal cutouts (hero, ribbon, served, 7 ingredients).
- `fonts/`: self-hosted woff2 + OFL licences.
- `prompt.md`: copy-paste prompt for an agent.

Crafted by Swapnil Agrawal (BDS intern).
