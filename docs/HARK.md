# Building with Motion Field on Hark (Hark Pages)

Hark can build outstanding Pages with this repo, but only if the agent works as the **art director**. Hark's
page builder is a separate coding agent that sees **only the brief and the asset files you hand it**, not
this repo. Given a thin brief, it falls back to Hark's default design language, and the page looks generic.
This is the workflow that made the 3D portfolio.

## The workflow (do every step)

1. **Clone and read**: `git clone https://github.com/swapagrawal14/Motion-field` in the sandbox. Read
   START_HERE.md, docs/PICTURE_FIRST.md and docs/ONE_LINE_BRIEFS.md.
2. **Direction**: write the metaphor, the big moment, the palette (hex), the fonts and the layer list. If the
   human gave a style reference (an artwork, a Pinterest pin, a brand grid), extract its palette, medium, line,
   texture, composition and mood (see "Style references" below) and swap every object to the new topic.
3. **Poster comp**: generate the first screen with `generate_image` (16:9, plus 9:16 for mobile). Make 2–3
   variations, look at them yourself, and show the best one to the human. Wait for a yes.
4. **Layers**: generate each piece (hero/character, every prop, background, texture) separately, with the same
   style words, *isolated on flat pure #00FF00 green, no shadow*. Cut them out with
   `python3 tools/cast_cut.py --despill all` (or `tools/animate_image.py extract`). Export transparent WebP.
   Check every cutout by viewing it. **No SVG, ever.**
5. **Build it yourself in the sandbox** (preferred): start from `templates/portfolio-3d/` or
   `recipes/image-to-motion/`, place the layers to match the comp, add idle motion, parallax, the big moment and
   object rooms. Run `qa/qa.py`, `qa/design_lint.py`, `qa/taste_lint.py` and `tools/no_svg.py`, and take
   desktop + mobile screenshots.
6. **Publish through `website_coding_agent`**:
   - pass **every image file as `assets`**, including the comp marked "design reference: match this";
   - start the prompt with: **"Custom design: depart from the default Hark design language entirely. Match the attached comp.png."** If you built the HTML yourself, give the files and say "ship this HTML as-is; do not restyle it";
   - write out the palette hex, fonts, each layer's position/depth/motion, every interaction, the banned-defaults list and "NO SVG";
   - use the `default` template only as a container, never its components.
7. **Verify**: open the built Page, screenshot it, and compare it with the comp. If it drifted to the default look,
   `edit` it with concrete fixes. Never hand over a Page that doesn't look like the poster.
8. Deliver the screenshots and offer a promo (`tools/promo.py --both --sfx --cursor`).

## Style references (the human gives an artwork or a Pinterest pin)

Write this card before generating anything:

| Extract | Example (a 1920s gouache poster) |
|---|---|
| Medium & texture | gouache, visible dry-brush grain, paper tooth |
| Palette | vermilion #E8362B, ink navy #14183A, teal #4FA7A0, bone #EFE6D8 |
| Shapes & line | elongated stylised figures, soft outlines, big flat colour blocks |
| Composition | hard vertical colour split, figures cropped by the frame, strong diagonals |
| Mood | sly, elegant, theatrical |
| Type that fits | Art Deco display (e.g. Poiret One / Limelight) + a refined serif |

Then: every generated layer prompt repeats the medium, palette and shape words; the page's backgrounds reuse
the reference's colour blocks; motion matches the mood (slow, theatrical easing here, not bouncy springs).
Copy the **style**, never the reference's subject or characters, and never ship the reference image itself.

## Common Hark failure → fix

| What went wrong | Fix |
|---|---|
| The Page looks like Hark's default UI | The brief didn't say "custom design, depart from default" or carried no comp. Redo step 6. |
| Flat clip-art or SVG shapes | Generate raster layers (step 4) and pass them as assets. |
| One big image with text on top | That's a poster, not a page. Split it into layers and animate them. |
| Generic sections after the hero | Every section is an object from the metaphor (ONE_LINE_BRIEFS.md). |
| Brand images ignored | The brand's products must appear as interactive objects; its palette is the palette. |
