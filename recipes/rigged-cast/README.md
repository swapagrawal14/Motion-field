# Rigged cast (The Puddle Choir)

Five storybook critters that **breathe, blink, gasp when tapped and sing together on cue**. Every character is a
**frame-set rig**: one neutral drawing plus edits of that same drawing (blink, sing, surprised, an optional wave),
registered onto the neutral by `tools/rig.py align` and played by `assets/rig-player.js`. The body never moves
between frames, so a swap reads as acting, not as a slideshow. Raster WebP only, no SVG.

Demo: [`index.html`](index.html) (serve the repo root: the page loads `../../assets/rigs/*/manifest.json`).

## When to use it

- Kids' products, storybook brands, pet and food mascots, onboarding hosts, a playful 404.
- Any page where a small cast should feel alive without a video or a 3D library.

Keep the cast at 3 to 6. Give each character a role (here: bass, alto, conductor, tenor, soprano) so the reactions mean something.

## What it shows

| Behaviour | How |
|---|---|
| Idle bob | `rig-player.js` breathes each rig with a small translate + squash; `data-rig-bob` (px) and `data-rig-tempo` (s) per character, random phase so the cast never moves in lockstep. |
| Blinks | random every 2.6 to 6 s (manifest `hints.blinkEvery`), 20 % chance of a double blink. |
| Tap reactions | click, Enter/Space or hover shows the react frame (`hints.react`, here `surprised`) with a squash-and-stretch poke. |
| Chorus | `RigPlayer.chorus({ frame: "sing", ms: 2400, group: "choir", stagger })` makes every rig in the group sing; the page adds text-glyph notes and a lyric bubble on `rig:chorus`. |
| Wave | the frog has a `wave` frame: `player.play([{ at: 1100, action: "wave" }])` says hello after the entrance. |
| Entrance | the cast hops on with a spring and a 90 ms stagger once the stage is in view. |
| Reduced motion | OS setting or the in-page "Motion" switch (`html.reduce-motion` + a `motionchange` event): no bob, no blinks, no entrance, no notes. Taps and the chorus still change faces, because a face is state, not motion. |

## Knobs

| Knob | Where | Default |
|---|---|---|
| `data-rig` | each character | manifest URL (or `#id` of an inline JSON script for file://) |
| `data-rig-group` | each character | `all`; chorus targets a group |
| `data-rig-bob` / `data-rig-tempo` | each character | `6` px / `3.6` s |
| `data-rig-react` | each character | manifest `hints.react` |
| `data-rig-hover="off"` | each character | hover reacts on hover-capable devices |
| width | CSS on `.rig` | the player keeps the frames' aspect |

## Make your own cast

```bash
python3 tools/rig.py prompts assets/cast/otter.webp --name otter --out rigs/otter/src --species "a small otter"
# generate each frame by EDITING the neutral on green (one generation per frame, never edit an edit)
python3 tools/rig.py align rigs/otter/src/otter-neutral-green.png rigs/otter/src/otter-*.png --name otter --out assets/rigs/otter
```

Open `assets/rigs/otter/check.png`: the onion-skin tile must read as one crisp drawing. Drop any frame whose body IoU is under 0.9.

## Performance

- 5 rigs, 4 to 5 WebP frames each, about 320 KB of art in total; one shared `requestAnimationFrame` loop for all 11 players.
- A rig that is offscreen or in a hidden tab stops ticking (IntersectionObserver + `visibilitychange`).
- Only `transform` and `opacity` change; no `will-change` (11 promoted layers would cost more than they save).

## Files

- `index.html`: self-contained demo (inline CSS/JS, self-hosted Titan One + Baloo 2 from `assets/fonts`).
- `prompt.md`: copy-paste prompt for an agent.
- Art: `assets/rigs/{frog,cat,bird,hamster,snail}/` (frames + `manifest.json` + `snippet.html`).

Rig technique after **Rigpop** by Swapnil Agrawal (`swapagrawal14/rigpop*`).
