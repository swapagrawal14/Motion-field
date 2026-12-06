# Image hover distortion

On hover a generated picture warps through a drifting displacement map — the surface shifts, the edges hold, then it settles when the pointer leaves. One tiny WebGL pass per image (`assets/warp-hover.js`, global `MFWarp`). **No SVG**: the pictures and the noise plate are rasters from an image model.

Demo: [`index.html`](index.html).

## When to use it

- Portfolio covers, editorial cards, product photography that should feel alive.
- Anywhere a flat image is the only static thing in an otherwise kinetic layout.

Keep the push subtle (strength 0.04–0.08). Strong values look like a broken image, not a design choice.

## How it works

1. Each figure holds a plain `<img>` (the generated picture, WebP). `MFWarp.mount(box, {src, noise})` lays a `<canvas>` over it.
2. The fragment shader samples the picture at `uv + (noise.rg − 0.5) × amount`, reading the noise plate twice at different scales and drift directions so the ripple keeps moving instead of freezing. Edges are faded out of the push so the frame never tears.
3. On hover/focus a rAF loop lerps `amount` to 1; on leave it returns to 0, the canvas fades out and the loop stops — the `<img>` underneath is the resting state.
4. `art/warp-noise.webp` (256 px, tileable, red = x push, green = y push) is a generated film-grain plate, block-averaged and smoothed so it reads as liquid, not static.

## Making the art

- Pictures: ask an image model for the subject (16:9, no text), export WebP ≤ 800 px wide, under 70 KB.
- Noise plate: generate a flat film-grain texture, average it down to ~6×6, tile and bicubic-upscale to a seamless 256 px plate, put two different crops in the red and green channels.

## Knobs

| Knob | Where | Default | Effect |
|---|---|---|---|
| `strength` | `MFWarp.mount` | `0.05` (demo 0.06) | max uv push at full warp. |
| `scale` | `MFWarp.mount` | `1.6` | noise tiling; higher = finer ripples. |
| `speed` | `MFWarp.mount` | `1` | drift of the noise plate. |
| `hoverEl` | `MFWarp.mount` | the box | element whose hover/focus drives the warp (e.g. a whole card). |
| in/out | `warp-hover.js` | `0.1` | lerp speed in and out. |

## Reduced motion

`MotionPref` / `prefers-reduced-motion`: the shader never runs and the plain `<img>` stays perfectly still.

## Performance

- One quad, two texture reads per pixel; the canvas only draws while its figure is hovered or focused.
- Device pixel ratio is capped at 2; the canvas follows the box with a `ResizeObserver`.
- Serve over http(s) and keep images same-origin (WebGL textures). No WebGL → the image is simply still.

## Files

- `index.html` – demo (inline HTML/CSS/JS, loads `../../assets/warp-hover.js`).
- `art/` – `dune.webp`, `pool.webp`, `iris.webp` (generated pictures), `warp-noise.webp` (generated displacement plate).
- `prompt.md` – copy-paste prompt for an agent.
