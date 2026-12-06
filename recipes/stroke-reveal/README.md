# Stroke reveal

One hand-drawn brush stroke — a raster made by an image model — paints itself along its own path between steps, and un-paints when you scroll back. The nodes light up as the brush tip reaches them. This replaces the old vector "path draw": **Motion Field has no SVG anywhere**, so the line is a picture, not path data.

Demo: [`index.html`](index.html).

## When to use it

- Process pages ("how it works"), timelines and numbered steps.
- Story pages with a clear direction (from → to, then → now).
- Anywhere four cards in a row feel like four separate things instead of one journey.

Keep the line inside one section: a line that runs the whole page is hard to follow and costs a lot of pixels.

## Make the art (two files)

1. **Generate the stroke** with an image model: *"a single continuous hand-drawn brush-pen line in pure white on a perfectly flat solid chroma green #00FF00 background, starts lower-left, [bends], ends upper-right, NEVER crosses or touches itself, rounded ends, consistent thickness, only one line, no text"*. Ask for the shape your layout needs (wide-and-low for a timeline strip).
2. **Key it**: `python3 tools/cast_cut.py raw/stroke.png --out art --key 00FF00 --max 1200 --quality 90` → `art/stroke.webp` (transparent, ~25–45 KB).
3. **Map it**: `python3 tools/stroke_map.py art/stroke.webp` → `art/stroke.map.png`. The map walks the line from one end (`--from left|right|top|bottom`) to the other along the stroke itself, 0 → 255. It follows the bends, so a self-crossing line would short-cut — regenerate instead.

## How it works

1. `assets/stroke-reveal.js` loads both images into a canvas and keeps only the stroke's own pixels.
2. `line.set(p)` shows every pixel whose map value is below `p`, with a smoothstep-feathered leading edge (`soft`), so the line grows exactly the way a brush would draw it.
3. On scroll, progress is `clamp((innerHeight * 0.9 - rect.top) / (rect.height + innerHeight * 0.55), 0, 1)`; a short rAF loop lerps toward it.
4. `line.head(p)` returns where the brush tip is (0–1 of the box). The demo places the four nodes at `head(cut[i])`, so they sit on the line whatever the image model drew.
5. Scroll back and the line retraces, because the reveal is a pure function of scroll.

## Knobs

| Knob | Where | Default | Effect |
|---|---|---|---|
| `color` | `MFStroke.mount` | `#3fdcff` | tint; alpha (and so the brush texture) is kept. Omit to keep the painted colour. |
| `soft` | `MFStroke.mount` | `0.04` | length of the feathered brush tip. |
| start / travel | `target()` | `0.9` / `0.55` | when the draw starts and how much scroll it spans. |
| `cut[]` | JS | `0, 0.34, 0.66, 1` | progress at which each node lights up (and where it sits). |
| lerp | JS | `0.12` | `0.06` floaty, `1` locked to the scrollbar. |
| ghost | CSS `.path-ghost` | `opacity .1` | the faint full line under the reveal. |

## Reduced motion

The line is painted completely, every node and step is lit, and the progress meter reads 100%. No scroll work happens.

## Performance

- Only the stroke's pixels (~8 % of the canvas) are rewritten per frame, one `putImageData`, only while progress moves.
- The rAF loop stops once the current value settles on the target.
- Two images, ~60 KB together. Serve over http(s): canvas pixel reads are blocked on `file://`.

## Files

- `index.html` – demo (HTML, CSS and JS inline; uses `../../assets/stroke-reveal.js`).
- `art/stroke.webp`, `art/stroke.map.png` – the generated stroke and its reveal map.
- `prompt.md` – copy-paste prompt for an agent.
