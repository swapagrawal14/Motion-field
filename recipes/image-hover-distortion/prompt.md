# Prompt: Image hover distortion

Paste this to an agent building a page. Replace the bracketed parts.

---

Add a **hover distortion** to the [portfolio / editorial] images. On hover and keyboard focus, the picture ripples through one small WebGL displacement pass (`assets/warp-hover.js`, `MFWarp.mount(box, { src, noise, strength: 0.06 })`), then settles back to the still image on leave. **No SVG anywhere** — no SVG filters, no turbulence filter, no inline SVG elements.

**Art**
- The pictures are rasters from an image model (16:9, no text), WebP ≤ 800 px wide, under 70 KB each.
- The displacement plate is a generated film-grain texture, smoothed into a seamless 256 px WebP (red = x push, green = y push).

**Behaviour**
- Each figure keeps a plain `<img>`; the canvas lays over it and only draws while hovered or focused.
- Lerp the warp amount at `0.1` in a rAF loop; stop the loop once it returns to 0.
- Add a tiny `scale(1.015)` push on the figure.

**Accessibility and fallbacks**
- `prefers-reduced-motion: reduce`: the shader never runs; the `<img>` stays still.
- No WebGL: the `<img>` is the result. Figures are focusable; keep a visible focus ring.

**Done when** the image settles perfectly still on leave, the effect works from the keyboard, `python3 tools/design_lint.py <dir>` passes (no SVG), and there are no console errors or overflow at 390px and 1440px.
