#!/usr/bin/env python3
"""2D rigging for generated characters: one neutral drawing in, an acting frame-set out.

Inspired by Swapnil Agrawal's Rigpop family (rigpop, rigpop-talk, rigpop-forge, rigpop-motion): never
redraw a character per frame — EDIT the same neutral image so the body stays identical and only the face or
one limb changes, then register every edit back onto the neutral so the swap never jitters.

    # 1. prompt pack: edit prompts + a chroma-green reference to feed the image model
    python3 tools/rig.py prompts assets/cast/frog.webp --name frog --out rigs/frog/src \\
        --style "flat pastel picture-book, thick dark-brown outline" --poses wave,lean

    # 2. align what the model gave back (green or magenta ground, any size) -> WebP frames + manifest
    python3 tools/rig.py align assets/cast/frog.webp rigs/frog/src/frog-blink.png rigs/frog/src/frog-sing.png \\
        --name frog --out assets/rigs/frog

    # 3. optional part rig: split one cutout into layers for CSS-transform rotation (small angles)
    python3 tools/rig.py parts assets/cast/cat.webp --name cat --out assets/rigs/cat-parts \\
        --part head=70,10,220,190@180,190 --part tail=250,300,104,140@262,420

Then drop `assets/rig-player.js` in the page and mount: <div data-rig="assets/rigs/frog/manifest.json"></div>.
Frames are named by the file stem after the character name ("frog-blink.png" -> "blink"); the reserved
names the player understands are neutral, blink, smile, sing, surprised, talkA, talkO, waveUp, waveDown, lean.
No SVG anywhere: frames are raster WebP, the player swaps <img> layers.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError:  # pragma: no cover
    sys.exit("rig.py needs numpy and Pillow: pip install numpy pillow")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cast_cut import key_alpha, parse_key  # noqa: E402

KEEP = ("Edit this exact image. Keep everything identical: the same character, same body, same pose, same size, "
        "same position in the frame, same framing and canvas, same outline weight, same flat colours and drawing "
        "style, same solid pure chroma green #00FF00 background.")
TAIL = "Everything else stays pixel-identical. No text, no shadow, no motion lines, no new objects, nothing touching the edges."

EXPRESSIONS = {
    "blink": "Change ONLY the eyes: both eyes CLOSED in a gentle blink, drawn as two short curved lines in the outline colour. Mouth unchanged.",
    "smile": "Change ONLY the mouth: a wide happy closed smile with slightly raised cheeks. Eyes unchanged.",
    "sing": "Change ONLY the face: singing happily, mouth open in a round 'O' with a dark inside and a small tongue, eyes squeezed into happy upward curves.",
    "surprised": "Change ONLY the face: SURPRISED, eyes wide open with small pupils, mouth a small open oval 'oh!'.",
    "talkA": "Change ONLY the mouth: open wide for an 'AH' sound (tall open mouth, dark inside, a hint of tongue). Eyes unchanged.",
    "talkO": "Change ONLY the mouth: rounded small 'OO' shape (small round open mouth). Eyes unchanged.",
}
POSES = {
    "waveUp": "Change ONLY one arm (the one on the viewer's right): raised up beside the head, open hand waving hello, palm facing the viewer.",
    "waveDown": "Change ONLY one arm (the one on the viewer's right): raised to shoulder height, open hand tilted outward, mid-wave.",
    "lean": "Change ONLY the upper body: lean the torso and head about 8 degrees toward the viewer's left as if listening; feet stay planted exactly where they are.",
    "point": "Change ONLY one arm (the one on the viewer's right): pointing up and outward with the index finger, like 'look at this!'.",
    "cheer": "Change ONLY both arms: raised up in a happy cheer, hands open.",
}
POSE_ALIAS = {"wave": ["waveUp", "waveDown"]}


# ------------------------------------------------------------------ loading
def load_rgba(path: Path, key: str = "auto") -> np.ndarray:
    """Any image -> RGBA float array. Real transparency is kept; an opaque image is chroma-keyed."""
    im = Image.open(path)
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        a = np.asarray(im.convert("RGBA")).astype(np.float32)
        if (a[..., 3] < 250).mean() > 0.02:  # genuinely transparent
            return a
    rgb = np.asarray(im.convert("RGB")).astype(np.float32)
    return key_alpha(rgb, parse_key(key, rgb))


def bbox(alpha: np.ndarray, thr: float = 128) -> tuple[int, int, int, int]:
    ys, xs = np.where(alpha > thr)
    if not len(xs):
        raise SystemExit("empty frame: nothing opaque after keying (wrong --key?)")
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def resize_rgba(a: np.ndarray, s: float) -> np.ndarray:
    h, w = a.shape[:2]
    nw, nh = max(1, round(w * s)), max(1, round(h * s))
    # premultiply so edges don't pick up the (unmixed) background colour
    pm = a.copy()
    pm[..., :3] *= pm[..., 3:4] / 255.0
    im = Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8), "RGBA").resize((nw, nh), Image.LANCZOS)
    out = np.asarray(im).astype(np.float32)
    al = np.clip(out[..., 3:4], 1e-3, 255) / 255.0
    out[..., :3] = np.where(out[..., 3:4] > 0, np.clip(out[..., :3] / al, 0, 255), 0)
    return out


def place(src: np.ndarray, shape: tuple[int, int], ox: int, oy: int) -> np.ndarray:
    """Paste src (2D or 3D) into zeros(shape) at (ox, oy), clipped."""
    out = np.zeros(shape + src.shape[2:], dtype=src.dtype)
    H, W = shape
    h, w = src.shape[:2]
    x0, y0, x1, y1 = max(0, ox), max(0, oy), min(W, ox + w), min(H, oy + h)
    if x1 > x0 and y1 > y0:
        out[y0:y1, x0:x1] = src[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    return out


# ------------------------------------------------------------------ registration
def is_pose(fid: str) -> bool:
    return any(fid.lower().startswith(p.lower()) for p in list(POSES) + list(POSE_ALIAS))


def register(neutral: np.ndarray, frame: np.ndarray, anchor: str = "body", search: float = 0.18, lower: float = 0.4):
    """Find scale s and offset (x, y) that map frame pixels onto the neutral's pixels.

    body  : maximise mask IoU over the neutral below `lower` of its height (0.4 for face edits; pose frames use
            0.65, the legs and floor, because the arms and torso are what changed)
    full  : maximise IoU over the whole figure
    floor : no search — match bbox height, centre x, and stand on the same floor line (rigpop-forge normalise)
    """
    na, fa = neutral[..., 3], frame[..., 3]
    nb, fb = bbox(na), bbox(fa)
    nh, fh = nb[3] - nb[1], fb[3] - fb[1]
    s0 = nh / fh
    if anchor == "floor":
        s = s0
        x = (nb[0] + nb[2]) / 2 - (fb[0] + fb[2]) / 2 * s
        y = nb[3] - fb[3] * s
        return s, x, y, None

    # work at a reduced resolution where the neutral is ~180 px tall
    r = min(1.0, 180 / nh)
    N = (np.asarray(Image.fromarray(na.astype(np.uint8)).resize(
        (max(1, round(na.shape[1] * r)), max(1, round(na.shape[0] * r))), Image.BILINEAR)) > 128).astype(np.float32)
    m = int(0.3 * max(N.shape))
    shape = (N.shape[0] + 2 * m, N.shape[1] + 2 * m)
    Nc = place(N, shape, m, m)
    top = int((nb[1] + lower * nh) * r) + m if anchor == "body" else 0
    rows = slice(top, shape[0])
    Nr = Nc[rows]
    Nsum = Nr.sum()

    def iou_at(Fm, ox, oy):
        P = place(Fm, shape, ox, oy)[rows]
        inter = (P * Nr).sum()
        return inter / (Nsum + P.sum() - inter + 1e-6)

    def frame_mask(s):
        k = s * r
        return (np.asarray(Image.fromarray(fa.astype(np.uint8)).resize(
            (max(1, round(fa.shape[1] * k)), max(1, round(fa.shape[0] * k))), Image.BILINEAR)) > 128).astype(np.float32)

    def floor_guess(s):
        # centre x and floor line of the frame bbox on the neutral's: a good start for the search
        k = s * r
        ox = ((nb[0] + nb[2]) / 2) * r + m - ((fb[0] + fb[2]) / 2) * k
        oy = nb[3] * r + m - fb[3] * k
        return int(round(ox)), int(round(oy))

    best = (-1.0, s0, 0, 0)
    for s in np.linspace(s0 * (1 - search), s0 * (1 + search), 15):
        Fm = frame_mask(s)
        cx, cy = floor_guess(s)
        for dy in range(-14, 15, 2):
            for dx in range(-14, 15, 2):
                v = iou_at(Fm, cx + dx, cy + dy)
                if v > best[0]:
                    best = (v, s, cx + dx, cy + dy)
    # fine pass: scale +-1.5 %, shift +-2 px
    v0, s1, ox1, oy1 = best
    for s in np.linspace(s1 * 0.985, s1 * 1.015, 7):
        Fm = frame_mask(s)
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                v = iou_at(Fm, ox1 + dx, oy1 + dy)
                if v > best[0]:
                    best = (v, s, ox1 + dx, oy1 + dy)
    v, s, ox, oy = best
    # canvas px at reduced res -> neutral px
    return s, (ox - m) / r, (oy - m) / r, v


def transform(frame: np.ndarray, s: float, x: float, y: float, shape: tuple[int, int]) -> np.ndarray:
    """Scale the frame by s and paste at (x, y) in a canvas of `shape` (neutral pixel space)."""
    F = resize_rgba(frame, s)
    return place(F, shape, int(round(x)), int(round(y)))


def body_iou(a: np.ndarray, b: np.ndarray, lower: float = 0.4) -> float:
    A, B = a[..., 3] > 128, b[..., 3] > 128
    x0, y0, x1, y1 = bbox(a[..., 3])
    top = int(y0 + lower * (y1 - y0))
    A, B = A[top:], B[top:]
    return float((A & B).sum() / max(1, (A | B).sum()))


# ------------------------------------------------------------------ commands
def frame_id(path: Path, name: str) -> str:
    stem = path.stem
    for pre in (name + "-", name + "_", name):
        if name and stem.lower().startswith(pre.lower()) and len(stem) > len(pre):
            stem = stem[len(pre):]
            break
    stem = re.sub(r"[-_]?green$", "", stem)
    parts = re.split(r"[-_ ]+", stem)
    return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:]) if parts else stem


def cmd_align(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = a.name or Path(a.neutral).stem.split("-")[0]
    neutral = load_rgba(Path(a.neutral), a.key)
    x0, y0, x1, y1 = bbox(neutral[..., 3], 8)
    neutral = neutral[y0:y1, x0:x1]
    m = int(max(neutral.shape[:2]) * a.margin)
    shape = (neutral.shape[0] + 2 * m, neutral.shape[1] + 2 * m)
    placed = {"neutral": place(neutral, shape, m, m)}
    stats = {}
    for f in a.frames:
        fid = frame_id(Path(f), name)
        if fid in ("neutral", "base"):
            continue
        fr = load_rgba(Path(f), a.key)
        fx0, fy0, fx1, fy1 = bbox(fr[..., 3], 8)
        fr = fr[fy0:fy1, fx0:fx1]
        lower = 0.65 if is_pose(fid) else 0.4
        s, x, y, score = register(neutral, fr, a.anchor, lower=lower)
        P = transform(fr, s, x + m, y + m, shape)
        placed[fid] = P
        bi = body_iou(placed["neutral"], P, lower)
        stats[fid] = {"scale": round(s, 4), "dx": round(x, 1), "dy": round(y, 1), "bodyIoU": round(bi, 3),
                      "kind": "pose" if is_pose(fid) else "expression"}
        flag = "" if bi >= a.warn else f"   <-- body changed (IoU < {a.warn}): regenerate from the NEUTRAL, or --anchor full"
        print(f"  {fid:10} scale {s:.3f}  shift ({x:+.0f}, {y:+.0f})  body IoU {bi:.3f}{flag}")

    # shared bounding box across every frame (so all frames are one canvas, one floor line)
    U = np.zeros(shape, bool)
    for P in placed.values():
        U |= P[..., 3] > 8
    ys, xs = np.nonzero(U)
    pad = int(max(shape) * 0.02)
    bx0, by0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
    bx1, by1 = min(shape[1], xs.max() + 1 + pad), min(shape[0], ys.max() + 1 + pad)
    k = min(1.0, a.max / max(bx1 - bx0, by1 - by0))
    frames, total = {}, 0
    for fid, P in placed.items():
        crop = P[by0:by1, bx0:bx1]
        im = Image.fromarray(np.clip(crop, 0, 255).astype(np.uint8), "RGBA")
        if k < 1:
            im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        fn = f"{name}-{fid}.webp"
        im.save(out / fn, "WEBP", quality=a.quality, method=6)
        frames[fid] = fn
        total += (out / fn).stat().st_size
        W, H = im.size
    manifest = {
        "version": 1, "name": name, "w": W, "h": H, "base": frames["neutral"], "frames": frames,
        "anchor": a.anchor, "align": stats,
        "hints": {"blinkEvery": [2.6, 6.0], "blinkMs": 120, "talkHoldMs": 90, "react": next(
            (r for r in ("surprised", "smile", "sing") if r in frames), "neutral")},
        "credits": "Frame-set rig by tools/rig.py (Motion Field), technique after Rigpop by Swapnil Agrawal.",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    check_sheet(out, frames, out / "check.png")
    rel = (out / "manifest.json").as_posix()
    (out / "snippet.html").write_text(
        f'<!-- {name}: a rigged cutout. width sets the size; the player keeps the aspect {W}:{H}. -->\n'
        f'<div class="rig" data-rig="{rel}" role="img" aria-label="{name}" tabindex="0" style="width:200px"></div>\n'
        f'<script src="assets/rig-player.js" defer></script>\n')
    print(f"wrote {len(frames)} frames ({total / 1024:.0f} KB) + manifest.json + check.png + snippet.html in {out}")
    print("look at check.png: the onion-skin tile must look like ONE crisp drawing, not a double exposure")
    return 0


def check_sheet(folder: Path, frames: dict, dest: Path, tile: int = 220):
    ims = [(fid, Image.open(folder / fn).convert("RGBA")) for fid, fn in frames.items()]
    cols = len(ims) + 1
    sheet = Image.new("RGB", (tile * cols, tile + 22), (246, 239, 227))
    d = ImageDraw.Draw(sheet)
    onion = None
    for i, (fid, im) in enumerate(ims):
        t = im.copy()
        t.thumbnail((tile - 12, tile - 12))
        sheet.paste(t, (i * tile + (tile - t.width) // 2, (tile - t.height) // 2), t)
        d.text((i * tile + 8, tile + 4), fid, fill=(42, 33, 24))
        o = im.copy()
        o.putalpha(o.getchannel("A").point(lambda v: v * 0.35))
        onion = o if onion is None else Image.alpha_composite(onion, o)
    if onion:
        onion.thumbnail((tile - 12, tile - 12))
        sheet.paste(onion, ((cols - 1) * tile + (tile - onion.width) // 2, (tile - onion.height) // 2), onion)
        d.text(((cols - 1) * tile + 8, tile + 4), "onion skin", fill=(226, 96, 74))
    sheet.save(dest)


def cmd_prompts(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = a.name or Path(a.neutral).stem
    src = load_rgba(Path(a.neutral), a.key)
    x0, y0, x1, y1 = bbox(src[..., 3], 8)
    src = src[y0:y1, x0:x1]
    side = int(max(src.shape[:2]) * 1.35)
    canvas = Image.new("RGBA", (side, side), (0, 255, 0, 255))
    cut = Image.fromarray(np.clip(src, 0, 255).astype(np.uint8), "RGBA")
    canvas.alpha_composite(cut, ((side - cut.width) // 2, (side - cut.height) // 2))
    ref = out / f"{name}-neutral-green.png"
    canvas.convert("RGB").save(ref)

    exprs = [e.strip() for e in a.expressions.split(",") if e.strip()]
    poses = []
    for p in [p.strip() for p in a.poses.split(",") if p.strip()]:
        poses += POSE_ALIAS.get(p, [p])
    style = f" Style lock: {a.style}." if a.style else ""
    who = f" The character is {a.species}." if a.species else ""
    items = []
    for fid in exprs + poses:
        change = EXPRESSIONS.get(fid) or POSES.get(fid)
        if not change:
            raise SystemExit(f"unknown frame '{fid}'. Expressions: {', '.join(EXPRESSIONS)}; poses: {', '.join(POSES)}, wave")
        items.append({"id": fid, "file": f"{name}-{fid}.png", "reference": ref.name,
                      "kind": "expression" if fid in EXPRESSIONS else "pose",
                      "prompt": f"{KEEP}{who}{style} {change} {TAIL}"})
    (out / "prompts.json").write_text(json.dumps({"name": name, "reference": ref.name, "frames": items}, indent=2))
    md = [f"# Rig prompt pack — {name}", "",
          f"Reference image: `{ref.name}` (the neutral on chroma green). **Attach it as the FIRST reference to every "
          "generation.** One generation per frame. Never edit an edit: every frame starts from the neutral, or the "
          "character drifts a little more with each step.", "",
          "Save each result with the file name below, then:", "", "```bash",
          f"python3 tools/rig.py align {a.neutral} {out.as_posix()}/{name}-*.png --name {name} --out assets/rigs/{name}",
          "```", "", "Reject and regenerate any frame where the body, size or outline changed (align prints a body IoU; "
          "under 0.9 means the model redrew the character).", ""]
    for it in items:
        md += [f"## {it['id']} → `{it['file']}` ({it['kind']})", "", "```text", it["prompt"], "```", ""]
    (out / "prompts.md").write_text("\n".join(md))
    print(f"wrote {ref} + prompts.md + prompts.json ({len(items)} frames) in {out}")
    return 0


def parse_part(spec: str):
    m = re.match(r"^([A-Za-z][\w-]*)=(\d+),(\d+),(\d+),(\d+)@(\d+),(\d+)(?::([\d.]+))?$", spec.strip())
    if not m:
        raise SystemExit(f"bad --part '{spec}'. Use name=x,y,w,h@pivotX,pivotY[:degrees] in cutout pixels")
    n, x, y, w, h, px, py, deg = m.groups()
    return n, (int(x), int(y), int(w), int(h)), (int(px), int(py)), float(deg) if deg else None


def cmd_parts(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = a.name or Path(a.cutout).stem
    src = load_rgba(Path(a.cutout), a.key)
    H, W = src.shape[:2]
    body = src.copy()
    parts = []
    default_deg = {"head": 3, "tail": 10, "ear": 6, "wing": 9}
    for z, spec in enumerate(a.part, start=2):
        pn, (x, y, w, h), (px, py), deg = parse_part(spec)
        x, y = max(0, x), max(0, y)
        w, h = min(w, W - x), min(h, H - y)
        crop = src[y:y + h, x:x + w].copy()
        fn = f"{name}-{pn}.webp"
        Image.fromarray(np.clip(crop, 0, 255).astype(np.uint8), "RGBA").save(out / fn, "WEBP", quality=a.quality, method=6)
        # erase the part from the body, but keep a disc around the pivot so the joint never opens a gap
        yy, xx = np.mgrid[y:y + h, x:x + w]
        keep = (xx - px) ** 2 + (yy - py) ** 2 < (0.18 * max(w, h)) ** 2
        body[y:y + h, x:x + w, 3] = np.where(keep, body[y:y + h, x:x + w, 3], 0)
        base_deg = deg if deg is not None else next((v for k, v in default_deg.items() if k in pn.lower()),
                                                    8 if "arm" in pn.lower() else 4)
        parts.append({"name": pn, "file": fn, "z": z, "x": round(x / W * 100, 3), "y": round(y / H * 100, 3),
                      "w": round(w / W * 100, 3), "h": round(h / H * 100, 3),
                      "pivot": [round((px - x) / w * 100, 2), round((py - y) / h * 100, 2)], "swing": base_deg})
    bfn = f"{name}-body.webp"
    Image.fromarray(np.clip(body, 0, 255).astype(np.uint8), "RGBA").save(out / bfn, "WEBP", quality=a.quality, method=6)
    man = {"version": 1, "name": name, "w": W, "h": H, "mode": "parts", "base": bfn, "frames": {"neutral": bfn},
           "parts": parts, "hints": {"note": "keep swings small (<= 10 deg); big moves need drawn pose frames"},
           "credits": "Part rig by tools/rig.py (Motion Field), technique after Rigpop by Swapnil Agrawal."}
    (out / "manifest.json").write_text(json.dumps(man, indent=2))
    prev = Image.new("RGBA", (W, H), (246, 239, 227, 255))
    prev.alpha_composite(Image.open(out / bfn))
    d = ImageDraw.Draw(prev)
    for p in parts:
        px0, py0 = p["x"] * W / 100, p["y"] * H / 100
        pw, ph = p["w"] * W / 100, p["h"] * H / 100
        prev.alpha_composite(Image.open(out / p["file"]), (round(px0), round(py0)))
        d.rectangle([px0, py0, px0 + pw, py0 + ph], outline=(226, 96, 74, 255), width=2)
        cx, cy = px0 + p["pivot"][0] * pw / 100, py0 + p["pivot"][1] * ph / 100
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(226, 96, 74, 255))
    prev.convert("RGB").save(out / "check.png")
    print(f"wrote body + {len(parts)} parts + manifest.json + check.png in {out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="2D rigging: prompt pack, frame aligner, part rig.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("prompts", help="write an edit-prompt pack + chroma-green reference for the image model")
    p.add_argument("neutral", help="the neutral cutout (transparent WebP/PNG) or a flat-ground image")
    p.add_argument("--name", default="")
    p.add_argument("--out", required=True)
    p.add_argument("--species", default="", help='one line, e.g. "a small green frog"')
    p.add_argument("--style", default="", help="style lock repeated in every prompt")
    p.add_argument("--expressions", default="blink,smile,sing,surprised,talkA,talkO")
    p.add_argument("--poses", default="wave,lean", help="comma list: wave (= waveUp,waveDown), lean, point, cheer")
    p.add_argument("--key", default="auto")
    p.set_defaults(fn=cmd_prompts)

    p = sub.add_parser("align", help="key, register and export generated frames as one jitter-free set")
    p.add_argument("neutral")
    p.add_argument("frames", nargs="+")
    p.add_argument("--name", default="")
    p.add_argument("--out", required=True)
    p.add_argument("--key", default="auto", help="RRGGBB or auto (border median); transparent inputs skip keying")
    p.add_argument("--anchor", choices=["body", "full", "floor"], default="body")
    p.add_argument("--max", type=int, default=460, help="longest side of the exported frames")
    p.add_argument("--quality", type=int, default=84)
    p.add_argument("--margin", type=float, default=0.25, help="room around the neutral for poses (fraction)")
    p.add_argument("--warn", type=float, default=0.9, help="body IoU under this is flagged")
    p.set_defaults(fn=cmd_align)

    p = sub.add_parser("parts", help="split a cutout into layers for CSS-transform rotation")
    p.add_argument("cutout")
    p.add_argument("--name", default="")
    p.add_argument("--out", required=True)
    p.add_argument("--part", action="append", required=True, help="name=x,y,w,h@pivotX,pivotY[:degrees]")
    p.add_argument("--key", default="auto")
    p.add_argument("--quality", type=int, default=86)
    p.set_defaults(fn=cmd_parts)

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
