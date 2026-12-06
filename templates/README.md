# Templates

Starter pages that combine the [recipes](../recipes/INDEX.md). Copy one to `sites/<name>/`, then follow its README.

| Template | For | Moves |
|---|---|---|
| [landing/](landing/) | product / launch page | Lenis smooth scroll, pinned hero shrink, word stagger, tide canvas, marquee, staggered reveals, 3D card wall, progress rail, magnetic CTA |
| [portfolio/](portfolio/) | creative portfolio | letter stagger, infinite marquee, pinned horizontal work gallery, card tilt, count-up stats, drawn process path, hover distortion, magnetic CTA |
| [event/](event/) | event / invite page | letter stagger, countdown, lime marquee, card tilt lineup, drawn schedule path, CSS map with pulsing pin, magnetic ticket CTA, native FAQ accordions |
| [product-launch/](product-launch/) | product launch / waitlist page | letter stagger, count-up stats, floating spec chips, CSS device mock, sticky three-stop tour, CSS link graph, spec tab switcher, timeline, waitlist form |
| [gallery/](gallery/) | image board / portfolio wall | masonry reveal, **six hover treatments** (zoom, desaturate, blur, caption, tilt, glare), custom cursor, floating hover preview, pinned horizontal strip, micro-interaction lab |
| [portfolio-3d/](portfolio-3d/) | a 3D cover image turned into a living portfolio | HTML extruded letters that spring, rigged cutout that blinks and waves (rig-player.js), floating props with pointer parallax that open rooms in a bottom sheet, magnetic CTA, muted UI sounds; no SVG. Worked example for `tools/animate_image.py` |

**No SVG — rasters from image models.** Visuals are CSS, canvas, WebGL or generated rasters (brush strokes,
icons, grain, thumbnails, PNG favicons, keyed to WebP / PNG) — no inline svg elements, no SVG files, data URIs or filters
(`python3 tools/design_lint.py --svg-only templates/` must report no SVG). Every template honours
`prefers-reduced-motion`; all five pass `tools/qa.py` at 390 and 1440. The landing page is the only
one that pulls libraries (Lenis + GSAP); the rest are vanilla. Placeholder copy is marked with
`data-swap`; never ship it or invent stats, prices or testimonials.

`gallery/` is the one image-led template — it ships twelve WebPs and shows what the hover treatments
look like against real artwork. If you want an asset-free board, keep the markup and drop the images.

Design lint every template with `python3 tools/design_lint.py templates/<name>/`.
