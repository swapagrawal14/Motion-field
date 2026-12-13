#!/usr/bin/env python3
"""Image -> motion: turn ANY flat image (a cover, a poster, a 3D render, a drawing) into a layered, interactive
page and a promo video. The worked example is templates/portfolio-3d/ (Dr. Swapnil Agrawal's 3D cover).

    python3 tools/animate_image.py plan  cover.png --name mine --out work/mine \
        --layer "her|character|the woman sitting on the giant tooth" --layer "plane|prop|a white paper plane" \
        --title PORTFOLIO --likeness photo.jpg
    python3 tools/animate_image.py grid  cover.png --out work/mine/grid.png        # % grid to read positions off
    python3 tools/animate_image.py extract cover.png --box plane=8,10,14,12 --out work/mine/raw   # flat-bg shortcut
    python3 tools/animate_image.py cut   work/mine/layers.json                       # key + register every layer
    python3 tools/animate_image.py build work/mine/layers.json --out sites/mine      # the layered page
    python3 tools/animate_image.py promo work/mine/layers.json --site sites/mine --run  # shots.json + promo.py

The pipeline (each step writes files the next one reads):

1. plan     reads the image: size, aspect, background colour (border median), a 6-colour palette and its accent;
            writes layers.json (the layer plan: one entry per layer, positions as % of the stage), prompts.md /
            prompts.json (an edit-prompt pack for an image model that takes reference images: every layer
            regenerated ALONE on flat chroma green #00FF00 with the source image as the FIRST reference, so the
            look matches) and ANIMATE.md (the checklist). Characters get the rig.py frame pack (blink, waveUp,
            waveDown) as edits of their own neutral.
2. grid     draws a 10 % grid with labels over the image, so an agent (or you) can read each layer's box.
3. extract  the no-generation shortcut: when the source background is flat and a layer does not overlap
            others, crop its box and key the background out directly (cast_cut.py).
4. cut      keys every raw/<id>.png (cast_cut.py; --despill all for white/glossy subjects) into
            <site assets>/layers/<id>.webp, and registers character frames raw/<id>-<frame>.png with
            rig.py align into assets/rigs/<id>/ (blink + wave).
5. build    writes a static page on recipes/image-to-motion/ (stage.css + stage.js + rig-player.js +
            ui-sound.js): optional HTML title letters (extruded, spring on hover, boing on click), cutout
            layers with parallax depth, an effects menu per layer (bob, sway, pop-hover, spin-hover, glow,
            tilt, squash-click), rig blink/wave, particles (sparkle, dust, embers, snow, petals, bubbles),
            rooms that open in a bottom sheet, a magnetic CTA and muted UI sounds. No SVG anywhere.
6. promo    writes promo-shots.json (cold open, a cursor that hovers the title, makes the character wave,
            opens each room) and, with --run, renders promo.py --both --sfx (16:9 + real 9:16).

Always finish with tools/qa.py, tools/design_lint.py and tools/taste_lint.py on the built page.
Credit: Dr. Swapnil Agrawal, BDS · Motion Field.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
ENGINE = REPO / "recipes" / "image-to-motion"
ROLES = ("character", "prop", "title", "fx", "background")
EFFECTS = ("bob", "sway", "pop-hover", "spin-hover", "glow", "tilt", "squash-click", "hair-sway", "blink", "breathe",
           "arm-wave")
PARTICLES = ("sparkle", "dust", "embers", "snow", "petals", "bubbles")

try:
    from PIL import Image, ImageDraw, ImageFilter
    import numpy as np
except ImportError:  # pragma: no cover
    sys.exit("animate_image.py needs Pillow + numpy: pip install pillow numpy")


# ---------------------------------------------------------------------------------------------- analysis
def hexc(c) -> str:
    return "#%02X%02X%02X" % tuple(int(v) for v in c[:3])


def analyse(path: Path) -> dict:
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    b = max(2, int(min(w, h) * .02))
    border = np.concatenate([a[:b].reshape(-1, 3), a[-b:].reshape(-1, 3), a[:, :b].reshape(-1, 3), a[:, -b:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    flat = float(np.mean(np.abs(border - bg).sum(axis=1) < 40))
    q = im.resize((200, max(1, int(200 * h / w)))).quantize(6, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[:18]
    counts = sorted(q.getcolors(), reverse=True)
    colours = [(n, tuple(pal[i * 3:i * 3 + 3])) for n, i in counts]

    def sat(c):
        mx, mn = max(c), min(c)
        return 0 if mx == 0 else (mx - mn) / mx

    accent = max(colours, key=lambda nc: sat(nc[1]) * (max(nc[1]) / 255) ** 1.5 * (nc[0] ** .25))[1]
    # the lit face of the boldest colour, not its shadow: median of the brighter saturated pixels
    mx, mn = a.max(axis=2), a.min(axis=2)
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    m = (s > .55) & (mx > 90)
    if m.mean() > .005:
        px, v = a[m], mx[m]
        accent = tuple(np.median(px[v >= np.percentile(v, 60)], axis=0))
    ink = min(colours, key=lambda nc: sum(nc[1]))[1]
    return {"width": w, "height": h, "aspect": round(w / h, 4), "bg": hexc(bg), "bg_flat": round(flat, 3),
            "palette": [hexc(c) for _, c in colours], "accent": hexc(accent), "ink": hexc(ink)}


# ---------------------------------------------------------------------------------------------- plan
CHAR_PROMPT = ("Recreate ONLY {desc} from the FIRST reference image, exactly as it appears there: same {style}, "
               "same pose, same proportions, same colours, same face and identity{likeness}. Full figure, centred, "
               "generous margin, nothing touching the image edges. Background: perfectly flat solid pure chroma "
               "green #00FF00 everywhere, no floor, no ground shadow, no text, no other objects from the scene.")
PROP_PROMPT = ("Recreate ONLY {desc} from the FIRST reference image, exactly as it appears there: same {style}, "
               "same angle, materials and colours. One object, centred, wide margins, nothing touching the edges. "
               "Background: perfectly flat solid pure chroma green #00FF00, no shadow, no other objects, no text, "
               "no green on the object itself.")
FRAME_PROMPTS = {
    "blink": "Change ONLY the eyes: both eyes gently CLOSED in a natural blink, eyelids matching the skin. Smile unchanged.",
    "waveUp": ("Change ONLY one arm (the viewer's right): raised beside the head, open hand waving hello, palm to the "
               "viewer. Anything it held stays where it was. Bigger happy smile."),
    "waveDown": ("Change ONLY one arm (the viewer's right): raised to shoulder height, open hand tilted outward "
                 "mid-wave, palm to the viewer. Anything it held stays where it was. Bigger happy smile."),
}
EDIT_HEAD = ("Edit this exact image. Keep everything identical: the same character, body, pose, size, position in "
             "the frame, framing and canvas, same {style}, same solid pure chroma green #00FF00 background. ")
EDIT_TAIL = " Everything else stays pixel-identical. No text, no shadow, no motion lines, no new objects."


def parse_layer(spec: str) -> dict:
    parts = [p.strip() for p in spec.split("|")]
    if len(parts) < 2 or parts[1] not in ROLES:
        raise SystemExit(f"--layer {spec!r}: use 'id|role|description' with role in {ROLES}")
    return {"id": parts[0], "role": parts[1], "desc": parts[2] if len(parts) > 2 else parts[0]}


def cmd_plan(a) -> int:
    src = Path(a.image)
    info = analyse(src)
    out = Path(a.out)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    layers = [parse_layer(s) for s in a.layer] or [
        {"id": "hero", "role": "character", "desc": "the main character (describe it)"},
        {"id": "prop1", "role": "prop", "desc": "a floating object (describe it)"},
        {"id": "prop2", "role": "prop", "desc": "another object (describe it)"}]
    style = a.style or "render style, lighting and materials"
    likeness = " (the extra reference photos are the real person: keep the likeness)" if a.likeness else ""
    refs = [str(src.resolve())] + [str(Path(p).resolve()) for p in a.likeness]
    prompts, plan_layers = [], []
    for k, L in enumerate(layers):
        entry = {"id": L["id"], "role": L["role"], "desc": L["desc"], "raw": f"raw/{L['id']}.png",
                 "x": 10 + (k * 23) % 70, "y": 12 + (k * 17) % 50, "w": 26 if L["role"] == "character" else 12,
                 "z": 3, "depth": .25 if L["role"] == "character" else round(.5 + .2 * (k % 4), 2),
                 "effects": ["bob", "pop-hover"] if L["role"] == "prop" else [],
                 "despill": "all", "open": None, "label": L["desc"][:40], "TODO": "set x/y/w (% of stage) from grid.png"}
        if L["role"] == "character":
            entry.update({"rig": True, "frames": ["blink", "waveUp", "waveDown"], "wave": True,
                          "zones": [], "aspect": None})
            prompts.append({"file": f"raw/{L['id']}.png", "refs": refs,
                            "prompt": CHAR_PROMPT.format(desc=L["desc"], style=style, likeness=likeness)})
            for f in entry["frames"]:
                prompts.append({"file": f"raw/{L['id']}-{f}.png", "refs": [f"raw/{L['id']}.png (the neutral, FIRST)"],
                                "prompt": EDIT_HEAD.format(style=style) + FRAME_PROMPTS[f] + EDIT_TAIL})
        elif L["role"] in ("prop", "fx"):
            prompts.append({"file": f"raw/{L['id']}.png", "refs": [str(src.resolve())],
                            "prompt": PROP_PROMPT.format(desc=L["desc"], style=style)})
        plan_layers.append(entry)
    plan = {
        "name": a.name, "source": str(src.resolve()), "credit": a.credit,
        "image": info,
        "palette": {"bg": info["bg"], "ink": info["ink"], "accent": a.accent or info["accent"]},
        "title": ({"text": a.title, "x": 50, "y": 52, "size": "min(19.6vw, 42svh)", "extrude": True,
                   "effect": "spring", "color": a.accent or info["accent"], "mobile": {"y": 31, "size": "21vw"}}
                  if a.title else None),
        "layers": plan_layers,
        "particles": {"kind": a.particles, "count": 36, "color": "#FFFFFF"} if a.particles else None,
        "rooms": [], "page": {"lang": "en", "description": "", "cta": None},
        "site_assets": "assets",
    }
    (out / "layers.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "prompts.json").write_text(json.dumps(prompts, indent=2, ensure_ascii=False), encoding="utf-8")
    md = [f"# Prompt pack — {a.name}", "",
          "One generation per file. Attach the listed references (FIRST = the style to copy). Character frames are "
          "EDITS of that character's own neutral (never edit an edit). Save each result at the file name shown.", ""]
    for p in prompts:
        md += [f"## `{p['file']}`", "", "Refs: " + ", ".join(f"`{r}`" for r in p["refs"]), "", "```text", p["prompt"], "```", ""]
    (out / "prompts.md").write_text("\n".join(md), encoding="utf-8")
    flat = info["bg_flat"] > .85
    checklist = f"""# Animate `{src.name}` — {a.name}

Image {info['width']}x{info['height']} · background {info['bg']} ({'flat: extract can cut layers straight out' if flat else 'not flat: regenerate layers'}) · accent {plan['palette']['accent']} · palette {' '.join(info['palette'])}

1. `python3 tools/animate_image.py grid {src} --out {out}/grid.png`, open it, and set each layer's x / y / w
   (% of the image) in `layers.json`. Add `mobile` overrides (x, y, w) for a portrait phone layout.
2. Get the layers: generate every file in `prompts.md` (an image model with reference images), or for a flat
   background run `extract` with `--box id=x,y,w,h` (percent). Check them side by side; regenerate outliers.
3. `python3 tools/animate_image.py cut {out}/layers.json --site <site>` (keys layers, registers rig frames;
   open `assets/rigs/<id>/check.png`: one crisp drawing, IoU >= 0.9).
4. Fill `rooms` (what each object opens) and `page.cta` with REAL content only, credit exactly as the owner says.
5. `python3 tools/animate_image.py build {out}/layers.json --out <site>` then `qa.py`, `design_lint.py`,
   `taste_lint.py` on `<site>`. Look at the screenshots yourself.
6. `python3 tools/animate_image.py promo {out}/layers.json --site <site> --run` and check frames with ffmpeg.
"""
    (out / "ANIMATE.md").write_text(checklist, encoding="utf-8")
    print(f"wrote {out}/layers.json, prompts.md ({len(prompts)} generations), ANIMATE.md")
    print(f"  bg {info['bg']} flat={info['bg_flat']} accent {plan['palette']['accent']} palette {' '.join(info['palette'])}")
    return 0


# ---------------------------------------------------------------------------------------------- grid / extract
def cmd_grid(a) -> int:
    im = Image.open(a.image).convert("RGB")
    w, h = im.size
    d = ImageDraw.Draw(im)
    for i in range(1, 10):
        x, y = w * i // 10, h * i // 10
        d.line([(x, 0), (x, h)], fill=(255, 0, 140), width=max(1, w // 800))
        d.line([(0, y), (w, y)], fill=(255, 0, 140), width=max(1, w // 800))
        d.text((x + 4, 4), f"{i * 10}%", fill=(255, 0, 140))
        d.text((4, y + 4), f"{i * 10}%", fill=(255, 0, 140))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    print("wrote", out)
    return 0


def cmd_extract_legacy(a) -> int:
    sys.path.insert(0, str(TOOLS))
    from cast_cut import key_out, parse_key  # noqa: E402
    im = Image.open(a.image).convert("RGB")
    w, h = im.size
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    key = a.key if a.key == "auto" else parse_key(a.key)
    if key == "auto":
        key = parse_key(analyse(Path(a.image))["bg"].lstrip("#"))
    bad = 0
    for spec in a.box:
        name, box = spec.split("=")
        x, y, bw, bh = (float(v) for v in box.split(","))
        crop = im.crop((int(x * w / 100), int(y * h / 100), int((x + bw) * w / 100), int((y + bh) * h / 100)))
        tmp = out / f"{name}.crop.png"
        crop.save(tmp)
        try:
            cw, ch, size = key_out(tmp, out / f"{name}.webp", key, a.max, 84, despill=a.despill)
        except SystemExit as e:  # nothing left after keying: wrong box or a non-flat background there
            print(f"  ! {name}: {e} (check the box on grid.png, or use a Ming backend)")
            bad += 1
            continue
        finally:
            tmp.unlink(missing_ok=True)
        print(f"  {name:12} {cw}x{ch}  {size / 1024:.0f} KB")
    return 1 if bad else 0


RIG_MOTION = [  # (name contains, effects, transform-origin, z-bias) for Ming rig parts and any named part
    ("front hair", ["hair-sway"], "50% 4%", 0), ("back hair", ["hair-sway"], "50% 2%", 0), ("hair", ["hair-sway"], "50% 4%", 0),
    ("eyebrow", [], None, 0), ("brow", [], None, 0), ("eye", ["blink"], "50% 55%", 0), ("mouth", [], None, 0),
    ("arm", ["arm-wave"], "50% 6%", 0), ("hand", ["arm-wave"], "50% 6%", 0), ("sleeve", ["arm-wave"], "50% 6%", 0),
    ("topwear", ["breathe"], "50% 100%", 0), ("torso", ["breathe"], "50% 100%", 0), ("body", ["breathe"], "50% 100%", 0),
]


def slug(s: str, i: int) -> str:
    t = "".join(c if c.isalnum() else "-" for c in s.lower()).strip("-")
    while "--" in t:
        t = t.replace("--", "-")
    return (t[:28] or "layer") if t else f"layer-{i}"


def is_background(name: str, k: int, n: int) -> bool:
    return "background" in name.lower() or (k == n and n > 1)


def layers_to_plan(rgba: list, names: list[str], mode: str, src: Path, site: Path, base: str, max_side: int,
                   bg_max: int) -> list[dict]:
    """Ordered full-canvas RGBA layers (front-most first) -> layers.json entries + cropped WebPs in site/base/layers."""
    out = site / base / "layers"
    out.mkdir(parents=True, exist_ok=True)
    n = len(rgba)
    entries, used = [], set()
    for k, (im, name) in enumerate(zip(rgba, names), 1):
        a = np.asarray(im.getchannel("A"))
        ys, xs = np.nonzero(a > 12)
        if not len(xs):
            print(f"  ! layer {k} ({name}) is empty, skipped")
            continue
        W, H = im.size
        x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        cut = im.crop((x0, y0, x1, y1))
        bg = is_background(name, k, n)
        cut.thumbnail((bg_max if bg else max_side,) * 2, Image.LANCZOS)
        lid = slug(name, k)
        while lid in used:
            lid += f"-{k}"
        used.add(lid)
        cut.save(out / f"{lid}.webp", "WEBP", quality=86 if bg else 84, method=6)
        area = (x1 - x0) * (y1 - y0) / (W * H)
        L = {"id": lid, "role": "background" if bg else ("part" if mode == "rig" else "prop"), "desc": name,
             "src": f"{base}/layers/{lid}.webp", "size": list(cut.size),
             "x": round(x0 * 100 / W, 2), "y": round(y0 * 100 / H, 2), "w": round((x1 - x0) * 100 / W, 2),
             "z": n - k + 1, "effects": [], "label": name}
        if bg:
            L["depth"] = 0.05
        elif mode == "rig":
            L.update({"depth": 0.3, "group": "figure"})
            low = name.lower()
            for key, eff, origin, _ in RIG_MOTION:
                if key in low:
                    L["effects"] = list(eff)
                    if origin:
                        L["origin"] = origin
                    break
            if "back hair" in low:
                L["bob_s"] = 6.2
        else:  # design / bbox: front layers parallax harder; small objects float and pop
            L["depth"] = round(0.3 + 0.7 * (n - k) / max(1, n - 1), 2)
            if area < 0.12:
                L["effects"] = ["bob", "pop-hover"]
                L["bob_s"] = round(4.4 + (k % 4) * 0.6, 1)
                L["bob_d"] = round(-0.7 * k, 1)
        entries.append(L)
    return entries


def chroma_layers(image: Path, boxes: list[str], key: str, despill: str) -> tuple[list, list[str]]:
    """Offline fallback: key each --box out of a flat background into a full-canvas RGBA layer; the background
    layer is the source with every cut painted over in the background colour (so parallax shows no ghost)."""
    sys.path.insert(0, str(TOOLS))
    from cast_cut import key_array, parse_key  # noqa: E402
    im = Image.open(image).convert("RGB")
    w, h = im.size
    info = analyse(image)
    k = parse_key(info["bg"].lstrip("#")) if key == "auto" else parse_key(key)
    bgc = np.array([int(info["bg"][i:i + 2], 16) for i in (1, 3, 5)], dtype=np.uint8)
    src = np.asarray(im).copy()
    layers, names = [], []
    for spec in boxes:
        name, box = spec.split("=")
        x, y, bw, bh = (float(v) for v in box.split(","))
        X0, Y0, X1, Y1 = int(x * w / 100), int(y * h / 100), int((x + bw) * w / 100), int((y + bh) * h / 100)
        rgba = key_array(im.crop((X0, Y0, X1, Y1)), k, despill=despill)
        full = np.zeros((h, w, 4), dtype=np.uint8)
        full[Y0:Y1, X0:X1, :3] = np.clip(rgba[..., :3], 0, 255).astype(np.uint8)
        full[Y0:Y1, X0:X1, 3] = (np.clip(rgba[..., 3], 0, 1) * 255).astype(np.uint8)
        if full[..., 3].max() < 128:
            print(f"  ! {name}: nothing left after keying (check the box on grid.png)")
            continue
        m = Image.fromarray((full[..., 3] > 8).astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(9))
        src[np.asarray(m) > 0] = bgc
        layers.append(Image.fromarray(full, "RGBA"))
        names.append(name)
    layers.append(Image.fromarray(src, "RGB").convert("RGBA"))
    names.append("background")
    return layers, names


def cmd_extract(a) -> int:
    if a.backend == "chroma" and not a.site:
        if not a.box:
            raise SystemExit("extract --backend chroma needs --box id=x,y,w,h (percent)")
        return cmd_extract_legacy(a)
    src = Path(a.image)
    out = Path(a.out)
    site = Path(a.site) if a.site else out / "site"
    base = "assets"
    if a.backend == "chroma":
        if not a.box:
            raise SystemExit("extract --backend chroma needs --box id=x,y,w,h (percent)")
        rgba, names = chroma_layers(src, a.box, a.key, a.despill)
        meta = {"backend": "chroma", "mode": "boxes"}
    else:
        sys.path.insert(0, str(TOOLS))
        import ming_layers as ml  # noqa: E402
        backend = {"ming-space": "space", "sglang": "sglang", "local": "local"}[a.backend]
        try:
            m = ml.decompose(src, out / "ming", backend, a.mode, a.layers, a.resolution, a.parts, a.subject, a.boxes,
                             a.prompt_file, a.steps, a.cfg, a.seed, a.space, a.server, a.api_key, a.ming_repo, a.model,
                             a.timeout)
        except ml.MingError as e:
            print(f"  ! Ming backend failed: {e}", file=sys.stderr)
            print("    nothing was faked. Retry later, set HF_TOKEN, use --backend sglang/local, or the offline "
                  "fallback: --backend chroma --box id=x,y,w,h", file=sys.stderr)
            return 3
        rgba = [Image.open(out / "ming" / L["file"]).convert("RGBA") for L in m["layers"]]
        names = [L["name"] for L in m["layers"]]
        meta = {"backend": a.backend, "mode": a.mode, "prompt": m["prompt"], "seconds": m["seconds"]}
        print(f"  Ming returned {len(rgba)} layers in {m['seconds']} s -> {out / 'ming'}/layer_*.png")
    entries = layers_to_plan(rgba, names, meta["mode"] if a.backend != "chroma" else "design", src, site, base,
                             a.max, a.bg_max)
    plan_path = Path(a.plan) if a.plan else out / "layers.json"
    info = analyse(src)
    if plan_path.exists():
        plan = json.loads(plan_path.read_text())
    else:
        plan = {"name": a.name or src.stem, "display_name": a.name or src.stem, "source": str(src.resolve()),
                "credit": a.credit, "image": info,
                "palette": {"bg": info["bg"], "ink": info["ink"], "accent": info["accent"]},
                "title": None, "layers": [], "particles": None, "rooms": [],
                "page": {"lang": "en", "description": f"{src.name} split into layers and brought to life.", "cta": None},
                "site_assets": base}
    plan["layers"] = entries
    plan["stage"] = {"aspect": f"{info['width']} / {info['height']}", "fit": True}
    plan["extract"] = meta
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {plan_path} ({len(entries)} layers) and {site / base / 'layers'}/*.webp")
    for L in entries:
        print(f"  z{L['z']:<2} {L['id']:26} depth {L.get('depth')}  {' '.join(L['effects']) or '-'}")
    print(f"  next: python3 tools/animate_image.py build {plan_path} --out {site}")
    return 0


# ---------------------------------------------------------------------------------------------- cut
def run(cmd: list[str]) -> None:
    print("  $", " ".join(cmd))
    subprocess.run(cmd, check=True)


def cmd_cut(a) -> int:
    plan_path = Path(a.plan)
    plan = json.loads(plan_path.read_text())
    base = plan_path.parent
    site = Path(a.site) / plan.get("site_assets", "assets")
    for L in plan["layers"]:
        raw = base / L.get("raw", f"raw/{L['id']}.png")
        if not raw.exists():
            print(f"  ! {L['id']}: {raw} missing (generate it from prompts.md)")
            continue
        despill = L.get("despill", "edge")
        if L.get("rig"):
            keyed = base / "keyed"
            frames = [raw] + [base / f"raw/{L['id']}-{f}.png" for f in L.get("frames", [])]
            frames = [f for f in frames if f.exists()]
            run([sys.executable, str(TOOLS / "cast_cut.py"), *map(str, frames), "--key", "auto", "--despill", despill,
                 "--keep-canvas", "--out", str(keyed)])
            ks = [keyed / (f.stem + ".png") for f in frames]
            run([sys.executable, str(TOOLS / "rig.py"), "align", str(ks[0]), *map(str, ks[1:]), "--name", L["id"],
                 "--out", str(site / "rigs" / L["id"]), "--max", str(a.rig_max)])
            man = json.loads((site / "rigs" / L["id"] / "manifest.json").read_text())
            L["src"] = f"{plan.get('site_assets', 'assets')}/rigs/{L['id']}/manifest.json"
            L["aspect"] = f"{man['w']} / {man['h']}"
        else:
            run([sys.executable, str(TOOLS / "cast_cut.py"), str(raw), "--key", "auto", "--despill", despill,
                 "--max", str(a.max), "--out", str(site / "layers")])
            out = site / "layers" / (raw.stem + ".webp")
            if raw.stem != L["id"]:
                out.rename(site / "layers" / f"{L['id']}.webp")
            with Image.open(site / "layers" / f"{L['id']}.webp") as im:
                L["size"] = list(im.size)
            L["src"] = f"{plan.get('site_assets', 'assets')}/layers/{L['id']}.webp"
    plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print("updated", plan_path, "(src / size / aspect per layer)")
    return 0


# ---------------------------------------------------------------------------------------------- build
def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


def pos_style(L: dict) -> str:
    st = [f"--x:{L['x']}%", f"--y:{L['y']}%", f"--w:{L['w']}%", f"--z:{L.get('z', 3)}"]
    m = L.get("mobile") or {}
    for k, v in (("x", "--mx"), ("y", "--my"), ("w", "--mw")):
        if k in m:
            st.append(f"{v}:{m[k]}%")
    if L.get("aspect"):
        st.append(f"--ar:{L['aspect']}")
    for k in ("bob_s", "bob_d"):
        if k in L:
            st.append(f"--{k.replace('_', '-')}:{L[k]}s")
    if L.get("fly"):
        st.append(f"--fx:{L['fly'][0]}px;--fy:{L['fly'][1]}px")
    if L.get("glow"):  # per-layer glow colour for the "glow" effect (any CSS colour)
        st.append(f"--glow:{L['glow']}")
    if L.get("origin"):  # transform-origin for sway / wave / blink presets, e.g. "50% 8%"
        st.append(f"--o:{L['origin']}")
    return ";".join(st)


def layer_html(L: dict) -> str:
    eff = " ".join(e for e in L.get("effects", []) if e in EFFECTS)
    depth = f' data-depth="{L["depth"]}"' if L.get("depth") is not None else ""
    if L.get("group"):
        depth += f' data-group="{esc(L["group"])}"'
    label = esc(L.get("label") or L["desc"])
    if L.get("rig"):
        zones = []
        if L.get("wave", True):
            zones.append(f'<button class="itm-zone" type="button" data-wave data-sfx="pop" style="left:18%;right:18%;top:0;height:50%" '
                         f'aria-label="Say hi: {label} waves"><span class="itm-tip">Hi!</span></button>')
        for z in L.get("zones", []):
            zones.append(f'<button class="itm-zone" type="button" data-open="{esc(z["open"])}" data-sfx="pop" '
                         f'style="left:{z["x"]}%;top:{z["y"]}%;width:{z["w"]}%;height:{z["h"]}%" aria-label="{esc(z["label"])}">'
                         f'<span class="itm-tip">{esc(z["label"])}</span></button>')
        return (f'<div class="itm-layer itm-layer--rig" data-effect="{eff}"{depth} style="{pos_style(L)}">\n'
                f'  <div class="itm-rig" data-rig="{esc(L["src"])}" data-rig-hover="off" data-rig-bob="3" role="img" aria-label="{label}"></div>\n'
                + "".join(f"  {z}\n" for z in zones) + "</div>")
    w, h = L.get("size", [400, 400])
    img = f'<img src="{esc(L["src"])}" width="{w}" height="{h}" alt="">'
    if L.get("open") or L.get("href"):
        attr = f'data-open="{esc(L["open"])}"' if L.get("open") else ""
        tag = "button type=\"button\"" if L.get("open") else f'a href="{esc(L["href"])}"'
        close = "button" if L.get("open") else "a"
        inner = f'<{tag} class="itm-hit" {attr} data-sfx="{esc(L.get("sfx", "pop"))}" aria-label="{label}">{img}<span class="itm-tip">{esc(L.get("tip") or label)}</span></{close}>'
    elif L.get("role") in ("part", "background"):
        inner = img  # parts of one picture: the stage carries the label
    else:
        inner = img.replace("alt=\"\"", f'alt="{label}"')
    return f'<div class="itm-layer" data-effect="{eff}"{depth} style="{pos_style(L)}">{inner}</div>'


def room_html(r: dict) -> str:
    items = "".join(
        f'<li class="itm-card"><h3>{esc(i["title"])}</h3>' + (f'<p>{esc(i.get("text"))}</p>' if i.get("text") else "")
        + (f'<a href="{esc(i["href"])}" target="_blank" rel="noopener">{esc(i.get("link") or i["href"])}</a>' if i.get("href") else "")
        + "</li>" for i in r.get("items", []))
    return (f'<section class="itm-room" id="{esc(r["id"])}" data-room aria-labelledby="{esc(r["id"])}-h">\n'
            f'  <h2 id="{esc(r["id"])}-h">{esc(r["title"])}</h2>\n'
            + (f'  <p class="itm-room__lede">{esc(r["lede"])}</p>\n' if r.get("lede") else "")
            + f'  <ul class="itm-cards">{items}</ul>\n</section>')


PAGE_CSS = """@font-face { font-family: "Oswald"; src: url("{fonts}/oswald-var-latin.woff2") format("woff2"); font-weight: 200 700; font-display: swap; }
@font-face { font-family: "Inter"; src: url("{fonts}/inter-var-latin.woff2") format("woff2"); font-weight: 100 900; font-display: swap; }
:root { --bg: {bg}; --ink: {ink}; --accent: {accent}; --muted: color-mix(in srgb, {ink} 62%, {bg}); --surface: color-mix(in srgb, #fff 45%, {bg});
  --itm-title: {title}; --itm-sheet-bg: {bg}; --itm-sheet-ink: {ink}; --r: 22px; --pad: clamp(20px, 4.4vw, 64px); }
html { background: var(--bg); color: var(--ink); }
body { margin: 0; font: 400 17px/1.55 "Inter", system-ui, sans-serif; overflow-x: clip; }
a { color: inherit; } :focus-visible { outline: 3px solid var(--ink); outline-offset: 4px; border-radius: 8px; }
.itm-bar { position: fixed; inset: 0 0 auto; z-index: 20; display: flex; gap: 16px; align-items: center; padding: 16px var(--pad);
  font: 700 14px/1 "Inter", sans-serif; text-transform: uppercase; letter-spacing: .04em; color: var(--accent);
  background: color-mix(in srgb, var(--bg) 86%, transparent); backdrop-filter: blur(10px); }
.itm-bar > span { flex: 1; height: 2px; background: currentColor; }
.itm-bar button { font: 600 12px/1 "Inter", sans-serif; letter-spacing: .06em; text-transform: uppercase; color: var(--ink); min-height: 36px;
  padding: 8px 12px; border-radius: 999px; border: 1.5px solid color-mix(in srgb, var(--ink) 20%, transparent); background: transparent; cursor: pointer; }
.itm-room { max-width: 1200px; margin: 0 auto; padding: clamp(64px, 8vw, 120px) var(--pad) 0; scroll-margin-top: 70px; }
.itm-room h2, .itm-sheet__title { margin: 0 0 12px; font: 700 clamp(44px, 7vw, 96px)/.9 "Oswald", sans-serif; text-transform: uppercase; }
.itm-room__lede { color: var(--muted); max-width: 52ch; margin: 0 0 28px; }
.itm-cards { list-style: none; margin: 0; padding: 0; display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); }
.itm-card { display: flex; flex-direction: column; gap: 8px; padding: 24px; border-radius: var(--r); background: var(--surface);
  box-shadow: 0 24px 60px -30px rgba(0,0,0,.35); transition: transform .45s cubic-bezier(.34,1.56,.64,1); }
.itm-card:hover { transform: translateY(-6px) rotate(-.6deg); }
.itm-card h3 { margin: 0; font: 600 24px/1.05 "Oswald", sans-serif; text-transform: uppercase; }
.itm-card p { margin: 0; color: var(--muted); font-size: 15.5px; }
.itm-card a { margin-top: auto; font-weight: 600; font-size: 14px; min-height: 44px; display: inline-flex; align-items: center; word-break: break-word; }
.itm-sheet__top { display: flex; justify-content: flex-end; }
.itm-sheet__close { min-height: 44px; padding: 8px 16px; border-radius: 999px; border: 1.5px solid var(--ink); background: transparent; font-weight: 600; cursor: pointer; }
.itm-cta { display: flex; justify-content: center; padding: clamp(64px, 8vw, 120px) var(--pad); }
.itm-cta a { display: inline-grid; place-items: center; width: 210px; aspect-ratio: 1; border-radius: 50%; background: var(--accent); color: #fff;
  text-decoration: none; text-align: center; padding: 24px; font: 600 21px/1.05 "Oswald", sans-serif; text-transform: uppercase;
  box-shadow: 0 24px 44px -18px color-mix(in srgb, var(--accent) 80%, #000); transition: translate .5s cubic-bezier(.34,1.56,.64,1); }
.itm-foot { padding: 40px var(--pad); color: var(--muted); font-size: 14px; text-align: center; }
"""


def rel(from_dir: Path, target: Path) -> str:
    return Path(os.path.relpath(target, from_dir)).as_posix()


def cmd_build(a) -> int:
    plan = json.loads(Path(a.plan).read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pal = plan["palette"]
    assets = out / plan.get("site_assets", "assets")
    if a.link:  # reference the engine in place (recipe demos inside this repo)
        css_href, js_href = rel(out, ENGINE / "stage.css"), rel(out, ENGINE / "stage.js")
        rig_href, snd_href = rel(out, REPO / "assets/rig-player.js"), rel(out, REPO / "assets/ui-sound.js")
        fonts = rel(out, Path(a.fonts) if a.fonts else REPO / "templates/portfolio-3d/assets/fonts")
    else:
        assets.mkdir(parents=True, exist_ok=True)
        for f in (ENGINE / "stage.css", ENGINE / "stage.js", REPO / "assets/rig-player.js", REPO / "assets/ui-sound.js"):
            shutil.copy2(f, assets / f.name)
        fsrc = Path(a.fonts) if a.fonts else REPO / "templates/portfolio-3d/assets/fonts"
        (assets / "fonts").mkdir(exist_ok=True)
        for f in fsrc.glob("*"):
            shutil.copy2(f, assets / "fonts" / f.name)
        b = plan.get("site_assets", "assets")
        css_href, js_href, rig_href, snd_href, fonts = f"{b}/stage.css", f"{b}/stage.js", f"{b}/rig-player.js", f"{b}/ui-sound.js", f"{b}/fonts"
    t = plan.get("title")
    title_html = ""
    if t:
        cls = "itm-title itm-title--extrude" if t.get("extrude") else "itm-title"
        m = t.get("mobile", {})
        st = f"--x:{t.get('x', 50)}%;--y:{t.get('y', 50)}%;--fs:{t.get('size', '18vw')};--z:{t.get('z', 1)}"
        if m:
            st += f";--mty:{m.get('y', t.get('y', 50))}%;--mfs:{m.get('size', t.get('size'))}"
        title_html = f'<h1 class="{cls}" data-itm-title data-effect="{esc(t.get("effect", "spring"))}" data-sfx="boing" style="{st}">{esc(t["text"])}</h1>'
    layers = "\n".join(layer_html(L) for L in plan["layers"] if L.get("src"))
    missing = [L["id"] for L in plan["layers"] if not L.get("src")]
    p = plan.get("particles")
    parts = (f'<canvas class="itm-particles" data-itm-particles="{esc(p["kind"])}" data-count="{p.get("count", 36)}" '
             f'data-color="{esc(p.get("color", "#fff"))}" aria-hidden="true"></canvas>') if p else ""
    rooms = "\n".join(room_html(r) for r in plan.get("rooms", []))
    cta = plan.get("page", {}).get("cta")
    cta_html = (f'<div class="itm-cta"><a href="{esc(cta["href"])}" data-magnetic data-sfx="success">{esc(cta["label"])}</a></div>' if cta else "")
    name = plan.get("display_name") or plan["name"]
    credit = plan.get("credit", "")
    page_title = f"{name} · {t['text'].title()}" if t else name
    st = plan.get("stage") or {}
    stage_cls, stage_style = "itm-stage", ""
    if st.get("fit") and st.get("aspect"):
        aw, ah = (float(v) for v in st["aspect"].split("/"))
        stage_cls += " itm-stage--fit"
        stage_style = f' style="--stage-ar:{st["aspect"]};--stage-arn:{aw / ah:.4f}"'
        if not any(L.get("role") == "background" for L in plan["layers"]):
            stage_style = stage_style[:-1] + f';--itm-bg:{pal["bg"]}"'
    css = PAGE_CSS
    for k, v in {"{fonts}": fonts, "{bg}": pal["bg"], "{ink}": pal["ink"], "{accent}": pal["accent"],
                 "{title}": (t or {}).get("color", pal["accent"])}.items():
        css = css.replace(k, v)
    doc = f"""<!doctype html>
<html lang="{esc(plan.get('page', {}).get('lang', 'en'))}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(page_title)}</title>
<meta name="description" content="{esc(plan.get('page', {}).get('description', ''))}">
<link rel="stylesheet" href="{css_href}">
<style>
{css}</style>
<!-- built by tools/animate_image.py (Motion Field, credit: Dr. Swapnil Agrawal, BDS). house-rule: no-svg -->
</head>
<body>
<header class="itm-bar"><b>{esc(name)}</b><span aria-hidden="true"></span><button type="button" data-sfx-toggle aria-pressed="false">Sound <span data-sfx-status>muted</span></button></header>
<main>
<section class="{stage_cls}" data-itm-stage aria-label="{esc(name)}"{stage_style}>
{title_html}
{layers}
{parts}
</section>
{rooms}
{cta_html}
</main>
<footer class="itm-foot">{esc(credit)}</footer>
<script src="{snd_href}" defer></script>
<script src="{rig_href}" defer></script>
<script src="{js_href}" defer></script>
</body>
</html>
"""
    (out / "index.html").write_text(doc, encoding="utf-8")
    print(f"wrote {out}/index.html ({len(plan['layers']) - len(missing)} layers, {len(plan.get('rooms', []))} rooms)")
    if missing:
        print("  ! skipped layers with no src (run cut first):", ", ".join(missing))
    print(f"  next: python3 tools/qa.py {out}/ && python3 tools/design_lint.py {out}/ && python3 tools/taste_lint.py {out}/")
    return 0


# ---------------------------------------------------------------------------------------------- promo
def cmd_promo(a) -> int:
    plan = json.loads(Path(a.plan).read_text())
    beats = [{"do": "wait", "s": 1.2, "caption": a.caption or "Now it moves", "hold": 0}]
    t = plan.get("title")
    if t:
        n = len(t["text"])
        beats.append({"do": "hover", "on": ".itm-title .itm-l:nth-child(1)", "hold": .2, "caption": "Every letter springs"})
        beats.append({"do": "click", "on": f".itm-title .itm-l:nth-child({max(2, n // 2 - 1)})", "hold": .3, "sound": "boing"})
        beats.append({"do": "click", "on": f".itm-title .itm-l:nth-child({n})", "hold": .4, "sound": "boing"})
    rooms = {r["id"]: r["title"] for r in plan.get("rooms", [])}
    for L in plan["layers"]:
        if L.get("rig") and L.get("wave", True):
            beats.append({"do": "click", "on": f".itm-layer--rig [data-wave]", "hold": 1.1, "caption": "Say hi", "sound": "plip"})
            break
    groups = [L for L in plan["layers"] if L.get("group") and "arm-wave" in L.get("effects", [])]
    if groups:
        beats.append({"do": "click", "on": f'.itm-layer[data-group="{groups[0]["group"]}"] img', "hold": 1.6,
                      "caption": "Say hi", "sound": "plip"})
    seen = set()
    for L in plan["layers"]:
        targets = []
        if L.get("open") and L["open"] not in seen:
            targets.append((f'[data-open="{L["open"]}"]', L["open"]))
        for z in L.get("zones", []):
            if z["open"] not in seen:
                targets.append((f'.itm-zone[data-open="{z["open"]}"]', z["open"]))
        for sel, room in targets:
            seen.add(room)
            beats.append({"do": "click", "on": sel, "hold": 1.4, "caption": f"{L.get('tip') or L.get('label') or L['id']} → {rooms.get(room, room)}"})
            beats.append({"do": "click", "on": ".itm-sheet__close", "hold": .3, "sound": "swish"})
            if len(seen) >= a.max_rooms:
                break
        if len(seen) >= a.max_rooms:
            break
    if plan.get("page", {}).get("cta"):
        beats.append({"do": "scroll", "to": ".itm-cta", "s": .9, "offset": .5, "hold": .2})
        beats.append({"do": "hover", "on": ".itm-cta a", "hold": .8})
    shots = {"intro": "cold", "cursor": True, "cursor_s": .38,
             "look": {"bg": plan["palette"]["bg"], "fg": plan["palette"]["ink"], "accent": plan["palette"]["accent"], "font": "Oswald"},
             "beats": beats,
             "end": {"title": plan.get("display_name") or plan["name"], "sub": a.end_sub or "", "cta": a.end_cta or "", "hold": 2.2}}
    site = Path(a.site)
    dest = site / "promo-shots.json"
    dest.write_text(json.dumps(shots, indent=2, ensure_ascii=False), encoding="utf-8")
    cmd = [sys.executable, str(TOOLS / "promo.py"), str(site) + "/", "--script", str(dest), "--both", "--sfx",
           "--out", a.out]
    print("wrote", dest, f"({len(beats)} beats)")
    print("  $", " ".join(cmd))
    if a.run:
        subprocess.run(cmd, check=True)
    return 0


def add_extract_args(p, auto: bool = False) -> None:
    p.add_argument("--backend", choices=["ming-space", "sglang", "local", "chroma"], default="ming-space" if auto else "chroma",
                   help="ming-space = public HF Space (ZeroGPU), sglang = your SGLang server, local = official infer.py, "
                        "chroma = offline crop + key of a flat background (--box)")
    if not auto:
        p.add_argument("--site", default="", help="site folder: WebP layers go to <site>/assets/layers and layers.json "
                                                  "is written (omit with chroma for the old raw-crop behaviour)")
        p.add_argument("--plan", default="", help="layers.json to update (default <out>/layers.json)")
    p.add_argument("--name", default=""); p.add_argument("--credit", default="")
    p.add_argument("--box", action="append", default=[], help="chroma: id=x,y,w,h in percent of the image")
    p.add_argument("--key", default="auto"); p.add_argument("--despill", choices=["edge", "all"], default="edge")
    p.add_argument("--max", type=int, default=900, help="longest side of a part/prop WebP (default 900)")
    p.add_argument("--bg-max", type=int, default=1600, help="longest side of the background WebP")
    sys.path.insert(0, str(TOOLS))
    import ming_layers as ml  # noqa: E402
    ml.add_args(p, with_backend=False)


def cmd_auto(a) -> int:
    out = Path(a.out)
    name = a.name or Path(a.image).stem
    work = Path(a.work) if a.work else out.parent / f"{out.name}-work"
    a.site, a.plan, a.out = str(out), str(work / "layers.json"), str(work)
    if not a.name:
        a.name = name
    rc = cmd_extract(a)
    if rc:
        return rc
    if a.particles:
        plan = json.loads(Path(a.plan).read_text())
        plan["particles"] = {"kind": a.particles, "count": 36, "color": "#FFFFFF"}
        Path(a.plan).write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    b = argparse.Namespace(plan=a.plan, out=str(out), link=False, fonts="")
    cmd_build(b)
    if a.reel:
        pr = argparse.Namespace(plan=a.plan, site=str(out), out=str(out / "promo.mp4"), caption="", end_sub="",
                                end_cta="", max_rooms=3, run=True)
        cmd_promo(pr)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Image -> layered interactive page -> promo video (Motion Field).",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="read the image, write layers.json + prompt pack + ANIMATE.md")
    p.add_argument("image"); p.add_argument("--name", required=True); p.add_argument("--out", required=True)
    p.add_argument("--layer", action="append", default=[], help="'id|role|description'; role: " + ", ".join(ROLES))
    p.add_argument("--title", default="", help="text to rebuild as HTML letters (e.g. PORTFOLIO)")
    p.add_argument("--style", default="", help="style lock, e.g. '3D Pixar-style render, soft studio light'")
    p.add_argument("--likeness", action="append", default=[], help="real photo(s) of the person, extra references")
    p.add_argument("--accent", default="", help="override the detected accent hex")
    p.add_argument("--particles", choices=PARTICLES, default=None)
    p.add_argument("--credit", default="", help="footer credit, exactly as the owner wants it")
    p.set_defaults(fn=cmd_plan)
    p = sub.add_parser("grid", help="draw a labelled 10%% grid over the image"); p.add_argument("image"); p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_grid)
    p = sub.add_parser("extract", help="split the image into layers: Ming (Space / SGLang / local) or the chroma fallback")
    p.add_argument("image"); p.add_argument("--out", required=True)
    add_extract_args(p)
    p.set_defaults(fn=cmd_extract)
    p = sub.add_parser("auto", help="one command: extract -> build (-> promo reel with --reel)")
    p.add_argument("image"); p.add_argument("--out", required=True, help="the site folder to write")
    p.add_argument("--work", default="", help="working folder (default: <out>/../<name>-work)")
    add_extract_args(p, auto=True)
    p.add_argument("--reel", action="store_true", help="also render the promo (16:9 + 9:16, sfx, cursor)")
    p.add_argument("--particles", choices=PARTICLES, default=None)
    p.set_defaults(fn=cmd_auto)
    p = sub.add_parser("cut", help="key raw layers (cast_cut.py) and register rig frames (rig.py align)")
    p.add_argument("plan"); p.add_argument("--site", required=True); p.add_argument("--max", type=int, default=440)
    p.add_argument("--rig-max", type=int, default=1100)
    p.set_defaults(fn=cmd_cut)
    p = sub.add_parser("build", help="write the layered page from layers.json")
    p.add_argument("plan"); p.add_argument("--out", required=True)
    p.add_argument("--link", action="store_true", help="reference the engine in this repo instead of copying it")
    p.add_argument("--fonts", default="", help="folder with oswald-var-latin.woff2 + inter-var-latin.woff2")
    p.set_defaults(fn=cmd_build)
    p = sub.add_parser("promo", help="write promo-shots.json for promo.py (and --run it)")
    p.add_argument("plan"); p.add_argument("--site", required=True); p.add_argument("--out", default="promo.mp4")
    p.add_argument("--caption", default=""); p.add_argument("--end-sub", default=""); p.add_argument("--end-cta", default="")
    p.add_argument("--max-rooms", type=int, default=3); p.add_argument("--run", action="store_true")
    p.set_defaults(fn=cmd_promo)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
