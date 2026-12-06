/* Motion Field · warp-hover.js — a generated picture ripples under the pointer. One tiny WebGL pass.
   No SVG filters: the picture is a raster from an image model, the displacement is a smooth noise
   raster (red = x push, green = y push) made from a generated film-grain plate. Vanilla, ~1.6 KB gz.

   const w = MFWarp.mount(figureEl, { src: "art/dune.webp", noise: "art/warp-noise.webp", strength: 0.06 });
   // figureEl gets a <canvas> laid over its <img> (the <img> stays as the no-WebGL / reduced-motion fallback)
   w.to(1);   // ease the warp in (0..1); hover/focus wiring is automatic unless { hover: false }
   w.to(0);   // settle back to the still picture

   strength: max uv push at full warp (default 0.05). speed: drift of the noise (default 1).
   scale: noise tiling (default 1.6). Respects MotionPref / prefers-reduced-motion (never warps).
   Same-origin or CORS-enabled images only (WebGL textures). */
(function () {
  "use strict";
  const reduced = () => (window.MotionPref ? window.MotionPref.reduced : matchMedia("(prefers-reduced-motion: reduce)").matches);
  const load = (src) => new Promise((res, rej) => {
    const im = new Image(); im.crossOrigin = "anonymous"; im.decoding = "async";
    im.onload = () => res(im); im.onerror = () => rej(new Error("warp-hover: cannot load " + src)); im.src = src;
  });
  const VS = "attribute vec2 p;varying vec2 v;void main(){v=p*.5+.5;v.y=1.-v.y;gl_Position=vec4(p,0.,1.);}";
  const FS = "precision mediump float;varying vec2 v;uniform sampler2D img,nz;uniform float amt,t,sc;uniform vec2 fit;" +
    "void main(){vec2 uv=(v-.5)*fit+.5;" +
    "vec2 n=texture2D(nz,v*sc+vec2(t*.031,t*.019)).rg-.5;vec2 m=texture2D(nz,v*sc*.7-vec2(t*.017,t*.027)).gr-.5;" +
    "vec2 d=(n+m)*amt;float e=smoothstep(0.,.08,min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y)));" +
    "gl_FragColor=texture2D(img,clamp(uv+d*e,0.,1.));}";

  async function mount(root, opts) {
    const o = Object.assign({ strength: 0.05, speed: 1, scale: 1.6, hover: true }, opts);
    const base = root.querySelector("img");
    const cv = document.createElement("canvas");
    cv.setAttribute("aria-hidden", "true");
    cv.style.cssText = "position:absolute;inset:0;width:100%;height:100%;display:block;opacity:0;transition:opacity .25s;border-radius:inherit;pointer-events:none";
    if (getComputedStyle(root).position === "static") root.style.position = "relative";
    root.appendChild(cv);
    const gl = cv.getContext("webgl", { premultipliedAlpha: false, antialias: false });
    const api = { to() {}, canvas: cv };
    if (!gl) return api;
    const [im, nz] = await Promise.all([load(o.src), load(o.noise)]);
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    const pr = gl.createProgram();
    gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(pr); gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(pr, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const tex = (src, unit, repeat) => {
      const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, src);
      const w = repeat ? gl.REPEAT : gl.CLAMP_TO_EDGE; // REPEAT needs a power-of-two noise plate (256 px)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, w); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, w);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    };
    tex(im, 0, false); tex(nz, 1, true);
    const U = (n) => gl.getUniformLocation(pr, n);
    gl.uniform1i(U("img"), 0); gl.uniform1i(U("nz"), 1); gl.uniform1f(U("sc"), o.scale);
    let cur = 0, target = 0, raf = 0;
    const size = () => {
      const r = root.getBoundingClientRect(), dpr = Math.min(2, devicePixelRatio || 1);
      cv.width = Math.max(1, Math.round(r.width * dpr)); cv.height = Math.max(1, Math.round(r.height * dpr));
      gl.viewport(0, 0, cv.width, cv.height);
      const ca = r.width / Math.max(1, r.height), ia = im.naturalWidth / im.naturalHeight; // object-fit: cover
      gl.uniform2f(U("fit"), ca > ia ? 1 : ca / ia, ca > ia ? ia / ca : 1);
    };
    const draw = (now) => {
      raf = 0;
      cur += (target - cur) * 0.1;
      if (Math.abs(target - cur) < 0.004) cur = target;
      gl.uniform1f(U("amt"), cur * o.strength); gl.uniform1f(U("t"), (now / 1000) * o.speed);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
      cv.style.opacity = cur > 0.002 ? "1" : "0";
      if (cur !== target || target > 0) raf = requestAnimationFrame(draw);
    };
    size();
    new ResizeObserver(size).observe(root);
    api.to = (v) => { target = reduced() ? 0 : Math.max(0, Math.min(1, v)); if (!raf) raf = requestAnimationFrame(draw); };
    if (o.hover) {
      const host = o.hoverEl || root;
      host.addEventListener("pointerenter", () => api.to(1)); host.addEventListener("pointerleave", () => api.to(0));
      host.addEventListener("focusin", () => api.to(1)); host.addEventListener("focusout", () => api.to(0));
    }
    if (base) base.style.visibility = "visible";
    return api;
  }
  window.MFWarp = { mount };
})();
