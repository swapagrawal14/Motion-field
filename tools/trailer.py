#!/usr/bin/env python3
"""Record a short site trailer — a cold open, a scroll-through, an end card — for any aspect ratio.

    python3 tools/trailer.py http://localhost:8080/ --out trailer.webm
    python3 tools/trailer.py templates/portfolio/ --out trailer.mp4 --intro kinetic --title "I build sites that move."
    python3 tools/trailer.py templates/event/ --out reel.mp4 --aspect 9:16 --sfx --end-cta "RSVP at fieldday.club"
    python3 tools/trailer.py site/ --out promo.mp4 --aspect 1:1 --bg "#F3EBDD" --fg "#2B211A" \\
        --font "Playfair Display" --accent "#D98E2B" --audio music.mp3 --sfx

Aspect presets (--aspect):  16:9 → 1280x720 (default)  ·  9:16 → 1080x1920 Reels/Shorts/TikTok (mobile layout)
                            ·  1:1 → 1080x1080.  --width/--height still override the output size.
Opening (--intro): cold (default) reloads the page on camera so its own hero entrance plays from frame 0 (no
title card; --sfx lands a slam on frame 0) · kinetic: the hero at once, the headline (h1 text or --title)
slams in word by word over it in the page's display type, gone by 1.2 s · card: the classic title card ·
none: the page as is. A raw <title> ("A · b · c") is never shown.
Look: cards wear the page's own type by default: the h1's font, weight, tracking, case and colour (stroke and
shadow too), the page's --bg and --accent. --bg / --fg / --accent take a hex colour or "page"; --font takes a
family name (a face the page ships is used as is, else Google Fonts). The end card wipes in, its words pop,
an accent bar draws and the headline keeps drifting: brief, never a dead slab.
Sound: --sfx scores the video with tools/sfx.py (a quiet pad, a whoosh on every scroll beat, a chime on the
end card); --audio <file> muxes your own track (mixed under the sfx when both are given). Needs ffmpeg.

Output is MP4 when ffmpeg is on PATH and --out ends in .mp4, else WebM. tools/promo.py builds directed
launch videos (acting beats, close-ups, both aspects) on the same Director class.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sys.exit("trailer.py needs Playwright: pip install playwright && python3 -m playwright install chromium "
             "(bare Linux: python3 -m playwright install-deps chromium)")

TOOLS = Path(__file__).resolve().parent

# aspect -> (css viewport w, h, device scale, output w, h). 9:16 records the phone layout at 2.4x so the
# reel is the mobile site, not a squeezed desktop.
ASPECTS = {
    "16:9": (1280, 720, 1, 1280, 720),
    "9:16": (450, 800, 2.4, 1080, 1920),
    "1:1": (720, 720, 1.5, 1080, 1080),
}

CARD_CSS = """
#mf-trailer-card { position: fixed; inset: 0; z-index: 2147483000; display: grid; place-content: center; justify-items: center;
  gap: 16px; text-align: center; background: var(--mf-paint, var(--mf-bg)); color: var(--mf-fg); padding: 8vw; overflow: hidden;
  clip-path: inset(100% 0 0 0); transition: clip-path .55s cubic-bezier(.76,0,.24,1), opacity .45s ease; }
#mf-trailer-card.is-in, #mf-trailer-card.is-instant { clip-path: inset(0 0 0 0); }
#mf-trailer-card.is-instant { transition: opacity .45s ease; }
#mf-trailer-card .mf-h { position: relative; font: var(--mf-weight, 700) clamp(38px, 9vw, 120px)/.98 var(--mf-font);
  letter-spacing: var(--mf-track, -.02em); text-transform: var(--mf-case, none); -webkit-text-stroke: var(--mf-stroke, 0 transparent);
  paint-order: stroke fill; text-shadow: var(--mf-shadow, none); text-wrap: balance; max-width: 15ch; }
#mf-trailer-card .mf-h .w { display: inline-block; opacity: 0; transform: translateY(.55em) scale(.86) rotate(-3deg);
  transition: transform .62s cubic-bezier(.34,1.56,.64,1) calc(.16s + var(--i) * 70ms), opacity .25s ease calc(.16s + var(--i) * 70ms); }
#mf-trailer-card.is-in .mf-h .w, #mf-trailer-card.is-instant .mf-h .w { opacity: 1; transform: none; }
#mf-trailer-card.is-in .mf-h, #mf-trailer-card.is-instant .mf-h { animation: mf-drift 4s cubic-bezier(.16,1,.3,1) .5s both; }
@keyframes mf-drift { from { transform: scale(1); } to { transform: scale(1.045); } }
#mf-trailer-card .mf-bar { width: 0; height: max(5px, .55vw); border-radius: 9px; background: var(--mf-accent);
  transition: width .7s cubic-bezier(.16,1,.3,1) calc(.3s + var(--n, 1) * 70ms); }
#mf-trailer-card.is-in .mf-bar, #mf-trailer-card.is-instant .mf-bar { width: min(32vw, 180px); }
#mf-trailer-card small { font: 500 clamp(13px, 1.9vw, 21px)/1.4 var(--mf-body, var(--mf-font)); max-width: 34ch; opacity: 0; color: var(--mf-ink, inherit);
  transform: translateY(10px); transition: opacity .5s ease calc(.4s + var(--n, 1) * 70ms), transform .6s cubic-bezier(.16,1,.3,1) calc(.4s + var(--n, 1) * 70ms); }
#mf-trailer-card.is-in small, #mf-trailer-card.is-instant small { opacity: .78; transform: none; }
#mf-trailer-card .mf-cta { margin-top: 8px; padding: .7em 1.3em; border-radius: 999px;
  background: var(--mf-accent); color: var(--mf-cta-ink, var(--mf-bg)); font: 700 clamp(15px, 2.3vw, 26px)/1.1 var(--mf-body, var(--mf-font));
  letter-spacing: -.01em; transform: scale(.6); opacity: 0;
  transition: transform .6s cubic-bezier(.34,1.56,.64,1) calc(.55s + var(--n, 1) * 70ms), opacity .3s calc(.55s + var(--n, 1) * 70ms); }
#mf-trailer-card.is-in .mf-cta, #mf-trailer-card.is-instant .mf-cta { transform: none; opacity: 1; }
#mf-trailer-card.is-out { opacity: 0; pointer-events: none; }
@media (max-aspect-ratio: 3/4) { #mf-trailer-card .mf-h { font-size: clamp(38px, 14vw, 120px); max-width: 11ch; }
  #mf-trailer-card small { font-size: clamp(13px, 4vw, 21px); } }

#mf-kinetic { position: fixed; inset: 0; z-index: 2147483000; display: grid; place-content: center; justify-items: center; gap: 18px;
  padding: 7vw; text-align: center; pointer-events: none;
  background: color-mix(in srgb, var(--mf-bg) 74%, transparent); animation: mf-k-scrim 1.15s linear both; }
@keyframes mf-k-scrim { 0%, 64% { opacity: 1; } 100% { opacity: 0; } }
#mf-kinetic .mf-h { font: var(--mf-weight, 700) clamp(46px, 11vw, 170px)/.94 var(--mf-font); color: var(--mf-fg);
  letter-spacing: var(--mf-track, -.02em); text-transform: var(--mf-case, none); -webkit-text-stroke: var(--mf-stroke, 0 transparent);
  paint-order: stroke fill; text-shadow: var(--mf-shadow, none); max-width: 12ch; text-wrap: balance; }
#mf-kinetic .w { display: inline-block; animation: mf-k-in .42s cubic-bezier(.2,1.5,.4,1) calc(var(--i) * 85ms) both,
  mf-k-out .3s cubic-bezier(.6,0,.8,.3) calc(.74s + var(--i) * 35ms) forwards; }
@keyframes mf-k-in { from { opacity: .45; transform: scale(2.3) rotate(-5deg); filter: blur(5px); } to { opacity: 1; transform: none; filter: none; } }
@keyframes mf-k-out { to { opacity: 0; transform: translateY(-70%) scale(.92); } }
#mf-kinetic .mf-bar { height: max(6px, .6vw); width: min(34vw, 200px); border-radius: 9px; background: var(--mf-accent);
  transform-origin: left; animation: mf-k-bar .5s cubic-bezier(.16,1,.3,1) .2s both, mf-k-out .3s ease .82s forwards; }
@keyframes mf-k-bar { from { transform: scaleX(0); } }
@media (max-aspect-ratio: 3/4) { #mf-kinetic .mf-h { font-size: clamp(46px, 17vw, 170px); max-width: 9ch; } }
"""

COVER_JS = """(() => {
  // a cold open reloads the page to play its own entrance on camera: no cover that time
  try { if (sessionStorage.getItem('mf-nocover')) { sessionStorage.removeItem('mf-nocover'); return; } } catch (e) {}
  const mk = () => {
    if (document.getElementById('mf-trailer-card')) return;
    const c = document.createElement('div'); c.id = 'mf-trailer-card';
    c.style.cssText = 'position:fixed;inset:0;z-index:2147483000;background:%s';
    (document.body || document.documentElement).appendChild(c);
  };
  if (document.documentElement) mk(); else document.addEventListener('readystatechange', mk, { once: true });
})();"""

READ_TOKEN = """([names, fallbackProp]) => {
  const cs = getComputedStyle(document.documentElement);
  for (const n of names) { const v = cs.getPropertyValue(n).trim(); if (v) return v; }
  const b = getComputedStyle(document.body)[fallbackProp];
  return b && b !== 'rgba(0, 0, 0, 0)' ? b : '';
}"""


# The page's own display type: the first visible h1 (font, weight, tracking, case, colour, stroke, shadow,
# with px lengths turned into em so they scale with the card), plus the body font.
READ_TYPE = """() => {
  const vis = e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    return r.width > 4 && r.height > 4 && c.visibility !== 'hidden' && c.display !== 'none'; };
  const h = [...document.querySelectorAll('h1')].find(vis) || document.querySelector('h1, .display, h2');
  const b = getComputedStyle(document.body);
  // the paint behind the headline: first ancestor with a colour or a gradient (an image url is skipped)
  let paint = '', solid = '';
  for (let e = h || document.body; e && e.nodeType === 1; e = e.parentElement) {
    const c = getComputedStyle(e), img = c.backgroundImage, col = c.backgroundColor;
    const opaque = col && col !== 'transparent' && !/rgba\\([^)]*,\\s*0\\)$/.test(col);
    if (img && img !== 'none' && !img.includes('url(')) { paint = img + (opaque ? `, ${col}` : '');
      solid = opaque ? col : (img.match(/(rgba?\\([^)]*\\)|#[0-9a-f]{3,8})/i) || [''])[0]; break; }
    if (opaque) { solid = paint = col; break; }
  }
  if (!h) return { text: '', body: b.fontFamily, paint, solid };
  const c = getComputedStyle(h), fs = parseFloat(c.fontSize) || 16;
  const em = v => (v || '').replace(/(-?[\\d.]+)px/g, (_, n) => (parseFloat(n) / fs).toFixed(3) + 'em');
  const sw = parseFloat(c.webkitTextStrokeWidth) || 0;
  const fill = c.webkitTextFillColor && c.webkitTextFillColor !== c.color ? c.webkitTextFillColor : c.color;
  return { text: h.innerText.replace(/\\s+/g, ' ').trim(), family: c.fontFamily, weight: c.fontWeight,
           track: c.letterSpacing === 'normal' ? '0' : em(c.letterSpacing), case: c.textTransform, color: fill,
           clipText: (c.webkitBackgroundClip || c.backgroundClip) === 'text',
           stroke: sw > 0 ? `${(sw / fs).toFixed(3)}em ${c.webkitTextStrokeColor}` : '', strokeColor: c.webkitTextStrokeColor,
           strokeEm: sw / fs, shadow: c.textShadow === 'none' ? '' : em(c.textShadow), body: b.fontFamily, paint, solid };
}"""

CONTRAST_JS = """([a, b]) => {
  const rgb = c => { const e = document.createElement('i'); e.style.color = c; document.documentElement.appendChild(e);
    const m = getComputedStyle(e).color.match(/[\\d.]+/g).map(Number); e.remove(); return m; };
  const A = rgb(a), B = rgb(b);
  if ((A[3] ?? 1) < .5) return 1;
  const lum = ([r, g, b]) => [r, g, b].map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)
    .reduce((s, v, i) => s + v * [.2126, .7152, .0722][i], 0);
  const [x, y] = [lum(A), lum(B)].sort((p, q) => q - p); return (x + .05) / (y + .05);
}"""

INTROS = ("cold", "kinetic", "card", "none")
# seconds each intro takes before the first scroll/beat (card: + its hold); --duration budgets around these
INTRO_S = {"cold": 1.5, "kinetic": 1.3, "card": .8, "none": .3}


def clean_title(t: str) -> str:
    """A <title> like "The Puddle Choir · rigged cast · Motion Field recipe" -> "The Puddle Choir"."""
    for sep in (" · ", " — ", " | ", " – ", " - "):
        if sep in t:
            return t.split(sep)[0].strip()
    return t.strip()


def has_ffmpeg() -> bool:
    return bool(shutil.which("ffmpeg"))


class Director:
    """Drives one Playwright page and logs every beat with its time, so the soundtrack lands on the cut."""

    def __init__(self, page, look: dict):
        self.page, self.look, self.events = page, look, []
        self.t0 = time.time()
        self.lead = 0.0
        self.lead_strict = False  # True: the video starts on the first frame painted after `lead`
        self.type: dict = {}

    # ---- time
    def now(self) -> float:
        return time.time() - self.t0

    def mark(self, sound: str, gain: float = 1.0, offset: float = 0.0):
        self.events.append((self.now() + offset, sound, gain))

    def hold(self, s: float):
        self.page.wait_for_timeout(int(s * 1000))

    # ---- look
    def persist(self, css: str = "", link: str = ""):
        """Add CSS (and an optional stylesheet <link>) now and on every later load, so a cold-open reload keeps it."""
        import json
        js = ("(() => { const go = () => { " +
              (f"const s = document.createElement('style'); s.textContent = {json.dumps(css)}; document.head.appendChild(s); " if css else "") +
              (f"const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = {json.dumps(link)}; document.head.appendChild(l); " if link else "") +
              "}; if (document.head) go(); else document.addEventListener('DOMContentLoaded', go, { once: true }); })();")
        self.page.add_init_script(js)
        if css:
            self.page.add_style_tag(content=css)

    def resolve_look(self):
        """Cards and the kinetic title wear the page's own type: the h1's font, weight, tracking, case, colour
        (and stroke / shadow), the page's background and accent. --bg/--fg/--accent/--font override."""
        lk, p = self.look, self.page
        ty = self.type = p.evaluate(READ_TYPE) or {}
        paint = ""
        if lk.get("bg") in ("page", "", None):  # what is behind the hero headline (gradient kept), else the --bg token
            lk["bg"] = (ty.get("solid") or p.evaluate(READ_TOKEN, [["--bg", "--color-bg", "--background"], "backgroundColor"])
                        or "#070d1a")
            paint = ty.get("paint") or ""
        accent_from_page = lk.get("accent") in ("", "page", None)
        if accent_from_page:
            lk["accent"] = p.evaluate(READ_TOKEN, [["--accent", "--brand", "--color-accent"], "_"]) or "#3fdcff"
        ink = p.evaluate(READ_TOKEN, [["--ink", "--fg", "--text", "--color-ink"], "color"]) or "#e8eff9"
        stroke, shadow = ty.get("stroke", ""), ty.get("shadow", "")
        if lk.get("fg") in ("page", "", None):
            fg = ty.get("color") or ink
            # what the eye reads: a thick stroke (sticker type) or the fill; gradient-clipped text has no usable colour
            seen = ty.get("strokeColor") if ty.get("strokeEm", 0) >= .04 else fg
            if ty.get("clipText") or p.evaluate(CONTRAST_JS, [seen, lk["bg"]]) < 2.6:
                fg, stroke, shadow = ink, "", ""
                if p.evaluate(CONTRAST_JS, [fg, lk["bg"]]) < 2.6:
                    fg = "#111" if p.evaluate(CONTRAST_JS, ["#111", lk["bg"]]) > 4 else "#fff"
            lk["fg"] = fg
        else:
            stroke = shadow = ""  # an explicit --fg is a flat colour: don't mix it with the page's outline
        font = lk.get("font") or ""
        if font:
            stack = f'"{font}", -apple-system, "Segoe UI", Inter, system-ui, sans-serif'
            weight, track, case = "700", "-.02em", "none"
            stroke = shadow = ""
        else:  # the page's own display face, as the browser resolved it
            stack = (ty.get("family") or "") + ', -apple-system, "Segoe UI", Inter, system-ui, sans-serif'
            weight, track, case = ty.get("weight") or "700", ty.get("track") or "-.02em", ty.get("case") or "none"
        body = (ty.get("body") or "system-ui") if not font else stack
        # a face the page already ships (self-hosted @font-face) is used as is: no Google Fonts round trip
        on_page = bool(font) and p.evaluate("""f => [...document.fonts].some(ff => ff.family.replace(/["']/g, '') === f)""", font)
        link = ""
        if font and lk.get("webfont", True) and not on_page:
            link = f"https://fonts.googleapis.com/css2?family={font.replace(' ', '+')}:wght@500;600;700&display=swap"
            p.evaluate("""href => new Promise(res => { const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = href;
              l.onload = l.onerror = res; setTimeout(res, 3000); document.head.appendChild(l); })""", link)
        # body ink for the small line (the h1's fill may only read thanks to its stroke)
        body_ink = lk["fg"] if not stroke else ink
        if p.evaluate(CONTRAST_JS, [body_ink, lk["bg"]]) < 3:
            body_ink = "#111" if p.evaluate(CONTRAST_JS, ["#111", lk["bg"]]) > 4 else "#fff"
        # CTA ink: whichever of bg / body ink reads better on the accent
        cta_ink = p.evaluate(READ_TOKEN, [["--accent-ink", "--on-accent", "--accent-contrast"], "_"]) if accent_from_page else ""
        if not cta_ink or p.evaluate(CONTRAST_JS, [cta_ink, lk["accent"]]) < 3:
            better_bg = p.evaluate(CONTRAST_JS, [lk["accent"], lk["bg"]]) >= p.evaluate(CONTRAST_JS, [lk["accent"], body_ink])
            cta_ink = lk["bg"] if better_bg else body_ink
        root = (f":root{{--mf-bg:{lk['bg']};--mf-fg:{lk['fg']};--mf-accent:{lk['accent']};--mf-font:{stack};--mf-body:{body};"
                f"--mf-weight:{weight};--mf-track:{track};--mf-case:{case};--mf-cta-ink:{cta_ink};--mf-ink:{body_ink};--mf-paint:{paint or lk['bg']};"
                + (f"--mf-stroke:{stroke};" if stroke else "") + (f"--mf-shadow:{shadow};" if shadow else "") + "}")
        self.persist(root + CARD_CSS, link)
        if font:
            p.evaluate("""f => Promise.race([Promise.all([document.fonts.load(`400 40px "${f}"`), document.fonts.load(`700 40px "${f}"`)]).catch(() => {}),
                                          new Promise(r => setTimeout(r, 2500))])""", font)

    def headline(self, explicit: str = "") -> str:
        """--title, else the page's h1 text, else the <title> cut at its first separator. Never the raw <title>."""
        return explicit or self.type.get("text") or clean_title(self.page.title()) or "Motion Field"

    # ---- cards
    def card(self, title: str, sub: str = "", cta: str = "", edge: str = "bottom", instant: bool = False):
        """A full-frame card in the page's type: wipes in (or is simply there with instant=True), words pop in
        one by one, an accent bar draws, the sub and CTA follow, and the headline keeps drifting so it never sits dead."""
        self.page.evaluate("""({ title, sub, cta, edge, instant }) => {
          let c = document.getElementById('mf-trailer-card');
          if (!c) { c = document.createElement('div'); c.id = 'mf-trailer-card'; document.body.appendChild(c); }
          c.removeAttribute('style'); c.className = '';
          if (edge === 'top') c.style.clipPath = 'inset(0 0 100% 0)';
          const esc = s => s.replace(/[&<>]/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[m]));
          const words = title.split(/\\s+/).filter(Boolean);
          c.style.setProperty('--n', words.length);
          c.innerHTML = `<div class="mf-h">${words.map((w, i) => `<span class="w" style="--i:${i}">${esc(w)}</span>`).join(' ')}</div>` +
                        '<i class="mf-bar"></i>' + (sub ? `<small>${esc(sub)}</small>` : '') +
                        (cta ? `<span class="mf-cta">${esc(cta)}</span>` : '');
          if (instant) { c.style.clipPath = ''; c.getBoundingClientRect(); c.classList.add('is-instant'); return; }
          requestAnimationFrame(() => requestAnimationFrame(() => { c.style.clipPath = ''; c.classList.add('is-in'); }));
        }""", {"title": title, "sub": sub, "cta": cta, "edge": edge, "instant": instant})

    def card_out(self):
        self.page.evaluate("() => document.getElementById('mf-trailer-card')?.classList.add('is-out')")
        self.hold(.5)
        self.page.evaluate("() => document.getElementById('mf-trailer-card')?.remove()")

    # ---- intros
    def _uncover(self):
        self.page.evaluate("""() => new Promise(r => { document.getElementById('mf-trailer-card')?.remove();
          requestAnimationFrame(() => requestAnimationFrame(r)); })""")

    def intro(self, mode: str = "cold", title: str = "", sub: str = "", hold: float | None = None) -> float:
        """Open the video. Sets self.lead (time zero of the cut) and returns the seconds spent after it.
        cold    reload the page with no cover and start on its first painted frame, so the hero's own
                entrance plays live from frame 0; a slam hit lands on frame 0
        kinetic the hero is there at once, the headline slams in word by word over it in the page's display
                type, then clears (<= 1.2 s)
        card    the classic full-frame title card (h1 text / --title), held, then faded
        none    the page as it is, no reload"""
        p, t = self.page, self.now()
        if mode == "card":
            self.card(title or self.headline(), sub, instant=True)
            self.lead = max(0.0, self.now() - .05)
            self.mark("pop", .6, offset=.05)
            self.hold(hold if hold is not None else 1.6)
            self.mark("whoosh", .5)
            self.card_out()
        elif mode == "cold":
            p.evaluate("""() => { try { sessionStorage.setItem('mf-nocover', '1'); } catch (e) {}
              history.scrollRestoration = 'manual'; scrollTo(0, 0); }""")
            p.reload(wait_until="commit")
            p.wait_for_function("() => document.body && document.readyState !== 'loading'", timeout=15000)
            # fonts + two painted frames: nothing before this is kept, so no white or fallback-font frames
            p.evaluate("""() => Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 2500))])
              .then(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))))""")
            self.lead, self.lead_strict = self.now(), True
            self.mark("slam", 1.0)
            self.hold(hold if hold is not None else INTRO_S["cold"])
        elif mode == "kinetic":
            words = (title or self.headline()).split()
            p.evaluate("""words => new Promise(r => { document.getElementById('mf-trailer-card')?.remove(); scrollTo(0, 0);
              const esc = s => s.replace(/[&<>]/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[m]));
              const k = document.createElement('div'); k.id = 'mf-kinetic';
              k.innerHTML = `<div class="mf-h">${words.map((w, i) => `<span class="w" style="--i:${i}">${esc(w)}</span>`).join(' ')}</div><i class="mf-bar"></i>`;
              document.documentElement.appendChild(k); requestAnimationFrame(() => requestAnimationFrame(r)); })""", words)
            self.lead, self.lead_strict = self.now(), True
            self.mark("slam", .9)
            for i in range(1, len(words)):
                self.mark("pop", .5, offset=i * .085)
            self.mark("swish", .5, offset=.74)
            self.hold(1.15 + .05 * len(words))
            p.evaluate("() => document.getElementById('mf-kinetic')?.remove()")
            self.hold(.1)
        else:  # none
            self._uncover()
            self.lead, self.lead_strict = self.now(), True
            self.hold(hold if hold is not None else INTRO_S["none"])
        return self.now() - max(self.lead, t)

    # ---- camera
    def scroll_y(self, y: float, s: float, sound: str | None = "whoosh"):
        """Eased glide from the current scroll position to y over s seconds."""
        start = self.page.evaluate("() => scrollY")
        if sound and abs(y - start) > 40:
            self.mark(sound, .9)
        t_start = time.monotonic()
        while True:  # clock-driven, so slow evaluate() calls never stretch the shot
            p = min(1.0, (time.monotonic() - t_start) / max(s, 1e-3))
            e = p * p * (3 - 2 * p)
            self.page.evaluate("""y => { if (window.lenis && window.lenis.scrollTo) window.lenis.scrollTo(y, { immediate: true });
              else window.scrollTo({ top: y, behavior: 'instant' }); }""", start + (y - start) * e)
            if p >= 1.0:
                break
            self.page.wait_for_timeout(16)

    def max_scroll(self) -> float:
        return self.page.evaluate("() => Math.max(0, document.documentElement.scrollHeight - innerHeight)")

    def beat_targets(self, n: int) -> list[float]:
        """Section tops to stop on (data-beat, section, header, footer), thinned to n, else evenly spaced."""
        tops = self.page.evaluate("""() => [...document.querySelectorAll('[data-beat], main > section, body > section, section, footer')]
          .map(e => e.getBoundingClientRect().top + scrollY).filter(y => y > innerHeight * .4)""")
        total = self.max_scroll()
        tops = sorted({min(total, round(t)) for t in tops})
        if len(tops) > n:
            tops = [tops[round(i * (len(tops) - 1) / (n - 1))] for i in range(n)] if n > 1 else [tops[-1]]
        if len(tops) < 2:
            tops = [total * (i + 1) / n for i in range(n)]
        if tops and tops[-1] < total - 10:
            tops[-1] = total
        return tops

    def scroll_through(self, seconds: float, mode: str = "smooth"):
        total = self.max_scroll()
        if mode == "smooth" or total < 50:
            if total >= 50:
                self.mark("whoosh", .6)
            self.scroll_y(total, seconds, sound=None)
            return
        n = max(2, min(7, int(seconds / 1.5)))
        targets = self.beat_targets(n)
        per = seconds / max(1, len(targets))  # fewer sections than beats: linger longer, keep --duration
        for y in targets:
            self.scroll_y(y, per * .55)
            self.hold(per * .45)

    def scroll_to(self, sel: str, s: float = 1.0, offset: float = .12):
        y = self.page.evaluate("""([sel, off]) => { const e = document.querySelector(sel); if (!e) return null;
          return Math.max(0, Math.min(e.getBoundingClientRect().top + scrollY - innerHeight * off,
                                       document.documentElement.scrollHeight - innerHeight)); }""", [sel, offset])
        if y is None:
            print(f"  ! scroll_to: no element matches {sel!r}")
            return
        self.scroll_y(y, s)

    def zoom(self, sel: str, scale: float = 1.6, s: float = .9):
        ok = self.page.evaluate("""([sel, k, s]) => { const e = document.querySelector(sel); if (!e) return false;
          const r = e.getBoundingClientRect(), h = document.documentElement;
          h.style.transformOrigin = `${r.left + r.width / 2}px ${r.top + scrollY + r.height / 2}px`;
          h.style.transition = `transform ${s}s cubic-bezier(.16,1,.3,1)`; h.style.transform = `scale(${k})`; return true; }""",
                               [sel, scale, s])
        if ok:
            self.mark("swish", .8)
            self.hold(s)
        else:
            print(f"  ! zoom: no element matches {sel!r}")

    def unzoom(self, s: float = .7):
        self.page.evaluate("""s => { const h = document.documentElement; h.style.transition = `transform ${s}s cubic-bezier(.16,1,.3,1)`;
          h.style.transform = ''; }""", s)
        self.hold(s)

    def click(self, sel: str):
        try:
            try:
                self.page.locator(sel).first.click(timeout=1500)
            except Exception:  # noqa: BLE001  (an ever-bobbing layer is never 'stable')
                self.page.locator(sel).first.click(timeout=1500, force=True)
            self.mark("pop", .9)
        except Exception as exc:  # noqa: BLE001
            print(f"  ! click {sel!r}: {exc.__class__.__name__}")

    def hover(self, sel: str):
        try:
            try:
                self.page.locator(sel).first.hover(timeout=1500)
            except Exception:  # noqa: BLE001  (an ever-bobbing layer is never 'stable')
                self.page.locator(sel).first.hover(timeout=1500, force=True)
            self.mark("plip", .7)
        except Exception as exc:  # noqa: BLE001
            print(f"  ! hover {sel!r}: {exc.__class__.__name__}")

    # ---- post
    def finish(self, rec: "Recorder", out: Path, sfx: bool, audio: str | None, out_size: tuple[int, int]) -> Path:
        end = self.now()
        dur = max(1.0, end - self.lead)
        track = None
        if sfx:
            sys.path.insert(0, str(TOOLS))
            from sfx import render_timeline
            ev = [(t - self.lead, n, g) for t, n, g in self.events]
            track = render_timeline(ev, dur, rec.tmp / "sfx.wav")
        return rec.encode(out, self.t0 + self.lead, dur, track, audio, out_size, strict=self.lead_strict)


class Recorder:
    """Sharp capture: a CDP screencast at device resolution (a 9:16 reel is real 1080x1920, not an upscale).
    Falls back to Playwright's own (viewport-sized) WebM recorder when ffmpeg is missing."""

    def __init__(self, ctx, page, out_w: int, out_h: int):
        self.tmp = Path(tempfile.mkdtemp(prefix="trailer-"))
        self.frames: list[tuple[float, Path]] = []
        self.page, self.ctx = page, ctx
        self.cdp = ctx.new_cdp_session(page)
        self.cdp.on("Page.screencastFrame", self._frame)
        self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 90, "maxWidth": out_w,
                                               "maxHeight": out_h, "everyNthFrame": 1})

    def _frame(self, f):
        import base64
        path = self.tmp / f"f{len(self.frames):05d}.jpg"
        path.write_bytes(base64.b64decode(f["data"]))
        self.frames.append((float(f["metadata"].get("timestamp") or time.time()), path))
        try:
            self.cdp.send("Page.screencastFrameAck", {"sessionId": f["sessionId"]})
        except Exception:  # noqa: BLE001  (page closing)
            pass

    def stop(self):
        try:
            self.cdp.send("Page.stopScreencast")
        except Exception:  # noqa: BLE001
            pass

    def encode(self, out: Path, t_start: float, dur: float, sfx_wav, music, size, strict: bool = False) -> Path:
        frames = [(t, f) for t, f in self.frames]
        if not frames:
            raise SystemExit("no frames were captured")
        # keep the last frame at or before t_start, then everything after it; strict (a cold open) starts on the
        # first frame painted at/after t_start instead, so a pre-paint frame can never be frame 0
        after = [i for i, (t, _) in enumerate(frames) if t >= t_start - .005]
        first = after[0] if strict and after else max([i for i, (t, _) in enumerate(frames) if t <= t_start] or [0])
        frames = frames[first:]
        lines = []
        t_end = t_start + dur
        for i, (t, f) in enumerate(frames):
            t0 = t_start if i == 0 else max(t, t_start)
            t1 = min(frames[i + 1][0] if i + 1 < len(frames) else t_end, t_end)
            if t1 <= t0:
                continue
            lines += [f"file '{f.as_posix()}'", f"duration {t1 - t0:.4f}"]
        lines.append(lines[-2])  # concat demuxer: repeat the last file so its duration counts
        lst = self.tmp / "frames.txt"
        lst.write_text("\n".join(lines) + "\n")
        dest = encode(lst, out, 0.0, dur, sfx_wav, music, size, concat=True)
        shutil.rmtree(self.tmp, ignore_errors=True) if dest.exists() else None
        return dest


class VideoFileRecorder:
    """No-ffmpeg fallback: Playwright's WebM, kept as is (no audio, viewport resolution)."""

    def __init__(self, page):
        self.page, self.tmp = page, Path(tempfile.mkdtemp(prefix="trailer-"))
        self.src = None

    def stop(self):
        pass

    def encode(self, out: Path, t_start: float, dur: float, sfx_wav, music, size, strict: bool = False) -> Path:
        dest = out.with_suffix(".webm")
        shutil.move(str(self.src), str(dest))
        if sfx_wav or music:
            print("  ! ffmpeg not found: audio skipped (install ffmpeg to mux --sfx / --audio)")
        return dest


def probe_duration(path: Path) -> float | None:
    if not shutil.which("ffprobe"):
        return None
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:  # webm from Playwright sometimes has no duration header; count frames instead
        r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                            "stream=nb_read_packets,r_frame_rate", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
        try:
            rate, n = r.stdout.strip().split(",")[:2]
            a, b = rate.split("/")
            return int(n) / (float(a) / float(b))
        except Exception:  # noqa: BLE001
            return None


def encode(src: Path, out: Path, lead: float, dur: float, sfx_wav: Path | None, music: str | None,
           size: tuple[int, int], concat: bool = False) -> Path:
    """src = a video file, or (concat=True) an ffmpeg concat list of timed frames."""
    if not concat:
        src_dur = probe_duration(src)
        if src_dur:
            dur = max(0.5, min(dur, src_dur - lead))
    mp4 = out.suffix.lower() == ".mp4"
    dest = out if mp4 or out.suffix.lower() == ".webm" else out.with_suffix(".mp4")
    mp4 = dest.suffix.lower() == ".mp4"
    w, h = size
    cmd = ["ffmpeg", "-y", "-v", "error"] + (["-f", "concat", "-safe", "0"] if concat else ["-ss", f"{lead:.3f}"]) + ["-i", str(src)]
    inputs = []
    if sfx_wav:
        cmd += ["-i", str(sfx_wav)]
        inputs.append(f"[{len(inputs) + 1}:a]")
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
        inputs.append(f"[{len(inputs) + 1}:a]")
    vf = (f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
          f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p")
    fc = [f"[0:v]{vf}[v]"]
    if inputs:
        parts = []
        for i, lab in enumerate(inputs):
            vol = "0.55" if (music and sfx_wav and i == len(inputs) - 1) else "1.0"
            parts.append(f"{lab}volume={vol},apad,atrim=0:{dur:.3f}[a{i}]")
        fc += parts
        mix = "".join(f"[a{i}]" for i in range(len(inputs)))
        fade_st = max(0, dur - 1.2)
        fc.append(f"{mix}amix=inputs={len(inputs)}:normalize=0,afade=t=in:d=0.01,afade=t=out:st={fade_st:.3f}:d=1.2[a]"
                  if len(inputs) > 1 else f"{mix}afade=t=in:d=0.01,afade=t=out:st={fade_st:.3f}:d=1.2[a]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]"]
    if inputs:
        cmd += ["-map", "[a]"]
    cmd += ["-t", f"{dur:.3f}"]
    if mp4:
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium", "-movflags", "+faststart"]
        cmd += ["-c:a", "aac", "-b:a", "160k"] if inputs else []
    else:
        cmd += ["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "34", "-row-mt", "1"]
        cmd += ["-c:a", "libopus", "-b:a", "128k"] if inputs else []
    cmd.append(str(dest))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not dest.exists():
        sys.stderr.write(r.stderr[-2000:])
        raise SystemExit("ffmpeg failed (see above)")
    return dest


def resolve_target(target: str, ap=None):
    if target.startswith(("http://", "https://", "file://")):
        return target, None
    if not Path(target).exists():
        msg = f"not a URL and not a local path: {target}"
        ap.error(msg) if ap else sys.exit(msg)
    sys.path.insert(0, str(TOOLS))
    from qa import serve_local
    return serve_local(target)


def open_recording(pw, url: str, aspect: str, width: int | None, height: int | None, look: dict, timeout: int):
    """Returns browser, ctx, page, director, recorder, output size."""
    vw, vh, dsf, ow, oh = ASPECTS[aspect]
    if width and height:
        ow, oh = width, height
        if aspect == "16:9" and (width, height) != (1280, 720):
            vw, vh = width, height  # old behaviour: --width/--height set the viewport too
            dsf = 1
    browser = pw.chromium.launch()
    opts = dict(viewport={"width": vw, "height": vh}, device_scale_factor=dsf,
                is_mobile=aspect == "9:16", has_touch=aspect == "9:16")
    fallback = not has_ffmpeg()
    if fallback:
        tmp = Path(tempfile.mkdtemp(prefix="trailer-"))
        opts.update(record_video_dir=str(tmp), record_video_size={"width": vw, "height": vh})
    ctx = browser.new_context(**opts)
    ctx.add_init_script(COVER_JS % (look.get("bg") if look.get("bg") not in (None, "page") else "#070d1a"))
    page = ctx.new_page()
    rec = VideoFileRecorder(page) if fallback else Recorder(ctx, page, int(vw * dsf), int(vh * dsf))
    d = Director(page, look)
    page.goto(url, wait_until="load", timeout=timeout * 1000)
    page.wait_for_timeout(900)
    return browser, ctx, page, d, rec, (ow, oh)


def close_recording(browser, ctx, page, rec):
    rec.stop()
    video = page.video
    ctx.close()
    if isinstance(rec, VideoFileRecorder):
        rec.src = Path(video.path()) if video else None
    browser.close()


def main() -> None:
    ap = argparse.ArgumentParser(description="Record a short cold open → scroll → end-card trailer of a page.")
    ap.add_argument("target", help="URL or local file/folder (served automatically)")
    ap.add_argument("--out", default="trailer.webm", help="output video (mp4 if ffmpeg, else webm)")
    ap.add_argument("--intro", choices=INTROS, default="cold",
                    help="cold (default: the page's own entrance, live from frame 0), kinetic (headline slams in over "
                         "the hero, <=1.2 s), card (classic title card), none (the page as is)")
    ap.add_argument("--title", default="", help="headline for kinetic/card intros (default: the page's h1 text)")
    ap.add_argument("--subtitle", default="", help="card intro subtitle (default: page description)")
    ap.add_argument("--duration", type=float, default=15, help="total seconds (default 15)")
    ap.add_argument("--aspect", choices=list(ASPECTS), default="16:9", help="16:9 (default), 9:16 reels, 1:1")
    ap.add_argument("--width", type=int, default=None, help="output width (overrides the aspect preset)")
    ap.add_argument("--height", type=int, default=None, help="output height (overrides the aspect preset)")
    ap.add_argument("--bg", default="page", help='card background hex, or "page" = the page\'s --bg (default)')
    ap.add_argument("--fg", default="page", help='card text hex, or "page" = the h1\'s colour (default)')
    ap.add_argument("--accent", default="page", help='accent hex, or "page" = the page\'s --accent (default)')
    ap.add_argument("--font", default="", help='card font family, e.g. "Baloo 2" (default: the h1\'s own face)')
    ap.add_argument("--end-title", default="Made with Motion Field", help="end card headline")
    ap.add_argument("--end-sub", default="Recipes for agents · vanilla HTML/CSS/JS", help="end card small line")
    ap.add_argument("--end-cta", default="", help='end card button text, e.g. "Join the waitlist → paw.fm"')
    ap.add_argument("--scroll", choices=["smooth", "beats"], default=None,
                    help="smooth glide, or stop on sections (default: beats with --sfx, else smooth)")
    ap.add_argument("--sfx", action="store_true", help="score it: pad + whoosh per scroll beat + end-card chime")
    ap.add_argument("--audio", default=None, help="music/sfx file to mux (looped/trimmed to length)")
    ap.add_argument("--timeout", type=int, default=30)
    a = ap.parse_args()
    if a.audio and not Path(a.audio).exists():
        ap.error(f"--audio file not found: {a.audio}")

    url, httpd = resolve_target(a.target, ap)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    look = {"bg": a.bg, "fg": a.fg, "accent": a.accent, "font": a.font}
    hold_title, hold_end = 1.6, 1.8 + (0.6 if a.end_cta else 0)
    mode = a.scroll or ("beats" if a.sfx else "smooth")

    with sync_playwright() as pw:
        browser, ctx, page, d, rec, size = open_recording(pw, url, a.aspect, a.width, a.height, look, a.timeout)
        subtitle = a.subtitle or page.evaluate("() => document.querySelector('meta[name=description]')?.content || ''")
        if len(subtitle) > 90:
            subtitle = subtitle[:88].rsplit(" ", 1)[0] + "…"
        d.resolve_look()
        spent = d.intro(a.intro, d.headline(a.title), subtitle, hold_title)
        d.scroll_through(max(4.0, a.duration - spent - hold_end), mode)
        d.card(a.end_title, a.end_sub, a.end_cta, edge="top")
        d.mark("chime", 1.0, offset=.15)
        d.hold(hold_end)
        close_recording(browser, ctx, page, rec)

    if httpd:
        httpd.shutdown()
    dest = d.finish(rec, out, a.sfx, a.audio, size)
    print("wrote", dest, f"({dest.stat().st_size / 1024 / 1024:.1f} MB)",
          "" if has_ffmpeg() else "(install ffmpeg for MP4 + audio)")
    if a.sfx:
        print("beats:", ", ".join(f"{t - d.lead:.1f}s {n}" for t, n, _ in d.events))


if __name__ == "__main__":
    main()
