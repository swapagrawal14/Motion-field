/* Chain Reaction · a three-beat cartoon short on MFScene (assets/scene.js).
 * Beat 1: kid jumps, stomps the tube, paste ribbons onto the brush.
 * Beat 2: hen lays an egg that arcs into the pan and fries sunny side up.
 * Beat 3: the limb-rig dentist walks in, double-takes, points at the kid and lifts the brush.
 * Raster only (NO SVG). The dentist's poses and the held brush are pure functions of scene time,
 * so tap-replay, scroll scrub and reduced motion (end state) all show the same frames.
 * Motion Field, crafted by Dr. Swapnil Agrawal, BDS.
 */
(function () {
  "use strict";
  var $ = function (s) { return document.querySelector(s); };
  var stage = $("#stage"), held = $("#held"), card = $("#card"), reel = $("#reel");
  var mqMobile = matchMedia("(max-width: 640px)");
  var DOC_URL = "../../assets/rigs/doc-parts/manifest.json";

  // ---------------------------------------------------------------- layouts (% of the stage)
  // Desktop: one long counter (16:9). Mobile: a wall shelf above the counter (3:4).
  var LAYOUTS = {
    wide: {
      ratio: 16 / 9,
      kid: { at: [7.5, 77], w: 12 }, kidLand: [21.5, 61.2], jumpH: 26,
      tube: { at: [27, 77.5], w: 28 },
      dish: { at: [52, 77.5], w: 11 },
      brush: { at: [55, 71], w: 18 },
      ribbon: { path: [[40.3, 68.6], [44, 58], [47, 64.4]], size: [1.45, 1.55], pile: [0.07, 0], count: 40 },
      hen: { at: [68.5, 77], w: 13.5 }, egg: { at: [72.7, 76.1], w: 2.16 }, eggH: 12, eggMs: 640,
      pan: { at: [88, 74], w: 24 }, panIn: [83.4, 67.8], fried: { at: [83.4, 67.2], w: 10 },
      doc: { y: 75.5, w: 26, from: -16 },
      grab: { upperArmL: -26, forearmL: -6, head: 8, root: 3 }, grabArc: 3, grabSpin: 0,
      point: { upperArmR: 86, forearmR: 4, head: -10, root: -2 },
      docX: "auto",
    },
    tall: {
      ratio: 3 / 4,
      kid: { at: [11, 43.2], w: 17 }, kidLand: [27, 34.6], jumpH: 14,
      tube: { at: [36, 43.4], w: 36 },
      dish: { at: [72, 43.4], w: 16 },
      brush: { at: [74, 39.5], w: 24 },
      ribbon: { path: [[53.2, 38.6], [58.6, 30.5], [64.3, 35.5]], size: [2.9, 3.1], pile: [0.065, 0], count: 40 },
      hen: { at: [20, 86], w: 19 }, egg: { at: [25.9, 85.5], w: 3 }, eggH: 30, eggMs: 900,
      pan: { at: [88, 85.5], w: 30 }, panIn: [82.3, 82.6], fried: { at: [82.3, 81.8], w: 11.5 },
      doc: { y: 88, w: 36, from: -24 },
      grab: { upperArmL: -150, forearmL: -16, head: -8, root: 0 }, grabArc: 10, grabSpin: 360,
      point: { upperArmR: 135, forearmR: 8, head: -12, root: -2 },
      docX: 55,
    },
  };

  // ---------------------------------------------------------------- dentist choreography (beat-3 local ms)
  var WALK = 2000;                  // walk-in duration
  var REST = {};
  var RAISE = { upperArmL: -168, forearmL: -4, upperArmR: 28, forearmR: -100, head: -8, root: -3, rootY: -3 };
  var WALK_A = { thighR: 10, shinR: -4, thighL: 4, shinL: -14, upperArmR: -14, forearmR: -6, upperArmL: -14, forearmL: -6, root: 1.5, head: -2 };
  var WALK_B = { thighR: -4, shinR: 14, thighL: -10, shinL: 4, upperArmR: 14, forearmR: 6, upperArmL: 14, forearmL: 6, root: -1.5, head: 2 };
  var G0 = 2150, G1 = 2400;         // brush hand-off window (after the walk)
  function keys(L) {
    var grabDip = Object.assign({}, L.grab, { rootY: 5 });
    return [
      [0, REST], [300, { head: 12, root: 2.5 }, "inOut"], [480, { head: 3, root: 1 }, "inOut"], [650, { head: 14, root: 3 }, "outBack"],
      [1000, L.point, "outBack"], [1300, Object.assign({}, L.point, { forearmR: L.point.forearmR - 10 }), "inOut"],
      [1550, L.point, "inOut"], [1800, { head: 4 }, "inOut"], [G0, L.grab, "outCubic"], [2450, grabDip, "outCubic"],
      [2950, RAISE, "outBack"], [3400, Object.assign({}, RAISE, { rootY: -1 }), "inOut"],
    ];
  }
  var BEAT3 = 3400 + 1000;
  var EASE = {
    inOut: function (t) { return 0.5 - 0.5 * Math.cos(Math.PI * t); },
    outCubic: function (t) { return 1 - Math.pow(1 - t, 3); },
    outBack: function (t) { var c = 1.70158, u = t - 1; return 1 + (c + 1) * u * u * u + c * u * u; },
  };
  var PARTS = ["head", "upperArmR", "forearmR", "upperArmL", "forearmL", "thighR", "shinR", "thighL", "shinL", "root", "rootX", "rootY"];
  function full(m) { var o = {}; PARTS.forEach(function (k) { o[k] = (m && m[k]) || 0; }); return o; }
  function poseAt(K, b) {
    if (b <= K[0][0]) return full(K[0][1]);
    for (var i = 1; i < K.length; i++) {
      if (b <= K[i][0]) {
        var a = full(K[i - 1][1]), z = full(K[i][1]), p = (b - K[i - 1][0]) / (K[i][0] - K[i - 1][0]);
        var e = (EASE[K[i][2]] || EASE.inOut)(p), o = {};
        PARTS.forEach(function (k) { o[k] = a[k] + (z[k] - a[k]) * e; });
        return o;
      }
    }
    return full(K[K.length - 1][1]);
  }

  // ---------------------------------------------------------------- helpers
  // a smooth parabola through [start, apex, end] (quadratic Bezier sampled), so the paste flies in a real arc
  function curve(p3) {
    var a = p3[0], m = p3[1], b = p3[2], c = [2 * m[0] - (a[0] + b[0]) / 2, 2 * m[1] - (a[1] + b[1]) / 2], out = [];
    for (var i = 0; i <= 14; i++) {
      var t = i / 14, u = 1 - t;
      out.push([u * u * a[0] + 2 * u * t * c[0] + t * t * b[0], u * u * a[1] + 2 * u * t * c[1] + t * t * b[1]]);
    }
    return out;
  }
  function apply(M, x, y) { return [M[0] * x + M[2] * y + M[4], M[1] * x + M[3] * y + M[5]]; }
  var HAND = [37, 232], FACE = [86, 140];        // forearm-part px of the palm, head-part px of the smile
  var GRIP = [0.80, 0.605];                       // grip point on brush-paste.webp (fraction of its box)

  var scene = null, rig = null, man = null, L = null, K = null, T = {}, building = false;

  // where the doc's hand is, in % of the stage, for a pose and a doc position
  function handPct(map, dx, dy, part, pt) {
    var M = rig.world(map)[part || "forearmL"], p = apply(M, (pt || HAND)[0], (pt || HAND)[1]);
    var ww = L.doc.w, wh = ww * man.h / man.w;            // in % of stage width
    var left = dx - ww / 2, topW = dy / L.ratio - 0.991 * wh;   // top in % of width (H = W / ratio)
    var hx = left + p[0] / man.w * ww, hyW = topW + p[1] / man.w * ww;
    return [hx, hyW * L.ratio];                           // y back to % of height
  }
  function brushGripRest() {
    var b = L.brush, hPct = b.w * 199 / 640 * L.ratio;   // brush-paste height in % of stage height
    return [b.at[0] + (GRIP[0] - 0.5) * b.w, b.at[1] - (0.905 - GRIP[1]) * hPct];
  }

  function build() {
    L = LAYOUTS[mqMobile.matches ? "tall" : "wide"];
    K = keys(L);
    var rest = brushGripRest();
    var docX = L.docX;
    if (docX === "auto") { var h0 = handPct(full(L.grab), 0, L.doc.y); docX = rest[0] - h0[0]; }
    L._docX = docX;
    var raiseHand = handPct(full(RAISE), docX, L.doc.y), face = handPct(full(RAISE), docX, L.doc.y, "head", FACE);
    var R = L.ribbon, rp = curve(R.path), land = rp[rp.length - 1];
    var bristles = [land[0] + R.pile[0] * 20, land[1] - 2.5];
    held.style.width = L.brush.w + "%";

    var tl = [
      { do: "wait", ms: 450, label: "open" },
      // ---- beat 1: the stomp
      { actor: "kid", do: "frame", id: "crouch", label: "b1" },
      { actor: "kid", do: "squash", amount: 0.16, hold: true, ms: 320, with: "prev" },
      { do: "wait", ms: 120 },
      { actor: "kid", do: "frame", id: "launch" },
      { actor: "kid", do: "squash", amount: -0.16, ms: 300, with: "prev" },
      { actor: "kid", do: "arc", to: L.kidLand, height: L.jumpH, ms: 560, ease: "linear", label: "jump", sfx: "boing", with: "prev", delay: 60 },
      { actor: "kid", do: "frame", id: "air", with: "jump", delay: 110 },
      { actor: "kid", do: "frame", id: "stomp", after: "jump", label: "stomp", sfx: "thud" },
      { actor: "kid", do: "squash", amount: 0.3, ms: 360, with: "stomp" },
      { actor: "tube", do: "squash", amount: 0.16, ms: 260, with: "stomp" },
      { actor: "tube", do: "squeeze", from: "left", amount: 0.42, reach: 0.68, ms: 950, ease: "out", with: "stomp", label: "sq", sfx: "squish" },
      { do: "fx", sprite: "dust", at: [L.kidLand[0], L.kidLand[1] + 1], emit: "burst", count: 6, spread: 80, dir: -90, speed: [10, 20], gravity: 20, size: [4, 7], life: 650, layer: "back", with: "stomp" },
      { do: "fx", sprite: "impact", at: [L.kidLand[0] - 4, L.kidLand[1] - 4], emit: "burst", count: 1, speed: 0, gravity: 0, size: L.kid.w * 0.9, life: 300, with: "stomp" },
      { do: "shake", px: 5, ms: 260, with: "stomp" },
      { do: "fx", sprite: "media/paste-seg.webp", emit: "stream", count: R.count, ms: 760, with: "sq", delay: 120, path: rp, pathMs: 480,
        stick: true, pile: R.pile, orient: true, pop: false, size: R.size, layer: "front", label: "ribbon", clear: 1300 },
      { actor: "kid", do: "frame", id: "squash", with: "stomp", delay: 170 },
      { actor: "kid", do: "frame", id: "recover", with: "stomp", delay: 520 },
      { actor: "kid", do: "arc", to: L.kid.at, height: L.jumpH * 0.45, ms: 460, with: "stomp", delay: 760 },
      { actor: "kid", do: "frame", id: "neutral", with: "stomp", delay: 1220 },
      { actor: "kid", do: "squash", amount: 0.18, ms: 320, with: "prev" },
      { actor: "brushP", do: "show", with: "ribbon", delay: 1240, label: "pasted", sfx: "ding" },
      { actor: "brush", do: "hide", with: "pasted" },
      { actor: "brushP", do: "squash", amount: -0.1, ms: 360, with: "pasted" },
      { do: "fx", sprite: "sparkle-sheet", at: bristles, emit: "burst", count: 6, spread: 150, dir: -90, speed: [8, 18], gravity: -4, size: [1.4, 2.4], life: 900, with: "pasted" },
      // ---- beat 2: breakfast, direct
      { actor: "hen", do: "play", seq: "lay-egg", end: "proud", label: "lay", after: "pasted", delay: 520 },
      { actor: "hen", do: "squash", amount: 0.12, hold: true, ms: 300, with: "lay", delay: 100 },
      { actor: "hen", do: "shake", px: 2, ms: 300, with: "lay", delay: 120 },
      { actor: "hen", do: "squash", amount: -0.12, ms: 380, with: "lay", delay: 420, sfx: "pop" },
      { actor: "egg", do: "show", with: "lay", delay: 420 },
      { actor: "egg", do: "squash", amount: 0.22, ms: 260, with: "lay", delay: 900 },
      { actor: "egg", do: "arc", to: L.panIn, height: L.eggH, ms: L.eggMs, spin: 540, ease: "linear", with: "lay", delay: 1060, label: "fly", sfx: "whoosh" },
      { actor: "egg", do: "hide", after: "fly", label: "crack", sfx: "crack" },
      { do: "fx", sprite: "shell-sheet", at: [L.panIn[0], L.panIn[1] - 1.5], emit: "burst", count: 7, spread: 130, dir: -90, speed: [18, 34], gravity: 220, size: [L.fried.w * 0.22, L.fried.w * 0.32], spin: [120, 360], life: 900, with: "crack" },
      { do: "fx", sprite: "yolk", at: L.fried.at, emit: "burst", count: 1, speed: 0, gravity: 0, size: L.fried.w * 1.15, life: 260, with: "crack" },
      { actor: "fried", do: "spawn", at: L.fried.at, ms: 280, with: "crack" },
      { actor: "fried", do: "squash", amount: 0.22, ms: 420, with: "crack", delay: 200 },
      { actor: "pan", do: "shake", px: 3, ms: 220, with: "crack" },
      { do: "sfx", name: "sizzle", with: "crack", delay: 150 },
      { do: "fx", sprite: "steam", at: [L.fried.at[0], L.fried.at[1] - 3], emit: "stream", count: 9, ms: 1500, dir: -90, spread: 30, speed: [5, 9], gravity: -4, size: [L.fried.w * 0.32, L.fried.w * 0.48], grow: 0.5, life: 1200, layer: "front", with: "crack", delay: 120 },
      { do: "fx", sprite: "sparkle-sheet", at: [L.fried.at[0], L.fried.at[1] - 2], emit: "stream", count: 8, ms: 900, spread: 160, dir: -90, speed: [8, 16], gravity: -2, size: [1.2, 2.2], life: 800, with: "crack", delay: 200 },
      // ---- beat 3: doctor's orders (poses run in onFrame from the "doc" label)
      { actor: "doc", do: "move", to: [docX, L.doc.y], ms: WALK, ease: "out", after: "crack", delay: 700, label: "doc" },
      { actor: "kid", do: "frame", id: "recover", with: "doc", delay: WALK + 1050 },
      { actor: "kid", do: "squash", amount: -0.14, ms: 320, with: "prev" },
      { actor: "brushP", do: "hide", with: "doc", delay: WALK + (L === LAYOUTS.tall ? G0 - 300 : G0), label: "handoff" },
      { actor: "hen", do: "frame", id: "proud", with: "doc", delay: WALK + 2950 },
      { do: "fx", sprite: "sparkle-sheet", at: raiseHand, emit: "stream", count: 12, ms: 900, spread: 200, dir: -90, speed: [8, 18], gravity: -3, size: [1.6, 2.8], life: 1000, with: "doc", delay: WALK + 2900, sfx: "ding" },
      { do: "fx", sprite: "sparkle", at: face, emit: "burst", count: 1, speed: 0, gravity: 0, size: 2.6, life: 520, with: "doc", delay: WALK + 3150 },
      { do: "wait", ms: WALK + BEAT3, with: "doc", label: "end" },
    ];

    scene = MFScene.create(stage, {
      seed: 14,
      triggers: ["inview", "tap", "scroll"],
      scroll: { el: "#track", start: 0, end: 1 },
      actors: {
        tube: { el: "#tube", at: L.tube.at, w: L.tube.w, anchor: [0.5, 0.88], z: 14 },
        dish: { el: "#dish", at: L.dish.at, w: L.dish.w, anchor: [0.5, 0.926], z: 11 },
        brush: { el: "#brush", at: L.brush.at, w: L.brush.w, anchor: [0.5, 0.87], z: 12 },
        brushP: { el: "#brushP", at: L.brush.at, w: L.brush.w, anchor: [0.5, 0.905], z: 12, hidden: true },
        pan: { el: "#pan", at: L.pan.at, w: L.pan.w, anchor: [0.5, 0.91], z: 15 },
        fried: { el: "#fried", at: L.fried.at, w: L.fried.w, anchor: [0.5, 0.5], z: 16, hidden: true },
        egg: { el: "#egg", at: L.egg.at, w: L.egg.w, anchor: [0.5, 1], z: 17, hidden: true },
        hen: { el: "#hen", at: L.hen.at, w: L.hen.w, anchor: [0.5, 0.96], z: 18 },
        kid: { el: "#kid", at: L.kid.at, w: L.kid.w, anchor: [0.5, 0.96], z: 20 },
        doc: { el: "#doc", at: [L.doc.from, L.doc.y], w: L.doc.w, anchor: [0.5, 0.991], z: 9 },
      },
      timeline: tl,
    });
    var seek0 = scene.seek.bind(scene);                    // keep the doc in sync on programmatic seeks too
    scene.seek = function (t) { seek0(t); render(scene.t); return scene; };
    window.__chain = { scene: scene, layout: L, render: render, labels: function () { return T; } };
    var fired = (window.__fired = { steps: new Set(), ends: 0, lands: 0, total: 0 });
    scene.on("step", function (d) { fired.steps.add(d.index); });
    scene.on("end", function () { fired.ends++; });
    scene.on("frame", function (d) { render(d.t); });
    return scene.ready.then(function () {
      fired.total = scene.steps.length;
      T = {};
      scene.steps.forEach(function (r) { if (r.label) T[r.label] = r.t0; });
      render(scene.t);
    });
  }

  // ---------------------------------------------------------------- per-frame: doc pose, held brush, captions
  var lastCard = "";
  function render(t) {
    if (!scene || !scene.steps || T.doc == null) return;
    var td = t - T.doc, st = scene.stateAt(t).actors.doc;
    var map;
    if (td < WALK) {
      var b0 = full(REST), dist = st.x - L.doc.from, ph = dist / (L.doc.w * 0.16) * Math.PI;
      var amp = td < 0 ? 0 : Math.min(1, (WALK - td) / 260), mix = 0.5 + 0.5 * Math.sin(ph), A = full(WALK_A), B = full(WALK_B);
      map = {};
      PARTS.forEach(function (k) { map[k] = b0[k] + amp * (A[k] + (B[k] - A[k]) * mix); });
      map.rootY = -6 * amp * Math.abs(Math.cos(ph));
      map.root += amp * 3;                                   // lean into the walk
    } else map = poseAt(K, td - WALK);
    rig.pose(map, 0);

    // the brush: in the scene until the hand-off, then in the doc's hand
    var tb = td - WALK, g0 = L === LAYOUTS.tall ? G0 - 300 : G0;
    if (tb >= g0) {
      var hand = handPct(map, st.x, st.y), rest = brushGripRest(), p = Math.min(1, (tb - g0) / (G1 - g0));
      var e = L === LAYOUTS.tall ? p * p : EASE.inOut(p);
      var x = rest[0] + (hand[0] - rest[0]) * e, y = rest[1] + (hand[1] - rest[1]) * e - L.grabArc * 4 * p * (1 - p);
      var rot = L.grabSpin * EASE.outCubic(p);
      var W = stage.clientWidth, H = stage.clientHeight, bw = held.offsetWidth, bh = held.offsetHeight;
      held.style.transform = "translate(" + (x / 100 * W - GRIP[0] * bw).toFixed(1) + "px," + (y / 100 * H - GRIP[1] * bh).toFixed(1) + "px) rotate(" + rot.toFixed(1) + "deg)";
      held.style.transformOrigin = (GRIP[0] * 100) + "% " + (GRIP[1] * 100) + "%";
      held.style.visibility = "visible";
    } else held.style.visibility = "hidden";

    var c = t < T.lay ? "<b>1</b>The stomp" : t < T.doc ? "<b>2</b>Breakfast, direct" : t < T.doc + WALK + 3100 ? "<b>3</b>Doctor's orders" : "<b>The end</b>Brush after breakfast";
    if (c !== lastCard) { card.innerHTML = c; lastCard = c; }
    reel.style.transform = "scaleX(" + (scene.duration ? t / scene.duration : 0).toFixed(4) + ")";
  }

  // ---------------------------------------------------------------- boot
  function boot() {
    rig = MFLimb.mount($("#doc"), DOC_URL);
    rig.ready.then(function () { man = rig.manifest; return build(); }).catch(function (e) { console.error("[chain]", e); });
    $("#replay").addEventListener("click", function () { if (scene) { scene._scrollHold = true; scene.replay(); } });
    var snd = $("#sound");
    snd.addEventListener("click", function () {
      var on = MFScene.sound(!MFScene.sound());
      snd.setAttribute("aria-pressed", String(on)); snd.textContent = on ? "Sound on" : "Sound off";
    });
    var onBp = function () {
      if (!scene || building) return;
      building = true;
      scene.destroy();
      stage.querySelectorAll(".mfs-warp, .mfs-back, .mfs-front").forEach(function (n) { n.remove(); });
      build().then(function () { building = false; if (MFScene.reduced && MFScene.reduced()) scene.seek(scene.duration); render(scene.t); });
    };
    mqMobile.addEventListener ? mqMobile.addEventListener("change", onBp) : mqMobile.addListener(onBp);
    matchMedia("(prefers-reduced-motion: reduce)").addEventListener("change", function () { setTimeout(function () { if (scene) render(scene.t); }, 50); });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
