#!/usr/bin/env python3
"""Launch / promo video maker: a cold open, directed beats with captions, an end card with a CTA.

    python3 tools/promo.py templates/event/ --out promo.mp4 --aspect 9:16 --sfx
    python3 tools/promo.py templates/product-launch/ --script tools/examples/promo-shots.json --both --sfx --out launch.mp4
    python3 tools/promo.py https://example.com --out promo.mp4 --bg page --fg page --font "Inter" --audio music.mp3

It is tools/trailer.py's Director + Recorder (same CDP capture at device resolution, same card look, same
encoder, same tools/sfx.py scoring) with a beat runner on top. Where trailer.py glides top to bottom,
promo.py acts: scroll to a section, push in on a region, hover, click, type into a field, each with an
optional caption, and a sound on every beat so the soundtrack lands on the cut.

Target: a URL, or a local folder / file (served on a local port automatically).

Output
  --aspect 16:9 (1280x720, default) | 9:16 (1080x1920, real phone layout) | 1:1 (1080x1080)
  --both   render 16:9 AND 9:16; --out promo.mp4 becomes promo_16x9.mp4 + promo_9x16.mp4
  MP4 when ffmpeg is on PATH, else WebM without audio.

Opening (same as trailer.py)
  --intro cold     default: the page reloads on camera and its own hero entrance plays from frame 0 (slam on --sfx)
          kinetic  the hero at once, the headline (h1 / --title) slams in word by word over it, gone by 1.2 s
          card     the classic full-frame title card (h1 / --title + subtitle), held "title_hold" seconds
          none     the page as is
  The raw <title> ("A · b · c") is never shown.

Look (same semantics as trailer.py): cards wear the page's own type unless overridden
  --bg / --fg / --accent  a hex colour or "page" (default: the page's --bg, the h1's colour, the page's --accent)
  --font                  card font family (default: the h1's own face; a face the page ships is used as is)
  The script's "look" object sets the same keys; a CLI flag you pass explicitly wins.

Sound
  --sfx          procedural bed + whoosh per scroll, swish per zoom, plip per hover, pop per click,
                 tick per typed key, slam on the cold open, chime on the end card (tools/sfx.py)
  --audio FILE   mux your own track (looped / trimmed; mixed under the sfx when both are given)

Without --script, beats are picked from the page: up to --max-beats sections (data-beat / section /
footer) that sit below the first screen, each captioned with its own heading (h1-h3), a push-in on one
mid-page heading, a few keys typed into the first visible text/email field, and a hover on the last
call-to-action button. --duration sets the rough length (default 20 s).

--script shots.json schema (all keys optional except "beats"; see tools/examples/promo-shots.json)
{
  "intro": "cold",                         cold | kinetic | card | none (--intro wins)
  "title": "Halcyon",                      kinetic / card headline (default: --title, else the page's h1)
  "subtitle": "Notes that think in outlines",  card small line (default: --subtitle, else meta description)
  "title_hold": 1.6,                       seconds the card intro stays up
  "end": {"title": "...", "sub": "...", "cta": "Join the waitlist", "hold": 2.4},
  "look": {"bg": "page", "fg": "page", "accent": "#ff5a36", "font": "Inter"},
  "cursor": true,                          a visible pointer glides to each hover/click target (--cursor)
  "cursor_s": 0.45,                        its glide time per target
  "caption_style": "lower",               "lower" = lower-third pill over the shot (default),
                                           "card"  = a full caption card before the beat
  "beats": [ BEAT, ... ]
}
BEAT = {"do": ACTION, ...action keys..., plus any of these common keys:
  "caption": "text",   shown while the beat plays (style from caption_style or a per-beat "caption_style")
  "hold": 1.0,         seconds to linger after the action (default 0.8; 0 for wait/type)
  "sound": "pop"|null, override the beat's sound (any tools/sfx.py name), null = silent
  "only": "9:16"       play the beat only in that aspect (e.g. a hover that only makes sense on desktop)
}
ACTION
  "scroll"  "to": CSS selector | "top" | "bottom", "s": glide seconds (1.1), "offset": fraction of the
            viewport left above the element (0.12)
  "zoom"    "on": selector, "scale": 1.6, "s": 0.9 — CSS transform push-in centred on the element;
            it pulls back out after "hold" unless "keep": true (then use an "unzoom" beat)
  "unzoom"  "s": 0.7
  "click"   "on": selector
  "hover"   "on": selector
  "type"    "on": selector, "text": "you@studio.co", "delay": 0.07 per key, "clear": true (default)
  "wait"    "s": seconds
  "card"    "title", "sub", "cta" — an interstitial card mid-video (it fades out after "hold")
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

from trailer import (ASPECTS, INTRO_S, INTROS, Director, close_recording,  # noqa: E402
                     has_ffmpeg, open_recording, resolve_target)
from playwright.sync_api import sync_playwright  # noqa: E402

CAPTION_CSS = """
#mf-promo-cap { position: fixed; left: 50%; bottom: 7vh; z-index: 2147482500; max-width: 86vw; pointer-events: none;
  transform: translate(-50%, 18px); opacity: 0; transition: transform .45s cubic-bezier(.16,1,.3,1), opacity .3s ease;
  padding: .55em 1.05em .6em; border-radius: 14px; background: var(--mf-bg); color: var(--mf-fg);
  border-left: 6px solid var(--mf-accent); box-shadow: 0 14px 40px rgba(0,0,0,.28);
  font: 650 clamp(17px, 3.1vw, 34px)/1.15 var(--mf-font); letter-spacing: -.02em; text-align: left; }
#mf-promo-cap.is-in { transform: translate(-50%, 0); opacity: 1; }
@media (max-aspect-ratio: 3/4) { #mf-promo-cap { bottom: 9vh; } }
#mf-cursor { position: fixed; left: 0; top: 0; z-index: 2147482400; width: 30px; height: 30px; margin: -15px 0 0 -15px;
  border-radius: 50%; pointer-events: none; opacity: 0; background: rgba(255,255,255,.55); border: 2.5px solid #111;
  box-shadow: 0 6px 16px rgba(0,0,0,.28); transition: opacity .25s ease; }
#mf-cursor::after { content: ""; position: absolute; left: 50%; top: 50%; width: 6px; height: 6px; margin: -3px 0 0 -3px;
  border-radius: 50%; background: #111; }
#mf-cursor.is-on { opacity: 1; }
#mf-cursor.is-press { animation: mf-press .42s cubic-bezier(.34,1.56,.64,1); }
#mf-cursor.is-press::before { content: ""; position: absolute; inset: -3px; border-radius: 50%; border: 2px solid var(--mf-accent);
  animation: mf-ring .5s ease-out forwards; }
@keyframes mf-press { 40% { transform: scale(.72); } }
@keyframes mf-ring { to { transform: scale(2.6); opacity: 0; } }
"""

CURSOR_JS = """([sel, s]) => { const e = document.querySelector(sel); if (!e) return false;
  let c = document.getElementById('mf-cursor');
  if (!c) { c = document.createElement('div'); c.id = 'mf-cursor'; document.documentElement.appendChild(c);
    c.style.transform = `translate(${innerWidth * .62}px, ${innerHeight * .72}px)`; }
  const r = e.getBoundingClientRect();
  const x = Math.min(innerWidth - 20, Math.max(20, r.left + r.width / 2)), y = Math.min(innerHeight - 20, Math.max(20, r.top + r.height / 2));
  void c.offsetWidth; c.classList.add('is-on');
  c.style.transition = `transform ${s}s cubic-bezier(.45,0,.2,1), opacity .25s ease`;
  c.style.transform = `translate(${x}px, ${y}px)`; return true; }"""

AUTO_JS = """(n) => {
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return r.width > 4 && r.height > 4 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const clean = s => (s || '').replace(/\\s+/g, ' ').trim();
  const secs = [...document.querySelectorAll('[data-beat], main > section, body > section, section, footer')]
    .filter((e, i, a) => vis(e) && !a.some(p => p !== e && p.contains(e)))
    .filter(e => e.getBoundingClientRect().top + scrollY > innerHeight * .4);
  let pick = secs;
  if (secs.length > n) pick = n > 1 ? [...new Set(Array.from({length: n}, (_, i) => secs[Math.round(i * (secs.length - 1) / (n - 1))]))] : [secs.at(-1)];
  const out = [];
  pick.forEach((s, i) => {
    s.setAttribute('data-mf-beat', i);
    const h = s.querySelector('h1, h2, h3');
    if (h) h.setAttribute('data-mf-head', i);
    // caption: the section's eyebrow / kicker (the heading itself is already on screen), else its id, else the heading
    const brow = [h?.previousElementSibling, s.querySelector('[class*=eyebrow], [class*=kicker], [class*=overline]')]
      .find(e => e && vis(e) && clean(e.innerText).length > 2 && clean(e.innerText).length < 48);
    const human = t => t ? t.replace(/[-_]+/g, ' ').replace(/^./, c => c.toUpperCase()) : '';
    let cap = clean(brow?.innerText) || human(s.id || s.getAttribute('aria-label')) || clean(h?.innerText);
    if (cap === cap.toUpperCase()) cap = cap.toLowerCase().replace(/^./, c => c.toUpperCase());
    if (cap.length > 46) cap = cap.slice(0, 44).replace(/\\s\\S*$/, '') + '…';
    out.push({ sel: `[data-mf-beat="${i}"]`, head: h ? `[data-mf-head="${i}"]` : null, caption: cap });
  });
  const field = [...document.querySelectorAll('input[type=email], input[type=text], input:not([type]), textarea')].find(vis);
  if (field) field.setAttribute('data-mf-field', '');
  const ctas = [...document.querySelectorAll('a.btn, .btn, button[type=submit], a[class*=cta], button[class*=cta]')]
    .filter(e => vis(e) && !e.closest('nav, header'));
  const cta = ctas.at(-1);
  if (cta) cta.setAttribute('data-mf-cta', '');
  return { sections: out, field: field ? '[data-mf-field]' : null, cta: cta ? '[data-mf-cta]' : null,
           fieldType: field?.type || '' };
}"""


class PromoDirector(Director):
    """trailer.Director plus captions, typing, a body-level zoom (so captions stay put) and a beat runner."""

    def __init__(self, page, look: dict):
        super().__init__(page, look)
        self.zoomed = False
        self.cursor_s = .45  # glide seconds (script "cursor_s")
        self.cursor = False  # --cursor / script "cursor": a visible pointer glides to every hover/click target

    def resolve_look(self):
        super().resolve_look()
        self.persist(CAPTION_CSS)

    # ---- captions (lower third, attached to <html> so a body zoom never scales it)
    def caption(self, text: str):
        self.page.evaluate("""t => { let c = document.getElementById('mf-promo-cap');
          if (!c) { c = document.createElement('div'); c.id = 'mf-promo-cap'; document.documentElement.appendChild(c); }
          c.textContent = t; c.classList.remove('is-in');
          requestAnimationFrame(() => requestAnimationFrame(() => c.classList.add('is-in'))); }""", text)

    def caption_out(self):
        self.page.evaluate("() => document.getElementById('mf-promo-cap')?.classList.remove('is-in')")

    # ---- camera: zoom on <body> (Director.zoom scales <html>, which would scale fixed overlays too)
    def zoom(self, sel: str, scale: float = 1.6, s: float = .9, sound: str | None = "swish"):
        ok = self.page.evaluate("""([sel, k, s]) => { const e = document.querySelector(sel); if (!e) return false;
          const b = document.body, br = b.getBoundingClientRect();
          // centre on the ink, not the box: a left-aligned heading's block is full width, its text is not
          const rg = document.createRange(); rg.selectNodeContents(e);
          const tr = rg.getBoundingClientRect(), er = e.getBoundingClientRect();
          const r = tr.width > 4 && tr.height > 4 && tr.width < er.width * .98 ? tr : er;
          // origin in viewport coords: centred on the ink, then nudged so its start edge stays on screen
          const m = 24, fit = (lo, hi, size) => {
            let o = (lo + hi) / 2;
            o = Math.max(o, (k * hi - size + m) / (k - 1));   // keep the far edge in if it fits
            return Math.min(o, (k * lo - m) / (k - 1));       // the start edge always wins
          };
          const ox = k > 1 ? fit(r.left, r.right, innerWidth) : r.left + r.width / 2;
          const oy = k > 1 ? fit(r.top, Math.min(r.bottom, r.top + innerHeight), innerHeight) : r.top + r.height / 2;
          b.style.transformOrigin = `${ox - br.left}px ${oy - br.top}px`;
          b.style.transition = `transform ${s}s cubic-bezier(.16,1,.3,1)`; b.style.transform = `scale(${k})`; return true; }""",
                                [sel, scale, s])
        if not ok:
            print(f"  ! zoom: no element matches {sel!r}")
            return
        self.zoomed = True
        if sound:
            self.mark(sound, .8)
        self.hold(s)

    def unzoom(self, s: float = .7, sound: str | None = None):
        if sound:
            self.mark(sound, .5)
        self.page.evaluate("""s => { const b = document.body; b.style.transition = `transform ${s}s cubic-bezier(.16,1,.3,1)`;
          b.style.transform = ''; }""", s)
        self.hold(s)
        self.zoomed = False

    def scroll_edge(self, where: str, s: float, sound: str | None = "whoosh"):
        self.scroll_y(0 if where == "top" else self.max_scroll(), s, sound=sound)

    def type_into(self, sel: str, text: str, delay: float = .07, clear: bool = True, sound: str | None = "tick"):
        loc = self.page.locator(sel).first
        try:
            loc.scroll_into_view_if_needed(timeout=3000)
            loc.click(timeout=3000)
            if clear:
                loc.fill("", timeout=3000)
        except Exception as exc:  # noqa: BLE001
            print(f"  ! type {sel!r}: {exc.__class__.__name__}")
            return
        for ch in text:
            loc.press_sequentially(ch, timeout=3000)
            if sound:
                self.mark(sound, .45)
            self.hold(delay)

    # ---- beats
    def run_beat(self, b: dict, aspect: str, caption_style: str):
        if b.get("only") and b["only"] != aspect:
            return
        act = b.get("do", "wait")
        snd = b["sound"] if "sound" in b else "__default__"
        pick = (lambda default: default if snd == "__default__" else snd)
        cap = b.get("caption", "")
        style = b.get("caption_style", caption_style)
        if cap and style == "card":
            if self.zoomed:
                self.unzoom()
            self.card(cap, b.get("caption_sub", ""))
            self.mark("swish", .5, offset=.05)
            self.hold(b.get("caption_hold", 1.2))
            self.card_out()
            cap = ""
        if cap:
            self.caption(cap)
        hold = b.get("hold", 0 if act in ("wait", "type") else .8)
        if act == "scroll":
            to = b.get("to", "bottom")
            if self.zoomed:
                self.unzoom()
            if to in ("top", "bottom"):
                self.scroll_edge(to, b.get("s", 1.1), sound=pick("whoosh"))
            else:
                start = self.page.evaluate("() => scrollY")
                y = self.page.evaluate("""([sel, off]) => { const e = document.querySelector(sel); if (!e) return null;
                  return Math.max(0, Math.min(e.getBoundingClientRect().top + scrollY - innerHeight * off,
                                               document.documentElement.scrollHeight - innerHeight)); }""",
                                       [to, b.get("offset", .12)])
                if y is None:
                    print(f"  ! scroll: no element matches {to!r}")
                else:
                    self.scroll_y(y, b.get("s", 1.1), sound=pick("whoosh") if abs(y - start) > 40 else None)
        elif act == "zoom":
            self.zoom(b["on"], b.get("scale", 1.6), b.get("s", .9), sound=pick("swish"))
        elif act == "unzoom":
            self.unzoom(b.get("s", .7), sound=pick(None))
        elif act == "click":
            self._act(b["on"], "click", pick("pop"), .9)
        elif act == "hover":
            self._act(b["on"], "hover", pick("plip"), .7)
        elif act == "type":
            self.type_into(b["on"], b.get("text", ""), b.get("delay", .07), b.get("clear", True), sound=pick("tick"))
        elif act == "wait":
            self.hold(b.get("s", 1.0))
        elif act == "card":
            if self.zoomed:
                self.unzoom()
            self.card(b.get("title", ""), b.get("sub", ""), b.get("cta", ""))
            s = pick("pop")
            if s:
                self.mark(s, .6, offset=.05)
            self.hold(hold or 1.4)
            self.card_out()
            hold = 0
        else:
            print(f"  ! unknown beat action {act!r} (scroll, zoom, unzoom, click, hover, type, wait, card)")
        if hold:
            self.hold(hold)
        if act == "zoom" and not b.get("keep"):
            self.unzoom(b.get("out_s", .7))
        if cap:
            self.caption_out()
            self.hold(.25)

    def _act(self, sel: str, how: str, sound: str | None, gain: float):
        try:
            loc = self.page.locator(sel).first
            if self.cursor and self.page.evaluate(CURSOR_JS, [sel, self.cursor_s]):
                self.hold(self.cursor_s + .04)
                if how == "click":
                    self.page.evaluate("() => { const c = document.getElementById('mf-cursor'); c.classList.remove('is-press');"
                                       " void c.offsetWidth; c.classList.add('is-press'); }")
            try:
                getattr(loc, how)(timeout=600)
            except Exception:  # noqa: BLE001
                # layers that bob or drift forever never pass Playwright's "stable" check: act on them anyway
                getattr(loc, how)(timeout=1500, force=True)
            if sound:
                self.mark(sound, gain)
        except Exception as exc:  # noqa: BLE001
            print(f"  ! {how} {sel!r}: {exc.__class__.__name__}")


def auto_beats(d: PromoDirector, duration: float, max_beats: int, intro_s: float = 1.6) -> list[dict]:
    """Pick beats from the page's own sections and headings, sized to roughly `duration` seconds."""
    info = d.page.evaluate(AUTO_JS, max_beats)
    secs = info["sections"]
    body = max(6.0, duration - intro_s - 2.4 - 1.0)  # minus the intro, end card, fades
    extras = (1 if info["field"] else 0) + (1 if info["cta"] else 0) + 1
    per = max(1.6, body / max(1, len(secs) + extras))
    beats: list[dict] = []
    zoom_at = len(secs) // 2 if len(secs) > 2 else -1
    for i, s in enumerate(secs):
        beats.append({"do": "scroll", "to": s["sel"], "s": min(1.2, per * .5), "caption": s["caption"],
                      "hold": max(.6, per * .5)})
        if i == zoom_at and s["head"]:
            beats.append({"do": "zoom", "on": s["head"], "scale": 1.5, "s": .8, "hold": .7})
    if info["field"]:
        text = "hello@studio.co" if info["fieldType"] in ("email", "") else "Motion Field"
        beats.append({"do": "scroll", "to": info["field"], "s": .9, "offset": .35, "hold": .3})
        beats.append({"do": "type", "on": info["field"], "text": text, "delay": .06})
    if info["cta"]:
        beats.append({"do": "scroll", "to": info["cta"], "s": .7, "offset": .4, "hold": .2, "sound": None})
        beats.append({"do": "hover", "on": info["cta"], "hold": .9})
    if not secs:
        beats.append({"do": "scroll", "to": "bottom", "s": body * .8, "hold": .6})
    return beats


def record(url: str, aspect: str, out: Path, a, script: dict) -> tuple[Path, PromoDirector]:
    look = dict(script.get("look", {}))
    for k, default in (("bg", "page"), ("fg", "page"), ("accent", "page"), ("font", "")):
        cli = getattr(a, k)
        if cli is not None:
            look[k] = cli
        look.setdefault(k, default)
    end = script.get("end", {})
    end_title = a.end_title or end.get("title") or "Made with Motion Field"
    end_sub = a.end_sub if a.end_sub is not None else end.get("sub", "Recipes for agents · vanilla HTML/CSS/JS")
    end_cta = a.end_cta or end.get("cta", "")
    hold_title = script.get("title_hold", 1.6)
    hold_end = end.get("hold", 1.8 + (.6 if end_cta else 0))
    cap_style = a.caption_style or script.get("caption_style", "lower")

    with sync_playwright() as pw:
        browser, ctx, page, d0, rec, size = open_recording(pw, url, aspect, None, None, look, a.timeout)
        d = PromoDirector(page, look)
        d.t0 = d0.t0
        d.cursor = bool(a.cursor or script.get("cursor"))
        d.cursor_s = float(script.get("cursor_s", .45))
        subtitle = a.subtitle or script.get("subtitle") or page.evaluate(
            "() => document.querySelector('meta[name=description]')?.content || ''")
        if len(subtitle) > 90:
            subtitle = subtitle[:88].rsplit(" ", 1)[0] + "…"
        d.resolve_look()
        title = d.headline(a.title or script.get("title") or "")  # --title / script, else the h1, never the raw <title>
        intro = a.intro or script.get("intro", "cold")
        d.intro(intro, title, subtitle, hold_title)
        if intro == "card":
            d.hold(.3)
        # picked after the intro: a cold open reloads the page, which drops the beat markers
        beats = script.get("beats") or auto_beats(d, a.duration, a.max_beats,
                                                 INTRO_S.get(intro, 1.5) + (hold_title if intro == "card" else 0))
        for i, b in enumerate(beats):
            skip = " (skipped: only " + b["only"] + ")" if b.get("only") and b["only"] != aspect else ""
            print(f"  beat {i + 1}/{len(beats)}: {b.get('do')} {b.get('to') or b.get('on') or ''} {b.get('caption', '')}{skip}".rstrip())
            d.run_beat(b, aspect, cap_style)
        if d.zoomed:
            d.unzoom()
        d.card(end_title, end_sub, end_cta, edge="top")
        d.mark("chime", 1.0, offset=.15)
        d.hold(hold_end)
        close_recording(browser, ctx, page, rec)
    return d.finish(rec, out, a.sfx, a.audio, size), d


def main() -> None:
    ap = argparse.ArgumentParser(description="Directed launch/promo video: cold open, captioned beats, end card + CTA.")
    ap.add_argument("target", help="URL or local file/folder (served automatically)")
    ap.add_argument("--out", default="promo.mp4", help="output video (mp4 if ffmpeg, else webm)")
    ap.add_argument("--script", default=None, help="shots.json with beats (schema in this file's docstring)")
    ap.add_argument("--intro", choices=INTROS, default=None,
                    help="cold (default: the page's own entrance live from frame 0), kinetic (headline slams in over "
                         "the hero, <=1.2 s), card (classic title card), none")
    ap.add_argument("--title", default="", help="kinetic/card headline (default: script, else the page's h1)")
    ap.add_argument("--subtitle", default="", help="card intro subtitle (default: script, else meta description)")
    ap.add_argument("--aspect", choices=list(ASPECTS), default="16:9", help="16:9 (default), 9:16, 1:1")
    ap.add_argument("--both", action="store_true", help="render 16:9 and 9:16 (_16x9 / _9x16 suffixes)")
    ap.add_argument("--bg", default=None, help='card background hex, or "page" (default: the page\'s --bg)')
    ap.add_argument("--fg", default=None, help='card text hex, or "page" (default: the h1\'s colour)')
    ap.add_argument("--accent", default=None, help='accent hex, or "page" (default: the page\'s --accent)')
    ap.add_argument("--font", default=None, help='card font family, e.g. "Baloo 2" (default: the h1\'s own face)')
    ap.add_argument("--end-title", default="", help="end card headline (default: script, else 'Made with Motion Field')")
    ap.add_argument("--end-sub", default=None, help="end card small line")
    ap.add_argument("--end-cta", default="", help='end card button, e.g. "Get tickets → fieldday.club"')
    ap.add_argument("--caption-style", choices=["lower", "card"], default=None, help="lower-third (default) or full card")
    ap.add_argument("--duration", type=float, default=20, help="rough length for auto beats (default 20)")
    ap.add_argument("--max-beats", type=int, default=5, help="max sections for auto beats (default 5)")
    ap.add_argument("--sfx", action="store_true", help="score it with tools/sfx.py, synced to the beats")
    ap.add_argument("--audio", default=None, help="music file to mux (looped/trimmed to length)")
    ap.add_argument("--cursor", action="store_true",
                    help="show a pointer that glides to each hover/click target and pulses on click (script: \"cursor\": true)")
    ap.add_argument("--timeout", type=int, default=30)
    a = ap.parse_args()
    if a.audio and not Path(a.audio).exists():
        ap.error(f"--audio file not found: {a.audio}")
    script = {}
    if a.script:
        try:
            script = json.loads(Path(a.script).read_text())
        except (OSError, json.JSONDecodeError) as exc:
            ap.error(f"--script: {exc}")
        if not isinstance(script.get("beats", []), list):
            ap.error('--script: "beats" must be a list')

    url, httpd = resolve_target(a.target, ap)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    aspects = ["16:9", "9:16"] if a.both else [a.aspect]
    try:
        for asp in aspects:
            dest = out.with_name(f"{out.stem}_{asp.replace(':', 'x')}{out.suffix}") if a.both else out
            print(f"recording {asp} -> {dest}")
            dest, d = record(url, asp, dest, a, script)
            print("wrote", dest, f"({dest.stat().st_size / 1024 / 1024:.1f} MB)",
                  "" if has_ffmpeg() else "(install ffmpeg for MP4 + audio)")
            if a.sfx:
                print("beats:", ", ".join(f"{t - d.lead:.1f}s {n}" for t, n, _ in d.events if n != "tick"))
    finally:
        if httpd:
            httpd.shutdown()


if __name__ == "__main__":
    main()
