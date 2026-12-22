# AGENTS.md — quickstart for AI agents

> **Read [START_HERE.md](START_HERE.md) first.** Its hard rules override anything below. Using a hosted builder (Hark Pages, v0, Lovable, Bolt)? Its section on platforms is mandatory.

You were given this repo and asked for a website or web app. This page is the whole loop: what you need, what to
ask, the pipeline, the QA gates every page must pass, and the rules. The craft (motion principles, layout map,
art direction) is in [SKILL.md](SKILL.md); read it once before you start. Ready-made pieces are in
[recipes/](recipes/INDEX.md) and [templates/](templates/).

**Goal:** an outstanding, fast, accessible site where motion *explains and rewards* (things move because the
reader did something: scrolled, hovered, clicked), with one strong visual system from top to bottom. Not a
generic template with fade-ins sprinkled on.

---

## 0. Triage the brief (60 seconds, before anything else)

Run the planner on the one-line brief, then read its plan:

```bash
python3 tools/brief.py --brief "a pet playlist app for dog owners" --out PLAN.md
```

It picks a **register**, the starter template, a recipe shortlist and the one big moment, and it is
deterministic — the same brief always gives the same plan. Then sanity-check the register yourself:

| The brief smells like | Register | Palette | Type | Motion | Starter |
|---|---|---|---|---|---|
| Fintech, SaaS, devtools, "premium", "trust us" | **A · Midnight** | deep navy + one cyan | tight grotesque | slow lerp, pinned hero, card tilt | `templates/landing/` |
| Editorial, clinic, restaurant, studio, "elegant", lots of words | **B · Paper** | off-white + ink + vermilion | serif display | soft reveals, path draws | `templates/portfolio/` |
| Streetwear, music, festival, gaming, "loud", poster-like | **C · Pop** | near-black + acid lime | hard grotesque | scrambles, marquees, shaders | `templates/event/` |
| Kids, pets, toys, food, mascot, learning, "cute", "fun" | **D · Sunny** | powder blue + cream + coral | chunky rounded (Baloo 2) | spring entrances, typewriter, ambient bob | `templates/landing/` + `recipes/character-scene/` or `recipes/rigged-cast/` |
| Scrapbook, Pinterest, moodboard, "aesthetic", journal, collage, polaroid, cafe or maker | **E · Scrapbook** | cream paper + espresso ink + mustard tape | Playfair Display italic + Caveat hand, Lora body | polaroid drop-and-settle, washi press, envelope flap | `templates/gallery/` |

**The most common failure this repo exists to prevent:** a playful brief (pet app, kids brand, snack) built
as a dark glass SaaS page because the agent only knows that register. If the brief has a face, a mascot or a
child in it, it is D. Flat fills, thick outlines, overshoot springs, copy that talks like a person.

If `brief.py` says the register is a coin flip, ask the human for one reference **before** building. One
question, not a survey.

### 0b. Picture first (this is what makes it not look AI-made)

Before any code, follow [docs/PICTURE_FIRST.md](docs/PICTURE_FIRST.md): name one metaphor and one big moment,
**generate the first screen as a finished poster**, show it to the human, split it into layers, rebuild it
pixel-close in the browser, then bring every layer to life. It works for sites, web apps, games and reels.
Run its anti-boring checklist before handing over.

## 1. Prerequisites

| Need | Why | Check |
|---|---|---|
| A browser-capable shell: `python3` + `pip install playwright pillow && python3 -m playwright install chromium` (on a bare Linux box the browser also needs system libraries; see **Chromium libraries** below) | screenshots and QA gates (`tools/qa.py`) | `python3 tools/qa.py --help` |
| A static server | preview | `python3 -m http.server 8080` |
| An **image generator** that takes **reference images** (first ref = style to copy) | hero art, section art, textures, product shots in ONE consistent style | generate one test image first |
| `cwebp` or Pillow / ImageMagick | convert every raster to WebP/AVIF under budget | `cwebp -version` or `python3 -c "import PIL"` |
| Optional: `ffmpeg` + `ffprobe` | `tools/frames.py video` → scroll-scrub frame sequences | `ffmpeg -version` |
| Optional: `numpy` | `tools/sfx.py` → WAV previews of the sound kit | `python3 -c "import numpy"` |
| Optional: a framework (Next.js, Astro, Vite+React) | only if the human wants one; every recipe here is vanilla and ports 1:1 | |

**Chromium libraries (bare Linux / containers).** If `chromium.launch()` fails with "Host system is missing
dependencies" (libnss3, libatk, libgbm…), install them once:

```bash
python3 -m playwright install --with-deps chromium          # browser + system libs in one go (uses sudo/apt)
# or, when Playwright was pip-installed for your user and plain `sudo python3` can't import it:
sudo env "PATH=$PATH" "PYTHONPATH=$(python3 -c 'import site;print(site.getusersitepackages())')" \
     python3 -m playwright install-deps chromium
```

Check with `python3 -c "from playwright.sync_api import sync_playwright as p; b=p().start().chromium.launch(); print('ok')"`.
`tools/trailer.py` (and any recorder built on it) needs `ffmpeg` on PATH for MP4; without it you get WebM.

**Never hard-code an API key** in code, commits or messages; read it from the environment. No image generator?
Say so up front and offer: real photos the human supplies, CSS/shader art, or typographic design. Never ship
broken `<img>` paths or placeholder stock you invented.

## 2. Ask the human first (one short message)

1. **Purpose + one action.** What is the site for and what should a visitor do (book, buy, sign up, hire, play)?
2. **Audience.** Who visits, on what device? (default: mobile-first, desktop-polished)
3. **Vibe + references.** 1–3 sites or images they love (e.g. "like scrolltide.co"). Ask what they like about each.
4. **Stack + hosting.** Plain HTML/CSS/JS (default, zero build) or React/Next/Astro? Where will it live?
5. **Content + assets.** Real copy, logo, photos, brand colours, credit line exactly as they want it. Anything
   factual (prices, medical, legal) they must check before launch.

Offer a default for each so a one-word answer works. Don't ask more; decide the rest yourself.

## 3. Pipeline

Work in a new folder (e.g. `sites/<name>/`) or copy the closest starter from `templates/`.

1. **Reference teardown.** For each reference: screenshot it at 1440 and 390 (`tools/qa.py <url>`), then write
   ten lines: palette (hex), type (families, sizes, weights, tracking), grid + spacing, corner radii, imagery
   style, section order, and its **motion language** (what moves, on which trigger, how fast, which easing).
2. **Art direction (write it down in `DESIGN.md`).** No reference yet? Run
   `python3 tools/treatments.py --name <slug> --brief "..."` — it writes complete `DESIGN.md` art
   directions (A · Midnight, B · Paper, C · Pop, D · Sunny, E · Scrapbook). **Show the human the three that fit
   the brief and wait for a letter before building.** Have a reference? `python3 tools/style_ref.py <url-or-screenshot> --out DESIGN.md` reads its
   palette, type ladder, letter-spacing and radii into tokens — then confirm them with the human.
   The file must contain: palette (bg, surface, ink, muted, 1 accent, 1 support), type pair + scale
   (clamp() sizes), radius + border + shadow rules, image style prompt, and 3–5 named moves with durations
   and easings. One system, used everywhere.
3. **Assets.** Generate the hero image first, check it, then pass it as the **first reference** to every later
   image so the set matches. Export WebP/AVIF at the size it displays (×2 for retina, max ~2400 px), hero
   ≤ 250 KB, others ≤ 150 KB, video ≤ 2 MB with a poster. Give every image `width`/`height` and `alt`.
   For a scroll-scrub hero: `python3 tools/frames.py video hero.mp4 --out <site>/frames --count 24`
   (or `demo` to render the built-in turntable) → WebP sequence + poster + `manifest.json`; keep it under
   ~30 frames.
4. **Build section by section.** Static layout and real content first, all breakpoints, no motion. Use the
   layout map in SKILL.md. Screenshot each section at 1440 and 390 before moving on.
5. **Motion pass.** Add moves from `recipes/` (each has a demo, README and `prompt.md`). Every move needs a
   reason (guide the eye, show cause and effect, reward an action). One hero-scale moment per screen, the rest
   quiet. Wire `prefers-reduced-motion` as you go, not at the end.
6. **QA** (§4), fix, repeat. Then show the human screenshots + a local link or a preview build, and wait.
   Record a scroll-through for review and the README with `python3 tools/qa.py <target> --record qa/scroll.mp4`.
   For a launch promo, `python3 tools/trailer.py <target> --out trailer.mp4` records a 15 s
   cold open → scroll → end card reel (MP4 needs ffmpeg; otherwise WebM). `--intro cold` (default) reloads the
   page on camera so its own hero entrance plays from frame 0 (no title card; `--sfx` slams on frame 0);
   `--intro kinetic` slams the headline (h1 text or `--title`) in word by word over the hero in the page's own
   display type, gone by 1.2 s; `--intro card` is the old title card; `--intro none` the page as is. Cards and
   the end card wear the page's h1 font/colours and page background unless `--bg/--fg/--accent/--font` say
   otherwise; the raw `<title>` is never shown.
   For a directed launch video, `python3 tools/promo.py <target> --both --sfx --end-cta "..." --out promo.mp4`
   writes `promo_16x9.mp4` + `promo_9x16.mp4`: cold open (same `--intro` choices), captioned beats (scroll to a section, zoom on a
   region, hover, click, type into a field), end card with CTA, sfx synced to every beat. Without
   `--script` it picks beats from the page's sections and headings; for a real launch write a `shots.json`
   (schema in the promo.py docstring, example `tools/examples/promo-shots.json`). Check a few frames
   (`ffmpeg -ss 5 -i promo_9x16.mp4 -frames:v 1 f.jpg`) before sending it; frame 0 must already be the
   designed page, never a blank or a flat card.

### Rigged characters (a cast that acts)

When the brief has a mascot or a cast, rig it instead of drawing every pose. A frame-set rig is **one neutral
drawing plus edits of that same drawing**; the body never moves, so a face swap reads as acting.

1. **Neutral on green.** Generate each character once on solid chroma green `#00FF00` (no shadow, no ground,
   nothing touching the edges). Key a preview with `python3 tools/cast_cut.py raw/otter.png --out assets/cast --key auto`.
2. **Prompt pack.** `python3 tools/rig.py prompts raw/otter.png --name otter --out rigs/otter/src --species "a small otter" --style "<style lock>"`
   writes `prompts.md` / `prompts.json` (blink, smile, sing, surprised, talkA, talkO, plus `--poses wave,lean,point,cheer`)
   and `otter-neutral-green.png`, the reference to attach.
3. **Generate by editing, never redrawing.** One generation per frame, the neutral attached as the FIRST
   reference every time, saved as `otter-<frame>.png`. Never edit an edit: the character drifts with each step.
4. **Align.** `python3 tools/rig.py align rigs/otter/src/otter-neutral-green.png rigs/otter/src/otter-*.png --name otter --out assets/rigs/otter`
   keys every frame, registers it onto the neutral (scale + offset on the lower body, or the legs for pose
   frames) and writes WebP frames, `manifest.json`, `snippet.html` and `check.png`. **Open `check.png`**: the
   onion-skin tile must read as one crisp drawing. Drop or regenerate any frame flagged with body IoU < 0.9.
5. **Play.** `<div class="rig" data-rig="assets/rigs/otter/manifest.json" role="img" aria-label="Otter" tabindex="0"></div>`
   plus `<script src="assets/rig-player.js" defer></script>`. Idle bob + random blinks, tap/Enter/hover react,
   `RigPlayer.chorus({ frame: "sing", group })`, `player.play([...])`, `player.wave()`, `player.talk()`.
   Reduced motion (OS or `html.reduce-motion` + a `motionchange` event) stops the bob and blinks; taps still
   change faces. Working demo: [`recipes/rigged-cast/`](recipes/rigged-cast/). For small limb sways on a
   single cutout, `rig.py parts` splits it into pivoted layers (keep swings ≤ 10°).
6. **Action sequences (a whole move, not a face).** For a jump, stomp, peck, squeeze or lay-egg:
   `python3 tools/rig.py seq-prompts raw/kid.png --name kid --out rigs/kid/src --action jump --species "a 7-year-old kid" --style "<style lock>"`
   writes `seq-prompts.md/json` (one edit prompt per keyframe: jump = crouch, launch, air, stomp, squash,
   recover; lay-egg = squat, strain, eggOut, proud; also peck, squeeze; add your own with `--frame id="pose"`)
   plus the green reference. Generate each keyframe as an edit of that reference (flat `#00FF00`), then LOOK:
   the model often zooms in on big poses, so regenerate any frame drawn bigger than the neutral ("drawn SMALL,
   the same size as the reference, do not zoom in" fixes it). Then
   `python3 tools/rig.py align rigs/kid/src/kid-neutral-green.png rigs/kid/src/kid-{crouch,launch,air,stomp,squash,recover}.png --name kid --out assets/rigs/kid --anchor feet --frame-anchor air=canvas --seq jump:12:0 --hold stomp=140`
   - `--anchor feet|center|head|canvas` registers action keyframes at ONE fixed scale (from the shared canvas;
     `--scale height|<n>` to override) on the floor line, the centroid, the head, or where the model drew it.
   - `--frame-anchor air=canvas` keeps the model's jump height for one frame (repeatable).
   - `--seq name:fps:loop[:f1,f2@ms,...]` adds `manifest.sequences[name] = {frames, fps, loop, hold}`
     (frames default to the input order; `@ms` is a per-frame hold); `--hold id=ms` adds a hold everywhere.
   - `check.png` prints the floor line per frame: every grounded frame must share it.
   Play it: `const p = await RigPlayer.mount(el); await p.play("jump", { fps, loop, blend, end })`. The promise
   resolves `{ name, completed, loops }` at the end (rejects for an unknown name), frames are decoded first, the
   idle bob and blinks pause during the move, `blend: true | ms` crossfades into the next frame, `end` is
   `"neutral"` (default), `"last"` or a frame id, and `loop: true` runs until `p.stop()`. `p.frame(id)` pins a
   frame. Events `rig:seqstart` / `rig:seqend` fire on the element. Reduced motion jumps to the final frame and
   resolves at once. Old `p.play([{ at, frame, for }])` timelines still work. Demo + Playwright check:
   `tools/examples/seq-demo.html`, `python3 tools/examples/seq_demo_check.py --sheet sheet.png`. Ready
   sequence rigs: `assets/rigs/kid` (jump) and `assets/rigs/hen` (lay-egg).
7. **Smooth rig from a video (optional, more frames for free).** Animate the neutral with an image-to-video model,
   then key the clip: `ffmpeg -i kid.mp4 -vf fps=24 frames/f%04d.png` and
   `python3 tools/video_to_rig.py frames --name kid-smooth --out assets/rigs/kid-smooth --seq idle:0-46:loop
   --seq wave:46-94 --seq jump:108-210 --seq dance:228-318:loop --height 360 --quality 64 --same 1.2 --drop-shadow`
   (ranges are 0-based source frames; clips animated on twos keep every 2nd frame at 12 fps; aim < 1.5 MB).
   Prompt recipe for the clip: "locked-off static camera, no zoom or pan; flat solid chroma-green background,
   no gradient or texture; the character stays the same size on the same floor line the whole time; <action beats
   with rough timings>; ends exactly on the starting pose." Check a contact sheet for green fringe, leftover
   shadow and jitter. Demo: `tools/examples/video-rig-demo.html`.

### Human limb rigs (big poses: wave, walk, point)
`rig.py parts` cuts rectangles out of one drawing, so joints open past ~10°. For a HUMAN that must wave, walk or
point, use **limb rigs v2** — entry point `python3 tools/limb_rig.py` (separate from `rig.py`):

1. `python3 tools/limb_rig.py prompts ref.png --name doc --out rigsrc/doc --who "<character>" --style "<style lock>"`
   writes one prompt per part (head, torso, upperArm, forearm+hand, thigh, shin+foot). Generate each with the
   full-body reference attached, flat #00FF00, every joint end a full ROUND cap; save as `rigsrc/doc/doc-<part>.png`.
   Left limbs are mirrored from the right drawing, so pairs always match.
2. `python3 tools/limb_rig.py build --src rigsrc/doc --name doc --out assets/rigs/doc-parts` keys to WebP, scales
   the parts to each other (sleeve widths match across joints), finds pivots at the cap centres, clears the torso's
   neck-stub outline (`--open-neck auto`), writes `manifest.json` (`mode: "limbs"`, `parts: {name: {src, pivot,
   parent, at, z, rest}}`) and `check.png` (rest with red pivots + wave/reach/stride/bend). Fix a joint with
   `--pivot NAME=x,y` / `--at NAME=x,y` (part / parent px), `--scale DRAWING=k`, `--z NAME=z`, `--rest NAME=deg`.
3. Page: `<div data-limb-rig="assets/rigs/doc-parts/manifest.json" data-limb-action="idle"></div>` +
   `<script src="assets/limb-rig.js"></script>`. JS: `const rig = MFLimb.mount(el, url); await rig.ready;`
   `rig.pose({upperArmR: 100, forearmR: 60}, 450, "outBack")` (deg on top of rest, clockwise +; extra keys
   `rootX`, `rootY`, `root`), `rig.wave({times})`, `rig.walk({stepMs})` (loops), `rig.nod()`, `rig.point({side})`,
   `rig.idle()` (loops), `rig.stop()`, `rig.rest(ms)`. Canvas only (no SVG), hierarchical 2x3 matrices identical to
   `limb_rig.py world()`, z-sorted; reduced motion snaps to key poses; pauses offscreen / hidden tab.
   Demo: [`tools/examples/limb-demo.html`](tools/examples/limb-demo.html) (rig: `assets/rigs/doc-parts/`).

### Scene engine: chained gags (MFScene)
For a Rube-Goldberg beat (a kid stomps a tube, paste ribbons onto a brush; a hen lays an egg that arcs into a pan)
use **`assets/scene.js`** — global `MFScene`, vanilla, one shared rAF, raster only (NO SVG: actors and FX are
generated WebP cutouts; canvas only composites and warps them). Raster FX kit: `assets/fx/` (ribbon, splat, yolk,
shell + sheet, steam, dust, sparkle + sheet, impact, prop-tube; names in `assets/fx/manifest.json`).

```js
const scene = MFScene.create(rootEl, {        // root: position:relative, an aspect-ratio box
  actors: { kid: { el: "#kid", at: [20, 30], w: 18 }, tube: { el: "#tube", at: [55, 88], w: 30 } },
  timeline: [ /* steps, below */ ],
  triggers: ["inview", "tap", "scroll"],       // or "load", "tap:<actorId>"
  seed: 7,                                     // FX randomness is seeded, so scrubbing is deterministic
  scroll: { el: rootEl, start: 0.9, end: 0.35 }, // scroll-scrub window (viewport fractions)
  fx: "assets/fx/manifest.json",               // FX manifest (default: next to scene.js)
});
```

- **Actors**: `{ el, at: [x,y] (% of root), w (% of root width), anchor: [0.5, 1], z, rig?, sprite? }`. An actor with
  `data-rig` is mounted with `RigPlayer` (so `play`/`frame` steps drive its rig). **An actor that squashes or
  squeezes must be a wrapper `<div>`** (with the `<img>` or rig inside): the warp canvas is drawn inside it. A bare
  `<img>` actor cannot host a canvas and falls back to a plain scale.
- **Step types (`do`)**: `move {to:[x,y]|actorId, offset, ms, ease}` · `arc {to, height, ms, spin}` ·
  `rotate {deg, ms}` · `fade {to, ms}` · `shake {px, ms, actor?}` · `drop {to, gravity, bounce, maxBounces, squash}`
  (fires `land`, auto squash) · `squash {amount, axis:"y"|"x", base, ms}` · `squeeze {from:"left"|"right"|"top"|"bottom",
  amount, reach, ms, release}` (mesh warp, for tubes) · `play {seq, ms, fallback}` (rig sequence) · `frame {id}` ·
  `spawn {at, ms}` / `show` / `hide {ms}` · `attach {to, offset}` / `detach` (prop handoff) ·
  `fx {sprite, at | actor+offset, emit:"burst"|"stream", count, ms, life, spread, dir, speed, gravity, size, spin,
  fade, grow, layer, path, pathMs, stick, pile, orient, clear}` · `sfx {name}` · `wait {ms}` · `call {fn}`.
- **Timing**: `{ at: ms }` absolute · `{ after: "prev" | label }` (default `"prev"`) · `{ with: "prev" | label }`
  (start together) · `{ with: "label.land" }` / `"prev.land2"` (a drop's 1st / Nth impact) · `{ delay: ms }` on any
  of them · `{ label: "name" }` names a step.
- **Triggers**: `load` (play at once) · `inview` (play when 30% visible) · `tap` / `tap:<actorId>` (click or
  Enter/Space replays) · `scroll` (progress 0..1 scrubbed over the root; a tap takes over until the next scroll).
- **Methods**: `scene.play()`, `pause()`, `replay()`, `seek(ms)`, `progress(p)`, `on(evt, fn)` / `off`,
  `stateAt(ms)` (pure state snapshot), `stats()` (fps / render cost / particles / triangles), `destroy()`;
  `scene.ready` (Promise), `scene.duration`, `scene.steps`. Events: `ready`, `start`, `step`, `land`, `end`,
  `frame` (also dispatched on the root as `mfscene:<evt>`).
- `MFScene.sound(true)` enables `sfx` steps (off by default; uses `UIsound` when present).
- The timeline compiles to absolute times, so `seek`/`progress` are pure functions of time: scrubbing back and
  forth always shows the same frame. **prefers-reduced-motion**: every scene shows its END state and triggers jump
  there. Offscreen or hidden tab: nothing ticks.
- Demo: [`tools/examples/scene-demo.html`](tools/examples/scene-demo.html) (live:
  https://motion-field-nine.vercel.app/tools/examples/scene-demo.html). Scene engine by Dr. Swapnil Agrawal, BDS.

### Animate ANY image (image → layers → page → reel)

When someone hands you an image they made (a cover, a poster, a 3D render, a character sheet) and says "make it
move", use `tools/animate_image.py` and the [`recipes/image-to-motion/`](recipes/image-to-motion/) engine.
Worked example: [`templates/portfolio-3d/`](templates/portfolio-3d/), story in
[docs/guides/portfolio-3d-how-it-was-made.md](docs/guides/portfolio-3d-how-it-was-made.md).

```bash
# one command: split into layers -> build the page (-> render the reel)
python3 tools/animate_image.py auto cover.png --backend ming-space --mode rig --out sites/me --reel

# step by step
python3 tools/animate_image.py plan    cover.png --name me --out work/me --title PORTFOLIO   # palette, layer plan, prompt pack, ANIMATE.md
python3 tools/animate_image.py grid    cover.png --out work/me/grid.png                       # % grid to read boxes off
python3 tools/animate_image.py extract cover.png --backend ming-space --mode design --layers 6 --out work/me --site sites/me
python3 tools/animate_image.py build   work/me/layers.json --out sites/me
python3 tools/animate_image.py promo   work/me/layers.json --site sites/me --run              # promo.py --both --sfx, cursor on
```

**Layer splitting backends** (`extract --backend`):

| Backend | What it runs | Notes |
|---|---|---|
| `ming-space` | the public Hugging Face Space `inclusionAI/Ming-Image-0.2-Design-Layer` via `gradio_client` (`/decompose`) | ZeroGPU, 1-12 layers, `--resolution 512|1024`, 12 steps, CFG 2.0. `HF_TOKEN` is optional, but anonymous quota runs out fast |
| `sglang` | your `sglang serve --model-path .../Ming-Image-0.2-Design-Layer` (`--server http://host:30000`) | `POST /v1/images/edits` with `num_layers`, `response_format=b64_json`; every `data[]` entry is one ordered layer, all saved |
| `local` | the official `infer.py --task layer-decompose` in a clone of [inclusionAI/Ming-Image](https://github.com/inclusionAI/Ming-Image) (`--ming-repo`) | needs one 80 GB GPU |
| `chroma` | offline: crop each `--box id=x,y,w,h` (%) and key the flat background (`cast_cut.py`) | no model; the background layer gets the cuts painted out |

**Modes** (`--mode`): `design` (general graphic-design decomposition, `--layers N`), `rig` (character rigging:
front hair, eyes, brows, mouth, head, topwear, arms, bottomwear, legs, back hair, background, front to back;
`--parts` to override), `bbox` (`--boxes "id:x0,y0,x1,y1[:target]"`, normalized 0-1, the model's 0-999 scale
also accepted). `--prompt-file` takes a full Ming layer specification. Raw layers land in `work/me/ming/layer_NN.png`
(layer 1 front-most) with `ming.json`; `extract` crops them to WebP in `<site>/assets/layers/` and writes
`layers.json` with positions, z order, depth and motion presets: rig parts share one depth and a `group`, hair
gets `hair-sway`, eyes `blink`, topwear `breathe`, arms `arm-wave` (hover/click any part); design/bbox layers
get front-to-back parallax and small ones `bob` + `pop-hover`. **Never fake model output:** if a backend fails,
`extract` exits 3 with the error and writes nothing; say so and use another backend or the chroma fallback.
Ming-Image-0.2-Design-Layer is MIT-licensed (inclusionAI, 6B DiT, released 2026-12-01).

`tools/expressions.py` is the sibling path for rigpop-forge packs (face patches on one base; used by
`recipes/expression-cast/`). Use rig.py + rig-player.js for whole-frame swaps and poses, expressions.py when
you need Forge interop.

Send progress (art direction, first section screenshots, motion pass). An hour of silence then a finished site
is worse than three check-ins.

## 4. QA gates (every page, before the human sees it)

Run `python3 tools/qa.py http://localhost:8080/ --out qa/` (or pass a local folder/file, e.g.
`python3 tools/qa.py templates/landing/`, and it serves it for you). It takes screens at 1440×900 and 390×844 at
0 / 25 / 50 / 75 / 100 % scroll, runs a reduced-motion pass, builds `qa/contact-sheet.png`, and writes
`qa/report.md` + `qa/report.json` (console errors, failed requests, overflow culprits, LCP on a throttled mobile
load, page weight). Exit code 1 = a gate failed. Then **open the contact sheet and look at it.**
Fail a gate → fix it, don't hide it. (`--ignore-host <cdn>` only for hosts your sandbox blocks, never to hide real 404s.)

**A. Visual.** Nothing clipped, overlapping or cut mid-word; headings don't orphan one word; images not
stretched; sections look designed at both widths, not just stacked. Compare side by side with the reference
screenshots: same visual system?

**A2. Design lint.** Run `python3 tools/design_lint.py <target> --out qa/lint`: accent under 10% of the
viewport, no more than one pinned section visible at once, no transition or `@keyframes` animating
`top/left/width/height/margin`, no finite motion over 1.4 s, and **no SVG** of any kind (hard fail). Fix the cause; don't raise the budgets.

**A3. Taste lint.** Run `python3 tools/taste_lint.py <target> --out qa/taste`. It catches the page that is
technically fine and creatively empty: no webfont, no design tokens, barely any motion, six identical
siblings in a row, lorem copy. Score under 60 = FAIL. A FAIL here is not a style opinion — it means the page
would be mistaken for a template. Re-run the triage: usually the register is wrong, not the code.

**B. Console clean.** Zero errors and zero failed requests (404 fonts/images, CORS). `qa.py` lists them.

**C. No horizontal overflow** at 390 and 1440 (`scrollWidth <= innerWidth`). Marquees, tilted cards and
off-canvas menus are the usual suspects: clip them with `overflow: clip` on their section.

**D. Contrast.** Body text ≥ 4.5:1, large text ≥ 3:1, including text over images/video/shaders (add a scrim).
Visible focus ring on every interactive element; tab through the page once.

**E. Reduced motion.** With `prefers-reduced-motion: reduce`: no smooth-scroll hijack, no pinning, no loops,
no parallax; content still fully visible (nothing stuck at `opacity: 0`). `qa.py` screenshots this pass.

**F. Performance budget.** LCP < 2.5 s on a fast-3G-ish profile (`qa.py` reports LCP and page weight);
first-load page weight ≤ ~2.5 MB; no image > 300 KB; fonts ≤ 2 families, `font-display: swap`;
`loading="lazy"` below the fold; **pause offscreen video, canvas and WebGL loops** (IntersectionObserver +
`visibilitychange`); cap devicePixelRatio at 1.5–2 for canvases; animate only `transform`, `opacity`, `filter`.

**G. Mobile behaviour.** Tap targets ≥ 44 px, no hover-only information, pointer effects off on touch,
pinned sections shorter on mobile, menu works.

## 5. Rules

- **NO SVG. EVER. (owner's hard rule, applies to every page, app, game, reel and asset from this repo.)**
  No `<svg>`, no `.svg` files, no SVG data URIs, no SVG filters/masks/clipPaths, no SVG path animation, no JS that
  creates SVG, no illustrations faked with CSS shapes either. Favicon and icons included. Every visual is a
  **raster image**:
  1. **Generate it** with an image generation/editing model (characters, props, textures, icons, backgrounds),
     on flat chroma green `#00FF00` (magenta `#FF00FF` for green subjects), no shadow, no ground, then cut out
     with `tools/cast_cut.py` to a transparent WebP under 40 KB with `width`/`height`/`alt`
     (prompt skeletons: `assets/cast/README.md`, `assets/mascot/README.md`).
  2. **No image model?** Use real, properly licensed images from the internet (Openverse, Unsplash, Pexels,
     Wikimedia Commons, the brand's own photos), cut out and colour-matched so they look like one art direction.
  3. **Still nothing?** Ask the human to attach images or generate the poster for you. Do not fall back to SVG.
  What replaces what: icons = keyed WebP or text glyphs; favicons = small generated PNGs; textures, tape and
  chevrons = CSS gradients / `clip-path` or a generated grain WebP; charts = CSS; line draws = `stroke-reveal`
  brush rasters (`assets/stroke-reveal.js`); image warps = WebGL (`assets/warp-hover.js`).
  Before handing over: `python3 tools/no_svg.py <site>` must print `no_svg: PASS`
  (`tools/design_lint.py` runs the same check on every page; `--svg-only` for the static gate alone).
- **Sound is opt-in.** Any audio (UI sound kit, background music) ships **muted by default** with a visible
  toggle; one sound at a time; peaks under 0.2. Never autoplay.
- **Never deploy, publish, push to a public repo, or post anything in the owner's name without asking first.**
  Show screenshots / a local preview and wait for an explicit yes.
- **When the human gives a reference, match the reference's visual system** (palette, type, spacing, motion
  language). Never reskin their old look with new colours and call it done. If they want both, ask which wins.
- When editing an existing site: keep its stack, components and content; add, don't redesign, unless asked.
- Credit exactly as the owner specifies (e.g. "Dr. Swapnil Agrawal, BDS").
- Real content only: never invent testimonials, client logos, stats or prices. Use clearly marked placeholders.
- Don't commit secrets, other people's reference images, or unoptimised source art.
- Motion is never the only way to get information, and nothing traps the scroll.

## 6. Repo map

```text
SKILL.md            craft: approach, motion principles, layout map, art direction
recipes/INDEX.md    every recipe: when to use, weight, dependencies
recipes/<name>/     index.html (live demo) + README.md (when/how) + prompt.md (copy-ready prompt)
templates/          starter pages that combine recipes (landing, portfolio, event, product-launch, gallery)
recipes/character-scene/  the storybook register: a cast takes the stage, typewriter headline, poke on hover
recipes/rigged-cast/ frame-set rigs that breathe, blink, react on tap and sing a chorus (rig-player.js)
tools/qa.py         screenshot + QA gate runner; --record writes a scroll MP4/WebM
tools/brief.py      one-line brief -> register, template, recipes, one big moment (PLAN.md)
tools/design_lint.py accent budget, pinned sections, layout animation, duration + hard No-SVG gate (--svg-only: static, no browser)
tools/taste_lint.py generic-page detector: type, tokens, motion, uniform grids, placeholder copy
tools/frames.py     video (ffmpeg) or built-in turntable → WebP frame sequence + poster
tools/style_ref.py  reference URL/screenshot → DESIGN.md tokens (palette, type, radii)
tools/treatments.py five art directions (A/B/C/D/E) as DESIGN.md files
tools/cast_cut.py   generated character -> transparent WebP (magenta or chroma-green key, --key auto)
tools/rig.py        rigging: prompts (edit-prompt pack), seq-prompts (action keyframes), align (frames -> WebP + manifest,
                    --anchor/--seq/--hold sequences), parts (pivot layers)
tools/video_to_rig.py image-to-video clip on green -> smooth 12 fps rig-player frame-set (key, shadow, specks)
tools/expressions.py rigpop-forge face-patch packs (build / bundle / qa / export / import)
assets/rig-player.js plays rig.py frame-sets: bob, blinks, reactions, chorus, talk, wave, play(name) sequences; no SVG
tools/limb_rig.py   human limb rigs v2: per-part prompts + build (round joint caps, pivots, manifest, check.png)
assets/limb-rig.js  MFLimb canvas player for limb rigs: pose / wave / walk / nod / point / idle; no SVG
assets/scene.js     MFScene gag engine: actors + timeline (move/arc/drop/squash/squeeze/play/fx/attach...), load/inview/tap/scroll triggers; no SVG
assets/fx/          raster FX kit for scene.js (ribbon, splat, yolk, shell, steam, dust, sparkle, impact, prop-tube) + manifest.json
tools/stroke_map.py generated brush stroke -> grayscale reveal map (draw order along the stroke)
assets/stroke-reveal.js MFStroke: paints a brush-stroke raster along its own path (recipes/stroke-reveal)
assets/warp-hover.js MFWarp: WebGL hover displacement over a generated picture (recipes/image-hover-distortion)
tools/trailer.py     15 s site trailer: cold open (--intro cold|kinetic|card|none) + scroll-through + end card (MP4 with ffmpeg)
tools/promo.py      launch/promo video: cold open (--intro), captioned beats (scroll/zoom/hover/click/type), end card + CTA, --both 16:9 + 9:16, --sfx, --cursor
tools/examples/     promo-shots.json, the promo.py --script example
tools/animate_image.py image -> layers -> page -> reel: plan, grid, extract (--backend ming-space|sglang|local|chroma), cut, build, promo, auto
tools/ming_layers.py Ming-Image-0.2-Design-Layer client (HF Space / SGLang / local infer.py; design, rig, bbox modes)
recipes/image-to-motion/ the layer engine (stage.css + stage.js) and its demo
templates/portfolio-3d/  Dr. Swapnil Agrawal's 3D cover as a living page; media/ holds its promo
docs/guides/        how-it-was-made guides (portfolio-3d)
tools/sfx.py        renders the UI sound kit to WAV (the WebAudio version is assets/ui-sound.js)
assets/ui-sound.js  procedural WebAudio sound kit, muted by default
index.html, app.js, styles.css, assets/   the Motion Field showcase site itself
```

Crafted by Dr. Swapnil Agrawal, BDS.
