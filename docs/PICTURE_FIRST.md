# Picture first: how to make anything look like nobody else made it

This is the method behind `templates/portfolio-3d/` (see the full build log in
[guides/portfolio-3d-how-it-was-made.md](guides/portfolio-3d-how-it-was-made.md)). It works for a website, a
web app, a landing page, a game, a reel or a pitch deck. Read it before you write a single line of HTML.

**The core idea:** most AI-built pages look the same because the agent starts from code. It opens a template,
picks a dark gradient, adds cards and fade-ins, and so it lands on the average of every site it has seen.
Here you start from **one finished picture** of the screen, the way an art director starts from a poster.
Then you take that picture apart and make every piece of it live. The code serves the picture, never the other
way round.

Crafted by Dr. Swapnil Agrawal, BDS.

---

## The loop (8 steps)

### 1. Find the one idea (5 minutes, in words)
Before any image, write three lines in `PLAN.md`:

- **Who it is for, and what they feel in the first 3 seconds** ("a recruiter smiles, then gets curious").
- **The metaphor**: one physical, specific object or scene the whole page lives inside. Not "modern and
  clean". Think "her desk seen from above", "a dental tray where each tool is a menu item", "a
  haunted haveli at dusk where each window is a section", "a pinboard of polaroids", "a cereal box".
- **The one big moment**: the single interaction people will screen-record (a character waves back, the
  letters crack, the page tilts into 3D, a drawer slides open with the projects inside).

If the brief gives you a reference, the metaphor and palette come from the reference, with every object swapped
to the new subject. Never keep the reference's objects and only change the colours.

### 2. Generate the hero as a finished poster (the comp)
Generate **one raster image of the whole first screen**, as if it were a magazine cover or a movie poster:
giant type, the character or hero object, props, light and depth. This is your art-direction comp, the target
the build must match. Write a full prompt, and lock these in it:

- the **palette**: 2 or 3 colours plus one accent, named;
- the **type**: e.g. "huge extruded red condensed uppercase letters";
- the **camera**: eye-level, top-down, low angle or isometric;
- the **material**: clay 3D render, ink-and-wash, risograph, paper cut-out, Mewar miniature, pencil on white;
- the **composition**: what overlaps what (a character in front of the title and props behind it is what
  makes it feel layered and deep).

Make 3 or 4 variations, pick the strongest, and show it to the human **before** building. A picture is a
10-second yes or no; a built page is an hour.

### 3. Plan the layers
Look at the comp and list every piece that should move on its own, back to front, in `layers.json`
(see `recipes/image-to-motion/`):

`background → far props → title letters → mid props → character (head, arms, hair) → foreground props → UI`

Each layer gets a depth (for parallax), an idle motion (bob, sway, blink, breathe), and, if it is
interactive, what happens on hover or click.

### 4. Split the picture into real layers
Pick one:

- **Ming layer split** (best): `python3 tools/animate_image.py extract comp.png --backend ming-space --mode design`
  (or `--mode rig` for a character, which gives body parts in occlusion order). See AGENTS.md, "Animate ANY image".
- **Regenerate each piece** on flat chroma green or magenta (same prompt style, one object per image), then
  `tools/cast_cut.py --despill all` to cut it out. This is what the portfolio used, and it gives the
  cleanest edges.
- **Type stays live HTML**: rebuild the poster's letters in a real font with CSS (extrusion with stacked
  `text-shadow`, a gradient face), so the text stays sharp, selectable and animatable.

Ship transparent WebP, each under ~40 KB where you can. Raster art only: no SVG characters.

### 5. Rebuild the comp in the browser, pixel-close
Stack the layers with absolute positioning in one stage that keeps the comp's aspect ratio
(`recipes/image-to-motion/stage.css`). Put the comp at 30% opacity behind your build and nudge until they
match. If your page doesn't look like the poster yet, stop and fix it before adding any motion.

### 6. Make it alive (in this order)
1. **Idle life**: everything breathes a little (blink every 3–6 s, hair sway, props bob a few px, out of phase).
2. **Pointer parallax**: each layer moves by its depth, so the scene feels 3D under the cursor or gyro.
3. **The big moment**: the one interaction from step 1, polished until it feels great.
4. **Every object is a door**: hovering a prop shows a label, clicking opens its "room" (a bottom sheet,
   a drawer, a zoom). The metaphor *is* the navigation. A book prop opens Books, a laptop opens Projects.
5. **Sound** only if it adds charm: muted by default, with a toggle.

### 7. Everything after the hero speaks the same language
Same palette, same type, same material. Sections are more objects from the same world (a second scene, a
shelf, a pinned note), never a switch to generic cards. If you need cards, make them physical: polaroids,
tickets, file folders, tooth charts, game cartridges.

### 8. Prove it, then show it
Run the gates (`qa/qa.py`, `qa/design_lint.py`, `qa/taste_lint.py`), take desktop and mobile screenshots,
and render a short promo with `tools/promo.py --both --sfx --cursor`. Show the human the screenshots and the
video, not a description.

---

## The same loop for other things

| Making | The poster in step 2 is | The layers are | The big moment is |
|---|---|---|---|
| Portfolio or personal site | them as a character inside their world | character parts, props, title | the character reacts to the visitor |
| Product or startup landing | the product as a hero object in a scene | product, scene, floating UI bits | the product opens or assembles on scroll |
| Web app or tool | a mascot or object that *is* the app (an OPG viewer as a lightbox) | panels as physical objects, mascot | the first useful action feels like play |
| Game | the key-art splash screen | player, enemies, parallax backgrounds, HUD | the first 10 seconds of play |
| Reel or promo | the cover frame | the same layers, animated on a timeline | the hook in the first second |

---

## Anti-boring checklist (fail any, redo)

- [ ] Could this page belong to anyone else if you swapped the name? It fails.
- [ ] Is there a dark navy gradient, glass cards and a generic "Get started" hero, with no reason the brief gave? It fails.
- [ ] Is there one specific metaphor you can name in five words?
- [ ] Is there a character, object or giant type that overlaps other layers (real depth, not flat blocks)?
- [ ] Does something respond to the visitor within 2 seconds, without a scroll?
- [ ] Do the palette and type come from the comp, with at most one accent colour?
- [ ] Is every illustration a generated raster cutout, with no clip-art and no SVG people?
- [ ] Does the mobile version still feel like the poster, recomposed rather than squashed?
- [ ] Is it fast (the hero is interactive under ~2.5 s) and accessible (alt text, reduced motion, keyboard)?

## Prompt skeleton for the comp

```
[MATERIAL] poster of [SUBJECT/CHARACTER doing ACTION], [CAMERA] view.
Huge [TYPE STYLE] letters reading "[WORD]" behind/around them, [PALETTE: bg, main, accent].
Props that tell the story: [3-6 specific objects from their world].
Composition: character overlaps the letters, props at different depths, clear negative space at [where UI goes].
Style refs: Pinterest editorial, magazine cover, playful and premium, high detail, soft studio light.
No text other than "[WORD]". No watermark. [ASPECT, e.g. 16:9 desktop / 9:16 mobile].
```

Then for each layer: the same prompt, one object, "isolated on flat pure #00FF00 green, no shadow, no ground".
