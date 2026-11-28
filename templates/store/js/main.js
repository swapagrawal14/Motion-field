/* Motion Field — store template.
   Catalogue lives in the HTML (one <li data-product> per piece, prices in paise-free rupees on
   data-price). This file adds: reveal, hero drift, card tilt + glare, filter/sort with a FLIP
   re-layout, quick view (<dialog>), add-to-bag with a fly-to-bag ghost, a cart drawer saved to
   localStorage, and a checkout stub that validates and stops. No libraries.
   Reduced motion: no drift, tilt, FLIP or fly; everything still works instantly. */
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduced = () => window.MotionPref?.reduced ?? matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fine = matchMedia("(hover: hover) and (pointer: fine)").matches;
  const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });

  /* Placeholder shop rules — replace with the real ones before launch. */
  const FREE_SHIP_OVER = 25000;   // ₹, matches the strip text
  const FLAT_SHIPPING = 350;      // ₹, sample only
  const STORE_KEY = "mf-store-bag";

  /* ---------- catalogue from the DOM ---------- */
  const cards = $$("[data-product]");
  const catalogue = Object.fromEntries(cards.map((li) => [li.dataset.id, {
    id: li.dataset.id,
    name: $(".card__name", li).textContent.trim(),
    meta: $(".card__meta", li).textContent.trim(),
    desc: $(".card__desc", li)?.textContent.trim() || "",
    price: Number(li.dataset.price),
    img: $(".card__media img", li).getAttribute("src"),
    alt: $(".card__media img", li).getAttribute("alt") || "",
  }]));

  /* ---------- nav shadow ---------- */
  const nav = $("[data-nav]");
  const onScroll = () => nav?.classList.toggle("is-scrolled", scrollY > 8);
  addEventListener("scroll", onScroll, { passive: true }); onScroll();

  /* ---------- reveal ---------- */
  const revealEls = $$("[data-reveal]");
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => entries.forEach((e) => {
      if (e.isIntersecting) { e.target.classList.add("is-in"); io.unobserve(e.target); }
    }), { rootMargin: "0px 0px -8% 0px", threshold: 0.12 });
    revealEls.forEach((el, i) => { el.style.transitionDelay = `${(i % 4) * 70}ms`; io.observe(el); });
  } else revealEls.forEach((el) => el.classList.add("is-in"));

  /* ---------- hero drift: the arch sinks a little slower than the page ---------- */
  const drift = $("[data-drift]");
  let driftRaf = 0;
  const driftFrame = () => {
    driftRaf = 0;
    if (!drift || reduced()) { if (drift) drift.style.transform = ""; return; }
    const r = drift.getBoundingClientRect();
    if (r.bottom < 0 || r.top > innerHeight) return;
    drift.style.transform = `translate3d(0, ${Math.round(-r.top * 0.08)}px, 0)`;
  };
  addEventListener("scroll", () => { if (!driftRaf) driftRaf = requestAnimationFrame(driftFrame); }, { passive: true });

  /* ---------- card tilt + glare (desktop pointers only) ---------- */
  if (fine) $$("[data-tilt]").forEach((el) => {
    el.addEventListener("pointermove", (e) => {
      if (reduced()) return;
      const r = el.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
      el.classList.add("is-tilting");
      el.style.setProperty("--ry", `${(x - 0.5) * 7}deg`); el.style.setProperty("--rx", `${(0.5 - y) * 7}deg`);
      el.style.setProperty("--gx", `${x * 100}%`); el.style.setProperty("--gy", `${y * 100}%`);
    });
    el.addEventListener("pointerleave", () => {
      el.classList.remove("is-tilting"); el.style.setProperty("--rx", "0deg"); el.style.setProperty("--ry", "0deg");
    });
  });

  /* ---------- filter + sort with FLIP ---------- */
  const grid = $("[data-grid]"), chips = $$("[data-chips] [data-cat]"), metalSel = $("[data-metal]"), sortSel = $("[data-sort]");
  const results = $("[data-results]"), empty = $("[data-empty]");
  const state = { cat: "all", metal: "all", sort: "featured" };

  const applyFilters = () => {
    const first = new Map(cards.map((c) => [c, c.getBoundingClientRect()]));
    const visible = cards.filter((c) => (state.cat === "all" || c.dataset.cat === state.cat)
      && (state.metal === "all" || c.dataset.metal === state.metal));
    const order = [...cards].sort((a, b) => {
      if (state.sort === "price-asc") return a.dataset.price - b.dataset.price;
      if (state.sort === "price-desc") return b.dataset.price - a.dataset.price;
      return a.dataset.order - b.dataset.order;
    });
    order.forEach((c) => { grid.appendChild(c); c.hidden = !visible.includes(c); });
    grid.classList.toggle("is-filtered", state.cat !== "all" || state.metal !== "all" || state.sort !== "featured");
    const n = visible.length;
    results.textContent = n ? `Showing ${n} piece${n === 1 ? "" : "s"}` : "No pieces match";
    empty.hidden = n > 0;
    if (reduced() || !Element.prototype.animate) return;
    visible.forEach((c, i) => {
      const a = first.get(c), b = c.getBoundingClientRect();
      if (a.width === 0) {   // it was hidden: rise in
        c.animate([{ opacity: 0, transform: "translateY(16px)" }, { opacity: 1, transform: "none" }],
          { duration: 480, delay: i * 40, easing: "cubic-bezier(.16,1,.3,1)", fill: "backwards" });
        return;
      }
      const dx = a.left - b.left, dy = a.top - b.top;
      if (dx || dy) c.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }],
        { duration: 560, easing: "cubic-bezier(.16,1,.3,1)" });
    });
  };
  const pickChip = (btn) => {
    chips.forEach((c) => c.setAttribute("aria-checked", String(c === btn)));
    state.cat = btn.dataset.cat; applyFilters();
  };
  chips.forEach((btn, i) => {
    btn.addEventListener("click", () => pickChip(btn));
    btn.addEventListener("keydown", (e) => {   // radiogroup arrows
      const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (!d) return; e.preventDefault();
      const next = chips[(i + d + chips.length) % chips.length]; next.focus(); pickChip(next);
    });
    btn.tabIndex = btn.getAttribute("aria-checked") === "true" ? 0 : -1;
  });
  const syncChipTabs = () => chips.forEach((c) => { c.tabIndex = c.getAttribute("aria-checked") === "true" ? 0 : -1; });
  $("[data-chips]")?.addEventListener("click", syncChipTabs);
  $("[data-chips]")?.addEventListener("keyup", syncChipTabs);
  metalSel?.addEventListener("change", () => { state.metal = metalSel.value; applyFilters(); });
  sortSel?.addEventListener("change", () => { state.sort = sortSel.value; applyFilters(); });
  $("[data-reset]")?.addEventListener("click", () => {
    state.metal = "all"; metalSel.value = "all"; pickChip(chips[0]); syncChipTabs();
  });

  /* ---------- bag (localStorage) ---------- */
  let bag = {};
  try { bag = JSON.parse(localStorage.getItem(STORE_KEY) || "{}") || {}; } catch (e) { bag = {}; }
  Object.keys(bag).forEach((id) => { if (!catalogue[id] || !(bag[id] > 0)) delete bag[id]; });
  const save = () => { try { localStorage.setItem(STORE_KEY, JSON.stringify(bag)); } catch (e) {} };

  const countEl = $("[data-count]"), bagBtn = $("[data-open-cart]");
  const lines = $("[data-lines]"), cartEmpty = $("[data-cart-empty]"), cartFoot = $("[data-cart-foot]");
  const subtotalEl = $("[data-subtotal]"), shipEl = $("[data-shipping]"), totalEl = $("[data-total]"), shipNote = $("[data-ship-note]");
  const form = $("[data-checkout-form]"), formMsg = $("[data-checkout-msg]");

  const totals = () => {
    const sub = Object.entries(bag).reduce((s, [id, q]) => s + catalogue[id].price * q, 0);
    const ship = sub === 0 || sub >= FREE_SHIP_OVER ? 0 : FLAT_SHIPPING;
    return { sub, ship, total: sub + ship, count: Object.values(bag).reduce((s, q) => s + q, 0) };
  };

  const render = (newId) => {
    const t = totals();
    countEl.textContent = String(t.count);
    bagBtn.setAttribute("aria-label", `Bag, ${t.count} item${t.count === 1 ? "" : "s"}`);
    lines.replaceChildren(...Object.entries(bag).map(([id, q]) => {
      const p = catalogue[id], li = document.createElement("li");
      li.className = "line" + (id === newId && !reduced() ? " is-new" : "");
      li.innerHTML = `<img src="${p.img}" width="76" height="76" alt="" loading="lazy" decoding="async">
        <div><p class="line__name"></p><p class="line__price"></p>
          <div class="line__qty" role="group"><button type="button" class="icon-btn" data-dec>−</button><output></output><button type="button" class="icon-btn" data-inc>+</button></div></div>
        <div class="line__total"><span></span><button type="button" class="linkish line__remove" data-remove>Remove</button></div>`;
      $(".line__name", li).textContent = p.name;
      $(".line__price", li).textContent = inr.format(p.price);
      $("output", li).textContent = String(q);
      $(".line__qty", li).setAttribute("aria-label", `Quantity of ${p.name}`);
      $("[data-dec]", li).setAttribute("aria-label", `One fewer ${p.name}`);
      $("[data-inc]", li).setAttribute("aria-label", `One more ${p.name}`);
      $("[data-remove]", li).setAttribute("aria-label", `Remove ${p.name}`);
      $(".line__total span", li).textContent = inr.format(p.price * q);
      $("[data-dec]", li).onclick = () => setQty(id, q - 1, `[data-dec]`);
      $("[data-inc]", li).onclick = () => setQty(id, q + 1, `[data-inc]`);
      $("[data-remove]", li).onclick = () => setQty(id, 0);
      li.dataset.id = id;
      return li;
    }));
    const isEmpty = t.count === 0;
    cartEmpty.hidden = !isEmpty; cartFoot.hidden = isEmpty;
    if (isEmpty) { form.hidden = true; }
    subtotalEl.textContent = inr.format(t.sub);
    shipEl.textContent = t.sub === 0 ? "—" : t.ship === 0 ? "Free" : inr.format(t.ship);
    totalEl.textContent = inr.format(t.total);
    shipNote.textContent = t.sub > 0 && t.sub < FREE_SHIP_OVER
      ? `Add ${inr.format(FREE_SHIP_OVER - t.sub)} more for free insured shipping.` : t.sub ? "Free insured shipping applied." : "";
  };
  const setQty = (id, q, refocus) => {
    if (q <= 0) delete bag[id]; else bag[id] = Math.min(q, 9);
    save(); render();
    // keep keyboard focus on the same control after the list re-renders
    const li = lines.querySelector(`[data-id="${id}"]`);
    if (refocus && li) $(refocus, li)?.focus(); else if (!li) (lines.querySelector("button") || $("[data-close]", cart))?.focus();
  };

  const bump = () => { if (reduced()) return; bagBtn.classList.remove("is-bump"); void bagBtn.offsetWidth; bagBtn.classList.add("is-bump"); };
  const fly = (img) => {
    if (reduced() || !img || !Element.prototype.animate) return Promise.resolve();
    const a = img.getBoundingClientRect(), b = $(".bag-btn__count").getBoundingClientRect();
    if (a.bottom < 0 || a.top > innerHeight) return Promise.resolve();
    const size = Math.min(a.width, 120), ghost = document.createElement("img");
    ghost.src = img.currentSrc || img.src; ghost.alt = ""; ghost.className = "fly";
    Object.assign(ghost.style, { width: `${size}px`, height: `${size}px`, left: `${a.left + a.width / 2 - size / 2}px`, top: `${a.top + a.height / 2 - size / 2}px` });
    document.body.appendChild(ghost);
    const dx = b.left + b.width / 2 - (a.left + a.width / 2), dy = b.top + b.height / 2 - (a.top + a.height / 2);
    const anim = ghost.animate([
      { transform: "translate(0,0) scale(1)", opacity: 1 },
      { transform: `translate(${dx * 0.55}px, ${dy * 0.55 - 60}px) scale(.55)`, opacity: 1, offset: 0.55 },
      { transform: `translate(${dx}px, ${dy}px) scale(.12)`, opacity: 0.2 },
    ], { duration: 720, easing: "cubic-bezier(.5,0,.2,1)" });
    return anim.finished.catch(() => {}).then(() => ghost.remove());
  };
  const add = (id, qty, img, btn) => {
    bag[id] = Math.min((bag[id] || 0) + qty, 9); save();
    fly(img).then(() => { render(id); bump(); });
    if (btn) {
      const label = btn.textContent; btn.textContent = "Added"; btn.classList.add("is-added");
      setTimeout(() => { btn.textContent = label; btn.classList.remove("is-added"); }, 1400);
    }
  };
  cards.forEach((li) => {
    $("[data-add]", li).addEventListener("click", (e) => add(li.dataset.id, 1, $(".card__media img", li), e.currentTarget));
    $("[data-quick]", li).addEventListener("click", (e) => openQuick(li.dataset.id, e.currentTarget));
  });

  /* ---------- dialogs ---------- */
  const qv = $("[data-qv]"), cart = $("[data-cart]");
  let returnFocus = null;
  const openDialog = (dlg, from) => {
    returnFocus = from || document.activeElement;
    document.documentElement.classList.add("has-modal");
    if (dlg.showModal) dlg.showModal(); else dlg.setAttribute("open", "");
  };
  [qv, cart].forEach((dlg) => {
    dlg.addEventListener("close", () => {
      document.documentElement.classList.remove("has-modal");
      returnFocus?.focus?.(); returnFocus = null;
    });
    dlg.addEventListener("click", (e) => {
      if (e.target === dlg) dlg.close();               // backdrop
      if (e.target.closest("[data-close]")) dlg.close();
    });
  });

  /* quick view */
  let qvId = null, qvQty = 1;
  const qvQtyEl = $("[data-qv-qty]");
  const openQuick = (id, from) => {
    const p = catalogue[id]; qvId = id; qvQty = 1; qvQtyEl.textContent = "1";
    const img = $("[data-qv-img]"); img.src = p.img; img.alt = p.alt;
    $("[data-qv-name]").textContent = p.name; $("[data-qv-meta]").textContent = p.meta;
    $("[data-qv-price]").textContent = inr.format(p.price); $("[data-qv-desc]").textContent = p.desc;
    openDialog(qv, from);
  };
  $("[data-qv-dec]").addEventListener("click", () => { qvQty = Math.max(1, qvQty - 1); qvQtyEl.textContent = String(qvQty); });
  $("[data-qv-inc]").addEventListener("click", () => { qvQty = Math.min(9, qvQty + 1); qvQtyEl.textContent = String(qvQty); });
  $("[data-qv-add]").addEventListener("click", () => {
    const id = qvId, q = qvQty, card = cards.find((c) => c.dataset.id === id);
    returnFocus = bagBtn; qv.close();
    add(id, q, null, null);
    openDialog(cart, card ? $("[data-quick]", card) : bagBtn);
  });

  /* cart drawer + checkout stub */
  bagBtn.addEventListener("click", () => { form.hidden = true; cartFoot.hidden = totals().count === 0; openDialog(cart, bagBtn); });
  $("[data-checkout]").addEventListener("click", () => {
    cartFoot.hidden = true; form.hidden = false; formMsg.textContent = ""; form.elements.name.focus();
  });
  $("[data-back]").addEventListener("click", () => { form.hidden = true; cartFoot.hidden = false; $("[data-checkout]").focus(); });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    let firstBad = null;
    [...form.elements].forEach((el) => {
      if (!el.name) return;
      const ok = el.checkValidity() && el.value.trim() !== "";
      el.setAttribute("aria-invalid", String(!ok));
      if (!ok && !firstBad) firstBad = el;
    });
    if (firstBad) { formMsg.textContent = "Please fill in every field (PIN code is six digits)."; firstBad.focus(); return; }
    formMsg.textContent = "Sample store — no order was placed. Connect a payment provider (Razorpay, Stripe, Shopify) here.";
  });

  render();
  document.addEventListener("motionchange", () => { driftFrame(); $$("[data-tilt]").forEach((el) => { el.style.setProperty("--rx", "0deg"); el.style.setProperty("--ry", "0deg"); }); });
})();
