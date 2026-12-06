# Prompt: Image to motion

Paste this to an agent. Replace the bracketed parts.

---

Turn [the image: path or description] into a **layered, interactive page** with Motion Field's
`tools/animate_image.py` and the `recipes/image-to-motion/` engine (stage.css + stage.js). Keep the image's own look:
same colours, same type, same characters. Raster only, no SVG.

**Layers**
1. `python3 tools/animate_image.py plan <image> --name <slug> --out work/<slug> --title "[TITLE TEXT or omit]"`
   and read `ANIMATE.md`.
2. Split the image into layers, best first:
   - `extract --backend ming-space --mode design --layers [N]` (Ming-Image-0.2-Design-Layer on its Hugging Face Space),
     or `--mode rig` for a character (hair, eyes, brows, mouth, head, garments, arms, legs, background),
     or `--mode bbox --boxes "id:x0,y0,x1,y1"` (normalized 0-1) to pull out specific objects;
   - `--backend sglang --server http://<host>:30000` or `--backend local --ming-repo <Ming-Image clone>` on your own GPU;
   - offline: regenerate each layer alone on chroma green #00FF00 from `prompts.md`, then `cut`; or for a flat
     background `extract --backend chroma --box id=x,y,w,h`.
   Never invent layers a backend did not return; if a backend is down, say so and use another.
3. Rebuild any big title as HTML letters (`title` in layers.json) so it can spring.

**Motion** (per layer in `layers.json`)
- Props: `bob` (vary `bob_s` / `bob_d`), `pop-hover`, `spin-hover`, `tilt`, `glow` with a `glow` colour that fits the art, `squash-click`.
- Character parts: `hair-sway`, `blink` (eyes), `breathe` (torso), `arm-wave` (arms, waves when any part of the
  `group` is hovered or clicked); all parts of one figure share one `depth`.
- Depth parallax: background ~0.05, figure ~0.3, props 0.5 to 1.2.
- Clicks open rooms (bottom sheet) with REAL content only: [rooms and their items].

**Finish**
- `python3 tools/animate_image.py build work/<slug>/layers.json --out sites/<slug>`
- Gates: `python3 tools/qa.py sites/<slug>/`, `python3 tools/design_lint.py sites/<slug>/`, `python3 tools/taste_lint.py sites/<slug>/`. Look at the screenshots yourself.
- Reel: `python3 tools/animate_image.py promo work/<slug>/layers.json --site sites/<slug> --run` (16:9 + 9:16, sfx, cursor).
- Credit exactly as the owner says: "[credit line]".
