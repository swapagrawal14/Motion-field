# Prompt: Ingredient ballet (pinned scroll story)

Paste this to an agent building a page. Replace the bracketed parts.

---

Build an **ingredient ballet** scroll story for [product, e.g. "our masala chai"]. One pinned section, about 560vh of scroll, drawn on a single 2D canvas. The product comes apart into its ingredients and goes back together. It must look like premium Pinterest web design: photoreal cutouts and editorial serif type. Never flat or cartoon art.

**Art (generate first, one consistent light source)**
- Use an image model that accepts a reference image. Pass the hero shot as the reference for every other image. Ask for "photoreal studio product photography, warm soft key light from upper left, floating, no shadow, solid flat pure chroma green #00FF00 background, no text".
- You need: `hero` (the product in its moment: a pour, splash or twirl), `ribbon` (the product as one continuous vertical spiral; generate a horizontal corkscrew and transpose it), `served` (the finished, plated product, three-quarter view) and [5–8 ingredients]. Several ingredients can share one sheet in a row and be split by column.
- Generate green ingredients (herbs, leaves) on magenta #FF00FF, not chroma green.
- Key, despill, erode 1 px, trim, then export WebP. Keep each ingredient ≤ 560 px and each hero ≤ 1100 px, under ~1.5 MB in total.

**Story (p = scroll progress 0..1 over the pinned stage; render = pure function of p)**
1. 0–.10 **Hero**: dark [brand colour, e.g. chai-brown #3a1915] with a warm radial glow behind the product, product on the right, big uppercase serif headline on the left ([e.g. "Seven spices. One *sip.*"]), one line of copy, an outlined pill CTA, a small scroll cue.
2. .08–.26 The light background opens as a **growing circle out of the product** (no colour cross-fade, which goes muddy). Hero copy lifts and fades.
3. .10–.34 The product moves to centre and dissolves. The ribbon is revealed bottom-up with a clip rect. Ingredients **burst out of the product along quadratic arcs**, staggered, spinning to rest.
4. .31–.61 **The ballet**: slow wobble/orbit. Each ingredient gets a thin leader line that draws on (dot → kink → horizontal run) and a DOM label (italic serif name + tiny uppercase note) that slides in. Small chapter title at the top centre, headline top-left ([e.g. "A little bit of *everything.*"]).
5. .65–.88 The served plate rises in. The spiral shrinks onto the cup or bowl and **drains into it** (clip at the rim). Every ingredient drops into the same spot and fades.
6. .82–1 Final headline centred above the plate ([e.g. "Your cup is *waiting.*"]) and **one** outlined CTA pill ([e.g. "Order a flask"]).

**Depth**
Give every ingredient a z. Draw z < 0 behind the ribbon and the rest in front. Add 2 near props (big, pre-blurred once into offscreen canvases, drawn last) and 2 far props (small, sharp). Add a soft elliptical contact shadow under the plate and a very light grain overlay.

**Type and layout**
Use a display serif (e.g. Playfair Display) for headlines and labels, and a wide sans (e.g. Archivo, `font-stretch: 112%`) for the tiny tracked uppercase nav, eyebrows and notes. Self-host both (OFL). Keep the nav tiny: wordmark, 4 links, an outlined "Order" pill, a burger. Nav colour flips with the background, and the nav slides away once the story has scrolled past. Use 2–3 colours plus one accent for rules and focus only.

**Mobile (≤ 720px)**
Stack the hero copy above the product. Squeeze ingredient x-offsets (~0.62×) and scale items down. Put each label under its item on a short drop line (above for the top item), names only.

**Performance and accessibility**
- Lerp p toward the scroll target (0.14). Run rAF only while it settles and while the stage is on screen. Cap DPR at 2. Cache the hero background per size and force-decode every bitmap at load. Target 16.7 ms frames.
- The canvas gets `role="img"` with an aria-label describing the whole story. Labels are real text.
- `prefers-reduced-motion: reduce`: no scrub. Show three still frames (p 0, .5, 1) chosen by scroll third, with no transitions.
- Expose `window.__ballet(p)` for screenshots.

**Done when** scrolling back up rewinds every beat exactly, there are no console errors and no overflow at 390px and 1440px, reduced motion shows three complete stills, and the page works from `file://`.
