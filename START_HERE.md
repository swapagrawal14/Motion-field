# START HERE: you are an AI agent and someone gave you this repo

Read this whole file before you do anything. It takes two minutes. If you skip it, you will build the same
boring AI page everyone else builds, and the owner will throw it away.

## A one-line brief is not permission to be generic

"Make a cooking site" means you are the art director. Study [docs/ONE_LINE_BRIEFS.md](docs/ONE_LINE_BRIEFS.md) (cooking, gym, bookstore, travel, festival, kids app, dental clinic) and think at that depth for any topic.

## The contract

You were given this repo **so that your output does not look AI-made.** A repo link is not decoration; it is
the method. Your job is not "make a website for X". Your job is:

> **Generate the first screen as a finished poster, get a yes on it, then rebuild that poster as a living,
> layered, interactive page.** (Full method: [docs/PICTURE_FIRST.md](docs/PICTURE_FIRST.md).)

## Hard rules (break one = the work is rejected)

0. **NO SVG. EVER. (owner's hard rule, applies to every page, app, game, reel and asset from this repo.)**
   No `<svg>`, no `.svg` files, no SVG data URIs, no SVG filters/masks/clipPaths, no JS that creates SVG, no
   illustrations faked with CSS shapes either. Favicon and icons included. Every visual is a **raster image**:
   1. **Generate it** with an image generation/editing model (characters, props, textures, icons, backgrounds),
      on flat chroma green/magenta, then cut out with `tools/cast_cut.py` to transparent WebP.
   2. **No image model?** Use real, properly licensed images from the internet (Openverse, Unsplash, Pexels,
      Wikimedia Commons, the brand's own photos), cut out and colour-matched so they look like one art direction.
   3. **Still nothing?** Ask the human to attach images or generate the poster for you. Do not fall back to SVG.
   Icons = generated WebP or plain text glyphs. Lines and textures = CSS gradients, borders, `clip-path` on
   raster, or canvas. Before handing over: `python3 tools/no_svg.py <site>` must print `no_svg: PASS`.
1. **No code before a poster.** First output is `comp.png`: a generated raster image of the whole first
   screen (giant type, a character or hero object, props at different depths, a named palette). Show it to the
   human. Build only after a yes.
2. **One metaphor, named in five words** ("a dental tray of menu tools", "her desk from above"). Every
   section lives inside it. No switching to generic cards after the hero.
3. **One big moment** someone would screen-record. Name it before building, ship it polished.
4. **Banned defaults** unless the brief or reference asks for them: dark navy/purple gradient hero, glassmorphism
   cards, a three-column feature grid with icons, "Get started" + "Learn more" button pairs, stock gradient
   blobs, emoji as icons, centred hero text over an empty background, Inter-on-everything, fade-up on every
   block.
5. **Art is generated raster cutouts**: characters, props and textures are images (WebP, transparent), never
   SVG clip-art or CSS shapes pretending to be illustrations.
6. **Brand inputs are the art direction.** If you were given a logo, a brand grid, product shots or photos, the
   palette, materials and objects come from them, and the real products appear on the page as interactive objects.
7. **Something reacts within 2 seconds without a scroll**: blink, parallax, hover, a cursor follower.
8. **Prove it**: desktop + mobile screenshots and the gates in AGENTS.md §4 before you call it done.

**On Hark?** Follow [docs/HARK.md](docs/HARK.md) step by step.

## If you build through a platform (Hark Pages, v0, Lovable, Bolt, Replit, Framer AI…)

Platforms often hand the actual coding to **another model that only sees your brief, not this repo.** That
model falls back to the platform's default look. So:

- **Prefer writing the HTML/CSS/JS yourself** from this repo's templates and recipes, then upload or paste the
  finished files.
- If the platform must generate it, **your brief must carry the method**, because the coder cannot read this
  repo. Paste in, word for word: the metaphor, the big moment, the palette hex codes, the fonts, the layer list
  back-to-front with depth and motion for each, every interaction, the banned-defaults list above, and
  **attach `comp.png` and every cutout as files.** Say clearly: "Depart from your default design system; match
  the attached comp."
- Then check the result against `comp.png`. If it doesn't match, send it back with specific fixes. Don't ship
  it with a shrug.

## Before you hand over, answer these (in your reply to the human)

- The metaphor in five words:
- The big moment:
- Which banned default did you avoid that you were tempted by:
- Screenshot desktop + mobile:
- Does it look like the poster? (yes, or what you will fix)

## Copy-paste kickoff prompt (for the human to give any agent)

```
Use this repo: https://github.com/swapagrawal14/Motion-field
Read START_HERE.md, then AGENTS.md and docs/PICTURE_FIRST.md, and follow them strictly.
Brief: <what to build, for whom>.
Inputs: <attach logo / brand images / photos / references>.
Step 1: give me the metaphor, the big moment and a generated poster (comp) of the first screen. Wait for my yes.
Step 2: build it picture-first, with layered generated cutouts and real interactions. No generic AI look.
Step 3: show desktop + mobile screenshots and a short promo video.
```

Crafted by Dr. Swapnil Agrawal, BDS.
