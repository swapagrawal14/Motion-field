/* Motion Field · stroke-reveal.js — a generated raster brush stroke paints itself along its own path.
   No SVG: the line is a keyed WebP from an image model, the order it draws in is a grayscale reveal map
   made by tools/stroke_map.py (0 = start, 255 = end). Vanilla, ~1.5 KB gz.

   const line = await MFStroke.mount(canvas, { src: "art/stroke.webp", map: "art/stroke.map.png",
                                               color: "#3fdcff", soft: 0.04 });
   line.set(0.42);            // draw 42 % of the line (0..1), call on scroll / in rAF
   line.head(0.42);           // -> [x, y] as 0..1 of the canvas box: where the brush tip is
   line.width, line.height    // natural pixel size (set the box's aspect-ratio from these)

   color: optional tint (the stroke's alpha is kept, its RGB replaced); omit to keep the painted colour.
   soft:  width of the feathered leading edge, as a fraction of the line (default 0.04).
   Pages must be served over http(s) (canvas pixel reads are blocked on file://). */
(function () {
  "use strict";
  const load = (src) => new Promise((res, rej) => {
    const im = new Image();
    im.decoding = "async"; im.crossOrigin = "anonymous";
    im.onload = () => res(im); im.onerror = () => rej(new Error("stroke-reveal: cannot load " + src));
    im.src = src;
  });
  const pixels = (im) => {
    const c = document.createElement("canvas");
    c.width = im.naturalWidth; c.height = im.naturalHeight;
    const x = c.getContext("2d", { willReadFrequently: true });
    x.drawImage(im, 0, 0);
    return x.getImageData(0, 0, c.width, c.height).data;
  };
  const hex = (h) => {
    const m = /^#?([0-9a-f]{6})$/i.exec(String(h || "").trim());
    if (!m) return null;
    const n = parseInt(m[1], 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  };

  async function mount(canvas, opts) {
    const o = Object.assign({ soft: 0.04 }, opts);
    const [im, mp] = await Promise.all([load(o.src), load(o.map)]);
    const W = im.naturalWidth, H = im.naturalHeight;
    canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext("2d");
    const S = pixels(im), M = pixels(mp);
    const tint = hex(o.color);

    // only stroke pixels are touched per frame
    const idx = [], val = [];
    const sx = new Float64Array(256), sy = new Float64Array(256), sn = new Float64Array(256);
    for (let i = 0, p = 0; i < S.length; i += 4, p++) {
      if (S[i + 3] < 4) continue;
      const v = M[i] / 255;
      idx.push(i); val.push(v);
      if (S[i + 3] > 160) { const b = M[i]; sx[b] += p % W; sy[b] += (p / W) | 0; sn[b]++; }
    }
    const I = Uint32Array.from(idx), V = Float32Array.from(val);
    const out = ctx.createImageData(W, H), D = out.data;
    for (let k = 0; k < I.length; k++) {
      const i = I[k];
      if (tint) { D[i] = tint[0]; D[i + 1] = tint[1]; D[i + 2] = tint[2]; }
      else { D[i] = S[i]; D[i + 1] = S[i + 1]; D[i + 2] = S[i + 2]; }
    }
    // brush-tip centroid for every map level, gaps filled from the nearest level
    const tip = [];
    for (let b = 0; b < 256; b++) tip.push(sn[b] ? [sx[b] / sn[b] / W, sy[b] / sn[b] / H] : null);
    for (let b = 0; b < 256; b++) if (!tip[b]) {
      for (let r = 1; r < 256; r++) {
        const a = tip[b - r] || tip[b + r];
        if (a) { tip[b] = a; break; }
      }
    }

    let last = -1;
    const api = {
      width: W, height: H,
      set(p) {
        p = Math.min(1, Math.max(0, +p || 0));
        if (Math.abs(p - last) < 0.0005) return;
        last = p;
        const soft = o.soft, edge = p * (1 + soft);
        for (let k = 0; k < I.length; k++) {
          let t = (edge - V[k]) / soft;
          t = t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t);
          D[I[k] + 3] = S[I[k] + 3] * t;
        }
        ctx.putImageData(out, 0, 0);
      },
      head(p) {
        const b = Math.round(Math.min(1, Math.max(0, p)) * 255);
        return (tip[b] || [0, 0]).slice();
      }
    };
    api.set(0);
    return api;
  }

  window.MFStroke = { mount };
})();
