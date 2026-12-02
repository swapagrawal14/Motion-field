# Prompt: Rigged cast

Paste this to an agent building a page. Replace the bracketed parts.

---

Add a **rigged cast** of [3 to 6 characters] to [the page]. Each character is a frame-set rig made with Motion Field's
`tools/rig.py` and played by `assets/rig-player.js`.

**Art**
1. Generate ONE neutral drawing per character on solid chroma green (#00FF00), [style: flat pastel picture-book, thick dark outline].
2. Run `python3 tools/rig.py prompts <neutral> --name <id> --out rigs/<id>/src` and generate every frame in the pack
   (blink, sing, surprised; optional wave) by **editing the neutral**: attach the neutral as the reference every time,
   one generation per frame, never edit an edit.
3. Run `python3 tools/rig.py align <neutral> <frames...> --name <id> --out assets/rigs/<id>`. Check `check.png`; drop any
   frame flagged with body IoU < 0.9 and regenerate it from the neutral.

**Behaviour**
- Mount each character with `<div class="rig" data-rig="assets/rigs/<id>/manifest.json" role="img" aria-label="…" tabindex="0">` and one `<script src="assets/rig-player.js" defer>`.
- Idle: the player's breathing bob and random blinks; vary `data-rig-bob` / `data-rig-tempo` per character.
- Tap / Enter / hover: the surprised frame with a poke.
- A "Sing together" button calls `RigPlayer.chorus({ frame: "sing", ms: 2400, group: "<group>", stagger: 120 })`.
- Entrance: the cast springs in with a short stagger when the stage enters view.

**Accessibility and fallbacks**
- `prefers-reduced-motion` (and an in-page motion switch that toggles `html.reduce-motion` and dispatches `motionchange`):
  no bob, blinks, entrance or floating notes; taps and the chorus still change faces instantly.
- Every rig is focusable with an `aria-label`; never make a character the only carrier of information.

**Look**
Raster WebP frames only. **No SVG** anywhere: no inline SVG characters, icons or decorations (use text glyphs or CSS shapes).

**Done when** blinks happen, taps react, the chorus makes every character in the group sing, reduced motion holds still
but still changes faces, and `tools/qa.py`, `tools/design_lint.py` and `tools/taste_lint.py` pass with no console errors
or overflow at 390 px and 1440 px.
