/* Portfolio 3D · Dr. Swapnil Agrawal · Motion Field
 * The layer engine (same contract as recipes/image-to-motion):
 *   [data-depth]   parallax layer: follows the pointer and drifts on scroll by its depth (0 = still, 1 = foreground)
 *   [data-open]    opens a room: the matching [data-room] section's content in a bottom sheet
 *   [data-wave]    makes the rig in the same .her wave (rig-player.js)
 *   .l             a display letter: springs on hover, boings on click
 *   [data-magnetic] pulls toward the pointer and springs home
 * Reduced motion: no parallax, no idle wave, sheet appears without sliding. Offscreen / hidden tab: loop stops.
 */
(() => {
  "use strict";
  const root = document.documentElement;
  root.classList.add("js");
  const mq = matchMedia("(prefers-reduced-motion: reduce)");
  const reduced = () => mq.matches || root.classList.contains("reduce-motion");
  const fine = matchMedia("(hover: hover) and (pointer: fine)").matches;

  /* ---------------- parallax (one rAF loop, paused offscreen) ---------------- */
  const hero = document.querySelector(".hero");
  const layers = [...document.querySelectorAll("[data-depth]")].map((el) => ({ el, d: +el.dataset.depth || 0, x: 0, y: 0 }));
  let tx = 0, ty = 0, raf = 0, heroOn = true;
  const tick = () => {
    raf = 0;
    if (reduced()) { layers.forEach((l) => (l.el.style.translate = "")); return; }
    const sy = Math.min(scrollY, innerHeight);
    let moving = false;
    for (const l of layers) {
      const gx = tx * l.d * 26, gy = ty * l.d * 18 - sy * l.d * 0.18;
      l.x += (gx - l.x) * 0.1; l.y += (gy - l.y) * 0.1;
      if (Math.abs(gx - l.x) > 0.05 || Math.abs(gy - l.y) > 0.05) moving = true;
      l.el.style.translate = `${l.x.toFixed(2)}px ${l.y.toFixed(2)}px`;
    }
    if (moving) wake();
  };
  const wake = () => { if (!raf && heroOn && !document.hidden) raf = requestAnimationFrame(tick); };
  if (fine) addEventListener("pointermove", (e) => { tx = e.clientX / innerWidth - 0.5; ty = e.clientY / innerHeight - 0.5; wake(); }, { passive: true });
  addEventListener("scroll", wake, { passive: true });
  if (hero) new IntersectionObserver(([e]) => { heroOn = e.isIntersecting; wake(); }).observe(hero);
  document.addEventListener("visibilitychange", wake);

  /* ---------------- letters ---------------- */
  document.querySelectorAll(".word .l").forEach((l) => {
    l.addEventListener("click", () => {
      l.classList.remove("is-pop"); void l.offsetWidth; l.classList.add("is-pop");
      if (!reduced() && l.animate) l.animate([
        { scale: "1 1" }, { scale: "1.12 .86" }, { scale: ".94 1.1" }, { scale: "1 1" }],
        { duration: 620, easing: "cubic-bezier(.34,1.56,.64,1)" });
      setTimeout(() => l.classList.remove("is-pop"), 700);
    });
  });

  /* ---------------- her: wave on hover/click, once on arrival ---------------- */
  const her = document.querySelector(".her");
  const player = () => window.RigPlayer && window.RigPlayer.players.find((p) => her && her.contains(p.el));
  const wave = (ms = 1600) => {
    const p = player(); if (!p) return;
    p.wave(ms); her.classList.add("is-waving");
    clearTimeout(wave.t); wave.t = setTimeout(() => her.classList.remove("is-waving"), ms);
  };
  document.querySelectorAll("[data-wave]").forEach((b) => {
    b.addEventListener("click", () => wave());
    if (fine) b.addEventListener("pointerenter", () => wave(1100));
  });
  window.addEventListener("load", () => { if (!reduced()) setTimeout(() => wave(1300), 1500); });

  /* ---------------- rooms in a sheet ---------------- */
  const sheet = document.querySelector(".sheet");
  const body = sheet.querySelector("[data-sheet-body]");
  const titleEl = sheet.querySelector("[data-sheet-title]");
  const browEl = sheet.querySelector("[data-sheet-eyebrow]");
  const more = sheet.querySelector("[data-sheet-more]");
  let opener = null, current = null;

  const openRoom = (name, from) => {
    const room = document.getElementById(name);
    if (!room) return;
    current = name; opener = from || document.activeElement;
    titleEl.textContent = room.querySelector("h2").textContent;
    browEl.textContent = room.querySelector(".eyebrow").textContent;
    body.replaceChildren();
    room.querySelectorAll(":scope > .cards, :scope > .shelf, :scope > .haunt, :scope > .links").forEach((n) => {
      const c = n.cloneNode(true);
      c.removeAttribute("id");
      [...c.children].forEach((ch, k) => { ch.style.setProperty("--k", k); ch.style.setProperty("--tilt", `${k % 2 ? 3 : -3}deg`); });
      body.appendChild(c);
    });
    more.href = `#${name}`;
    sheet.classList.remove("is-closing");
    if (!sheet.open) sheet.showModal();
    sheet.querySelector(".sheet__close").focus({ preventScroll: true });
  };
  const closeRoom = (then) => {
    if (!sheet.open) return then && then();
    const done = () => { sheet.close(); sheet.classList.remove("is-closing"); if (opener && opener.focus) opener.focus({ preventScroll: true }); then && then(); };
    if (reduced()) return done();
    sheet.classList.add("is-closing");
    setTimeout(done, 280);
  };
  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-open]");
    if (!t || t.closest(".sheet")) return;
    e.preventDefault();
    openRoom(t.dataset.open, t);
  });
  sheet.querySelector(".sheet__close").addEventListener("click", () => closeRoom());
  sheet.addEventListener("cancel", (e) => { e.preventDefault(); closeRoom(); });
  sheet.addEventListener("click", (e) => { if (e.target === sheet) closeRoom(); });
  more.addEventListener("click", (e) => {
    e.preventDefault();
    const room = document.getElementById(current);
    closeRoom(() => {
      room.scrollIntoView({ behavior: reduced() ? "auto" : "smooth" });
      room.classList.remove("is-lit"); void room.offsetWidth; room.classList.add("is-lit");
    });
  });

  /* ---------------- magnetic CTA ---------------- */
  document.querySelectorAll("[data-magnetic]").forEach((el) => {
    if (!fine) return;
    el.addEventListener("pointermove", (e) => {
      if (reduced()) return;
      const r = el.getBoundingClientRect();
      el.style.setProperty("--mx", `${((e.clientX - r.left) / r.width - 0.5) * 30}px`);
      el.style.setProperty("--my", `${((e.clientY - r.top) / r.height - 0.5) * 30}px`);
    });
    el.addEventListener("pointerleave", () => { el.style.setProperty("--mx", "0px"); el.style.setProperty("--my", "0px"); });
  });

  mq.addEventListener && mq.addEventListener("change", wake);
  wake();
})();
