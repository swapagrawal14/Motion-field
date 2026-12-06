/* Motion Field · rig-player.js — plays a frame-set rig made by tools/rig.py. Vanilla, no SVG, ~3 KB gz.
 *
 *   <div class="rig" data-rig="assets/rigs/frog/manifest.json" role="img" aria-label="A frog" tabindex="0"></div>
 *   <script src="assets/rig-player.js" defer></script>
 *
 * Every [data-rig] mounts itself. data-rig is a manifest URL or "#id" of a <script type="application/json">
 * (that form also works from file://). Frames are stacked <img> layers on one canvas; acting is a hard swap
 * (a face swap reads as acting, a cross-fade reads as a slideshow).
 *
 * Idle: a breathing bob + random blinks. Tap / hover / Enter: the react frame + a poke.
 * API: RigPlayer.players · RigPlayer.chorus({ frame: "sing", ms: 2400, group }) · player.show(frame, ms)
 *      player.play([{ at: 0, frame: "sing", for: 1200 }, { at: 1400, action: "wave" }]) · player.talk(ms)
 *      player.react() · player.blink() · player.wave()
 * Sequences (manifest.sequences, written by rig.py align --seq):
 *      player.play("jump", { fps, loop, blend, end, hold }) -> Promise<{ name, completed, loops }>
 *        rejects for an unknown sequence/frame; decodes every frame first; pauses the idle bob + blinks;
 *        holds (manifest hold + opts.hold, ms per frame id); blend: true | ms = crossfade into the next frame;
 *        end: "neutral" (default) | "last" | frame id; loop: true runs until player.stop().
 *        Reduced motion: shows the sequence's final frame (or `end` if it names a frame) and resolves at once.
 *      player.frame(id) pins a frame until frame("neutral")/stop() · player.stop() ends a sequence (resolves
 *      { completed: false, stopped: true }) · player.sequences lists names.
 *      Events on the element: rig:seqstart { name, frames } · rig:seqend { name, completed, stopped, loops }.
 *      A sequence advances on the shared loop, so it pauses while offscreen / in a hidden tab.
 * Options (attributes): data-rig-base, data-rig-react, data-rig-group, data-rig-bob (px), data-rig-tempo (s),
 *      data-rig-hover="off".  Reduced motion: no bob, no blinks, no talk cycling; taps still change the face.
 * Offscreen or hidden tab: one shared loop stops for that player (IntersectionObserver + visibilitychange).
 * Part rigs (rig.py parts): body + parts rotated about their pivots by a small idle sway and a wave.
 */
(() => {
  "use strict";
  if (window.RigPlayer) return;
  const mq = matchMedia("(prefers-reduced-motion: reduce)");
  const reduced = () => mq.matches || document.documentElement.classList.contains("reduce-motion");
  const players = [];
  let raf = 0, last = 0;

  const loadManifest = async (src) => {
    if (src && typeof src === "object") return src;
    if (src.startsWith("#")) return JSON.parse(document.querySelector(src).textContent);
    const r = await fetch(src);
    if (!r.ok) throw new Error(`rig manifest ${src}: ${r.status}`);
    return r.json();
  };

  class Player {
    constructor(el, man, base) {
      Object.assign(this, { el, man, base, t: 0, visible: true, queue: [], hold: null, poseFrame: "neutral" });
      const d = el.dataset, h = man.hints || {};
      this.group = d.rigGroup || "all";
      this.reactFrame = d.rigReact || h.react || "surprised";
      this.bob = d.rigBob ? +d.rigBob : 6;
      this.tempo = d.rigTempo ? +d.rigTempo : 3.6;
      this.phase = Math.random() * 10;
      this.blinkEvery = h.blinkEvery || [2.6, 6];
      this.blinkMs = h.blinkMs || 120;
      this.talkHold = h.talkHoldMs || 90;
      this.nextBlink = this.rand(...this.blinkEvery) * 1000;
      this.build();
      this.bind();
    }
    rand(a, b) { return a + Math.random() * (b - a); }
    has(f) { return !!(this.imgs && this.imgs[f]); }

    build() {
      const { el, man } = this;
      el.classList.add("rig");
      if (getComputedStyle(el).position === "static") el.style.position = "relative";
      this.bobEl = document.createElement("div");
      this.bobEl.className = "rig__bob";
      this.bobEl.style.cssText = "position:relative;transform-origin:50% 100%"; // no will-change: a cast of 10 would hog layers
      this.imgs = {};
      const add = (name, file, css) => {
        const i = new Image();
        i.src = this.base + file; i.alt = ""; i.decoding = "async"; i.draggable = false;
        i.setAttribute("aria-hidden", "true");
        i.width = man.w; i.height = man.h;
        i.style.cssText = "display:block;width:100%;height:auto;user-select:none;-webkit-user-drag:none;" + (css || "");
        this.bobEl.appendChild(i);
        return i;
      };
      const frames = man.frames || { neutral: man.base };
      add("neutral", frames.neutral || man.base);
      this.imgs.neutral = this.bobEl.lastChild;
      for (const [k, f] of Object.entries(frames)) {
        if (k === "neutral") continue;
        this.imgs[k] = add(k, f, "position:absolute;inset:0;height:100%;opacity:0");
      }
      this.parts = (man.parts || []).map((p) => {
        const i = add(p.name, p.file, `position:absolute;left:${p.x}%;top:${p.y}%;width:${p.w}%;height:${p.h}%;` +
          `transform-origin:${p.pivot[0]}% ${p.pivot[1]}%;z-index:${p.z || 2}`);
        return { ...p, img: i, extra: 0 };
      });
      el.appendChild(this.bobEl);
      this.current = "neutral";
    }

    bind() {
      const { el } = this;
      const go = (e) => { if (e.type === "keydown" && e.key !== "Enter" && e.key !== " ") return;
        if (e.type === "keydown") e.preventDefault(); this.react(); };
      el.addEventListener("click", go);
      el.addEventListener("keydown", go);
      if (el.dataset.rigHover !== "off" && matchMedia("(hover: hover)").matches)
        el.addEventListener("pointerenter", () => this.react(650));
      this.io = new IntersectionObserver(([e]) => { this.visible = e.isIntersecting; wake(); }, { rootMargin: "80px" });
      this.io.observe(el);
    }

    // ---- frames
    swap(f) {
      if (!this.has(f)) f = "neutral";
      if (f === this.current) return;
      // hide the neutral too: stacking a pose over it shows the old limb, and doubled anti-aliased edges look bold
      for (const [k, i] of Object.entries(this.imgs)) i.style.opacity = k === f ? "1" : "0";
      this.current = f;
      this.el.dispatchEvent(new CustomEvent("rig:frame", { detail: { frame: f } }));
    }
    show(frame, ms = 900) {
      if (this.seq) return this;
      this.hold = { frame, until: this.t + ms }; this.swap(frame); wake(); return this;
    }
    blink() { if (this.has("blink") && this.current === "neutral") this.show("blink", this.blinkMs); }
    react(ms = 900) {
      if (this.seq) return this;
      this.show(this.has(this.reactFrame) ? this.reactFrame : "neutral", ms);
      if (!reduced() && this.bobEl.animate) this.bobEl.animate([
        { transform: "scale(1,1)" }, { transform: "scale(1.1,.88) translateY(4%)" },
        { transform: "scale(.95,1.07) translateY(-5%)" }, { transform: "scale(1,1)" }],
        { duration: 520, easing: "cubic-bezier(.34,1.56,.64,1)", composite: "add" });
      if (this.parts.length) this.wave();
    }
    wave(ms = 1400) {
      if (this.has("waveUp")) {
        const seq = [];
        for (let k = 0; k * 260 < ms; k++) seq.push({ at: k * 260, frame: k % 2 ? "waveDown" : "waveUp", for: 260 });
        if (!this.has("waveDown")) seq.forEach((s) => (s.frame = "waveUp"));
        return this.play(seq);
      }
      if (this.has("wave")) return this.show("wave", ms);
      this.waveUntil = this.t + ms; wake(); return this;
    }
    talk(ms = 1600) {
      const shapes = ["talkA", "talkO", "sing", "smile"].filter((f) => this.has(f));
      if (!shapes.length || reduced()) return this.show(shapes[0] || "neutral", Math.min(ms, 600));
      const seq = [];
      let at = 0, prev = "";
      while (at < ms) {
        const opts = [...shapes, "neutral"].filter((f) => f !== prev);
        const f = opts[Math.floor(Math.random() * opts.length)];
        const d = this.talkHold + Math.random() * 90;
        seq.push({ at, frame: f, for: d }); at += d; prev = f;
      }
      return this.play(seq);
    }
    play(timeline, opts) {
      if (typeof timeline === "string") return this.playSeq(timeline, opts || {});
      const t0 = this.t;
      for (const s of timeline) this.queue.push({ ...s, at: t0 + (s.at || 0) });
      this.queue.sort((a, b) => a.at - b.at);
      wake(); return this;
    }

    // ---- sequences
    get sequences() { return Object.keys(this.man.sequences || {}); }
    async playSeq(name, opts = {}) {
      const def = (this.man.sequences || {})[name];
      if (!def) throw new Error(`rig ${this.man.name || ""}: unknown sequence "${name}"`);
      const frames = (def.frames || []).slice();
      const missing = frames.filter((f) => !this.has(f));
      if (!frames.length || missing.length)
        throw new Error(`rig ${this.man.name || ""}: sequence "${name}" has missing frames ${missing.join(", ")}`);
      const token = (this.seqToken = (this.seqToken || 0) + 1);
      await Promise.all(frames.map((f) => this.imgs[f]).map((i) => (i.decode ? i.decode() : Promise.resolve())
        .catch(() => { if (!i.complete || !i.naturalWidth) throw new Error(`rig frame failed to load: ${i.src}`); })));
      if (token !== this.seqToken) return { name, completed: false, interrupted: true, loops: 0 };
      this.endSeq(false, { interrupted: true });
      const fps = +(opts.fps || def.fps || 12), base = 1000 / fps;
      const hold = { ...(def.hold || {}), ...(opts.hold || {}) };
      const loop = opts.loop != null ? !!opts.loop : !!def.loop;
      const blend = opts.blend === true ? base * .5 : +(opts.blend || 0);
      const end = opts.end || "neutral";
      return new Promise((resolve) => {
        this.pinned = null; this.hold = null; this.queue.length = 0;
        this.seq = { name, frames, durs: frames.map((f) => base + (+hold[f] || 0)), i: 0, t: 0, loop, loops: 0,
          blend: Math.min(blend, base), end, resolve, key: "" };
        this.el.classList.add("rig--seq");
        this.el.dispatchEvent(new CustomEvent("rig:seqstart", { detail: { name, frames: frames.slice() } }));
        if (reduced()) {
          const fin = end !== "neutral" && end !== "last" && this.has(end) ? end : frames[frames.length - 1];
          this.paint(fin); this.endSeq(true, { final: fin });
        } else { this.paint(frames[0]); wake(); }
      });
    }
    paint(f, next = null, k = 0) {
      const key = f + "|" + next + "|" + k.toFixed(2);
      if (this.seq && this.seq.key === key) return;
      if (this.seq) this.seq.key = key;
      for (const [n, i] of Object.entries(this.imgs)) {
        i.style.opacity = n === f ? "1" : n === next ? k.toFixed(3) : "0";
        i.style.zIndex = n === next ? "2" : n === f ? "1" : "";
      }
      if (f !== this.current) {
        this.current = f;
        this.el.dispatchEvent(new CustomEvent("rig:frame", { detail: { frame: f } }));
      }
    }
    seqTick(dt) {
      const s = this.seq;
      s.t += dt;
      while (s.t >= s.durs[s.i]) {
        s.t -= s.durs[s.i]; s.i++;
        if (s.i >= s.frames.length) {
          if (!s.loop) return this.endSeq(true);
          s.i = 0; s.loops++;
        }
      }
      const f = s.frames[s.i];
      const next = s.i + 1 < s.frames.length ? s.frames[s.i + 1] : s.loop ? s.frames[0] : null;
      const left = s.durs[s.i] - s.t;
      if (s.blend && next && next !== f && left < s.blend) this.paint(f, next, 1 - left / s.blend);
      else this.paint(f);
    }
    endSeq(completed, { stopped = false, interrupted = false, final = null } = {}) {
      const s = this.seq;
      if (!s) return;
      this.seq = null;
      for (const i of Object.values(this.imgs)) i.style.zIndex = "";
      const fin = final || (s.end === "last" ? s.frames[s.frames.length - 1] : this.has(s.end) ? s.end : "neutral");
      if (!interrupted) {
        for (const [n, i] of Object.entries(this.imgs)) i.style.opacity = n === fin ? "1" : "0";
        if (fin !== this.current) { this.current = fin;
          this.el.dispatchEvent(new CustomEvent("rig:frame", { detail: { frame: fin } })); }
        if (fin !== "neutral") this.pinned = fin;
      }
      this.el.classList.remove("rig--seq");
      this.nextBlink = this.t + this.rand(...this.blinkEvery) * 1000;
      const detail = { name: s.name, completed, stopped, interrupted, loops: s.loops };
      this.el.dispatchEvent(new CustomEvent("rig:seqend", { detail }));
      s.resolve(detail);
    }
    frame(id) {
      if (this.seq) { this.seqToken++; this.endSeq(false, { interrupted: true }); }
      this.hold = null;
      if (!id || id === "neutral" || !this.has(id)) { this.pinned = null; this.swap("neutral"); }
      else { this.pinned = id; this.swap(id); }
      wake(); return this;
    }
    stop() {
      this.seqToken = (this.seqToken || 0) + 1;
      this.queue.length = 0; this.hold = null;
      if (this.seq) this.endSeq(false, { stopped: true });
      return this;
    }

    // ---- loop
    tick(dt) {
      this.t += dt;
      if (this.seq) {
        this.seqTick(dt);
        if (this.seq || reduced()) { this.bobEl.style.transform = ""; return; }
      }
      while (this.queue.length && this.queue[0].at <= this.t) {
        const s = this.queue.shift();
        if (s.action === "wave") this.wave(s.for || 1400);
        else if (s.action === "talk") this.talk(s.for || 1600);
        else if (s.action === "react") this.react(s.for || 900);
        else if (s.frame) this.show(s.frame, s.for || 600);
      }
      if (this.hold && this.t >= this.hold.until) { this.hold = null; this.swap(this.pinned || "neutral"); }
      if (reduced()) { this.bobEl.style.transform = ""; this.parts.forEach((p) => (p.img.style.transform = "")); return; }
      if (!this.hold && !this.queue.length && this.t >= this.nextBlink) {
        this.blink();
        if (Math.random() < .2) this.play([{ at: this.blinkMs + 110, frame: "blink", for: this.blinkMs }]);
        this.nextBlink = this.t + this.rand(...this.blinkEvery) * 1000;
      }
      const singing = this.current === "sing";
      const T = (singing ? this.tempo / 2.4 : this.tempo) * 1000;
      const ph = ((this.t / T) + this.phase) * Math.PI * 2;
      const y = -this.bob * (.5 - .5 * Math.cos(ph)) * (singing ? 1.3 : 1);
      const sq = 1 + .014 * Math.sin(ph + Math.PI / 2);
      this.bobEl.style.transform = `translate3d(0,${y.toFixed(2)}px,0) scale(${(2 - sq).toFixed(4)},${sq.toFixed(4)})`;
      const waving = this.waveUntil && this.t < this.waveUntil;
      for (const p of this.parts) {
        const big = waving && /arm|hand|wing|paw/i.test(p.name);
        const a = Math.sin(ph * (big ? 4 : 1) + p.z) * p.swing * (big ? 2.2 : .5);
        p.img.style.transform = `rotate(${a.toFixed(2)}deg)`;
      }
    }
    get active() { return this.visible && !document.hidden; }
    destroy() { this.io.disconnect(); this.bobEl.remove(); players.splice(players.indexOf(this), 1); }
  }

  function frame(now) {
    const dt = Math.min(64, last ? now - last : 16);
    last = now;
    let any = false;
    for (const p of players) if (p.active) { p.tick(dt); any = true; }
    raf = any ? requestAnimationFrame(frame) : 0;
    if (!raf) last = 0;
  }
  function wake() { if (!raf && players.some((p) => p.active)) raf = requestAnimationFrame(frame); }
  document.addEventListener("visibilitychange", wake);
  mq.addEventListener ? mq.addEventListener("change", wake) : mq.addListener(wake);
  document.addEventListener("motionchange", wake);

  // mount() is idempotent: a second call while the manifest is still loading gets the same promise
  function mount(el, src, opts = {}) {
    if (typeof el === "string") el = document.querySelector(el);
    if (!el) return Promise.resolve(null);
    if (!el.__rigP) el.__rigP = mountNow(el, src, opts);
    return el.__rigP;
  }
  async function mountNow(el, src, opts) {
    src = src || el.dataset.rig;
    const man = await loadManifest(src);
    let base = opts.base || el.dataset.rigBase;
    if (base == null) base = typeof src === "string" && !src.startsWith("#") ? src.replace(/[^/]*$/, "") : "";
    if (base && !base.endsWith("/")) base += "/";
    const p = new Player(el, man, base);
    el.__rig = p;
    players.push(p);
    wake();
    return p;
  }

  function chorus({ frame = "sing", ms = 2400, group = null, stagger = 0 } = {}) {
    const cast = players.filter((p) => !group || p.group === group);
    cast.forEach((p, i) => p.play([{ at: i * stagger, frame: p.has(frame) ? frame : "smile", for: ms }]));
    document.dispatchEvent(new CustomEvent("rig:chorus", { detail: { frame, ms, group, count: cast.length } }));
    return cast.length;
  }

  const auto = () => document.querySelectorAll("[data-rig]").forEach((el) =>
    mount(el).catch((e) => console.warn("[rig-player]", e.message)));
  window.RigPlayer = { mount, chorus, players, reduced };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", auto); else auto();
})();
