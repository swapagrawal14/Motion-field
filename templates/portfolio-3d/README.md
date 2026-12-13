# Portfolio 3D · a 3D cover rebuilt as a living page

<p align="center"><a href="media/promo_16x9.mp4"><img src="media/promo-preview.gif" alt="Portfolio 3D promo: the PORTFOLIO letters rise, Dr. Swapnil Agrawal's 3D character waves from the giant molar, a horror book opens the Books &amp; Horror room" width="720"></a><br>
<sub><b>▶ <a href="media/promo_16x9.mp4">Watch the 22 s promo (16:9, with sound)</a></b> · rendered from this page by <code>tools/promo.py --both --sfx --cursor</code> · <a href="../../docs/guides/portfolio-3d-how-it-was-made.md">How it was made</a></sub></p>

Dr. Swapnil Agrawal's portfolio cover (a Pixar-style render of her sitting on a giant molar, sketching, with
huge red **PORTFOLIO** letters behind and paper planes, laptops and horror books floating around) rebuilt as
**layers you can touch**. It is the worked example for [`tools/animate_image.py`](../../tools/animate_image.py)
and [`recipes/image-to-motion/`](../../recipes/image-to-motion/): any flat image becomes a layered, interactive
hero plus a promo video.

```bash
python3 -m http.server 8080 -d templates/portfolio-3d     # then open http://localhost:8080
python3 tools/qa.py templates/portfolio-3d/
python3 tools/promo.py templates/portfolio-3d/ --script templates/portfolio-3d/promo-shots.json --both --sfx --out promo.mp4
```

## What is on the page

| Layer / element | Made from | Moves | Does |
|---|---|---|---|
| **PORTFOLIO** letters | real HTML text, Oswald 700; face = gradient text, extrusion = stacked `text-shadow` on `::before` | rise in with an 55 ms stagger; spring up and tilt on hover; squash-and-stretch boing on click | the page's h1 |
| Her on the tooth | one generated neutral + 3 edits (blink, waveUp, waveDown), keyed with `cast_cut.py --despill all`, registered with `rig.py align` | drops in, breathes, blinks at random, waves once on arrival | hover/tap her: she waves; tap the tooth: **Dental Tools** |
| Paper planes ×2 | generated cutout | float (CSS bob), pointer parallax at their own depth | open **Say hello** |
| Laptops ×2 | generated cutout | float, parallax | open **AI Builds** |
| Horror books ×2 | generated cutouts | float, parallax | open **Books & Horror** |
| Cover lines | CSS (`.rule`: a 2 px line with two dots) | fade in | "DR. SWAPNIL AGRAWAL ●—● 2026", "DENTIST · AI BUILDER ●—" / "—● DESIGNER · AUTHOR" |

Rooms open in a bottom sheet (`<dialog>`, Esc / backdrop / Close, focus returns to the prop) whose cards deal in
one by one; the same rooms are ordinary sections further down, so the page works with JS off and for search.
Magnetic **Write to Dr. Swapnil** CTA, UI sounds muted by default (toggle in the bar), tooltips on hover/focus.

## Rules it follows
- **No SVG anywhere** (her house rule): pictures are WebP cutouts, lines and dots are CSS, the favicon is a PNG.
  `python3 tools/design_lint.py --svg-only templates/portfolio-3d/` reports no SVG.
- **Reduced motion**: no parallax, no bob, no entrance, no idle wave; the sheet appears without sliding.
- **Offscreen / hidden tab**: the parallax loop and the rig loop stop.
- **Touch**: no pointer parallax, no hover-only meaning (every prop is a button with a label).
- Credit is "Dr. Swapnil Agrawal, BDS" everywhere.

## Swap in your own image
Run `python3 tools/animate_image.py plan your-cover.png --name you` and follow the generated `ANIMATE.md`; it
writes the same layer contract this page uses (`[data-depth]`, `[data-open]`, `[data-wave]`, `.l`). See
[`recipes/image-to-motion/`](../../recipes/image-to-motion/).

## Known limits
- The character cutout is ~425×778 px (the generator's resolution at that framing), sharp at 1×, slightly soft on
  retina at full height.
- The accent budget (red under 10 % of the first screen) is tight because the letters *are* the cover; it passes
  at ~9.8 %. Make the letters bigger and `design_lint.py` will tell you.
