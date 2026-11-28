# Store template — register B · Paper (jewellery edition)

A one-page storefront that actually behaves like a shop: filter, sort, quick view, a bag that
remembers itself, and a checkout form that validates and then stops. Ivory linen `#f3eee4`, ink
`#1a1712`, one deep-green accent `#1d5b4b`, antique gold `#b48a3e` as the support. Cormorant Garamond
display + Manrope UI, both **self-hosted** in `fonts/` (OFL). The jharokha **arch** is the one shape
motif (hero frame, quick-view image). Six generated product shots on the same linen, same light. Vanilla,
no libraries, no build step. Sample brand: *Ruhaani*, heirloom jewellery.

```text
templates/store/
  index.html      markup + the catalogue (one <li data-product> per piece); every string has data-swap="…"
  css/style.css   @font-face, tokens (:root), one block per section, dialogs, responsive
  js/main.js      reveal, hero drift, card tilt, filter/sort (FLIP), quick view, bag + fly-to-bag, checkout stub
  assets/         choker, jhumka, bangles, ring, payal, nath — 800×800 WebP, 36–105 KB each
  fonts/          Cormorant Garamond (var 500–600 + italic), Manrope (var 400–700) latin woff2,
                  a 1 KB Manrope ₹ file (U+20B9 only), OFL texts
```

Preview: `python3 -m http.server 8080` from the repo root → `http://localhost:8080/templates/store/`.
QA: `python3 tools/qa.py templates/store/ --out qa/store` · `python3 tools/design_lint.py templates/store/` ·
`python3 tools/taste_lint.py templates/store/`.

## Sections and their moves

| # | Section | Element hooks | Move |
|---|---|---|---|
| — | Nav | `[data-nav]`, `[data-open-cart]`, `[data-count]` | sticky glass bar; the bag count **bumps** when something lands in it |
| 1 | Hero | `[data-drift]`, `[data-reveal]` | staggered reveal; the arched product frame **drifts** slower than the page |
| 2 | Collection | `[data-chips]`, `[data-metal]`, `[data-sort]`, `[data-grid]` | category radiogroup (arrow keys work), metal + sort selects; the grid re-lays itself with a **FLIP** move, new cards rise in. The lead piece (`.card--feature`) takes 2×2 cells until a filter is on |
| — | Cards | `[data-tilt]`, `[data-add]`, `[data-quick]` | **card tilt + glare** on desktop pointers (`card-tilt`); *Add to bag* sends a **ghost of the photo flying into the bag** (WAAPI, 720 ms) |
| 3 | Quick view | `dialog[data-qv]` | native `<dialog>`: focus trap, Esc, backdrop click; quantity stepper; adding opens the bag |
| 4 | Bag drawer | `dialog[data-cart]` | slides in from the right; per-line quantity / remove, subtotal, free-shipping nudge, total; saved to `localStorage` (`mf-store-bag`) |
| 5 | Checkout stub | `[data-checkout-form]` | name, phone, address, 6-digit PIN with `aria-invalid` and a message — **places no order** |
| 6 | Craft, care, footer | `.steps`, `.care__list` | numbered process, three policy cards (placeholder policy text) |

## How an agent adapts it

1. **Copy** the folder to `sites/<name>/`; don't edit the template in place.
2. **Catalogue.** One `<li data-product>` per product: `data-id` (unique), `data-cat` (must match a chip's
   `data-cat`), `data-metal` (match an `<option>`), `data-price` (whole rupees, no commas), `data-order`
   (featured order). The JS reads name, meta, description, price and image from the card, so the HTML
   is the single source. Rename the filters for your shop (size, colour, fabric) — keep the attributes.
3. **Photos.** Generate (or shoot) every product on **one** surface with one light, using your first image
   as the style reference for the rest. Square 800×800 WebP, ≤ 120 KB, `loading="lazy"` with
   `width`/`height` (the hero image is the only eager one and is preloaded).
4. **Rules.** `FREE_SHIP_OVER` and `FLAT_SHIPPING` at the top of `js/main.js` are **samples**; so are
   every price, the strip text and the three policy cards. Never ship a price, shipping rule or returns
   window the owner has not confirmed.
5. **Checkout.** The form validates and stops. Replace the submit handler with your provider (Razorpay,
   Stripe Checkout, Shopify Buy Button, a WhatsApp order link). Do not collect card details yourself.
6. **Tokens.** Edit `:root`. Keep one accent; it is the CTA and selected-chip colour. To change faces,
   replace the woff2 files and the `@font-face` blocks (self-host; no Google Fonts link). If your prices
   are not in ₹, drop the rupee `@font-face` and change the `Intl.NumberFormat` currency.

## Accessibility and performance

- `prefers-reduced-motion` turns off reveal, drift, tilt, FLIP, the fly-to-bag ghost, the bump and the
  dialog / drawer entrances; every action still works instantly.
- Chips are a real `radiogroup` (roving tabindex, arrow keys). Dialogs are native `<dialog>` with
  `showModal()`; focus returns to the button that opened them. The bag count and results line are
  `aria-live`; each bag line's buttons are labelled with the product name.
- At 390 px: two-column grid with stacked card buttons, chips scroll sideways, selects share one row,
  the bag label collapses to the icon + count.
- ≈ 480 KB total at first load (six product images, two font files).

Crafted by Swapnil Agrawal (BDS intern).
