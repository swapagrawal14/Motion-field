/* Motion Field — noir template.
   Torch, whispers, grain cadence and the diya are adapted from haunt-any-website by Swapnil Agrawal
   (https://github.com/swapagrawal14/haunt-any-website), rebuilt here as small vanilla modules.
   One rAF loop for scroll + torch; the grain runs at ~14 fps on a half-res canvas; every loop pauses
   offscreen / in a hidden tab. Reduced motion (or Calm mode) switches off flicker, grain, the cut,
   whispers and the tape glitch. Sound is opt-in: nothing plays until the reader presses Sound. */
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduced = () => window.MotionPref?.reduced ?? matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fine = matchMedia("(pointer: fine)").matches;
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

  /* ---------- content note + calm mode ---------- */
  const warn = $("[data-warn]"), calms = $$("[data-calm]");
  const syncCalm = () => calms.forEach((c) => c.setAttribute("aria-pressed", String(reduced())));
  calms.forEach((c) => c.addEventListener("click", () => window.MotionPref?.set(!reduced())));
  $("[data-warn-close]")?.addEventListener("click", () => warn.classList.add("is-gone"));
  document.addEventListener("motionchange", () => { syncCalm(); onMotionChange(); });
  syncCalm();

  /* ---------- reveal on scroll ---------- */
  const reveal = $$("[data-reveal], [data-held]");
  const io = "IntersectionObserver" in window ? new IntersectionObserver((es) => {
    es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("is-in"); io.unobserve(e.target); } });
  }, { rootMargin: "0px 0px -12% 0px", threshold: 0.12 }) : null;
  reveal.forEach((el) => io ? io.observe(el) : el.classList.add("is-in"));

  /* ---------- sound (opt-in WebAudio: drone, wind, payal, stinger) ---------- */
  const Sound = (() => {
    let ctx = null, master = null, on = false, payalTimer = 0;
    const btn = $("[data-sound]"), state = $("[data-sound-state]");
    const build = () => {
      ctx = new (window.AudioContext || window.webkitAudioContext)();
      master = ctx.createGain(); master.gain.value = 0; master.connect(ctx.destination);
      // drone: two detuned low sines through a lowpass
      const lp = ctx.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 220; lp.connect(master);
      [55, 55.7, 82.4].forEach((f, i) => {
        const o = ctx.createOscillator(); o.type = i === 2 ? "triangle" : "sine"; o.frequency.value = f;
        const g = ctx.createGain(); g.gain.value = i === 2 ? 0.025 : 0.06; o.connect(g).connect(lp); o.start();
      });
      // wind: looping filtered noise with a slow LFO on the filter
      const buf = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate), d = buf.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
      const n = ctx.createBufferSource(); n.buffer = buf; n.loop = true;
      const bp = ctx.createBiquadFilter(); bp.type = "bandpass"; bp.frequency.value = 500; bp.Q.value = 0.8;
      const ng = ctx.createGain(); ng.gain.value = 0.018; n.connect(bp).connect(ng).connect(master); n.start();
      const lfo = ctx.createOscillator(); lfo.frequency.value = 0.07; const lg = ctx.createGain(); lg.gain.value = 260;
      lfo.connect(lg).connect(bp.frequency); lfo.start();
    };
    // payal: a few tiny bell partials, panned, far away
    const payal = () => {
      if (!on || !ctx) return;
      const t = ctx.currentTime, pan = ctx.createStereoPanner ? ctx.createStereoPanner() : null;
      if (pan) { pan.pan.value = Math.random() * 1.6 - 0.8; pan.connect(master); }
      for (let k = 0; k < 4; k++) {
        const o = ctx.createOscillator(), g = ctx.createGain(), st = t + k * 0.07 + Math.random() * 0.03;
        o.type = "sine"; o.frequency.value = 3400 + Math.random() * 1400;
        g.gain.setValueAtTime(0, st); g.gain.linearRampToValueAtTime(0.03, st + 0.004); g.gain.exponentialRampToValueAtTime(0.0001, st + 0.35);
        o.connect(g).connect(pan || master); o.start(st); o.stop(st + 0.4);
      }
      payalTimer = setTimeout(payal, 7000 + Math.random() * 9000);
    };
    const sting = () => {
      if (!on || !ctx) return;
      const t = ctx.currentTime, o = ctx.createOscillator(), g = ctx.createGain(), ws = ctx.createWaveShaper();
      const curve = new Float32Array(256); for (let i = 0; i < 256; i++) { const x = i / 128 - 1; curve[i] = Math.tanh(x * 6); }
      ws.curve = curve; o.type = "sawtooth"; o.frequency.setValueAtTime(140, t); o.frequency.exponentialRampToValueAtTime(48, t + 0.7);
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.16, t + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.9);
      o.connect(ws).connect(g).connect(master); o.start(t); o.stop(t + 1);
    };
    const set = (v) => {
      on = v; btn?.setAttribute("aria-pressed", String(on)); if (state) state.textContent = on ? "on" : "off";
      if (on && !ctx) build();
      if (!ctx) return;
      if (on) ctx.resume();
      master.gain.cancelScheduledValues(ctx.currentTime);
      master.gain.setTargetAtTime(on ? 1 : 0, ctx.currentTime, 0.4);
      clearTimeout(payalTimer); if (on) payalTimer = setTimeout(payal, 2500);
    };
    btn?.addEventListener("click", () => set(!on));
    document.addEventListener("visibilitychange", () => { if (!ctx) return; document.hidden ? ctx.suspend() : on && ctx.resume(); });
    return { sting, get on() { return on; } };
  })();

  /* ---------- grain: half-res canvas, pre-baked frames, ~14 fps ---------- */
  const grain = (() => {
    const cv = $("[data-grain]"); if (!cv) return { start() {}, stop() {} };
    const g = cv.getContext("2d"); let frames = [], idx = 0, timer = 0;
    const bake = () => {
      const w = Math.ceil(innerWidth / 3), h = Math.ceil(innerHeight / 3);
      cv.width = w; cv.height = h; frames = [];
      for (let f = 0; f < 5; f++) {
        const img = g.createImageData(w, h), d = img.data;
        for (let i = 0; i < d.length; i += 4) { const v = Math.random() * 255 | 0; d[i] = d[i + 1] = d[i + 2] = v; d[i + 3] = 255; }
        frames.push(img);
      }
    };
    const tick = () => { if (frames.length) g.putImageData(frames[idx++ % frames.length], 0, 0); };
    const start = () => { if (timer || reduced()) return; if (!frames.length) bake(); timer = setInterval(tick, 70); };
    const stop = () => { clearInterval(timer); timer = 0; };
    let rt = 0; addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => { frames = []; if (timer) bake(); }, 200); });
    document.addEventListener("visibilitychange", () => document.hidden ? stop() : start());
    return { start, stop };
  })();

  /* ---------- hero: torch + scroll-scrub push-in + the cut ---------- */
  const hero = $("[data-hero]"), push = $("[data-push]"), torch = $("[data-torch]"), rail = $("[data-rail]");
  const cut = $("[data-cut]"), nav = $("[data-nav]"), copy = $("[data-hero-copy]");
  let tx = innerWidth * 0.5, ty = innerHeight * 0.44, cx = tx, cy = ty, userMoved = false, cutDone = false, heroVisible = true;
  let t0 = performance.now(), raf = 0;

  hero && setTimeout(() => hero.classList.add("is-awake"), 350);

  const pointer = (e) => { if (!e.clientX && !e.clientY) return; userMoved = true; tx = e.clientX; ty = e.clientY; kick(); };
  if (fine) addEventListener("pointermove", pointer, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => { userMoved = false; });
  hero?.addEventListener("pointerdown", pointer, { passive: true });

  const runCut = () => {
    if (cutDone || reduced() || !cut) return;
    cutDone = true;
    cut.classList.add("is-black");
    setTimeout(() => cut.classList.add("is-face"), 140);       // two-ish frames of her, then black
    setTimeout(() => cut.classList.remove("is-face"), 230);
    setTimeout(() => cut.classList.remove("is-black"), 520);
    Sound.sting();
  };

  const frame = (now) => {
    raf = 0;
    if (!hero) return;
    const r = hero.getBoundingClientRect();
    const span = Math.max(1, hero.offsetHeight - innerHeight);
    const p = clamp(-r.top / span, 0, 1);
    heroVisible = r.bottom > 0;
    if (rail) rail.style.transform = `scaleX(${p})`;
    nav?.classList.toggle("is-solid", r.bottom < innerHeight * 0.9);
    if (r.bottom < innerHeight * 0.5 && warn && !warn.classList.contains("is-gone")) warn.classList.add("is-gone");
    if (reduced()) { if (push) push.style.transform = ""; if (copy) { copy.style.opacity = ""; copy.style.transform = ""; } return; }
    if (push) push.style.transform = `scale(${1.02 + p * 0.42})`;
    if (copy) { const f = clamp(1 - (p - 0.28) / 0.3, 0, 1); copy.style.opacity = f; copy.style.transform = `translateY(${(1 - f) * -40}px)`; }
    // the torch: follows the hand with lag, breathes, and stutters like a bad bulb
    const t = (now - t0) / 1000;
    if (!userMoved) { tx = innerWidth * (0.5 + Math.sin(t * 0.31) * 0.12); ty = innerHeight * (0.46 + Math.sin(t * 0.23 + 1) * 0.07); }
    cx += (tx - cx) * 0.1; cy += (ty - cy) * 0.1;
    const unsteady = 1 + Math.sin(t * 9.3) * 0.02 + Math.sin(t * 23.1) * 0.015 + (Math.random() < 0.015 ? -0.25 : 0);
    const rad = (Math.max(innerWidth, innerHeight) * (0.42 - p * 0.14)) * unsteady;
    if (torch) {
      torch.style.setProperty("--x", `${cx}px`); torch.style.setProperty("--y", `${cy}px`); torch.style.setProperty("--r", `${rad}px`);
    }
    if (p > 0.9) runCut();
    if (p < 0.2) cutDone = false;    // walk back out and it can happen again
    if (heroVisible && !document.hidden) raf = requestAnimationFrame(frame);
  };
  const kick = () => { if (!raf) raf = requestAnimationFrame(frame); };
  addEventListener("scroll", kick, { passive: true });
  addEventListener("resize", kick);
  document.addEventListener("visibilitychange", kick);

  /* ---------- whispers: a word becomes something she says, for a moment ---------- */
  const whispers = (() => {
    const box = $("[data-whispers]"), words = $$("[data-wh]");
    let timer = 0, visible = false;
    const once = () => {
      if (!visible || reduced() || document.hidden) return schedule();
      const w = words[Math.random() * words.length | 0];
      w.classList.add("is-whisper");
      setTimeout(() => w.classList.remove("is-whisper"), 900 + Math.random() * 500);
      schedule();
    };
    const schedule = () => { clearTimeout(timer); timer = setTimeout(once, 4200 + Math.random() * 4800); };
    if (box && words.length && "IntersectionObserver" in window) {
      new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) schedule(); else clearTimeout(timer); }, { threshold: 0.4 }).observe(box);
    }
    return { stop() { clearTimeout(timer); words.forEach((w) => w.classList.remove("is-whisper")); } };
  })();

  /* ---------- stills: a bad-tape frame on hover / focus ---------- */
  $$("[data-tape]").forEach((el) => {
    const fig = el.closest("figure");
    const hit = () => {
      if (reduced() || el.classList.contains("is-tape")) return;
      el.classList.add("is-tape");
      setTimeout(() => el.classList.remove("is-tape"), 360);
    };
    fig.addEventListener("pointerenter", hit); fig.addEventListener("focus", hit);
  });

  /* ---------- the diya: oil burns while lit; when it dies, the wall changes ---------- */
  (() => {
    const sec = $("[data-diya]"), btn = $("[data-diya-btn]"), fill = $("[data-oil-fill]"), meter = $("[data-oil]");
    const status = $("[data-diya-status]"), after = $("[data-wall-after]");
    if (!sec || !btn) return;
    const BURN = 9000;
    let lit = false, oil = 1, last = 0, id = 0;
    const draw = () => { fill.style.transform = `scaleX(${oil})`; meter.setAttribute("aria-valuenow", String(Math.round(oil * 100))); };
    const loop = (now) => {
      const dt = last ? now - last : 0; last = now;
      oil = clamp(oil - dt / BURN, 0, 1); draw();
      sec.classList.toggle("is-low", oil < 0.25);
      if (oil <= 0) return die();
      id = requestAnimationFrame(loop);
    };
    const light = () => {
      lit = true; oil = oil <= 0 ? 1 : oil; last = 0;
      sec.classList.remove("is-dead"); sec.classList.add("is-lit");
      after.setAttribute("aria-hidden", "true");
      btn.setAttribute("aria-pressed", "true"); btn.textContent = "Put it out";
      status.textContent = "The diya is lit. Read the wall.";
      id = requestAnimationFrame(loop);
    };
    const out = (msg) => {
      lit = false; cancelAnimationFrame(id);
      sec.classList.remove("is-lit", "is-low");
      btn.setAttribute("aria-pressed", "false"); btn.textContent = oil <= 0 ? "Light it again" : "Light the diya";
      status.textContent = msg;
    };
    const die = () => {
      out("The flame is gone. Something wrote back.");
      sec.classList.add("is-dead"); after.removeAttribute("aria-hidden");
      Sound.sting();
      oil = 0; draw();
      setTimeout(() => { oil = 1; draw(); }, 1200);
    };
    btn.addEventListener("click", () => lit ? out("You put it out yourself. Brave.") : light());
    // stop burning while the section is offscreen, so nobody comes back to a dead lamp
    if ("IntersectionObserver" in window) new IntersectionObserver(([e]) => { if (!e.isIntersecting && lit) out("The lamp is out."); }).observe(sec);
    draw();
  })();

  /* ---------- notify form (stub — wire it to your list) ---------- */
  $("[data-notify]")?.addEventListener("submit", (e) => {
    e.preventDefault();
    const f = e.currentTarget, msg = $("[data-notify-msg]"), input = f.email;
    if (!input.checkValidity()) { msg.textContent = "That email doesn't look right."; input.focus(); return; }
    msg.textContent = "Placeholder: connect this form to your mailing list before launch.";
    f.reset();
  });

  /* ---------- motion preference changes at runtime ---------- */
  function onMotionChange() {
    if (reduced()) { grain.stop(); whispers.stop(); if (push) push.style.transform = ""; }
    else grain.start();
    kick();
  }
  onMotionChange();
  if (reduced()) reveal.forEach((el) => el.classList.add("is-in"));
})();
