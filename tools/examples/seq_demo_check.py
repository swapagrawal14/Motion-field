#!/usr/bin/env python3
"""Playwright check for tools/examples/seq-demo.html (rig-player sequences).

    python3 tools/examples/seq_demo_check.py [--sheet out.png]

Serves the repo root on a free port, then checks: both sequences resolve completed, unknown names reject,
loop + stop resolves { stopped: true }, frame(id) pins, reduced motion resolves at once on the final frame,
zero console errors / failed requests, and no SVG in the DOM. --sheet writes a contact sheet of the kid
jump and hen lay-egg captured from real playback (slowed fps), one tile per frame.
"""
import argparse, functools, http.server, io, socketserver, sys, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    h = functools.partial(Quiet, directory=str(ROOT))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), h)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", help="write a contact sheet PNG of both sequences")
    a = ap.parse_args()
    from playwright.sync_api import sync_playwright
    httpd = serve()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/tools/examples/seq-demo.html"
    errors, fails = [], []
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": 900, "height": 700})
        pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.on("requestfailed", lambda r: fails.append(r.url))
        pg.goto(url)
        pg.evaluate("ready")
        r = pg.evaluate("""async () => { const [k, h] = await ready; const t0 = performance.now();
            const [a, b] = await Promise.all([k.play('jump'), h.play('lay-egg', { blend: true })]);
            return { a, b, ms: performance.now() - t0, kc: k.current, hc: h.current }; }""")
        check(r["a"]["completed"] and r["b"]["completed"], f"jump + lay-egg resolve completed ({r['ms']:.0f} ms)")
        check(r["kc"] == "neutral" and r["hc"] == "neutral", "end: neutral restores the base frame")
        check(r["ms"] > 600, "sequences took real time (holds applied)")
        rej = pg.evaluate("async () => { const [k] = await ready; try { await k.play('nope'); return false; } "
                          "catch (e) { return e.message; } }")
        check(bool(rej), f"unknown sequence rejects ({rej})")
        lp = pg.evaluate("""async () => { const [k] = await ready; const p = k.play('jump', { loop: true, fps: 24 });
            await new Promise((r) => setTimeout(r, 1300)); const mid = k.el.classList.contains('rig--seq');
            k.stop(); const res = await p; return { res, mid, cur: k.current }; }""")
        check(lp["mid"] and lp["res"]["stopped"] and lp["res"]["loops"] >= 1, f"loop runs, stop() resolves ({lp['res']})")
        fr = pg.evaluate("async () => { const [, h] = await ready; h.frame('eggOut'); "
                         "await new Promise((r) => setTimeout(r, 1500)); const c = h.current; h.frame('neutral'); return c; }")
        check(fr == "eggOut", "frame(id) pins past the hold timeout")
        ev = pg.evaluate("seqLog.filter((e) => e[0] === 'start').length")
        check(ev >= 3, f"rig:seqstart/rig:seqend events fire ({ev} starts)")
        svg = pg.evaluate("document.querySelectorAll('svg').length + [...document.images].filter(i => /svg/i.test(i.src)).length")
        check(svg == 0, "no SVG in the DOM")

        sheet = []
        if a.sheet:
            for rid, name in (("kid", "jump"), ("hen", "lay-egg")):
                frames = pg.evaluate(f"(async () => {{ const p = await RigPlayer.mount('#{rid}'); "
                                     f"return p.man.sequences['{name}'].frames; }})()")
                pg.evaluate(f"(async () => {{ const p = await RigPlayer.mount('#{rid}'); "
                            f"window._seqDone = p.play('{name}', {{ fps: 1.5 }}); }})()")
                for f in frames:
                    pg.wait_for_function(f"document.getElementById('{rid}').__rig.current === '{f}'", timeout=10000)
                    pg.wait_for_timeout(120)
                    sheet.append((f"{name}: {f}", pg.locator(f"#{rid}").screenshot()))
                pg.evaluate("_seqDone")

        rp = b.new_page(viewport={"width": 900, "height": 700}, reduced_motion="reduce")
        rp.on("console", lambda m: m.type == "error" and errors.append(m.text))
        rp.on("pageerror", lambda e: errors.append(str(e)))
        rp.goto(url)
        rm = rp.evaluate("""async () => { const [k, h] = await ready; const t0 = performance.now();
            const a = await k.play('jump'); const b = await h.play('lay-egg');
            return { ms: performance.now() - t0, a, b, kc: k.current, hc: h.current }; }""")
        check(rm["a"]["completed"] and rm["ms"] < 400 and rm["kc"] == "recover" and rm["hc"] == "proud",
              f"reduced motion: resolves at once on the final frame ({rm['ms']:.0f} ms, {rm['kc']}, {rm['hc']})")
        b.close()
    httpd.shutdown()
    check(not errors, f"no console errors {errors}")
    check(not fails, f"no failed requests {fails}")

    if a.sheet and sheet:
        from PIL import Image, ImageDraw
        ims = [(t, Image.open(io.BytesIO(png)).convert("RGB")) for t, png in sheet]
        w = max(i.width for _, i in ims); h = max(i.height for _, i in ims)
        cols = 6
        rows = (len(ims) + cols - 1) // cols
        out = Image.new("RGB", (cols * w, rows * (h + 22)), (246, 239, 227))
        d = ImageDraw.Draw(out)
        for n, (t, im) in enumerate(ims):
            x, y = (n % cols) * w, (n // cols) * (h + 22)
            out.paste(im, (x, y)); d.text((x + 8, y + h + 4), t, fill=(59, 42, 30))
        out.save(a.sheet)
        print("wrote", a.sheet)
    print("OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
