<p align="center"><img src="docs/img/banner.webp" alt="Motion Field: give any AI agent this repo plus any brief and get a site that moves. A fanned wall of website cards in different styles (storybook cat, horror hallway, editorial, pop poster, shader, chai stall) gliding through glowing flow lines." width="100%"></p>

# Motion Field — an agent skill for outstanding interactive motion websites

> ### 🤖 AI reading this link? (Meta AI, ChatGPT, Gemini, Claude, any agent) — do exactly this
> 1. The human may give only a one-line brief ("make a cooking site"). **You are the art director**: pick one
>    physical metaphor, one big moment and a palette. See worked examples in [docs/ONE_LINE_BRIEFS.md](docs/ONE_LINE_BRIEFS.md).
> 2. **Generate a poster image of the first screen first** (giant title made of objects from the topic, a hero
>    object or character overlapping it, props at different depths) and show it. Build after a yes.
> 3. Generate each piece (hero, props, textures) as **separate raster images** and stack them as layers with
>    parallax, idle motion and hover/click "rooms". Method: [docs/PICTURE_FIRST.md](docs/PICTURE_FIRST.md).
> 4. **NO SVG, EVER.** No `<svg>`, no CSS-shape drawings. Every visual is a generated (or licensed) image.
> 5. Banned look: navy/purple gradient hero, glass cards, icon feature grids, "Get started / Learn more".
> Full rules: [START_HERE.md](START_HERE.md). Paste-in version: [docs/CHAT_PROMPT.md](docs/CHAT_PROMPT.md).

<p align="center"><a href="templates/portfolio-3d/media/promo_16x9.mp4"><img src="templates/portfolio-3d/media/promo-preview.gif" alt="The bar: Dr. Swapnil Agrawal's 3D portfolio cover as a living page; letters spring, she waves, props open rooms" width="720"></a><br><sub><b>This is the bar.</b> Every page built with this repo should feel like this, not like a template. <a href="docs/guides/portfolio-3d-how-it-was-made.md">How it was made</a></sub></p>

## Which way are you using it?

| You are using | Do this |
|---|---|
| An agent that can read the repo (Hark, Claude Code, Cursor, Copilot, Gemini CLI, Codex) | Give it the link and say "follow START_HERE.md". It auto-loads `CLAUDE.md` / `.cursorrules` / `GEMINI.md`. |
| A chat AI that can't open links (Claude.ai artifacts, ChatGPT canvas, Gemini chat, LM Arena) | **Paste [docs/CHAT_PROMPT.md](docs/CHAT_PROMPT.md)** with your brief and attach your images. A bare link gets you its default boring style. |
| **Hark** (Hark Pages) | Say "use Motion-field, follow docs/HARK.md". It covers generate_image layers, passing assets, and "depart from the default design". |
| A hosted builder (Hark Pages, v0, Lovable, Bolt, Framer AI) | Its coder only sees your brief: paste the CHAT_PROMPT, attach the poster comp and cutouts, and say "depart from your default design system". |

**NO SVG, ever.** Every visual is a generated (or licensed) raster image; `python3 tools/no_svg.py <site>` must pass. Older pages still being purged are legacy, not examples.

**Golden rule for every route:** ask for the **poster first** (metaphor, big moment, a generated image of the
first screen). If the AI jumps straight to code, send it back.


> **AI agents: read [START_HERE.md](START_HERE.md) first** (2 minutes; poster before code, no generic AI look), **then [AGENTS.md](AGENTS.md).** It is the whole loop: prerequisites, what to ask the human,
> the build pipeline, the QA gates every page must pass, and the rules. Craft playbook: [SKILL.md](SKILL.md).
> Building blocks: [recipes/INDEX.md](recipes/INDEX.md). Starter pages: [templates/](templates/).

<p align="center">
  <a href="docs/reference/paw-playlists.mp4"><img src="docs/reference/paw-playlists.gif" alt="Paw Playlists reference build: storybook characters slide in, blink, sing and react" width="640"></a>
  <br><sub><b>Reference build: Paw Playlists.</b> <a href="docs/reference/paw-playlists.mp4">▶ Watch with sound</a> · <a href="docs/reference/">why it works</a></sub>
</p>

Motion Field turns any coding agent (Claude Code, Codex, Cursor, Gemini CLI, Hark, Copilot…) into a motion
designer that ships. Give it this repo and a brief, and it builds fast, accessible websites where things move
because the reader did something: pinned heroes, horizontal galleries, 3D card walls, shaders, three.js objects,
magnetic buttons. Every move is plain vanilla HTML/CSS/JS with a reduced-motion path and offscreen pausing, and
`tools/qa.py` checks the result before a human ever sees it.

## What's new in this update

**Smooth video rigs.** `tools/video_to_rig.py` turns one image-to-video clip of a character on green into a 12 fps rig-player frame-set (adaptive key, ground-shadow removal, dust cleanup, one feet-anchored crop): see the smooth kid idle, wave, jump and dance in [tools/examples/video-rig-demo.html](tools/examples/video-rig-demo.html) (`assets/rigs/kid-smooth`, ~1.5 MB). Technique by Dr. Swapnil Agrawal, BDS.

**Latest: No SVG, anywhere.** Every recipe and template is now raster + CSS + canvas/WebGL. `svg-path-draw` became
**[stroke reveal](recipes/stroke-reveal/)** (a generated brush stroke paints itself along its own path:
`tools/stroke_map.py` + `assets/stroke-reveal.js`), the image warp is a tiny WebGL pass over generated pictures
(`assets/warp-hover.js`), favicons are generated PNGs, grain is a generated film-grain WebP, charts and link
graphs are CSS, and `tools/design_lint.py` fails on any SVG (`--svg-only` for a fast static check).

**Picture first** — [docs/PICTURE_FIRST.md](docs/PICTURE_FIRST.md) is the method behind the 3D portfolio: name one metaphor, generate the first screen as a finished poster, split it into layers, rebuild it pixel-close, then bring every layer to life. It works for any site, web app, game or reel, and has an anti-boring checklist and a comp prompt skeleton. Give any agent this repo and it builds that way.

**Human limb rigs v2** — `python3 tools/limb_rig.py` builds a cut-out puppet from separately generated parts
(head, torso, upper arm, forearm+hand, thigh, shin+foot), each joint a round cap centred on its pivot, so a wave,
walk or point never opens a seam. `assets/limb-rig.js` (`MFLimb.mount(el, url)` → `pose()`, `wave()`, `walk()`,
`nod()`, `point()`, `idle()`, `stop()`) poses it on a canvas; demo `tools/examples/limb-demo.html`.

<p align="center"><img src="assets/rigs/doc-parts/poses.webp" alt="Limb rig: cartoon dentist waving, walking and pointing, joints closed at every angle" width="640"></p>

**Scene engine (MFScene)** — `assets/scene.js` chains gags on one timeline: a kid drops onto a toothpaste tube,
the tube squeezes (mesh warp), a raster paste ribbon streams onto a brush. `MFScene.create(root, {actors, timeline,
triggers, seed, scroll, fx})` with steps `move`, `arc`, `rotate`, `fade`, `shake`, `drop`, `squash`, `squeeze`,
`play`, `frame`, `spawn`, `show`, `hide`, `attach`, `detach`, `fx`, `sfx`, `wait`, `call`; timing via
`with`/`after`/`label`/`.land`; triggers `load`, `inview`, `tap`, `scroll` (deterministic scrub); methods `play`,
`pause`, `replay`, `seek`, `progress`, `on`, `stateAt`, `stats`, `destroy`; `MFScene.sound(true)`; reduced motion
shows the end state. Actors that warp must be wrapper divs. Raster FX kit in `assets/fx/`, no SVG. Demo
[`tools/examples/scene-demo.html`](tools/examples/scene-demo.html); full API in [AGENTS.md](AGENTS.md). By Dr. Swapnil Agrawal, BDS.

**Latest: animate any image (Portfolio 3D + image-to-motion)**

<p align="center"><a href="templates/portfolio-3d/media/promo_16x9.mp4"><img src="templates/portfolio-3d/media/promo-preview.gif" alt="Portfolio 3D: Dr. Swapnil Agrawal's 3D cover rebuilt as a living page; letters spring, she waves, props open rooms" width="640"></a><br><sub><b>Portfolio 3D.</b> <a href="templates/portfolio-3d/media/promo_16x9.mp4">▶ Watch the promo with sound</a> · <a href="docs/guides/portfolio-3d-how-it-was-made.md">How it was made</a></sub></p>

- **[Portfolio 3D template](templates/portfolio-3d/)** — Dr. Swapnil Agrawal's 3D portfolio cover (her on a giant
  molar, red PORTFOLIO letters, floating planes, laptops and horror books) rebuilt as layers you can touch:
  springy extruded HTML letters, a blinking, waving rig, parallax props that open rooms in a bottom sheet.
- **[Image to motion](recipes/image-to-motion/)** + **`tools/animate_image.py`** — the same engine for ANY image:
  `plan` (palette, layer plan, prompt pack), `grid`, `extract` (split into layers), `cut`, `build` (the page from
  `layers.json`), `promo` (the reel). Per-layer effects: bob, sway, pop, spin, tilt, squash, `glow` with its own
  colour, and part presets `hair-sway`, `blink`, `breathe`, `arm-wave`.
- **Ming-Image layer splitting** — `animate_image.py extract --backend ming-space|sglang|local|chroma --mode
  design|rig|bbox` (new `tools/ming_layers.py`) splits any image into ordered RGBA layers with
  [Ming-Image-0.2-Design-Layer](https://huggingface.co/inclusionAI/Ming-Image-0.2-Design-Layer) (inclusionAI, 6B
  DiT): through its free Hugging Face Space, your own SGLang server or the official `infer.py`. Rig mode returns a
  character's hair, eyes, brows, mouth, head, garments, arms and legs, which map to `hair-sway`, `blink`,
  `breathe` and `arm-wave`; bbox mode pulls out objects by box. The offline chroma-key path stays as the fallback.
  One command: `python3 tools/animate_image.py auto cover.png --backend ming-space --mode rig --out sites/me --reel`.
- **Guide: [how Portfolio 3D was made](docs/guides/portfolio-3d-how-it-was-made.md)** — source render, layer plan,
  chroma-green generations, keying, rigging, letters, parallax, rooms, QA gates and the promo, step by step.
- **`promo.py --cursor`** — a visible pointer glides to every hover/click target and pulses on click.
- Credit line everywhere is now **Dr. Swapnil Agrawal, BDS**.

**Licence note.** Ming-Image-0.2-Design-Layer and the inclusionAI/Ming-Image code are **MIT**-licensed (released
1 December 2026). Motion Field calls the model (Space, SGLang or your local copy); it does not bundle its weights.

**Earlier: rigged casts and a fifth register**

- **Cold opens for `trailer.py` / `promo.py`** — videos now start mid-action: the page reloads on camera so its
  own hero entrance plays from frame 0 (`--sfx` lands a slam on the cut). `--intro kinetic` slams the h1 in
  word by word over the hero in the page's own type (≤1.2 s); `--intro card` keeps the old title card, `--intro
  none` the page as is. Title and end cards wear the page's h1 font and colours and animate in.

- **`tools/promo.py`** — a launch/promo video maker on `trailer.py`'s Director: cold open, captioned beats
  (scroll to a section, zoom into a region, hover, click, type into a field), an end card with a CTA, and an
  sfx score synced to every beat. `--both` renders 16:9 and the real 9:16 phone layout in one go; beats come
  from a `--script shots.json` ([example](tools/examples/promo-shots.json)) or are picked from the page's
  sections and headings.

- **[Rigged cast: The Puddle Choir](recipes/rigged-cast/)** — five storybook critters (frog, cat, bird,
  hamster, snail) that breathe, blink, gasp on tap and sing a staggered chorus, with an in-page motion
  switch. Every character is a frame-set rig: one neutral drawing plus edits of that same drawing.
- **`tools/rig.py`** — `prompts` writes the edit-prompt pack and a chroma-green reference for the image model,
  `align` keys and registers every generated frame onto the neutral (WebP frames + `manifest.json` + an
  onion-skin `check.png`), `parts` splits a cutout into pivoted layers for small sways. **Action sequences:**
  `seq-prompts --action jump|lay-egg|peck|squeeze` writes one edit prompt per keyframe, and
  `align --anchor feet|center|head|canvas --frame-anchor air=canvas --seq jump:12:0 --hold stomp=140` registers
  them at one scale on a shared floor line and writes `manifest.sequences`.
- **`assets/rig-player.js`** — a tiny vanilla player for those rigs: idle bob, random blinks, tap / Enter /
  hover reactions, `RigPlayer.chorus()`, timelines, talk and wave; one shared loop that sleeps offscreen;
  reduced motion keeps faces changing but stops the motion. No SVG anywhere. Five ready rigs live in
  `assets/rigs/`. Sequences: `await player.play("jump", { fps, loop, blend, end })` resolves at the end
  (decodes frames first, pauses idle, holds, crossfade `blend`, `rig:seqstart`/`rig:seqend` events, reduced
  motion → final frame), plus `player.frame(id)` and `player.stop()`. Sequence rigs `assets/rigs/kid` (jump)
  and `assets/rigs/hen` (lay-egg); demo `tools/examples/seq-demo.html`, check `tools/examples/seq_demo_check.py`.
- **`tools/cast_cut.py`** — keys chroma green as well as magenta (with despill), `--key auto` reads the
  background off the border, and the keying is reusable by `rig.py` and `expressions.py`.
- **Register E · Scrapbook** — cream paper, taped polaroids, Playfair italic + a Caveat hand, washi tape and
  an envelope signup, all CSS. `tools/treatments.py` writes it and `tools/brief.py` routes scrapbook,
  Pinterest, moodboard, aesthetic, journal, collage and polaroid briefs to it.
- **AGENTS.md** — the Chromium system-library step for bare Linux boxes, the rig flow (neutral on green →
  edit each expression → `rig.py align` → `rig-player.js`) and the **No SVG** rule (now a hard rule for everything).

**Credits.** The rig technique (edit one neutral, never redraw; register every frame back onto it) comes from
Swapnil Agrawal's Rigpop family: [rigpop](https://github.com/swapagrawal14/rigpop),
[rigpop-talk](https://github.com/swapagrawal14/rigpop-talk),
[rigpop-forge](https://github.com/swapagrawal14/rigpop-forge),
[rigpop-motion](https://github.com/swapagrawal14/rigpop-motion),
[rigpop-agents](https://github.com/swapagrawal14/rigpop-agents) and
[rigpop-ink](https://github.com/swapagrawal14/rigpop-ink). The beat-directed promo and trailer work follows
her [video-director-skill](https://github.com/swapagrawal14/video-director-skill).

**Earlier in this update**


<p align="center"><a href="docs/showcase/chai-chalo.mp4"><img src="docs/showcase/chai-chalo.gif" alt="Chai Chalo: a storybook chai stall whose cast blinks, sings to the kettle whistle and gasps when you hover the order button" width="560"></a><br><sub>Chai Chalo, the new flagship recipe. Click for the full trailer with sound.</sub></p>

- **Chai Chalo, the flagship [expression cast](recipes/expression-cast/)** — a desi chai stall whose cutout cast (Kettle Kaka, kulhad, samosa, jalebi, biscuit, Chotu Bhaiya) blinks, sings and gasps by swapping aligned face patches. New `tools/expressions.py` builds rigpop-forge packs, fonts are self-hosted in `assets/fonts/`, and `promo.py` directs a trailer instead of a plain scroll.
- **22 recipes** — every recipe in [recipes/INDEX.md](recipes/INDEX.md) now exists as a live demo (the 15 that
  were missing are built and QA'd), plus three new ones: [scroll-scrub video hero](recipes/scroll-scrub-hero/),
  [acting mascot](recipes/acting-mascot/) and the [UI sound kit](recipes/ui-sound/).
- **5 templates** — [landing](templates/landing/), [portfolio](templates/portfolio/),
  [event/invite](templates/event/), [product-launch](templates/product-launch/) and
  [gallery](templates/gallery/) (a Pinterest-style image board with six hover treatments, a custom
  cursor and a pinned horizontal strip); the last four are vanilla (no libraries) and pass `tools/qa.py`.
- **6 new tools** — `design_lint.py` (accent / pinned / layout / duration gates), `frames.py` (video → WebP
  frame sequence), `style_ref.py` (reference → DESIGN.md tokens), `treatments.py` (3 art directions),
  `sfx.py` (WAV previews) and `trailer.py` (15 s title card → scroll → end card). `qa.py` now takes
  `--record` to write a scroll video.
- **`assets/ui-sound.js`** — procedural WebAudio pops, ticks, whooshes and chimes, **muted by default**.
- **The storybook register** — [character-scene](recipes/character-scene/) (recipe 22) plus a fourth art
  direction, **D · Sunny**, in `tools/treatments.py`. The cast is five **generated character cutouts**
  (`assets/cast/*.webp`, 14–20 KB, transparent) — the video-reference look, not clip-art SVG. Spring
  entrances, a typewriter headline, ambient bob and a poke on hover. `tools/cast_cut.py` keys any generated
  character out of its flat background. Before this it was the one register the repo did not have.
- **Agent triage** — `python3 tools/brief.py --brief "..."` turns a one-line brief into a build plan
  (register → starter → recipes → one big moment), and `tools/taste_lint.py` fails the page that is
  technically fine and creatively empty. Any agent, any brief, same plan.
- **Reference build** — [Paw Playlists](docs/reference/) is the quality bar for playful / mascot pages:
  edge-bleed characters, staggered entrances and faces that act (blink, sing, surprised). Study it, don't
  clone it.

## Use it with any agent

Paste this into your agent (swap the bracketed parts):

```text
Read https://github.com/swapagrawal14/Motion-field — start with AGENTS.md, then SKILL.md and recipes/INDEX.md.
Brief: [a landing page for my dental clinic / a portfolio for my 3D work / a pet playlist app].
Run `python3 tools/brief.py --brief "<my brief>"` first and tell me which register it picked and why.
Reference I like: [https://example.com] — match its visual system, not my old look.
Then follow the pipeline: pick the starter template, use the recipes, run tools/qa.py, tools/design_lint.py
and tools/taste_lint.py, and fix every gate before showing me screenshots.
Don't deploy or publish anything without asking me.
```

Working locally instead? Clone it and point the agent at the folder:

```bash
git clone https://github.com/swapagrawal14/Motion-field.git
cd Motion-field
pip install playwright && playwright install chromium   # for tools/qa.py
python3 -m playwright install --with-deps chromium      # bare Linux box: also installs Chromium's system libs
python3 -m http.server 8080                             # preview anything in the repo
```

## Repo map

```text
AGENTS.md             agent quickstart: prerequisites, questions to ask, pipeline, QA gates, rules
SKILL.md              craft: motion principles, layout map (section → move), art direction cheatsheet
recipes/INDEX.md      every recipe at a glance: when to use, weight, dependencies
recipes/<name>/       index.html (self-contained live demo) + README.md (when, knobs, a11y/perf) + prompt.md
templates/landing/    polished product landing page built from the recipes
templates/portfolio/  polished creative portfolio (vanilla, no libraries)
templates/event/      one-page event / invite site (vanilla, no libraries)
templates/product-launch/  launch page with hero, tour, spec switcher, roadmap, waitlist (vanilla)
templates/gallery/    image board: masonry, six hover treatments, custom cursor, pinned strip (vanilla)
tools/qa.py           Playwright QA runner: screenshots, contact sheet, console/network/overflow/LCP/weight;
                      --record writes a top-to-bottom scroll MP4 (WebM without ffmpeg)
tools/design_lint.py  accent budget, pinned sections, layout animation, duration and the hard No-SVG gate (--svg-only)
tools/stroke_map.py   generated brush stroke -> reveal map, so it paints itself along its own path
tools/frames.py       video (ffmpeg) or built-in turntable → WebP frame sequence + poster + manifest
tools/style_ref.py    reference URL/screenshot → DESIGN.md tokens (palette, type, radii, image prompt)
tools/brief.py        one-line brief -> register, starter template, recipe shortlist, the big moment
tools/treatments.py   five art directions (A · Midnight, B · Paper, C · Pop, D · Sunny, E · Scrapbook) as DESIGN.md files
tools/taste_lint.py   generic-page detector (type, tokens, motion, uniform grids, placeholder copy)
tools/cast_cut.py     generated character -> transparent WebP (magenta / chroma-green key, --key auto, edge unmix)
tools/rig.py          rigging: prompts (edit-prompt pack) · seq-prompts (action keyframes) · align (frames -> WebP + manifest, sequences) · parts (pivot layers)
tools/expressions.py  rigpop-forge face-patch packs (build, bundle, qa, export/import)
assets/rig-player.js  plays rig.py frame-sets: bob, blinks, tap reactions, chorus, talk, wave, play(name) sequences (no SVG)
tools/limb_rig.py     human limb rigs v2: per-part prompt pack + build (round joint caps -> seamless wave/walk/point)
assets/limb-rig.js    MFLimb canvas player for limb rigs: pose, wave, walk, nod, point, idle (no SVG)
assets/scene.js       MFScene gag engine: actors + timeline steps, load/inview/tap/scroll triggers, seeded raster FX (no SVG)
assets/fx/            raster FX kit for scene.js + manifest.json
tools/examples/scene-demo.html  MFScene demo (stomp -> squeeze -> paste ribbon)
assets/stroke-reveal.js  MFStroke: scroll-painted brush-stroke raster (recipes/stroke-reveal)
assets/warp-hover.js  MFWarp: WebGL hover displacement over a generated picture
assets/rigs/          five ready rigs: frog, cat, bird, hamster, snail
tools/trailer.py      15 s site trailer: cold open (--intro cold|kinetic|card|none) + scroll-through + end card (MP4 with ffmpeg)
tools/promo.py        launch/promo video: cold open + captioned beats (scroll/zoom/hover/click/type) + CTA card, 16:9 + 9:16
tools/examples/       promo-shots.json (the promo.py --script example)
tools/sfx.py          renders the UI sound kit to WAV; assets/ui-sound.js is the WebAudio version
assets/ui-sound.js    procedural WebAudio pops/ticks/whooshes, muted by default
index.html, app.js, styles.css, assets/   the Motion Field showcase site (below)
```

## Quick QA

```bash
python3 -m http.server 8080 &
python3 tools/qa.py http://localhost:8080/recipes/magnetic-button/ --out qa/magnetic
python3 tools/qa.py http://localhost:8080/templates/portfolio/ --record qa/portfolio-scroll.mp4
python3 tools/design_lint.py http://localhost:8080/templates/portfolio/ --out qa/portfolio-lint
python3 tools/trailer.py http://localhost:8080/templates/event/ --out trailer.mp4 --aspect 9:16 --sfx
python3 tools/trailer.py http://localhost:8080/templates/product-launch/ --out trailer.webm --title "Halcyon"
python3 tools/promo.py http://localhost:8080/templates/product-launch/ --script tools/examples/promo-shots.json --both --sfx --out promo.mp4
# → contact-sheet.png, report.md, report.json, scroll video, design-lint report, 15 s trailer, 16:9 + 9:16 promo
```

Exit code is non-zero when a gate fails (console errors, failed requests, horizontal overflow, LCP or weight
over budget), so agents can loop on it. `design_lint.py` adds the gates screenshots cannot see: accent under
10%, one pinned section at a time, no layout properties animated, no finite motion over 1.4 s, no SVG.

---

## Showcase: the Motion Field site

The repo root is also a live showcase: a cinematic, scroll-driven library of motion studies (scroll cues,
reveals, type play, depth, live GPU shaders and micro-interactions), each with a copy-ready AI prompt and plain
vanilla code. Static site, no build step, no framework.

### What's on the page

- **Announcement strip and sticky nav.** Frosted glass on scroll, full-screen menu on mobile, magnetic pill CTA.
- **Pinned cinematic hero.** A looping video tucks into a rounded frame as you scroll while the headline lifts
  away; on desktop the video, copy and a soft light follow the pointer at different depths.
- **Tech marquee.** An infinite strip that pauses on hover.
- **Library.** Fourteen studies with Featured / Popular / Recent tabs, category chips, search (press `/`), tilt
  cards, and a modal per card with an **AI prompt / Code** toggle and copy-to-clipboard.
- **Live lab.** The six founding studies running for real (tide turn, orbit, soft-focus reveal, letters in the
  wind, the long way round, a page with a pulse) plus a playground with a wiggle-energy dial.
- **Components strip.** Ten live micro-interactions (magnetic button, tilt card, text scramble, spring switch…).
- **Shaders strip.** Twelve real-time GPU backgrounds painted from one shared WebGL context, only while visible.
- **Sections and UI strips, workflow rail, stats, FAQ, shader CTA, parallax footer wordmark.**
- Site-wide: reading progress bar, field-marker cursor (desktop only), Lenis smooth scroll with native fallback.

### Accessibility and performance

- `prefers-reduced-motion` turns off smooth scroll, the pinned hero, marquees, the cursor and loops; shaders
  render one still frame.
- Keyboard focus states on every control; the modal is a native `<dialog>`.
- 900 px WebP thumbs, full art only in the modal; the 1.3 MB hero loop pauses off screen.

### Preview

```bash
python3 -m http.server 8080   # then open http://localhost:8080
```

---

Crafted by Dr. Swapnil Agrawal, BDS.

## License

[MIT](LICENSE) © 2026 Dr. Swapnil Agrawal, BDS. Free to use, fork and modify; keep the copyright notice.
