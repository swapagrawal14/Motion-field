# Prompt: Stroke reveal

Paste this to an agent building a page. Replace the bracketed parts.

---

Add a **scroll-painted brush stroke** through the [process / timeline] section. One hand-drawn line connects [4] steps and paints itself along its own path as the visitor scrolls, retracing when they scroll back. **No SVG anywhere** — the line is a raster made with an image model.

**Art**
- Generate ONE continuous white brush-pen line on flat chroma green `#00FF00` with the image model, shaped for the section ([starts lower-left, two soft bends, ends upper-right]); it must never cross or touch itself.
- Key it: `python3 tools/cast_cut.py raw/stroke.png --out art --key 00FF00 --max 1200 --quality 90`.
- Map it: `python3 tools/stroke_map.py art/stroke.webp` → `art/stroke.map.png` (draw order along the line).

**Behaviour**
- `const line = await MFStroke.mount(canvas, { src, map, color: "[accent]", soft: 0.04 })` from `assets/stroke-reveal.js`; `line.set(p)` per frame.
- Progress = `clamp((innerHeight * 0.9 - rect.top) / (rect.height + innerHeight * 0.55), 0, 1)`; lerp toward it (`0.12`) in a requestAnimationFrame loop that stops when settled.
- Place each node at `line.head(cut[i])`; it lights up when progress passes `cut[i]`, and so does the matching step card.
- Keep a faint copy of the stroke image underneath as the ghost.

**Accessibility and fallbacks**
- Give the art box `role="img"` and an `aria-label` describing the journey; the visible step text stays real HTML.
- `prefers-reduced-motion: reduce`: line fully painted, all steps lit, no loop.

**Look**
Accent-tinted brush line with a soft CSS `drop-shadow` glow, faint ghost line underneath, dark surface. Vanilla HTML/CSS/JS, no build step.

**Done when** there are no console errors, no horizontal overflow at 390px and 1440px, the line is fully painted under reduced motion, and `python3 tools/design_lint.py <dir>` reports no SVG.
