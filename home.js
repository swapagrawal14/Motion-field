/* Motion Field · home.js: the show (cast, title, props), the bento, the workshop toys, the kit.
   One rAF loop for the hero, paused offscreen. house-rule: no-svg (every picture is a generated raster). */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const root = document.documentElement;
  const rmq = matchMedia("(prefers-reduced-motion: reduce)");
  const reduced = () => rmq.matches;
  const syncRM = () => root.classList.toggle("reduce-motion", reduced());
  syncRM();
  rmq.addEventListener ? rmq.addEventListener("change", syncRM) : rmq.addListener(syncRM);
  const fine = matchMedia("(hover: hover) and (pointer: fine)").matches;
  const sfx = (n) => { try { window.UIsound && !window.UIsound.muted && window.UIsound.play(n); } catch (_) {} };
  const restart = (el, cls) => { el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls); };
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

  /* ---------- toast (shared #toast element) ---------- */
  const toastEl = $("#toast"); let toastT;
  const toast = (msg) => { if (!toastEl) return; toastEl.textContent = msg; toastEl.classList.add("is-on"); clearTimeout(toastT); toastT = setTimeout(() => toastEl.classList.remove("is-on"), 2400); };
  async function copy(text) {
    try { await navigator.clipboard.writeText(text); return true; }
    catch (_) {
      const ta = document.createElement("textarea"); ta.value = text; ta.setAttribute("readonly", ""); ta.style.cssText = "position:fixed;opacity:0;top:0";
      document.body.append(ta); ta.select(); let ok = false; try { ok = document.execCommand("copy"); } catch (_) {} ta.remove(); return ok;
    }
  }
  const flash = (btn, label) => {
    const span = btn.querySelector("span") || btn; const old = btn.dataset.label || span.textContent;
    btn.dataset.label = old; span.textContent = label; btn.classList.add("is-copied");
    clearTimeout(btn._t); btn._t = setTimeout(() => { span.textContent = old; btn.classList.remove("is-copied"); }, 1600);
  };

  /* ---------- the show: one loop for pointer parallax + scroll exit ---------- */
  const show = $("#show");
  if (show) {
    let tx = 0, ty = 0, x = 0, y = 0, p = -1, raf = 0, inView = true;
    const loop = () => {
      raf = 0;
      if (!inView || document.hidden) return;
      const r = show.getBoundingClientRect();
      const np = clamp(-r.top / Math.max(1, r.height * .85), 0, 1);
      x += (tx - x) * .08; y += (ty - y) * .08;
      if (reduced()) { x = y = 0; }
      show.style.setProperty("--px", x.toFixed(4));
      show.style.setProperty("--py", y.toFixed(4));
      if (Math.abs(np - p) > .0005) { p = np; show.style.setProperty("--p", reduced() ? 0 : p.toFixed(4)); }
      if (Math.abs(tx - x) > .001 || Math.abs(ty - y) > .001) kick();
    };
    const kick = () => { if (!raf && inView) raf = requestAnimationFrame(loop); };
    if (fine) addEventListener("pointermove", (e) => { tx = (e.clientX / innerWidth - .5) * 2; ty = (e.clientY / innerHeight - .5) * 2; kick(); }, { passive: true });
    document.addEventListener("pointerleave", () => { tx = ty = 0; kick(); });
    addEventListener("scroll", kick, { passive: true });
    addEventListener("resize", kick);
    document.addEventListener("visibilitychange", kick);
    new IntersectionObserver(([e]) => { inView = e.isIntersecting; kick(); }).observe(show);
    kick();

    /* letters: boing on click / Enter on the title */
    const letters = $$(".l", show);
    letters.forEach((l) => {
      l.addEventListener("animationend", (e) => { if (e.animationName === "boing") l.classList.remove("boing"); });
      l.addEventListener("click", () => { if (reduced()) return; restart(l, "boing"); sfx("boing"); });
    });
    const wave = (gap = 40) => letters.forEach((l, i) => setTimeout(() => restart(l, "boing"), i * gap));

    /* actors: a hop on tap (the rig itself plays its gasp frame) */
    $$("[data-actor]", show).forEach((a) => {
      const pop = $(".pop", a);
      pop.addEventListener("animationend", (e) => { if (e.animationName === "hop") pop.classList.remove("hop"); });
      a.addEventListener("click", () => { if (!reduced() && !a.hasAttribute("data-gag")) { restart(pop, "hop"); sfx("plip"); } });
    });

    /* the speech bubble: a few lines while the visitor lingers at the top */
    const bubble = $("#bubble");
    const lines = ["psst… scroll!", "tap the kid!", "we sing too ♪", "boop a letter", "the hen has news"];
    let li = 0, bubT;
    const say = (txt, ms = 2600) => {
      if (!bubble) return;
      bubble.textContent = txt; bubble.classList.add("is-on");
      clearTimeout(bubT); bubT = setTimeout(() => bubble.classList.remove("is-on"), ms);
    };
    if (bubble && !reduced()) {
      setTimeout(() => say(lines[0]), 1700);
      setInterval(() => {
        if (!inView || document.hidden || p > .08 || show.classList.contains("is-singing")) return;
        li = (li + 1) % lines.length; say(lines[li]);
      }, 7000);
    }

    /* sing: the whole cast + the title bounce together */
    const singBtn = $("[data-sing]");
    let singT;
    singBtn && singBtn.addEventListener("click", () => {
      if (window.RigPlayer && typeof window.RigPlayer.chorus === "function") window.RigPlayer.chorus({ frame: "sing", ms: 2400, group: "cast", stagger: 110 });
      if (reduced()) return;
      show.classList.remove("is-singing"); void show.offsetWidth; show.classList.add("is-singing");
      say("la la laaa ♪", 2400);
      clearTimeout(singT); singT = setTimeout(() => show.classList.remove("is-singing"), 2500);
    });

    /* gags: the kid jumps and stomps (the whole stage shakes), the hen lays an egg that rolls away */
    const rigOf = (el) => window.RigPlayer ? window.RigPlayer.mount(el) : Promise.resolve(null);
    const kid = $("[data-gag='kid']", show), hen = $("[data-gag='hen']", show);
    if (kid) {
      const rig = $(".rig", kid); let busy = false;
      rig.addEventListener("rig:frame", (e) => {
        if (!busy || e.detail.frame !== "stomp") return;
        sfx("boing"); restart(show, "is-stomped"); wave(30);
        $$("[data-actor]:not([data-gag]) .pop", show).forEach((pp, i) => setTimeout(() => restart(pp, "hop"), 60 + i * 50));
        setTimeout(() => show.classList.remove("is-stomped"), 520);
      });
      kid.addEventListener("click", async () => {
        if (busy) return; busy = true;
        try { const pl = await rigOf(rig); if (pl && typeof pl.play === "function" && !reduced()) { sfx("whoosh"); await pl.play("jump", { end: "neutral" }); } }
        catch (_) {} finally { busy = false; }
      });
    }
    if (hen) {
      const rig = $(".rig", hen); let busy = false, eggs = 0;
      const layEgg = () => {
        if (eggs > 3) return;
        const egg = document.createElement("img");
        egg.className = "egg"; egg.src = "assets/home/egg.webp"; egg.width = 66; egg.height = 84; egg.alt = ""; egg.setAttribute("aria-hidden", "true");
        egg.style.setProperty("--roll", `${(110 + Math.random() * 80) * (eggs % 2 ? -1 : 1)}%`);
        $(".pop", hen).append(egg); eggs++; sfx("pop");
        egg.addEventListener("animationend", () => { egg.remove(); eggs--; });
      };
      rig.addEventListener("rig:frame", (e) => { if (busy && e.detail.frame === "eggOut") layEgg(); });
      hen.addEventListener("click", async () => {
        if (busy) return; busy = true;
        try { const pl = await rigOf(rig); if (pl && typeof pl.play === "function" && !reduced()) await pl.play("lay-egg", { end: "neutral" }); }
        catch (_) {} finally { busy = false; }
      });
    }
  }

  /* ---------- 01 fresh: tilt + the template video only plays while visible ---------- */
  if (fine) $$("[data-tilt]").forEach((t) => {
    t.addEventListener("pointermove", (e) => {
      if (reduced()) return;
      const r = t.getBoundingClientRect();
      t.style.setProperty("--ry", `${((e.clientX - r.left) / r.width - .5) * 6}deg`);
      t.style.setProperty("--rx", `${((e.clientY - r.top) / r.height - .5) * -6}deg`);
    });
    t.addEventListener("pointerleave", () => { t.style.setProperty("--rx", "0deg"); t.style.setProperty("--ry", "0deg"); });
  });
  $$("video[data-lazy-video]").forEach((v) => {
    let loaded = false;
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting && !reduced()) {
        if (!loaded) { $$("source[data-src]", v).forEach((s) => { s.src = s.dataset.src; }); v.load(); loaded = true; }
        const pr = v.play(); pr && pr.catch(() => {});
      } else if (!v.paused) v.pause();
    }, { threshold: .25 });
    io.observe(v);
  });

  /* ---------- 02 workshop: flipbook, keyer, reveal fallbacks ---------- */
  $$("[data-flip]").forEach((flip) => {
    const imgs = $$("img", flip), labels = $$(".flip__labels li", flip.parentElement);
    let i = 0, t = 0, vis = false;
    const step = () => {
      imgs.forEach((im, k) => im.classList.toggle("is-on", k === i));
      labels.forEach((lb, k) => lb.classList.toggle("is-on", k === i));
      i = (i + 1) % imgs.length;
    };
    const run = () => { clearInterval(t); if (vis && !reduced() && !document.hidden) { flip.classList.add("is-running"); step(); t = setInterval(step, 760); } };
    new IntersectionObserver(([e]) => { vis = e.isIntersecting; run(); }).observe(flip);
    document.addEventListener("visibilitychange", run);
    labels.forEach((lb, k) => lb.addEventListener("click", () => { clearInterval(t); flip.classList.add("is-running"); i = k; step(); }));
  });

  $$("[data-keyer]").forEach((k) => {
    const input = $("[data-key-range]", k); if (!input) return;
    const set = (v) => k.style.setProperty("--k", v);
    let touched = false;
    input.addEventListener("input", () => { touched = true; set(input.value); });
    const io = new IntersectionObserver(([e]) => {
      if (!e.isIntersecting) return; io.disconnect();
      if (reduced() || touched) return;
      const t0 = performance.now(), to = +input.value;
      const tick = (now) => { if (touched) return; const q = Math.min(1, (now - t0) / 1400); const ease = 1 - Math.pow(1 - q, 3); set((100 - (100 - to) * ease).toFixed(1)); if (q < 1) requestAnimationFrame(tick); };
      requestAnimationFrame(tick);
    }, { threshold: .5 });
    io.observe(k);
  });

  /* action sequences on loop while visible; tap replays */
  $$("[data-seq-loop]").forEach((el) => {
    const name = el.dataset.seqLoop, delay = +(el.dataset.seqDelay || 0), label = $("[data-seq-label]", el.parentElement);
    let vis = false, busy = false, t = 0;
    const go = async () => {
      clearTimeout(t);
      if (busy || !vis || document.hidden || reduced() || !window.RigPlayer) return;
      busy = true;
      try {
        const pl = await window.RigPlayer.mount(el);
        if (pl && typeof pl.play === "function") {
          if (label) label.textContent = `${name} · ${(pl.man.sequences && pl.man.sequences[name] && pl.man.sequences[name].fps) || 12} fps`;
          await pl.play(name, { end: "neutral" });
        }
      } catch (_) {} finally { busy = false; }
      if (vis) t = setTimeout(go, 2600);
    };
    new IntersectionObserver(([e]) => { const was = vis; vis = e.isIntersecting; if (vis && !was) t = setTimeout(go, 500 + delay); }, { threshold: .4 }).observe(el);
    el.addEventListener("click", () => { clearTimeout(t); go(); });
    document.addEventListener("visibilitychange", () => { if (!document.hidden && vis && !busy) go(); });
  });

  /* the limb-rigged dentist waves on tap */
  $$("[data-limb-rig]").forEach((el) => {
    let busy = false;
    const wave = async () => {
      const rig = el.mfLimb; if (!rig || busy) return; busy = true;
      try { await rig.ready; await rig.wave(); rig.idle(); } catch (_) {} finally { busy = false; }
    };
    el.addEventListener("click", wave);
    el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); wave(); } });
    let waved = false;
    new IntersectionObserver(([e]) => { if (e.isIntersecting && !waved && !reduced()) { waved = true; setTimeout(wave, 700); } }, { threshold: .5 }).observe(el);
  });

  // app.js reveals [data-reveal] with motion; without motion it leaves them static, so the end states (gates ticked) are set here
  if (reduced() || !("IntersectionObserver" in window)) $$("[data-reveal]").forEach((el) => el.classList.add("is-in"));

  /* command copy (workshop) */
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-cmd]"); if (!b) return;
    if (await copy(b.dataset.cmd)) { flash(b, "Copied"); toast("Command copied. Run it from the repo root."); }
  });

  /* ---------- 03 kit: filter, search, counts ---------- */
  const grid = $("#kit-grid");
  if (grid) {
    const items = $$(".kit", grid), chips = $$("[data-kit]"), search = $("#kit-search"), empty = $("#kit-empty");
    let group = "all";
    const counts = { all: items.length };
    items.forEach((it) => { counts[it.dataset.group] = (counts[it.dataset.group] || 0) + 1; });
    $$("[data-kit-count]").forEach((b) => { b.textContent = counts[b.dataset.kitCount] || 0; });
    const apply = () => {
      const q = (search.value || "").trim().toLowerCase().split(/\s+/).filter(Boolean);
      let n = 0;
      items.forEach((it) => {
        const hay = it.dataset.q || it.textContent.toLowerCase();
        const ok = (group === "all" || it.dataset.group === group) && q.every((w) => hay.includes(w));
        it.hidden = !ok; if (ok) n++;
      });
      empty.hidden = n > 0;
    };
    chips.forEach((c) => c.addEventListener("click", () => {
      group = c.dataset.kit;
      chips.forEach((x) => { const on = x === c; x.classList.toggle("is-on", on); x.setAttribute("aria-pressed", on); });
      apply();
    }));
    search && search.addEventListener("input", apply);
    $("#kit-clear") && $("#kit-clear").addEventListener("click", () => { search.value = ""; chips[0].click(); search.focus(); });
  }

  /* ---------- prompt sheet: fetch the file, show it, copy it ---------- */
  const sheet = $("#sheet");
  const REPO = "https://github.com/swapagrawal14/Motion-field/blob/main/";
  const cache = new Map();
  const getText = (path) => {
    if (!cache.has(path)) cache.set(path, fetch(path).then((r) => { if (!r.ok) throw new Error(r.status); return r.text(); }).catch((err) => { cache.delete(path); throw err; }));
    return cache.get(path);
  };
  if (sheet) {
    const sTitle = $("#sheet-title"), sKick = $("#sheet-kicker"), sText = $("#sheet-text"), sRaw = $("#sheet-raw"), sCopy = $("#sheet-copy");
    let current = "";
    document.addEventListener("click", async (e) => {
      const b = e.target.closest("[data-prompt]"); if (!b) return;
      e.preventDefault();
      const path = b.dataset.prompt, isBrief = /README\.md$/i.test(path);
      sTitle.textContent = b.dataset.title || path;
      sKick.textContent = isBrief ? "Template brief · " + path : "AI prompt · " + path;
      sRaw.href = REPO + path;
      sText.textContent = "Loading…"; current = "";
      if (typeof sheet.showModal === "function" && !sheet.open) sheet.showModal();
      try {
        current = await getText(path);
        sText.textContent = current; sText.scrollTop = 0;
        if (await copy(current)) { flash(b, "Copied"); toast(`${b.dataset.title || "Prompt"} copied. Paste it into your AI.`); }
      } catch (_) { sText.textContent = "Could not load this file. Open it on GitHub with the link below."; }
    });
    sCopy.addEventListener("click", async () => { if (current && await copy(current)) { flash(sCopy, "Copied"); toast("Copied. Paste it into your AI."); } });
    $$("[data-sheet-close]", sheet).forEach((b) => b.addEventListener("click", () => sheet.close()));
    sheet.addEventListener("click", (e) => { if (e.target === sheet) sheet.close(); });
  }
})();
