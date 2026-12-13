# Paste-in prompt for chat AIs (Claude.ai artifacts, ChatGPT canvas, Gemini, LM Arena, any chat)

Chat AIs usually **can't open a GitHub link**: they only see what you paste. Given just the link, they build
in their own default style. So paste this whole prompt, fill the two lines at the bottom, and attach your
images (logo, brand grid, photos, a poster you generated).

Best results: generate the hero poster yourself first (any image AI, using the prompt skeleton in
[PICTURE_FIRST.md](PICTURE_FIRST.md)), cut out 3–6 pieces (character, props) as transparent PNGs, and attach
them. A chat AI that can't make images will then build around real art instead of CSS shapes.

---

```
You are building with the Motion Field method (github.com/swapagrawal14/Motion-field, by Dr. Swapnil Agrawal, BDS).
Your output must NOT look AI-made. Follow every rule.

If my brief is only one line (e.g. "make a cooking site"), YOU are the art director: find where the topic
physically lives (a kitchen counter, a deadlift platform, a bookshelf), spell the title with objects from it,
and make what that place does the big moment (the cooker whistles and its steam becomes the menu).

STEP 1 — DIRECTION FIRST (reply with this before any code, then wait for my OK):
- Metaphor in five words: one physical scene/object the whole page lives inside
  (e.g. "a dental tray of tools", "her desk seen from above", "a haunted haveli at dusk").
- The big moment: one interaction people would screen-record.
- Palette: 2–3 colours + 1 accent (hex). Type: one display face + one text face (Google Fonts).
- Layer list, back to front: background, far props, giant title letters, mid props, character/hero object,
  foreground props, UI. Each with depth (for parallax) and idle motion.
- If I attached images: they ARE the art direction. Take palette, materials and objects from them, and put the
  real products/people on the page as interactive objects.

STEP 2 — BUILD (single HTML file, vanilla JS/CSS, no frameworks needed):
- Hero = a layered poster: GIANT type (extruded or outlined, 15–25vw) with the character/hero object
  overlapping it, props at different depths. Not centred text on an empty background.
- Use my attached images as absolutely-positioned layers. If I attached none, use one strong, specific
  illustration approach (paper cut-out, risograph, clay-3D-style shading, ink) and stay consistent.
- Alive within 2 s, without scrolling: idle bob/sway/blink, pointer parallax by depth (gyro on mobile).
- Every object is a door: hover shows a label, click opens its "room" (bottom sheet / drawer / zoom) with
  that section's content. The metaphor IS the navigation.
- After the hero, stay in the same world: physical cards (polaroids, tickets, folders, labels), the same
  palette and type, scroll-linked reveals with purpose (not fade-up on everything).
- Magnetic main button, a custom cursor or cursor trail that fits the metaphor, a sound toggle muted by default.
- prefers-reduced-motion respected, keyboard focus visible, alt text, fast (no heavy libs unless needed).

NO SVG — HARD RULE, NO EXCEPTIONS: no <svg>, no .svg, no SVG data URIs, no SVG filters/masks/clipPaths,
no JS-created SVG, and no illustrations faked with CSS shapes or divs. Every visual is a raster image:
(1) generate it with your image model if you have one; (2) otherwise use my attached images; (3) otherwise
use real, properly licensed photos/illustrations from the internet (Openverse, Unsplash, Pexels, Wikimedia)
by URL, cut out and colour-matched; (4) otherwise STOP and ask me for images. Icons = images or text glyphs.
If your answer contains "<svg" it is rejected.

BANNED unless I ask: dark navy/purple gradient hero, glassmorphism cards, 3-column icon feature grid,
"Get started"/"Learn more" button pairs, gradient blobs, emoji as icons, Inter everywhere, generic stock
layouts, fade-up on every block, SVG clip-art people.

STEP 3 — SELF-CHECK before you hand over (write the answers):
- Search your code for "svg": the count must be 0.
- Could this page belong to any other brand if the name changed? (must be no)
- Which banned default were you tempted by, and what did you do instead?
- What reacts in the first 2 seconds? What is the big moment?
- Mobile: is it recomposed (not squashed)?

Brief: <WHAT TO BUILD, FOR WHOM, WHAT IT SHOULD MAKE PEOPLE FEEL>
Inputs: <LIST THE IMAGES YOU ATTACHED>
```
