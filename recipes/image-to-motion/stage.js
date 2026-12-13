/* Motion Field · image-to-motion stage.js — the layer engine. Vanilla, no SVG, no dependencies.
 *
 *   [data-itm-stage]            the stage (one per page is the norm)
 *   .itm-title[data-itm-title]  text split into .itm-l letters (or pre-split); data-effect="spring" springs them,
 *                               a click boings one
 *   [data-depth]                parallax layer: follows the pointer and drifts on scroll by its depth (0..1.4)
 *   [data-effect]               bob · sway · pop-hover · spin-hover · glow · tilt · squash-click (see stage.css)
 *   [data-open="id"]            opens the content of #id ([data-room]) in a bottom-sheet <dialog>
 *   [data-wave]                 the rig (rig-player.js) in the same layer waves; hover waves too on fine pointers
 *   canvas[data-itm-particles]  sparkle | dust | embers | snow | petals | bubbles; data-count, data-color
 *   [data-magnetic]             pulls toward the pointer, springs home
 *   .itm-layer[data-group="g"]  split parts of one figure (Ming rig): hover/click any part -> the group's arm-wave
 *                               parts wave; presets hair-sway · blink · breathe · arm-wave pivot on --o
 * Reduced motion: no parallax, particles, idle wave or entrance; the sheet appears without sliding.
 * Offscreen or hidden tab: the parallax and particle loops stop. Pointer effects are off on touch.
 * Credit: Dr. Swapnil Agrawal, BDS · Motion Field (tools/animate_image.py builds pages on this contract).
 */
(() => {
  "use strict";
  if (window.ITMStage) return;
  const root = document.documentElement;
  root.classList.add("itm-js");
  const mq = matchMedia("(prefers-reduced-motion: reduce)");
  const reduced = () => mq.matches || root.classList.contains("reduce-motion");
  const fine = matchMedia("(hover: hover) and (pointer: fine)").matches;
  const stage = document.querySelector("[data-itm-stage]");

  /* title letters */
  document.querySelectorAll("[data-itm-title]").forEach((t) => {
    if (!t.querySelector(".itm-l")) {
      const txt = t.textContent.trim();
      t.setAttribute("aria-label", t.getAttribute("aria-label") || txt);
      t.textContent = "";
      [...txt].forEach((ch, i) => {
        const s = document.createElement("span");
        s.className = "itm-l"; s.dataset.l = ch; s.style.setProperty("--i", i); s.textContent = ch;
        s.setAttribute("aria-hidden", "true");
        t.appendChild(s);
      });
    }
    t.querySelectorAll(".itm-l").forEach((l) => l.addEventListener("click", () => {
      l.classList.remove("is-pop"); void l.offsetWidth; l.classList.add("is-pop");
      if (!reduced() && l.animate) l.animate([{ scale: "1 1" }, { scale: "1.12 .86" }, { scale: ".94 1.1" }, { scale: "1 1" }],
        { duration: 620, easing: "cubic-bezier(.34,1.56,.64,1)" });
      setTimeout(() => l.classList.remove("is-pop"), 700);
    }));
  });
  document.querySelectorAll(".itm-layer").forEach((l, k) => l.style.setProperty("--k", k));

  /* parallax + tilt: one rAF loop */
  const layers = [...document.querySelectorAll("[data-depth]")].map((el) => ({ el, d: +el.dataset.depth || 0, x: 0, y: 0 }));
  let tx = 0, ty = 0, raf = 0, on = true;
  const tick = () => {
    raf = 0;
    if (reduced()) { layers.forEach((l) => (l.el.style.translate = "")); return; }
    const sy = Math.min(scrollY, innerHeight);
    let moving = false;
    for (const l of layers) {
      const gx = tx * l.d * 26, gy = ty * l.d * 18 - sy * l.d * .18;
      l.x += (gx - l.x) * .1; l.y += (gy - l.y) * .1;
      if (Math.abs(gx - l.x) > .05 || Math.abs(gy - l.y) > .05) moving = true;
      l.el.style.translate = `${l.x.toFixed(2)}px ${l.y.toFixed(2)}px`;
    }
    if (moving) wake();
  };
  const wake = () => { if (!raf && on && !document.hidden) raf = requestAnimationFrame(tick); };
  if (fine) addEventListener("pointermove", (e) => { tx = e.clientX / innerWidth - .5; ty = e.clientY / innerHeight - .5; wake(); }, { passive: true });
  addEventListener("scroll", wake, { passive: true });
  if (stage) new IntersectionObserver(([e]) => { on = e.isIntersecting; wake(); parts.forEach((p) => p.wake()); }).observe(stage);
  document.addEventListener("visibilitychange", () => { wake(); parts.forEach((p) => p.wake()); });
  if (fine) document.querySelectorAll('[data-effect~="tilt"]').forEach((el) => {
    el.addEventListener("pointermove", (e) => { if (reduced()) return; const r = el.getBoundingClientRect();
      el.style.setProperty("--ry", `${((e.clientX - r.left) / r.width - .5) * 24}deg`);
      el.style.setProperty("--rx", `${-((e.clientY - r.top) / r.height - .5) * 24}deg`); });
    el.addEventListener("pointerleave", () => { el.style.setProperty("--rx", "0deg"); el.style.setProperty("--ry", "0deg"); });
  });
  document.querySelectorAll('[data-effect~="squash-click"] .itm-hit').forEach((b) => b.addEventListener("click", () => {
    if (reduced()) return; b.classList.remove("is-squash"); void b.offsetWidth; b.classList.add("is-squash"); }));

  /* rigs: wave on click / hover, once on arrival */
  const playerIn = (box) => window.RigPlayer && window.RigPlayer.players.find((p) => box.contains(p.el));
  const wave = (box, ms = 1600) => { const p = playerIn(box); if (!p) return;
    p.wave(ms); box.classList.add("is-waving"); clearTimeout(box._w); box._w = setTimeout(() => box.classList.remove("is-waving"), ms); };
  document.querySelectorAll("[data-wave]").forEach((b) => {
    const box = b.closest(".itm-layer") || b.parentElement;
    b.addEventListener("click", () => wave(box));
    if (fine) b.addEventListener("pointerenter", () => wave(box, 1100));
  });
  addEventListener("load", () => {
    const first = document.querySelector("[data-wave]");
    if (first && !reduced() && stage && stage.dataset.waveOnLoad !== "off") setTimeout(() => wave(first.closest(".itm-layer") || first.parentElement, 1300), 1500);
  });

  /* split-layer groups (e.g. a Ming rig): hover or click any part and the whole group reacts; arm parts wave */
  const groups = {};
  document.querySelectorAll(".itm-layer[data-group]").forEach((l) => (groups[l.dataset.group] ||= []).push(l));
  const groupWave = (g, ms = 1800) => { if (reduced()) return; (groups[g] || []).forEach((l) => {
    l.classList.remove("is-waving"); void l.offsetWidth; l.classList.add("is-waving");
    clearTimeout(l._w); l._w = setTimeout(() => l.classList.remove("is-waving"), ms); }); };
  Object.entries(groups).forEach(([g, ls]) => ls.forEach((l) => {
    const img = l.querySelector("img"); if (!img) return;
    img.addEventListener("click", () => groupWave(g));
    if (fine) img.addEventListener("pointerenter", () => groupWave(g, 1200));
  }));

  /* rooms in a bottom sheet */
  let sheet = document.querySelector(".itm-sheet");
  if (!sheet && document.querySelector("[data-open]")) {
    sheet = document.createElement("dialog");
    sheet.className = "itm-sheet"; sheet.setAttribute("aria-labelledby", "itm-sheet-title");
    sheet.innerHTML = '<div class="itm-sheet__panel"><div class="itm-sheet__top"><button class="itm-sheet__close" type="button" data-sfx="tick">Close ×</button></div>' +
      '<h2 class="itm-sheet__title" id="itm-sheet-title"></h2><div class="itm-sheet__body"></div></div>';
    document.body.appendChild(sheet);
  }
  let opener = null;
  const openRoom = (id, from) => {
    const room = document.getElementById(id);
    if (!room || !sheet) return;
    opener = from;
    const h = room.querySelector("h2, h3");
    sheet.querySelector(".itm-sheet__title").textContent = h ? h.textContent : "";
    const body = sheet.querySelector(".itm-sheet__body");
    body.replaceChildren();
    [...room.children].filter((n) => n !== h && !n.contains(h)).forEach((n) => {
      const c = n.cloneNode(true); c.removeAttribute("id");
      [...c.children].forEach((ch, k) => { ch.style.setProperty("--k", k); ch.style.setProperty("--tilt", `${k % 2 ? 3 : -3}deg`); });
      body.appendChild(c);
    });
    sheet.classList.remove("is-closing");
    if (!sheet.open) sheet.showModal();
    sheet.querySelector(".itm-sheet__close").focus({ preventScroll: true });
  };
  const closeRoom = () => {
    if (!sheet || !sheet.open) return;
    const done = () => { sheet.close(); sheet.classList.remove("is-closing"); opener && opener.focus && opener.focus({ preventScroll: true }); };
    if (reduced()) return done();
    sheet.classList.add("is-closing"); setTimeout(done, 280);
  };
  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-open]");
    if (t && !t.closest(".itm-sheet")) { e.preventDefault(); openRoom(t.dataset.open, t); return; }
    if (sheet && (e.target.closest(".itm-sheet__close") || e.target === sheet)) closeRoom();
  });
  if (sheet) sheet.addEventListener("cancel", (e) => { e.preventDefault(); closeRoom(); });

  /* magnetic */
  if (fine) document.querySelectorAll("[data-magnetic]").forEach((el) => {
    el.addEventListener("pointermove", (e) => { if (reduced()) return; const r = el.getBoundingClientRect();
      el.style.translate = `${((e.clientX - r.left) / r.width - .5) * 24}px ${((e.clientY - r.top) / r.height - .5) * 24}px`; });
    el.addEventListener("pointerleave", () => (el.style.translate = ""));
  });

  /* particles (canvas, raster) */
  const KINDS = {
    sparkle: { v: [-.15, .15, -.25, .05], size: [1.2, 3.2], life: true, twinkle: true },
    dust:    { v: [-.12, .12, -.12, .12], size: [1, 2.4], alpha: .35 },
    embers:  { v: [-.2, .2, -.9, -.35], size: [1.2, 3], glow: true },
    snow:    { v: [-.25, .25, .35, .9], size: [1.5, 3.6], alpha: .9 },
    petals:  { v: [.2, .6, .3, .8], size: [3, 6], petal: true },
    bubbles: { v: [-.1, .1, -.7, -.3], size: [3, 8], ring: true },
  };
  const rnd = (a, b) => a + Math.random() * (b - a);
  const parts = [...document.querySelectorAll("canvas[data-itm-particles]")].map((cv) => {
    const kind = KINDS[cv.dataset.itmParticles] || KINDS.sparkle, color = cv.dataset.color || "#ffffff";
    const n = Math.min(160, +cv.dataset.count || 40), ctx = cv.getContext("2d");
    let W = 0, H = 0, ps = [], raf2 = 0, vis = true;
    const size = () => { const dpr = Math.min(2, devicePixelRatio || 1); W = cv.clientWidth; H = cv.clientHeight;
      cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); };
    const spawn = (p = {}) => Object.assign(p, { x: rnd(0, W), y: rnd(0, H), vx: rnd(kind.v[0], kind.v[1]), vy: rnd(kind.v[2], kind.v[3]),
      r: rnd(...kind.size), a: rnd(.3, 1), ph: rnd(0, 6.28), rot: rnd(0, 6.28) });
    const frame = (t) => {
      raf2 = 0; ctx.clearRect(0, 0, W, H);
      for (const p of ps) {
        p.x += p.vx; p.y += p.vy; p.rot += .01;
        if (p.x < -10) p.x = W + 10; if (p.x > W + 10) p.x = -10; if (p.y < -10) p.y = H + 10; if (p.y > H + 10) p.y = -10;
        let a = (kind.alpha || 1) * p.a; if (kind.twinkle) a *= .5 + .5 * Math.sin(t / 400 + p.ph);
        ctx.globalAlpha = Math.max(0, a); ctx.fillStyle = color; ctx.strokeStyle = color;
        ctx.beginPath();
        if (kind.petal) { ctx.ellipse(p.x, p.y, p.r, p.r * .55, p.rot, 0, 6.28); ctx.fill(); }
        else if (kind.ring) { ctx.lineWidth = 1.2; ctx.arc(p.x, p.y, p.r, 0, 6.28); ctx.stroke(); }
        else { if (kind.glow) { ctx.shadowBlur = 8; ctx.shadowColor = color; } ctx.arc(p.x, p.y, p.r, 0, 6.28); ctx.fill(); ctx.shadowBlur = 0; }
      }
      go();
    };
    const go = () => { if (!raf2 && vis && on && !document.hidden && !reduced()) raf2 = requestAnimationFrame(frame); };
    new IntersectionObserver(([e]) => { vis = e.isIntersecting; go(); }).observe(cv);
    addEventListener("resize", () => { size(); }, { passive: true });
    size(); ps = Array.from({ length: n }, () => spawn());
    if (reduced()) cv.hidden = true;
    return { wake: go };
  });
  parts.forEach((p) => p.wake());

  window.ITMStage = { open: openRoom, close: closeRoom, groupWave, wave: (sel) => { const b = document.querySelector(sel); b && wave(b.closest(".itm-layer") || b); } };
  wake();
})();
