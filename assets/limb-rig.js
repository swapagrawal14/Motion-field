/* Motion Field - limb rig player (rigs built by `python3 tools/limb_rig.py build`).
 * Raster only: every part is a WebP drawn by an image model; this file just rotates/translates them on a <canvas>.
 *
 *   <div data-limb-rig="assets/rigs/doc-parts/manifest.json" data-limb-action="wave"></div>
 *   <script src="assets/limb-rig.js"></script>          // auto-mounts every [data-limb-rig]
 *
 *   const rig = MFLimb.mount(el, "assets/rigs/doc-parts/manifest.json");
 *   await rig.ready;
 *   await rig.pose({ upperArmR: 100, forearmR: 60, head: -6 }, 450, "outBack"); // degrees on top of each part's rest
 *   rig.wave(); rig.walk(); rig.nod(); rig.point(); rig.idle(); rig.stop();
 *
 * Angles: positive = clockwise on screen. R/L are the character's right/left (R is on the viewer's left).
 * Extra pose keys: rootX / rootY (px in rig space), root (deg, whole body about the hip pivot).
 * The maths mirrors world() in tools/limb_rig.py: M(part) = M(parent) * T(at) * R(rest+angle) * T(-pivot).
 * prefers-reduced-motion: no tweening, helpers snap to one key pose. Pauses offscreen and in hidden tabs.
 */
(function (root) {
  "use strict";
  if (root.MFLimb) return;

  var EASE = {
    linear: function (t) { return t; },
    inOut: function (t) { return 0.5 - 0.5 * Math.cos(Math.PI * t); },
    outCubic: function (t) { return 1 - Math.pow(1 - t, 3); },
    inOutCubic: function (t) { return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; },
    outBack: function (t) { var c = 1.70158, u = t - 1; return 1 + (c + 1) * u * u * u + c * u * u; }
  };
  var ROOT_KEYS = { rootX: 1, rootY: 1, root: 1 };

  function mul(a, b) {
    return [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
      a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]];
  }
  function T(x, y) { return [1, 0, 0, 1, x, y]; }
  function R(deg) { var r = deg * Math.PI / 180, c = Math.cos(r), s = Math.sin(r); return [c, s, -s, c, 0, 0]; }

  /** World matrices for every part (same as limb_rig.py world()). */
  function world(man, ang) {
    var parts = man.parts, out = {};
    function go(n) {
      if (out[n]) return out[n];
      var p = parts[n], a = (p.rest || 0) + (ang[n] || 0), base;
      if (p.parent) base = mul(go(p.parent), T(p.at[0], p.at[1]));
      else { base = T(man.rootAt[0] + (ang.rootX || 0), man.rootAt[1] + (ang.rootY || 0)); a += ang.root || 0; }
      return (out[n] = mul(mul(base, R(a)), T(-p.pivot[0], -p.pivot[1])));
    }
    for (var n in parts) go(n);
    return out;
  }

  function reducedMotion() {
    return !!(root.matchMedia && root.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  function mount(el, url, opts) {
    if (typeof el === "string") el = document.querySelector(el);
    if (el.mfLimb) return el.mfLimb;
    opts = opts || {};
    var canvas = document.createElement("canvas");
    canvas.style.cssText = "display:block;width:100%;height:auto;max-width:100%;";
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", el.getAttribute("aria-label") || "animated character");
    el.appendChild(canvas);
    var ctx = canvas.getContext("2d");
    var man = null, imgs = {}, order = [];
    var cur = {}, tween = null, clock = 0, last = 0, raf = 0;
    var visible = true, pageVisible = !document.hidden, token = 0;
    var rm = reducedMotion();

    function now() { return clock; }
    function running() { return visible && pageVisible; }

    function size() {
      if (!man) return;
      var dpr = Math.min(root.devicePixelRatio || 1, 2);
      var cssW = el.clientWidth || man.w;
      var w = Math.round(cssW * dpr), h = Math.round(cssW * man.h / man.w * dpr);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      draw();
    }

    function draw() {
      if (!man) return;
      var k = canvas.width / man.w, M = world(man, cur);
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.imageSmoothingQuality = "high";
      for (var i = 0; i < order.length; i++) {
        var n = order[i], m = M[n];
        if (!imgs[n]) continue;                       // a resize can land before the parts finish loading
        ctx.setTransform(m[0] * k, m[1] * k, m[2] * k, m[3] * k, m[4] * k, m[5] * k);
        ctx.drawImage(imgs[n], 0, 0);
      }
      ctx.setTransform(1, 0, 0, 1, 0, 0);
    }

    function step(ts) {
      raf = 0;
      if (!running()) { last = 0; return; }
      if (last) clock += Math.min(ts - last, 50); // clamp so a stalled tab doesn't jump
      last = ts;
      if (tween) {
        var t = tween.ms > 0 ? Math.min(1, (clock - tween.t0) / tween.ms) : 1, e = tween.ease(t);
        for (var key in tween.to) cur[key] = tween.from[key] + (tween.to[key] - tween.from[key]) * e;
        draw();
        if (t >= 1) { var done = tween.resolve; tween = null; done(); }
      }
      if (tween) kick();
    }
    function kick() { if (!raf && running() && tween) raf = requestAnimationFrame(step); }

    function finishTween() { if (tween) { var r = tween.resolve; tween = null; r(); } }

    /** Tween to `map` (degrees per part, plus rootX/rootY/root) over ms. Parts not named keep their angle. */
    function pose(map, ms, ease) {
      return ready.then(function () {
        finishTween();
        var to = {}, from = {};
        for (var key in map) {
          if (!(key in man.parts) && !ROOT_KEYS[key]) continue;
          to[key] = +map[key] || 0; from[key] = cur[key] || 0;
        }
        if (rm || !ms) { for (key in to) cur[key] = to[key]; draw(); return; }
        return new Promise(function (res) {
          tween = { from: from, to: to, t0: now(), ms: ms, ease: EASE[ease] || (typeof ease === "function" ? ease : EASE.inOut), resolve: res };
          kick();
        });
      });
    }

    function restMap() {
      var m = { rootX: 0, rootY: 0, root: 0 };
      for (var n in man.parts) m[n] = 0;
      return m;
    }

    // ---- helpers: each cancels the previous loop; resolve when finished (looping ones on stop()) ----
    function seq(fn) {
      var my = ++token;
      var alive = function () { return my === token; };
      return ready.then(function () { return fn(alive); });
    }
    function loop(alive, frames) { // frames: [[map, ms, ease], ...] repeated until stop()
      var i = 0;
      function next() {
        if (!alive()) return;
        var f = frames[i++ % frames.length];
        return pose(f[0], f[1], f[2]).then(next);
      }
      return next();
    }

    var api = {
      el: el, canvas: canvas, ready: null, world: function (a) { return world(man, a || cur); },
      get angles() { var o = {}; for (var k in cur) o[k] = cur[k]; return o; },
      get manifest() { return man; },
      pose: pose,
      rest: function (ms) { token++; return pose(restMap(), ms == null ? 400 : ms, "inOut"); },
      stop: function () { token++; finishTween(); return api.rest(300); },
      wave: function (o) {
        o = o || {};
        var times = o.times || 3, up = { upperArmR: 100, forearmR: 60, head: -6, upperArmL: 0, forearmL: 0 };
        return seq(function (alive) {
          up = Object.assign(restMap(), up);
          if (rm) return pose(up, 0);
          var p = pose(up, 420, "outBack");
          for (var i = 0; i < times; i++) {
            p = p.then(function () { if (alive()) return pose({ forearmR: 28 }, 230, "inOut"); })
                 .then(function () { if (alive()) return pose({ forearmR: 64 }, 230, "inOut"); });
          }
          return p.then(function () { if (alive() && !o.hold) return pose(restMap(), 450, "inOutCubic"); });
        });
      },
      walk: function (o) { // front-view walk-in-place: small leg swings, knee bend, bob, counter arm swing
        o = o || {};
        var ms = o.stepMs || 320;
        var A = { thighR: 10, shinR: -4, thighL: 4, shinL: -14, upperArmR: -14, forearmR: -6, upperArmL: -14, forearmL: -6, rootY: 0, root: 1.5, head: -2 };
        var B = { thighR: -4, shinR: 14, thighL: -10, shinL: 4, upperArmR: 14, forearmR: 6, upperArmL: 14, forearmL: 6, rootY: 0, root: -1.5, head: 2 };
        var mid = { rootY: -6 };
        return seq(function (alive) {
          if (rm) return pose(A, 0);
          return loop(alive, [[A, ms, "inOut"], [mid, ms * 0.35, "outCubic"], [B, ms, "inOut"], [mid, ms * 0.35, "outCubic"]]);
        });
      },
      nod: function (o) {
        o = o || {};
        return seq(function (alive) {
          if (rm) return pose({ head: 0 }, 0);
          var p = Promise.resolve();
          [12, -4, 9, 0].forEach(function (d, i) {
            p = p.then(function () { if (alive()) return pose({ head: d, rootY: i % 2 ? 0 : 2 }, 200, "inOut"); });
          });
          return p;
        });
      },
      point: function (o) {
        o = o || {};
        var left = o.side !== "right"; // default: character's LEFT arm points to the viewer's right
        var m = left ? { upperArmL: -88, forearmL: -6, head: 8, upperArmR: 0, forearmR: 0 }
                     : { upperArmR: 88, forearmR: 6, head: -8, upperArmL: 0, forearmL: 0 };
        return seq(function () { return pose(Object.assign(restMap(), m), rm ? 0 : 480, "outBack"); });
      },
      idle: function () { // breathing sway
        return seq(function (alive) {
          if (rm) return pose(restMap(), 0);
          return loop(alive, [
            [{ rootY: -2, head: 2.5, upperArmR: 3, upperArmL: -3, root: 0.6 }, 1300, "inOut"],
            [{ rootY: 0, head: -2, upperArmR: 0, upperArmL: 0, root: -0.6 }, 1300, "inOut"]]);
        });
      },
      destroy: function () {
        token++; finishTween(); if (raf) cancelAnimationFrame(raf);
        if (io) io.disconnect(); if (ro) ro.disconnect();
        document.removeEventListener("visibilitychange", onVis);
        canvas.remove(); delete el.mfLimb;
      }
    };

    var base = new URL(url, document.baseURI);
    var ready = fetch(base.href).then(function (r) {
      if (!r.ok) throw new Error("limb-rig: " + r.status + " " + base.href);
      return r.json();
    }).then(function (m) {
      man = m;
      order = Object.keys(m.parts).sort(function (a, b) { return m.parts[a].z - m.parts[b].z; });
      var cache = {};
      return Promise.all(order.map(function (n) {
        var src = new URL(m.parts[n].src, base).href;
        if (!cache[src]) cache[src] = new Promise(function (res, rej) {
          var im = new Image(); im.decoding = "async";
          im.onload = function () { res(im); }; im.onerror = function () { rej(new Error("limb-rig: cannot load " + src)); };
          im.src = src;
        });
        return cache[src].then(function (im) { imgs[n] = im; });
      }));
    }).then(function () {
      cur = restMap(); size(); el.classList.add("is-ready"); return api;
    });
    api.ready = ready;

    var io = null, ro = null;
    if ("IntersectionObserver" in root) {
      io = new IntersectionObserver(function (es) { visible = es[es.length - 1].isIntersecting; last = 0; kick(); });
      io.observe(el);
    }
    if ("ResizeObserver" in root) { ro = new ResizeObserver(size); ro.observe(el); }
    function onVis() { pageVisible = !document.hidden; last = 0; kick(); }
    document.addEventListener("visibilitychange", onVis);
    if (root.matchMedia) {
      var mq = root.matchMedia("(prefers-reduced-motion: reduce)");
      var onRm = function () { rm = mq.matches; };
      if (mq.addEventListener) mq.addEventListener("change", onRm);
    }

    el.mfLimb = api;
    return api;
  }

  function autoMount(scope) {
    var els = (scope || document).querySelectorAll("[data-limb-rig]");
    Array.prototype.forEach.call(els, function (el) {
      if (el.mfLimb) return;
      var rig = mount(el, el.getAttribute("data-limb-rig"));
      var act = el.getAttribute("data-limb-action");
      if (act && typeof rig[act] === "function") rig.ready.then(function () { rig[act](); });
    });
  }

  root.MFLimb = { mount: mount, world: world, ease: EASE, autoMount: autoMount, version: 2 };
  // mount what is already parsed (script at the end of <body>), then anything added before DOMContentLoaded
  autoMount();
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { autoMount(); });
})(window);
