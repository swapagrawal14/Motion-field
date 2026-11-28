# Noir template — register E · Noir (horror, thriller, true crime, film)

A one-page cinematic landing in the dread register: near-black `#0a0908`, bone ink `#e8e0d0`, one
blood accent `#b3261e` with an ember support `#d0622f`. Old-style serif display (IM Fell English) with
typewriter labels (Courier Prime), both **self-hosted** in `fonts/` (OFL). Five generated WebP stills,
no clip-art, no SVG-drawn figures. Vanilla, no libraries, no build step. Sample film: *Peeche Mat
Dekhna*, a haveli ghost story set in Udaipur.

```text
templates/noir/
  index.html      markup; every editable string carries data-swap="…"
  css/style.css   @font-face, tokens (:root), then one block per section
  js/main.js      calm mode, reveal, opt-in sound, grain, torch + push-in + cut, whispers, tape, diya, form
  assets/         corridor (hero, 1376×768), stairs / mirror / window (stills, 800×993), diya (360×270)
  fonts/          IM Fell English (roman + italic), Courier Prime (400, 700) — latin woff2 + OFL texts
```

Preview: `python3 -m http.server 8080` from the repo root → `http://localhost:8080/templates/noir/`.
QA: `python3 tools/qa.py templates/noir/ --out qa/noir` · `python3 tools/design_lint.py templates/noir/` ·
`python3 tools/taste_lint.py templates/noir/`.

## Sections and their moves

| # | Section | Element hooks | Move |
|---|---|---|---|
| — | Content note | `[data-warn]`, `[data-calm]` | warns about flicker, cuts and sound **before** anything flashes; *Calm mode* is a persistent, user-set reduced-motion switch (`localStorage` key `noir-calm`) |
| — | Nav | `[data-nav]`, `[data-sound]` | goes solid once the hero leaves; **Sound** is off until pressed (WebAudio drone, wind, payal, a stinger on the cut) |
| 1 | Hero | `[data-hero]`, `[data-push]`, `[data-torch]` | a **torch** that follows the pointer with lag and stutters like a bad bulb (idle drift on touch, tap to move it); **scroll-scrub push-in** down the corridor on a sticky stage (`scroll-scrub-hero` idea, one image instead of frames) |
| — | The cut | `[data-cut]` | at 90 % of the hero scroll: black, two-ish frames of the mirror still, black, back — once per pass, never under reduced motion |
| 2 | Premise | `[data-wh]` | **whispers**: every 4–9 s while the paragraph is in view, one word turns into what she says (Hinglish) for about a second, then back |
| 3 | Rules | `[data-held]` | one rule per screen, **held frames** that come up slowly and stay (`blur-reveal`, slowed) |
| 4 | Stills | `[data-tape]` | three stills with a **bad-tape** RGB split + roll on hover / keyboard focus (`image-hover-distortion` family) |
| 5 | The diya | `[data-diya]` | an interactive toy: light the lamp, the oil burns for ~9 s (`BURN` in `main.js`), the wall writing changes after it dies |
| 6 | Tickets | `[data-notify]` | release line, a notify form **stub**, credits |
| — | Atmosphere | `.grain`, `.vignette` | half-res film grain at ~14 fps from pre-baked frames, a breathing vignette (both `aria-hidden`, `pointer-events: none`) |

Torch, whispers, grain cadence and the diya are adapted from Swapnil Agrawal's
[haunt-any-website](https://github.com/swapagrawal14/haunt-any-website), rebuilt as small vanilla modules.

## How an agent adapts it

1. **Copy** the folder to `sites/<name>/`; don't edit the template in place.
2. **Art.** Generate the five images in **one** style with your first image as the reference for the
   rest: low-key, practical light only (candle, window, torch), desaturated warm blacks, film grain,
   35 mm. **Suggest, never show** — a figure far away, a hand on a rail, a reflection. No gore. Keep the
   sizes above and each file ≤ 120 KB WebP. The cut frame reuses the mirror still; point it at your
   scariest one.
3. **Tokens.** Edit `:root` in `css/style.css`. One accent only; if the brand is not red, use ember,
   sodium-orange or a cold cyan, never a rainbow. To change faces, replace the woff2 files and the
   `@font-face` blocks (self-host; no Google Fonts link).
4. **Copy.** Replace every `data-swap` string. The release date, certificate, director and cast are
   placeholders — **never ship them as real**. The whispers live in `.wh__w` spans; keep them short.
5. **Form.** `[data-notify]` only validates and thanks the reader. Wire it to your list provider.
6. **Sound.** Leave it opt-in. If you add recorded audio, keep it under ~200 KB and load it on the first
   press of Sound, not on page load.

## Accessibility and performance

- `prefers-reduced-motion` **or Calm mode** switches off the flicker, grain, push-in, the cut, whispers
  and tape glitch; every line of copy is visible and still. The content note names flashes before the
  reader can reach one.
- One `requestAnimationFrame` loop for torch + scroll; it stops when the hero is off screen or the tab is
  hidden. Grain is a half-resolution canvas from pre-baked frames.
- Hero image is preloaded with `fetchpriority="high"`; every other image is `loading="lazy"` with
  `width` / `height`. Whole folder ≈ 450 KB including fonts.
- Whisper text is `aria-hidden`; screen readers read the real sentence. The diya's oil is a
  `role="meter"` with a live status line. Keyboard: stills and whisper words take focus.
- Works at 390 px: the torch idles and moves on tap, the stills stack.

Crafted by Swapnil Agrawal (BDS intern).
