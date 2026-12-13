/* Motion Field · scene.js — the gag engine. Global MFScene. Vanilla, raster only (no vector markup), one shared rAF. By Dr. Swapnil Agrawal, BDS.
 *
 *   <div class="stage" id="gag">                       <!-- position:relative; an aspect-ratio box -->
 *     <div id="kid" data-rig="assets/rigs/frog/manifest.json"></div>
 *     <img id="tube" src="assets/fx/prop-tube.webp" width="420" height="197" alt="">
 *   </div>
 *   <script src="assets/rig-player.js" defer></script>
 *   <script src="assets/scene.js" defer></script>
 *   MFScene.create("#gag", {
 *     actors: { kid: { el: "#kid", at: [20, 30], w: 18 }, tube: { el: "#tube", at: [55, 88], w: 30 } },
 *     triggers: ["inview", "tap", "scroll"],
 *     timeline: [
 *       { actor: "kid", do: "drop", to: "tube", offset: [0, -14], bounce: 0.3 },    // fires `land` + auto squash
 *       { actor: "tube", do: "squeeze", from: "left", amount: 0.6, ms: 700, with: "prev", delay: 400 },
 *       { do: "fx", sprite: "ribbon", emit: "stream", count: 14, ms: 600, at: [74, 82],
 *         path: [[74, 82], [82, 70], [90, 84]], stick: true, pile: [0.9, 0], orient: true, with: "prev" },
 *       { do: "fx", sprite: "splat", count: 1, at: [90, 86], life: 900 },
 *     ],
 *   });
 *
 * Model: the timeline compiles once to absolute times (each step gets t0/t1 and a state snapshot), so
 * seek(t) / progress(p) are pure functions of time: scrubbing back and forth always shows the same frame.
 * Positions are % of the root box; an actor's `anchor` (default [0.5, 1] = bottom centre) is the point
 * placed there. Squash / squeeze draw the actor's raster through a triangle-grid warp canvas.
 * FX particles are seeded (scene `seed`) and evaluated analytically, so they scrub too.
 *
 * Step timing: { at: ms } absolute · { after: "prev" | label } (default "prev") · { with: "prev" | label }
 *   (start together) · { with: "label.land" | "prev.land2" } (a drop's 1st / Nth impact) · { delay: ms } added
 *   to any of them · { label: "name" } names a step.
 * Steps (do): move {to:[x,y]|"actorId", offset, ms, ease} · arc {to, height, ms, spin} ·
 *   drop {to, gravity, bounce, maxBounces, squash} · squash {amount, axis:"y"|"x", base, ms} ·
 *   squeeze {from:"left"|"right"|"top"|"bottom", amount, reach, ms, release} · play {seq, ms, fallback} ·
 *   frame {id} · fx {...} · spawn {at, ms} / show / hide {ms} · attach {to, offset} · detach ·
 *   shake {px, ms, actor?} · sfx {name} · wait {ms} · call {fn} · rotate {deg, ms} · fade {to, ms}
 * fx: {sprite: manifest name | url, at:[x,y] | actor+offset, emit:"burst"|"stream", count, ms, life,
 *   spread (deg), dir (deg, -90 = up), speed [min,max] (%W/s), gravity (%H/s²), size [min,max] (%W),
 *   spin (deg/s), fade, grow, layer:"front"|"back", path:[[x,y]...], pathMs, stick, pile:[dx,dy], orient, clear (ms: remove the FX, e.g. swap stuck paste for a baked prop)}
 * API: scene.play() pause() replay() seek(ms) progress(p) on(evt, fn) off(evt, fn) stateAt(ms) stats()
 *   scene.duration scene.steps (t0, t1, snapshot) scene.ready (Promise) scene.destroy()
 *   events: ready, start, step {index, step}, land {actor, bounce}, end, frame {t}
 * MFScene.sound(true) enables sfx (off by default; uses UIsound when present). MFScene.reduced() ·
 * MFScene.ease · MFScene.scenes. prefers-reduced-motion: every scene shows its end state, triggers jump there.
 * Offscreen (IntersectionObserver) or hidden tab: the scene stops ticking; nothing runs while idle.
 */
(() => {
  "use strict";
  if (window.MFScene) return;

  const SCRIPT_BASE = (() => {
    const s = document.currentScript && document.currentScript.src;
    return s ? s.replace(/[^/]*$/, "") : "assets/";
  })();
  const mq = matchMedia("(prefers-reduced-motion: reduce)");
  const reduced = () => mq.matches || document.documentElement.classList.contains("reduce-motion");
  const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v);
  const lerp = (a, b, p) => a + (b - a) * p;
  const D2R = Math.PI / 180;

  // ---------------------------------------------------------------- easing
  const ease = {
    linear: (p) => p,
    in: (p) => p * p * p,
    out: (p) => 1 - Math.pow(1 - p, 3),
    inOut: (p) => (p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2),
    outBack: (p) => { const c = 1.70158; return 1 + (c + 1) * Math.pow(p - 1, 3) + c * Math.pow(p - 1, 2); },
    inBack: (p) => { const c = 1.70158; return (c + 1) * p * p * p - c * p * p; },
    outElastic: (p) => (p === 0 || p === 1 ? p : Math.pow(2, -10 * p) * Math.sin((p * 10 - 0.75) * (2 * Math.PI) / 3) + 1),
    spring: (p) => 1 - Math.cos(p * 4.5 * Math.PI) * Math.exp(-p * 6),
  };
  const getEase = (e) => (typeof e === "function" ? e : ease[e] || ease.inOut);

  // ---------------------------------------------------------------- seeded rng
  const rng = (seed) => {
    let a = seed >>> 0;
    return () => {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };
  const range = (r, v, d) => { if (v == null) v = d; return Array.isArray(v) ? lerp(v[0], v[1], r()) : v; };

  // ---------------------------------------------------------------- assets
  const imgCache = new Map();
  const loadImg = (src) => {
    if (!imgCache.has(src)) imgCache.set(src, new Promise((res) => {
      const i = new Image();
      i.decoding = "async";
      i.onload = () => res(i);
      i.onerror = () => { console.warn("[MFScene] image failed:", src); res(null); };
      i.src = src;
    }));
    return imgCache.get(src);
  };
  const manCache = new Map();
  const loadManifest = (url) => {
    if (!manCache.has(url)) manCache.set(url, fetch(url).then((r) => (r.ok ? r.json() : null)).catch(() => null)
      .then((m) => ({ man: m || { fx: {}, props: {} }, base: url.replace(/[^/]*$/, "") })));
    return manCache.get(url);
  };

  // ---------------------------------------------------------------- sound (off until MFScene.sound(true))
  let soundOn = false, actx = null;
  const synth = {
    pop: [520, 0.08, "sine", 880], thud: [110, 0.16, "sine", 50], squish: [240, 0.22, "triangle", 120],
    boing: [200, 0.3, "sine", 620], tick: [1400, 0.03, "square", 1400], crack: [900, 0.06, "square", 300],
    sizzle: [0, 0.6, "noise", 0], whoosh: [0, 0.3, "noise", 0], ding: [1320, 0.4, "sine", 1320],
  };
  function sfx(name) {
    if (!soundOn) return;
    const U = window.UIsound;
    if (U && U.names && U.names.includes(name)) { try { U.setMuted(false); U.play(name); } catch (e) { /* noop */ } return; }
    try {
      actx = actx || new (window.AudioContext || window.webkitAudioContext)();
      const [f0, dur, type, f1] = synth[name] || synth.pop, t = actx.currentTime, g = actx.createGain();
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(0.18, t + 0.01);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      g.connect(actx.destination);
      let src;
      if (type === "noise") {
        const b = actx.createBuffer(1, Math.ceil(actx.sampleRate * dur), actx.sampleRate), d = b.getChannelData(0);
        for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (name === "sizzle" ? 0.5 + 0.5 * Math.random() : 1);
        src = actx.createBufferSource(); src.buffer = b;
        const hp = actx.createBiquadFilter(); hp.type = "highpass"; hp.frequency.value = name === "sizzle" ? 3000 : 800;
        src.connect(hp); hp.connect(g);
      } else {
        src = actx.createOscillator(); src.type = type;
        src.frequency.setValueAtTime(f0, t); src.frequency.exponentialRampToValueAtTime(Math.max(30, f1), t + dur);
        src.connect(g);
      }
      src.start(t); src.stop(t + dur + 0.02);
    } catch (e) { /* audio unavailable */ }
  }

  // ---------------------------------------------------------------- warp (affine triangle grid)
  // Draw img into ctx so that source point (u,v) in [0,1]² lands at map(u,v) -> [x,y] (canvas px).
  function drawWarp(ctx, img, map, cols, rows) {
    const iw = img.naturalWidth, ih = img.naturalHeight, P = [];
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) P.push(map(i / cols, j / rows));
    let tris = 0;
    const tri = (s0, s1, s2, d0, d1, d2) => {
      // expand the clip a hair around the centroid to hide seams
      const cx = (d0[0] + d1[0] + d2[0]) / 3, cy = (d0[1] + d1[1] + d2[1]) / 3, ex = (p) => {
        const dx = p[0] - cx, dy = p[1] - cy, l = Math.hypot(dx, dy) || 1;
        return [p[0] + (dx / l) * 0.7, p[1] + (dy / l) * 0.7];
      };
      const a = ex(d0), b = ex(d1), c = ex(d2);
      const x0 = s0[0], y0 = s0[1], x1 = s1[0], y1 = s1[1], x2 = s2[0], y2 = s2[1];
      const den = x0 * (y1 - y2) + x1 * (y2 - y0) + x2 * (y0 - y1);
      if (!den) return;
      const m11 = (d0[0] * (y1 - y2) + d1[0] * (y2 - y0) + d2[0] * (y0 - y1)) / den;
      const m12 = (d0[0] * (x2 - x1) + d1[0] * (x0 - x2) + d2[0] * (x1 - x0)) / den;
      const m13 = (d0[0] * (x1 * y2 - x2 * y1) + d1[0] * (x2 * y0 - x0 * y2) + d2[0] * (x0 * y1 - x1 * y0)) / den;
      const m21 = (d0[1] * (y1 - y2) + d1[1] * (y2 - y0) + d2[1] * (y0 - y1)) / den;
      const m22 = (d0[1] * (x2 - x1) + d1[1] * (x0 - x2) + d2[1] * (x1 - x0)) / den;
      const m23 = (d0[1] * (x1 * y2 - x2 * y1) + d1[1] * (x2 * y0 - x0 * y2) + d2[1] * (x0 * y1 - x1 * y0)) / den;
      ctx.save();
      ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.lineTo(c[0], c[1]); ctx.closePath();
      ctx.clip();
      ctx.transform(m11, m21, m12, m22, m13, m23);
      ctx.drawImage(img, 0, 0);
      ctx.restore();
      tris++;
    };
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const k = j * (cols + 1) + i, sx0 = (i / cols) * iw, sx1 = ((i + 1) / cols) * iw, sy0 = (j / rows) * ih, sy1 = ((j + 1) / rows) * ih;
      const p00 = P[k], p10 = P[k + 1], p01 = P[k + cols + 1], p11 = P[k + cols + 2];
      tri([sx0, sy0], [sx1, sy0], [sx0, sy1], p00, p10, p01);
      tri([sx1, sy0], [sx1, sy1], [sx0, sy1], p10, p11, p01);
    }
    return tris;
  }
  // squash: amount > 0 squashes (shorter + wider, base planted, middle bulges); < 0 stretches.
  function squashMap(a, axis, base, bx, by, w, h) {
    if (axis === "x") {
      const right = base === "right";
      return (u, v) => {
        const d = right ? 1 - u : u;                       // distance from the planted edge
        const nd = d * (1 - a);
        const bulge = 1 + a * (0.3 + 0.85 * Math.sin(Math.PI * d));
        const x = right ? w - nd * w : nd * w;
        return [bx + x, by + h / 2 + (v - 0.5) * h * bulge];
      };
    }
    const top = base === "top";
    return (u, v) => {
      const d = top ? v : 1 - v;                          // distance from the planted edge (0 = base)
      const nd = d * (1 - a);
      const bulge = 1 + a * (0.3 + 0.85 * Math.sin(Math.PI * Math.min(1, d * 1.15)));
      const y = top ? nd * h : h - nd * h;
      return [bx + w / 2 + (u - 0.5) * w * bulge, by + y];
    };
  }
  // squeeze: a pinch front runs from `from` to `reach`; behind it the body is flattened by `amount`,
  // just ahead of it the displaced paste bulges (pressure), the far end is untouched.
  function squeezeMap(sq, bx, by, w, h) {
    const { from, amount: a, p, reach = 0.8 } = sq, f = p * reach, bw = 0.12;
    const thick = (s) => {
      const flat = s < f ? 1 - a * clamp((f - s) / bw + 0.5, 0, 1) : 1;
      const bump = a * 0.55 * Math.exp(-Math.pow((s - f - bw * 0.6) / bw, 2)) * Math.min(1, p * 4);
      return Math.max(0.12, flat + bump);
    };
    if (from === "left" || from === "right") {
      return (u, v) => {
        const s = from === "left" ? u : 1 - u;
        return [bx + u * w, by + h / 2 + (v - 0.5) * h * thick(s)];
      };
    }
    return (u, v) => {
      const s = from === "top" ? v : 1 - v;
      return [bx + w / 2 + (u - 0.5) * w * thick(s), by + v * h];
    };
  }

  // ---------------------------------------------------------------- shared loop
  const scenes = [];
  let raf = 0, lastNow = 0;
  function loop(now) {
    const dt = Math.min(64, lastNow ? now - lastNow : 16.7);
    lastNow = now;
    let any = false;
    for (const s of scenes) if (s._wants()) { s._tick(dt, now); any = true; }
    raf = any ? requestAnimationFrame(loop) : 0;
    if (!raf) lastNow = 0;
  }
  const wake = () => { if (!raf && scenes.some((s) => s._wants())) raf = requestAnimationFrame(loop); };
  document.addEventListener("visibilitychange", wake);

  // ---------------------------------------------------------------- scene
  const INSTANT = new Set(["frame", "spawn", "show", "hide", "attach", "detach", "sfx", "call"]);

  class Scene {
    constructor(root, opts) {
      this.root = typeof root === "string" ? document.querySelector(root) : root;
      if (!this.root) throw new Error("MFScene.create: root not found");
      this.opts = opts;
      this.seed = opts.seed == null ? 7 : opts.seed;
      this.t = 0; this.prevT = -1; this.playing = false; this.visible = true; this.dirty = true;
      this.speed = opts.speed || 1;
      this.listeners = {};
      this.actors = {};
      this._stats = { frames: 0, sumDt: 0, sumRender: 0, maxRender: 0, maxDt: 0, particles: 0, triangles: 0 };
      if (getComputedStyle(this.root).position === "static") this.root.style.position = "relative";
      this.root.classList.add("mfs-root");
      this.ready = this._init().catch((e) => { console.error("[MFScene]", e); throw e; });
    }

    on(evt, fn) { (this.listeners[evt] = this.listeners[evt] || []).push(fn); return this; }
    off(evt, fn) { const l = this.listeners[evt]; if (l) l.splice(l.indexOf(fn) >>> 0, 1); return this; }
    emit(evt, detail) {
      (this.listeners[evt] || []).slice().forEach((fn) => { try { fn(detail, this); } catch (e) { console.error(e); } });
      this.root.dispatchEvent(new CustomEvent("mfscene:" + evt, { detail }));
    }

    async _init() {
      const { opts, root } = this;
      // stage layers: back canvas (z 1), actors (z 10+), front canvas (z 60)
      const mk = (cls, z) => {
        const c = document.createElement("canvas");
        c.className = cls; c.setAttribute("aria-hidden", "true");
        c.style.cssText = `position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:${z}`;
        root.appendChild(c);
        return c;
      };
      this.back = mk("mfs-back", 1); this.front = mk("mfs-front", 60);
      this.bctx = this.back.getContext("2d"); this.fctx = this.front.getContext("2d");
      this._measure();
      this.ro = new ResizeObserver(() => { this._measure(); this.dirty = true; this._renderNow(); });
      this.ro.observe(root);

      // fx manifest
      const fxm = await loadManifest(opts.fx || SCRIPT_BASE + "fx/manifest.json");
      this.fxman = fxm;

      // actors
      const rigWaits = [];
      for (const [id, def0] of Object.entries(opts.actors || {})) {
        const def = def0 instanceof HTMLElement || typeof def0 === "string" ? { el: def0 } : def0;
        const el = typeof def.el === "string" ? root.querySelector(def.el) || document.querySelector(def.el) : def.el;
        if (!el) throw new Error(`MFScene actor "${id}": element not found`);
        const a = { id, el, def, anchor: def.anchor || [0.5, 1], z: def.z == null ? 10 : def.z, player: null, img: null };
        el.classList.add("mfs-actor");
        el.style.position = "absolute"; el.style.left = "0"; el.style.top = "0"; el.style.margin = "0";
        el.style.zIndex = String(a.z);
        el.style.transformOrigin = `${a.anchor[0] * 100}% ${a.anchor[1] * 100}%`;
        if (def.w != null) el.style.width = def.w + "%";
        if (def.sprite || def.src) a.imgP = loadImg(this._spriteSrc(def.sprite || def.src));
        let rig = def.rig;
        if (!rig && el.hasAttribute("data-rig") && window.RigPlayer) rig = window.RigPlayer.mount(el);
        if (rig) rigWaits.push(Promise.resolve(rig).then((p) => { a.player = p; }).catch(() => {}));
        this.actors[id] = a;
      }
      await Promise.all(rigWaits);
      for (const a of Object.values(this.actors)) if (a.imgP) a.img = await a.imgP;

      // fx sprite images
      const sprites = new Set();
      for (const s of opts.timeline || []) if (s.do === "fx" && s.sprite) sprites.add(s.sprite);
      this.sprites = {};
      await Promise.all([...sprites].map(async (name) => {
        const info = this._spriteInfo(name);
        this.sprites[name] = { ...info, img: await loadImg(info.src) };
      }));

      this._compile();
      this._measure();
      this._bindTriggers();
      scenes.push(this);
      this._renderNow();
      this.emit("ready", { duration: this.duration });
      if (reduced()) this.seek(this.duration);
      else if (this.triggers.some((t) => t.type === "load" || t.type === "auto")) this.play();
      mq.addEventListener ? mq.addEventListener("change", this._onMotion = () => { if (reduced()) { this.pause(); this.seek(this.duration); } })
        : mq.addListener(this._onMotion = () => { if (reduced()) { this.pause(); this.seek(this.duration); } });
      return this;
    }

    _spriteInfo(name) {
      const m = this.fxman.man, e = (m.fx && m.fx[name]) || (m.props && m.props[name]);
      if (e) return { src: this.fxman.base + e.src, sheet: e.sheet || null, anchor: e.anchor || [0.5, 0.5] };
      return { src: name, sheet: null, anchor: [0.5, 0.5] };
    }
    _spriteSrc(name) { return this._spriteInfo(name).src; }

    _measure() {
      const r = this.root.getBoundingClientRect();
      this.W = r.width || 1; this.H = r.height || 1;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      this.dpr = dpr;
      for (const c of [this.back, this.front]) if (c) {
        const w = Math.round(this.W * dpr), h = Math.round(this.H * dpr);
        if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
      }
      for (const a of Object.values(this.actors || {})) { a.w = a.el.offsetWidth || 1; a.h = a.el.offsetHeight || 1; a.warpSized = false; }
    }

    // ------------------------------------------------------------ compile
    _initialState() {
      const st = { stage: { sx: 0, sy: 0 }, actors: {} };
      for (const [id, a] of Object.entries(this.actors)) {
        const d = a.def, at = d.at || [50, 100];
        st.actors[id] = { x: at[0], y: at[1], rot: d.rot || 0, s: d.scale || 1, o: d.opacity == null ? 1 : d.opacity,
          visible: !d.hidden, squash: 0, axis: "y", base: null, squeeze: null, frame: null, seq: null,
          attach: null, sx: 0, sy: 0 };
      }
      return st;
    }
    _resolveAttach(st) {
      const res = (id, depth) => {
        const s = st.actors[id];
        if (!s || !s.attach || depth > 4) return s;
        const t = res(s.attach.to, depth + 1);
        if (t) { s.x = t.x + s.attach.offset[0]; s.y = t.y + s.attach.offset[1]; }
        return s;
      };
      for (const id of Object.keys(st.actors)) res(id, 0);
    }
    stateAt(t, upto) {
      const st = this._initialState(), segs = upto == null ? this.segs : this.segs.slice(0, upto);
      for (const g of segs) {
        if (g.t0 > t) continue;
        const local = t - g.t0, p = g.dur > 0 ? clamp(local / g.dur) : 1;
        g.apply(st, p, local);
        if (g.attachAware) this._resolveAttach(st);
      }
      this._resolveAttach(st);
      return st;
    }
    _target(step, st) {
      let to = step.to;
      const off = step.offset || [0, 0];
      if (typeof to === "string") {
        const t = st.actors[to];
        if (!t) throw new Error(`MFScene: to:"${to}" is not an actor`);
        to = [t.x, t.y];
      }
      if (!to) { const s = st.actors[step.actor]; to = [s.x, s.y]; }
      return [to[0] + off[0], to[1] + off[1]];
    }

    _compile() {
      const tl = this.opts.timeline || [];
      this.steps = []; this.segs = []; this.fx = []; this.landTimes = [];
      const labels = {};
      let prev = null;
      tl.forEach((step0, index) => {
        const step = { ...step0 };
        if (step.target && !step.to) step.to = step.target;
        // ---- start time
        let t0;
        const delay = step.delay || 0;
        if (step.at != null && typeof step.at === "number") t0 = step.at;
        else if (step.with && /\.land(\d*)$/.test(step.with)) {     // "label.land" / "prev.land2": a drop's Nth impact
          const [, name, n] = step.with.match(/^(.*)\.land(\d*)$/), ref = name === "prev" ? prev : labels[name];
          const hit = ref && ref.lands && ref.lands[Math.max(0, (+n || 1) - 1)];
          if (!hit && ref) console.warn(`[MFScene] step ${index}: "${step.with}" has no impact; using its start`);
          t0 = hit != null ? hit : ref ? ref.t0 : 0;
        } else if (step.with) {
          const ref = step.with === "prev" ? prev : labels[step.with];
          t0 = ref ? ref.t0 : 0;
        } else {
          const ref = !step.after || step.after === "prev" ? prev : labels[step.after];
          t0 = ref ? ref.t1 : 0;
        }
        t0 += delay;
        const rec = { index, step, t0, t1: t0, label: step.label };
        const nSegsBefore = this.segs.length;
        const st = this.stateAt(t0, nSegsBefore);   // state at our start, from everything compiled so far
        rec.snapshot = JSON.parse(JSON.stringify(st));
        const dur = this._compileStep(step, rec, st);
        rec.t1 = t0 + (dur || 0);
        if (step.label) labels[step.label] = rec;
        this.steps.push(rec);
        prev = rec;
      });
      this.segs.sort((a, b) => a.t0 - b.t0 || a.order - b.order);
      let end = 0;
      for (const r of this.steps) end = Math.max(end, r.t1);
      for (const f of this.fx) end = Math.max(end, f.end);
      this.duration = Math.ceil(end + (this.opts.tail || 0));
    }

    _seg(t0, dur, apply, extra) {
      const g = Object.assign({ t0, dur, apply, order: this.segs.length }, extra);
      this.segs.push(g);
      return g;
    }

    _compileStep(step, rec, st) {
      const t0 = rec.t0, id = step.actor, a = id && this.actors[id], s0 = id && st.actors[id];
      if (id && !a) throw new Error(`MFScene step ${rec.index}: unknown actor "${id}"`);
      const kind = step.do;
      const need = () => { if (!a) throw new Error(`MFScene step ${rec.index} (${kind}) needs an actor`); };
      switch (kind) {
        case "move": {
          need();
          const from = [s0.x, s0.y], to = this._target(step, st), ms = step.ms == null ? 600 : step.ms, e = getEase(step.ease || "inOut");
          this._seg(t0, ms, (S, p) => { const s = S.actors[id], k = e(p); s.attach = null; s.x = lerp(from[0], to[0], k); s.y = lerp(from[1], to[1], k); });
          return ms;
        }
        case "arc": {
          need();
          const from = [s0.x, s0.y], to = this._target(step, st), ms = step.ms == null ? 700 : step.ms;
          const h = step.height == null ? 25 : step.height, spin = step.spin || 0, r0 = s0.rot, e = getEase(step.ease || "linear");
          this._seg(t0, ms, (S, p) => {
            const s = S.actors[id], k = e(p);
            s.attach = null;
            s.x = lerp(from[0], to[0], k);
            s.y = lerp(from[1], to[1], k) - 4 * h * k * (1 - k);
            if (spin) s.rot = r0 + spin * k;
          });
          return ms;
        }
        case "drop": {
          need();
          const from = [s0.x, s0.y], to = this._target(step, st);
          const g = step.gravity == null ? 260 : step.gravity;          // % of root height / s²
          const bounce = step.bounce == null ? 0.35 : step.bounce, maxB = step.maxBounces == null ? 3 : step.maxBounces;
          const sqAmp = step.squash == null ? 0.32 : step.squash;
          const h = Math.max(0.01, to[1] - from[1]);
          const tf = Math.sqrt((2 * h) / g);                               // s
          const v0 = g * tf;
          // impacts: [time s, impact speed]
          const hits = [[tf, v0]];
          let t = tf, v = v0 * bounce;
          for (let n = 0; n < maxB && (v * v) / (2 * g) > 0.35; n++) { t += (2 * v) / g; hits.push([t, v]); v *= bounce; }
          const total = t * 1000, sqMs = step.squashMs || 220;
          rec.lands = hits.map(([ht]) => t0 + ht * 1000);
          hits.forEach(([ht, hv], i) => this.landTimes.push({ t: t0 + ht * 1000, actor: id, bounce: i, speed: hv, step: rec.index }));
          this._seg(t0, total + sqMs, (S, p, local) => {
            const s = S.actors[id], ts = local / 1000;
            s.attach = null;
            s.x = lerp(from[0], to[0], clamp(ts / tf));
            if (ts < tf) {
              s.y = from[1] + 0.5 * g * ts * ts;
              s.squash = -Math.min(0.12, (g * ts) / v0 * 0.12 * (ts / tf)); // stretch into the fall
              return;
            }
            s.y = to[1];
            s.squash = 0;
            for (let i = 0; i < hits.length; i++) {
              const [ht, hv] = hits[i], next = hits[i + 1];
              if (ts >= ht && (!next || ts < next[0])) {
                const dt = ts - ht, up = hits[i + 1] ? hv * bounce : 0;
                if (next) s.y = to[1] - Math.max(0, up * dt - 0.5 * g * dt * dt);
                const k = dt * 1000 / sqMs;
                if (k < 1) s.squash = sqAmp * (hv / v0) * Math.sin(Math.PI * k) * (1 - k * 0.4);
                break;
              }
            }
          }, { drop: true });
          return total;
        }
        case "squash": {
          need();
          const amt = step.amount == null ? 0.3 : step.amount, ms = step.ms == null ? 420 : step.ms, axis = step.axis || "y", base = step.base || null;
          this._seg(t0, ms, (S, p) => {
            const s = S.actors[id];
            s.axis = axis; s.base = base;
            if (p >= 1) { s.squash = step.hold ? amt : 0; return; }
            if (step.hold) { s.squash = amt * ease.outBack(p); return; }
            const k = 0.22;
            s.squash = p < k ? amt * ease.out(p / k) : amt * Math.cos(((p - k) / (1 - k)) * 2.5 * Math.PI) * Math.pow(1 - (p - k) / (1 - k), 2);
          });
          return ms;
        }
        case "squeeze": {
          need();
          const amt = step.amount == null ? 0.55 : step.amount, ms = step.ms == null ? 800 : step.ms, from = step.from || "left";
          const reach = step.reach == null ? 0.8 : step.reach, e = getEase(step.ease || "out"), rel = step.release;
          this._seg(t0, ms, (S, p) => {
            const s = S.actors[id];
            s.squeeze = { from, amount: amt, reach, p: e(p) };
          });
          if (rel) this._seg(t0 + ms + (typeof rel === "number" ? rel : 300), 260, (S, p) => {
            const s = S.actors[id];
            s.squeeze = p >= 1 ? null : { from, amount: amt * (1 - ease.out(p)), reach, p: 1 };
          });
          return ms;
        }
        case "play": {
          need();
          const man = a.player && a.player.man, seq = man && man.sequences && man.sequences[step.seq];
          let ms = step.ms || 0;
          if (seq) {
            const fps = step.fps || seq.fps || 12, fr = seq.frames || [];
            const hold = seq.hold || {};
            const times = []; let acc = 0;
            fr.forEach((f) => { times.push([acc, f]); acc += 1000 / fps + (hold[f] || 0); });
            ms = step.ms || acc;
            rec.seqTimes = times;
            this._seg(t0, ms, (S, p, local) => {
              const s = S.actors[id];
              let f = times.length ? times[0][1] : null;
              for (const [tt, ff] of times) if (local >= tt) f = ff;
              s.seq = p < 1 ? { name: step.seq, frame: f } : null;
              if (p >= 1 && !seq.loop) s.frame = step.end || null;
            });
          } else if (step.fallback) {
            ms = ms || 700;
            this._seg(t0, ms, (S, p) => { S.actors[id].frame = p < 1 ? step.fallback : null; });
          }
          rec.hasSeq = !!seq;
          return ms;
        }
        case "frame": {
          need();
          const f = step.id || step.frame, ms = step.ms;
          this._seg(t0, ms || 0, (S, p) => { S.actors[id].frame = ms && p >= 1 ? null : f; });
          return 0;
        }
        case "spawn": case "show": {
          need();
          const at = Array.isArray(step.at) ? step.at : step.to || step.pos, ms = kind === "spawn" ? (step.ms == null ? 320 : step.ms) : (step.ms || 0);
          const pos = at ? this._target({ ...step, to: at }, st) : null;
          this._seg(t0, ms, (S, p) => {
            const s = S.actors[id];
            s.visible = true;
            if (pos) { s.x = pos[0]; s.y = pos[1]; s.attach = null; }
            if (kind === "spawn") s.s = ms ? ease.outBack(p) : 1;
            else s.o = ms ? p : 1;
          });
          return kind === "spawn" ? ms : 0;
        }
        case "hide": {
          need();
          const ms = step.ms || 0;
          this._seg(t0, ms, (S, p) => { const s = S.actors[id]; s.o = 1 - p; if (p >= 1) { s.visible = false; s.o = 1; } });
          return ms;
        }
        case "fade": {
          need();
          const to = step.to == null ? 0 : step.to, ms = step.ms == null ? 400 : step.ms, o0 = s0.o;
          this._seg(t0, ms, (S, p) => { S.actors[id].o = lerp(o0, to, p); });
          return ms;
        }
        case "rotate": {
          need();
          const ms = step.ms == null ? 400 : step.ms, r0 = s0.rot, r1 = step.to != null ? step.to : r0 + (step.deg || 0), e = getEase(step.ease || "inOut");
          this._seg(t0, ms, (S, p) => { S.actors[id].rot = lerp(r0, r1, e(p)); });
          return ms;
        }
        case "attach": {
          need();
          const to = step.to;
          if (!this.actors[to]) throw new Error(`MFScene step ${rec.index}: attach to unknown actor "${to}"`);
          const tgt = st.actors[to];
          const off = step.offset || [s0.x - tgt.x, s0.y - tgt.y];  // default: keep the current gap
          this._seg(t0, 0, (S) => { S.actors[id].attach = { to, offset: off }; }, { attachAware: true });
          return 0;
        }
        case "detach": {
          need();
          this._seg(t0, 0, (S) => { S.actors[id].attach = null; });
          return 0;
        }
        case "shake": {
          const px = step.px == null ? 8 : step.px, ms = step.ms == null ? 360 : step.ms, r = rng(this.seed * 31 + rec.index);
          const ph = [r() * 6.28, r() * 6.28];
          this._seg(t0, ms, (S, p, local) => {
            const tgt = id ? S.actors[id] : S.stage, k = p >= 1 ? 0 : (1 - p) * (1 - p) * px;
            tgt.sx = Math.sin(local * 0.09 + ph[0]) * k; tgt.sy = Math.cos(local * 0.11 + ph[1]) * k * 0.7;
          });
          return ms;
        }
        case "fx": return this._compileFx(step, rec, st);
        case "wait": return step.ms || 0;
        case "sfx": case "call": return 0;
        default: throw new Error(`MFScene step ${rec.index}: unknown do:"${kind}"`);
      }
    }

    _compileFx(step, rec, st) {
      const sp = this.sprites[step.sprite];
      if (!sp) throw new Error(`MFScene fx step ${rec.index}: no sprite "${step.sprite}"`);
      const r = rng((this.seed * 7919 + rec.index * 104729) >>> 0);
      let origin = step.at;
      if (typeof origin === "string" || (!origin && step.actor)) {
        const s = st.actors[typeof origin === "string" ? origin : step.actor], off = step.offset || [0, 0];
        origin = [s.x + off[0], s.y + off[1]];
      }
      origin = origin || [50, 50];
      const emit = step.emit || "burst", count = step.count == null ? (emit === "burst" ? 8 : 12) : step.count;
      const ms = step.ms == null ? (emit === "stream" ? 600 : 0) : step.ms, life = step.life == null ? 900 : step.life;
      const spread = step.spread == null ? (emit === "burst" ? 360 : 30) : step.spread, dir = step.dir == null ? -90 : step.dir;
      const path = step.path ? this._path(step.path) : null, pathMs = step.pathMs || life;
      const ps = [];
      for (let i = 0; i < count; i++) {
        const ts = emit === "stream" ? (count > 1 ? (i / (count - 1)) * ms : 0) : (r() * (step.jitter || 0));
        const ang = (dir + (r() - 0.5) * spread) * D2R, spd = range(r, step.speed, emit === "burst" ? [18, 42] : [20, 30]);
        ps.push({
          ts, vx: Math.cos(ang) * spd, vy: Math.sin(ang) * spd,
          size: range(r, step.size, 8), rot: range(r, step.rot, [-20, 20]), spin: range(r, step.spin, 0) * (r() < 0.5 ? -1 : 1),
          frame: sp.sheet ? (sp.sheet.random ? Math.floor(r() * sp.sheet.frames) : 0) : 0,
          jx: (r() - 0.5) * (step.jitterPos || 0), jy: (r() - 0.5) * (step.jitterPos || 0), i,
        });
      }
      const fx = { rec, step, sp, origin, ps, life, path, pathMs, layer: step.layer || "front", t0: rec.t0,
        gravity: step.gravity == null ? (path ? 0 : 60) : step.gravity, stick: !!step.stick, pile: step.pile || null,
        fade: step.fade !== false, grow: step.grow || 0, orient: !!step.orient,
        clearAt: step.clear == null ? null : rec.t0 + step.clear };   // clear: ms after the step starts, stuck particles vanish (prop swapped for a baked raster)
      const lastSpawn = Math.max(...ps.map((p) => p.ts), 0);
      fx.end = rec.t0 + lastSpawn + (fx.stick ? (path ? pathMs : life) : life);
      this.fx.push(fx);
      return ms;
    }
    _path(pts) {
      const segs = []; let L = 0;
      for (let i = 1; i < pts.length; i++) { const l = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); segs.push(l); L += l; }
      return { pts, segs, L };
    }
    _along(path, s) {   // s in 0..1 -> [x, y, angle] (angle in screen space, needs aspect)
      const { pts, segs, L } = path; let d = clamp(s) * L;
      for (let i = 0; i < segs.length; i++) {
        if (d <= segs[i] || i === segs.length - 1) {
          const k = segs[i] ? clamp(d / segs[i]) : 0, a = pts[i], b = pts[i + 1];
          return [lerp(a[0], b[0], k), lerp(a[1], b[1], k), Math.atan2((b[1] - a[1]) * this.H, (b[0] - a[0]) * this.W)];
        }
        d -= segs[i];
      }
      return [pts[0][0], pts[0][1], 0];
    }

    // ------------------------------------------------------------ triggers & visibility
    _bindTriggers() {
      let tr = this.opts.triggers || this.opts.trigger || "load";
      if (!Array.isArray(tr)) tr = [tr];
      this.triggers = tr.map((t) => {
        if (typeof t !== "string") return t;
        const [type, actor] = t.split(":");
        return { type, actor };
      });
      this.io = new IntersectionObserver(([e]) => {
        this.visible = e.isIntersecting;
        if (e.isIntersecting && e.intersectionRatio >= 0.3 && !this._inviewDone && this.triggers.some((t) => t.type === "inview")) {
          this._inviewDone = true;
          if (reduced()) this.seek(this.duration); else this.replay();
        }
        wake();
      }, { threshold: [0, 0.3, 0.6] });
      this.io.observe(this.root);
      for (const t of this.triggers) {
        if (t.type === "tap") {
          const el = t.actor ? this.actors[t.actor] && this.actors[t.actor].el : this.root;
          if (!el) continue;
          const go = (e) => {
            if (e.type === "keydown" && e.key !== "Enter" && e.key !== " ") return;
            if (e.type === "keydown") e.preventDefault();
            this._scrollHold = true;               // a tap takes over from the scroll scrub until the next scroll
            if (reduced()) this.seek(this.duration); else this.replay();
          };
          el.addEventListener("click", go); el.addEventListener("keydown", go);
          el.style.cursor = "pointer";
        }
        if (t.type === "scroll") {
          const sc = Object.assign({ el: this.root, start: 0.9, end: 0.35 }, this.opts.scroll || {});
          const sel = typeof sc.el === "string" ? document.querySelector(sc.el) : sc.el;
          this._onScroll = () => {
            if (reduced()) return;
            const r = sel.getBoundingClientRect(), vh = innerHeight;
            const p = clamp((vh * sc.start - r.top) / (vh * sc.start - vh * sc.end + r.height));
            if (this._scrollHold && this.playing) return;
            this._scrollHold = false;
            this.playing = false;
            this._scrubTo = p * this.duration;
            this.dirty = true; wake();
          };
          addEventListener("scroll", this._onScroll, { passive: true });
          this._onScroll();
        }
      }
    }
    _wants() {
      return (this.playing || this.dirty || this._scrubTo != null || this._settle) && this.visible && !document.hidden;
    }

    // ------------------------------------------------------------ playback
    play() {
      if (!this.steps) { this.ready.then(() => this.play()); return this; }
      if (reduced()) return this.seek(this.duration);
      if (this.t >= this.duration) this._jump(0);
      if (!this.playing) { this.playing = true; this._mode = "play"; this.emit("start", { t: this.t }); }
      wake(); return this;
    }
    pause() { this.playing = false; return this; }
    replay() {
      if (!this.steps) { this.ready.then(() => this.replay()); return this; }
      if (reduced()) return this.seek(this.duration);
      this._jump(0); this.prevT = -1;
      this._resetRigs();
      this.playing = true; this._mode = "play"; this.emit("start", { t: 0 });
      wake(); return this;
    }
    seek(t) {
      if (!this.steps) { this.ready.then(() => this.seek(t)); return this; }
      this._mode = "seek";
      this._advance(clamp(t, 0, this.duration), false);
      this._renderNow();
      return this;
    }
    progress(p) { return p == null ? (this.duration ? this.t / this.duration : 0) : this.seek(p * this.duration); }
    _jump(t) { this.t = t; this.prevT = t - 0.001; this.dirty = true; }
    _resetRigs() {
      for (const a of Object.values(this.actors)) {
        const p = a.player; if (!p) continue;
        if (typeof p.stop === "function") { try { p.stop(); } catch (e) { /* noop */ } }
        a._shownFrame = undefined;
      }
    }

    _advance(t, live) {
      const prev = this.t, fwd = t >= prev;
      this.t = t;
      if (fwd) {
        const lo = this.prevT;
        for (const r of this.steps) if (r.t0 > lo && r.t0 <= t) this._fire(r, live);
        for (const l of this.landTimes) if (l.t > lo && l.t <= t) this.emit("land", { actor: l.actor, bounce: l.bounce, speed: l.speed, t: l.t });
        if (lo < this.duration && t >= this.duration) this.emit("end", { t });
      }
      this.prevT = t;
    }
    _fire(r, live) {
      const s = r.step;
      this.emit("step", { index: r.index, label: r.label, do: s.do, actor: s.actor, t0: r.t0, t1: r.t1 });
      if (!live) return;
      if (s.do === "sfx") sfx(s.name);
      else if (s.sfx) sfx(s.sfx);
      if (s.do === "call" && typeof s.fn === "function") { try { s.fn(this, r); } catch (e) { console.error(e); } }
      if (s.do === "play") {
        const a = this.actors[s.actor], p = a && a.player;
        if (p && r.hasSeq && typeof p.play === "function") {
          a._seqLive = r.t1; a._shownFrame = undefined;
          try { const pr = p.play(s.seq, { fps: s.fps, loop: s.loop, blend: s.blend }); if (pr && pr.catch) pr.catch(() => {}); } catch (e) { console.warn(e); }
        }
      }
    }

    _tick(dt, now) {
      const t0 = performance.now();
      if (this._scrubTo != null) {
        const target = this._scrubTo; this._scrubTo = null;
        this._mode = "seek";
        this._advance(target, false);
      } else if (this.playing) {
        let t = this.t + dt * this.speed;
        if (t >= this.duration) { t = this.duration; this.playing = false; }
        this._advance(t, true);
      }
      this._render();
      this.dirty = false;
      const rt = performance.now() - t0, S = this._stats;
      S.frames++; S.sumDt += dt; S.sumRender += rt; S.maxRender = Math.max(S.maxRender, rt); S.maxDt = Math.max(S.maxDt, dt);
      this.emit("frame", { t: this.t });
    }
    _renderNow() { if (this.steps) { this._render(); this.dirty = false; } }

    stats() {
      const S = this._stats;
      return { frames: S.frames, avgFrameMs: S.frames ? +(S.sumDt / S.frames).toFixed(2) : 0, maxFrameMs: +S.maxDt.toFixed(2),
        avgRenderMs: S.frames ? +(S.sumRender / S.frames).toFixed(3) : 0, maxRenderMs: +S.maxRender.toFixed(3),
        particles: S.particles, triangles: S.triangles, duration: this.duration, t: Math.round(this.t), steps: this.steps ? this.steps.length : 0 };
    }

    // ------------------------------------------------------------ render
    _render() {
      const st = this.stateAt(this.t);
      const stage = st.stage;
      let tris = 0;
      for (const [id, a] of Object.entries(this.actors)) {
        const s = st.actors[id], el = a.el;
        if (!s.visible) { if (el.style.visibility !== "hidden") el.style.visibility = "hidden"; continue; }
        if (el.style.visibility) el.style.visibility = "";
        const px = (s.x / 100) * this.W - a.anchor[0] * a.w + stage.sx + s.sx;
        const py = (s.y / 100) * this.H - a.anchor[1] * a.h + stage.sy + s.sy;
        let tf = `translate3d(${px.toFixed(2)}px,${py.toFixed(2)}px,0)`;
        if (s.rot) tf += ` rotate(${s.rot.toFixed(2)}deg)`;
        if (s.s !== 1) tf += ` scale(${s.s.toFixed(4)})`;
        // squash/squeeze: warp canvas when there is a raster to warp, else plain scale
        const warping = Math.abs(s.squash) > 0.002 || (s.squeeze && s.squeeze.amount * s.squeeze.p > 0.002);
        const src = warping && el.tagName !== "IMG" ? this._rasterOf(a) : null;   // an <img> actor cannot host a canvas: plain scale
        if (warping && !src) {
          const k = s.squash || 0;
          tf += s.axis === "x" ? ` scale(${1 - k},${1 + k * 0.6})` : ` scale(${1 + k * 0.6},${1 - k})`;
        }
        el.style.transform = tf;
        if (el.style.opacity !== String(s.o)) el.style.opacity = s.o === 1 ? "" : String(s.o);
        if (src) tris += this._drawWarp(a, s, src);
        else if (a.warp && a.warpOn) { a.warpOn = false; a.warp.style.display = "none"; el.classList.remove("mfs-warping"); }
        this._applyRig(a, s);
      }
      this._stats.triangles = tris;
      this._drawFx(st);
    }

    _rasterOf(a) {
      if (a.img) return a.img;
      const p = a.player;
      if (p && p.imgs) { const i = p.imgs[p.current] || p.imgs.neutral; if (i && i.complete && i.naturalWidth) return i; }
      const img = a.el.tagName === "IMG" ? a.el : a.el.querySelector("img");
      return img && img.complete && img.naturalWidth ? img : null;
    }
    _drawWarp(a, s, img) {
      const el = a.el, M = 0.3;
      if (!a.warp) {
        const c = document.createElement("canvas");
        c.className = "mfs-warp"; c.setAttribute("aria-hidden", "true");
        c.style.cssText = `position:absolute;left:${-M * 100}%;top:${-M * 100}%;width:${(1 + 2 * M) * 100}%;height:${(1 + 2 * M) * 100}%;pointer-events:none;z-index:5`;
        el.appendChild(c);
        a.warp = c; a.wctx = c.getContext("2d");
      }
      const c = a.warp, dpr = this.dpr, cw = Math.round(a.w * (1 + 2 * M) * dpr), ch = Math.round(a.h * (1 + 2 * M) * dpr);
      if (c.width !== cw || c.height !== ch) { c.width = cw; c.height = ch; }
      const ctx = a.wctx;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, cw, ch);
      const bx = a.w * M * dpr, by = a.h * M * dpr, w = a.w * dpr, h = a.h * dpr;
      // when a rig is bobbing, follow its transform roughly by drawing the box as is (bob is tiny)
      let map;
      if (s.squeeze && s.squeeze.amount * s.squeeze.p > 0.002) {
        const sq = squeezeMap(s.squeeze, bx, by, w, h);
        if (Math.abs(s.squash) > 0.002) {
          const sh = squashMap(s.squash, s.axis, s.base, 0, 0, 1, 1);
          map = (u, v) => { const q = sh(u, v); return sq(q[0], q[1]); };
        } else map = sq;
      } else map = squashMap(s.squash, s.axis, s.base, bx, by, w, h);
      const n = a.def.grid || 10;
      const tris = drawWarp(ctx, img, map, n, n);
      if (!a.warpOn) { a.warpOn = true; c.style.display = ""; el.classList.add("mfs-warping"); }
      return tris;
    }

    _applyRig(a, s) {
      const p = a.player;
      if (!p) return;
      const live = this._mode === "play" && a._seqLive && this.t < a._seqLive;
      let want = s.seq ? s.seq.frame : s.frame;
      if (live) return;                                 // rig-player is running the sequence itself
      if (s.seq && typeof p.frame !== "function") want = null;
      if (want === a._shownFrame) return;
      a._shownFrame = want;
      if (want == null) {
        if (typeof p.frame === "function" && !s.seq) { try { p.frame(p.has && p.has("neutral") ? "neutral" : null); } catch (e) { /* noop */ } }
        else if (typeof p.swap === "function") { p.hold = null; p.swap("neutral"); }
        return;
      }
      if (typeof p.frame === "function") { try { p.frame(want); return; } catch (e) { /* fall through */ } }
      if (typeof p.show === "function") p.show(want, 864e5);
    }

    _drawFx(st) {
      const dpr = this.dpr, W = this.W, H = this.H;
      for (const ctx of [this.bctx, this.fctx]) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, ctx.canvas.width, ctx.canvas.height); }
      const sx = st.stage.sx * dpr, sy = st.stage.sy * dpr;
      let live = 0;
      for (const fx of this.fx) {
        if (this.t < fx.t0 || (fx.clearAt != null && this.t >= fx.clearAt)) continue;
        const ctx = fx.layer === "back" ? this.bctx : this.fctx, img = fx.sp.img;
        if (!img) continue;
        const sheet = fx.sp.sheet, fw = sheet ? img.naturalWidth / (sheet.cols || sheet.frames) : img.naturalWidth;
        const rows = sheet ? Math.ceil(sheet.frames / (sheet.cols || sheet.frames)) : 1, fh = img.naturalHeight / rows;
        let stuck = 0;
        for (const p of fx.ps) {
          const age = this.t - fx.t0 - p.ts;
          if (age < 0) continue;
          let x, y, ang, alpha = 1, scale = 1;
          if (fx.path) {
            const sp = age / fx.pathMs;
            if (sp >= 1 && !fx.stick && age > fx.life) continue;
            const q = this._along(fx.path, sp);
            x = q[0]; y = q[1];
            ang = fx.orient ? q[2] : p.rot * D2R;
            if (sp >= 1 && fx.stick) {
              if (fx.pile) { x += fx.pile[0] * stuck; y += fx.pile[1] * stuck; if (fx.orient) ang = Math.atan2(fx.pile[1] * H, fx.pile[0] * W) || ang; }
              stuck++;
            }
            if (!fx.stick && fx.fade) alpha = 1 - Math.pow(clamp(age / fx.life), 2);
          } else {
            const life = fx.life, a = Math.min(age, fx.stick ? life : age);
            if (!fx.stick && age > life) continue;
            const ts = a / 1000;
            x = fx.origin[0] + p.jx + p.vx * ts; y = fx.origin[1] + p.jy + p.vy * ts * (W / H) + 0.5 * fx.gravity * ts * ts;
            ang = fx.orient ? Math.atan2(p.vy * W / H + fx.gravity * ts, p.vx) : (p.rot + p.spin * ts) * D2R;
            if (fx.fade && !fx.stick) alpha = 1 - Math.pow(clamp(age / life), 2);
          }
          if (fx.grow) scale = 1 + fx.grow * clamp(age / fx.life);
          if (fx.step.pop !== false && age < 120) scale *= ease.outBack(age / 120);
          if (alpha <= 0.01 || scale <= 0.01) continue;
          const dw = (p.size / 100) * W * scale * dpr, dh = dw * (fh / fw);
          let fr = p.frame;
          if (sheet && sheet.fps && !sheet.random) fr = Math.floor((age / 1000) * sheet.fps + p.i) % sheet.frames;
          const col = sheet ? fr % (sheet.cols || sheet.frames) : 0, row = sheet ? Math.floor(fr / (sheet.cols || sheet.frames)) : 0;
          const an = fx.sp.anchor || [0.5, 0.5];
          ctx.setTransform(1, 0, 0, 1, (x / 100) * W * dpr + sx, (y / 100) * H * dpr + sy);
          if (ang) ctx.rotate(ang);
          ctx.globalAlpha = alpha;
          ctx.drawImage(img, col * fw, row * fh, fw, fh, -dw * an[0], -dh * an[1], dw, dh);
          live++;
        }
      }
      this.bctx.globalAlpha = 1; this.fctx.globalAlpha = 1;
      this._stats.particles = live;
    }

    destroy() {
      this.pause();
      this.io && this.io.disconnect(); this.ro && this.ro.disconnect();
      if (this._onScroll) removeEventListener("scroll", this._onScroll);
      this.back.remove(); this.front.remove();
      for (const a of Object.values(this.actors)) if (a.warp) a.warp.remove();
      scenes.splice(scenes.indexOf(this), 1);
    }
  }

  // hide the actor's own pixels while its warp canvas draws them
  const style = document.createElement("style");
  style.textContent = ".mfs-warping>:not(.mfs-warp){visibility:hidden}.mfs-actor{will-change:auto}";
  (document.head || document.documentElement).appendChild(style);

  window.MFScene = {
    version: "1.0.0",
    create: (root, opts = {}) => new Scene(root, opts),
    sound(on) { if (on != null) { soundOn = !!on; if (soundOn) sfx("tick"); } return soundOn; },
    sfx, reduced, ease, scenes, drawWarp, squashMap, squeezeMap,
  };
})();
