#!/usr/bin/env python3
"""Limb rigs v2 for HUMAN characters: separately generated body parts with round joint caps -> one cut-out puppet.

`rig.py parts` (v1) crops rectangles out of a single drawing, so anything past ~10 degrees opens a seam at the
joint. v2 never cuts: the image model draws every part as its OWN clean piece of the same character, each joint
end a full round cap. The child's cap and the parent's cap are circles centred on the same pivot, so the joint
stays closed at ANY angle (the upper piece's cap simply covers the lower one, like a split-pin paper puppet).

    # 1. prompt pack (one generation per part; L/R limbs are mirrored from one drawing so they always match)
    python3 tools/limb_rig.py prompts ref.png --name doc --out rigsrc/doc \\
        --who "a cartoon storybook woman dentist, white coat over teal scrubs" --style "flat pastel picture-book"

    # 2. generate each prompt with ref.png attached; save as rigsrc/doc/doc-<part>.png (flat #00FF00 ground)

    # 3. build: key -> WebP, scale parts to one another, auto pivots (joint-cap centroids), manifest + QA sheets
    python3 tools/limb_rig.py build --src rigsrc/doc --name doc --out assets/rigs/doc-parts \\
        [--pivot forearmR=61,40] [--at head=210,22] [--scale head=1.05] [--z head=6]

    # 4. page: <div data-limb-rig="assets/rigs/doc-parts/manifest.json"></div> + assets/limb-rig.js
    #    MFLimb.mount(el, url) -> { pose({upperArmR: 150}, 400, "outBack"), wave(), walk(), nod(), point(), idle() }

Manifest (version 2, mode "limbs"):
    "parts": { "<name>": { "src": "doc-head.webp", "pivot": [x, y],   # px in the part's own image: the joint-cap centre
                            "parent": "torso", "at": [x, y],          # px in the PARENT's image where the pivot sits
                            "z": 2, "size": [w, h], "rest": 0 } }     # draw order, image size, rest angle (deg)
    "root": "torso", "rootAt": [x, y] (canvas px of the torso pivot), "w"/"h" canvas size.
Overrides: --pivot NAME=x,y and --at NAME=x,y (part / parent px, see check.png), --scale NAME=k, --z, --rest.
Raster only: every part is a WebP from the image model; the player only rotates/translates them on a canvas.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import deque
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError:  # pragma: no cover
    sys.exit("limb_rig.py needs numpy and Pillow: pip install numpy pillow")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cast_cut import key_alpha, parse_key  # noqa: E402

# ------------------------------------------------------------------ the skeleton
# R/L are the CHARACTER's right/left (front view: R is on the viewer's left). A part with "mirror" is the
# horizontal flip of the drawing named there. "kind": limb (vertical, caps at both ends), end (cap at top only),
# head (neck cap at bottom), torso (sockets: neck, shoulders, hips).
SKELETON = {
    "torso":     {"file": "torso", "kind": "torso", "parent": None, "z": 30},
    "head":      {"file": "head", "kind": "head", "parent": "torso", "socket": "neck", "z": 20},
    "upperArmR": {"file": "upperArm", "kind": "limb", "parent": "torso", "socket": "shoulderR", "z": 50, "rest": 7},
    "forearmR":  {"file": "forearm", "kind": "end", "parent": "upperArmR", "socket": "distal", "z": 40, "rest": -3},
    "upperArmL": {"mirror": "upperArmR", "parent": "torso", "socket": "shoulderL", "z": 50, "rest": -7},
    "forearmL":  {"mirror": "forearmR", "parent": "upperArmL", "socket": "distal", "z": 40, "rest": 3},
    "thighR":    {"file": "thigh", "kind": "limb", "parent": "torso", "socket": "hipR", "z": 12, "rest": 2},
    "shinR":     {"file": "shin", "kind": "end", "parent": "thighR", "socket": "distal", "z": 10, "rest": -2},
    "thighL":    {"mirror": "thighR", "parent": "torso", "socket": "hipL", "z": 12, "rest": -2},
    "shinL":     {"mirror": "shinR", "parent": "thighL", "socket": "distal", "z": 10, "rest": 2},
}
# default scale: drawn length (height of the opaque piece) as a fraction of the torso's height, or match the
# width of the joint cap it meets (keeps sleeve/trouser widths continuous across a joint)
PLAN = {
    "head": {"len": 0.95},
    "forearm": {"len": 0.92},
    "upperArm": {"matchWidth": ("forearm", "top")},
    "shin": {"len": 0.98},
    "thigh": {"matchWidth": ("shin", "top")},
}

ROUND = ("Every joint end is a smooth, full, ROUND half-circle cap the same width as the limb, outlined all the way "
         "round (a split-pin paper-puppet joint), so the pieces can overlap and rotate without a gap.")
RULES = ("One single piece, centred, upright, filling about 60-70% of the canvas height, wide empty margin on every "
         "side. The thick outline sits directly on the background: NO white sticker border, NO halo, NO hollow or "
         "green-filled shapes. Solid flat pure chroma green #00FF00 background. No text, no shadow, no other objects.")
PROMPTS = {
    "head": "Draw ONLY the HEAD of this exact character as an isolated paper-puppet piece: same face, hair and skin, "
            "front view. Below the chin a short neck column that ends in a solid filled round cap at the bottom "
            "(skin-coloured, not hollow). No body, no collar.",
    "torso": "Draw ONLY the TORSO of this exact character as an isolated paper-puppet piece: clothing from the collar "
             "down to the hips, front view, symmetrical. NO head, NO neck (just the open collar), NO arms and NO "
             "sleeves: the shoulders are smooth rounded caps where the arms attach, the bottom edge at the hips is a "
             "smooth rounded line.",
    "upperArm": "A single SHORT sleeve piece for a paper puppet of this character: the right UPPER ARM ONLY (shoulder "
                "to elbow), a short rounded capsule / pill shape standing vertically, about 2.2 times as tall as it is "
                "wide. Both ends are full half-circle round caps. NO crease, NO cuff, NO dividing line across it, NO "
                "forearm, NO hand: one plain short capsule.",
    "forearm": "Draw ONLY the right FOREARM WITH HAND of this exact character as an isolated paper-puppet piece, "
               "hanging straight down: the top is a smooth round half-circle cap (the elbow, same width as the "
               "sleeve), then the cuff, then a relaxed open hand, fingers together pointing down, palm to the viewer, "
               "thumb on the viewer's left. No upper arm, no body.",
    "thigh": "A single SHORT trouser piece for a paper puppet of this character: the right THIGH ONLY (hip to knee), a "
             "short rounded capsule / pill shape standing vertically, about 2 times as tall as it is wide. Both ends "
             "are full half-circle round caps. NO crease, NO hem, NO dividing line across it, NO shin, NO shoe.",
    "shin": "Draw ONLY the right SHIN WITH FOOT of this exact character as an isolated paper-puppet piece, standing "
            "vertically: the top is a smooth round half-circle cap (the knee, same width as the trouser leg), the hem "
            "at the ankle, then the shoe, toe pointing slightly to the viewer's right, flat on the ground. No thigh, "
            "no body.",
}


# ------------------------------------------------------------------ image helpers
def load_part(path: Path, key: str, peel: int) -> np.ndarray:
    """Generated piece -> tight RGBA crop of its largest island, light halo peeled off."""
    im = Image.open(path)
    if im.mode == "RGBA" and (np.asarray(im)[..., 3] < 250).mean() > 0.02:
        a = np.asarray(im).astype(np.float32)
    else:
        rgb = np.asarray(im.convert("RGB")).astype(np.float32)
        a = key_alpha(rgb, parse_key(key, rgb))
    a = keep_largest(a)
    if peel:
        a = peel_halo(a, peel)
        a = keep_largest(a)
    ys, xs = np.where(a[..., 3] > 8)
    if not len(xs):
        raise SystemExit(f"{path}: nothing left after keying")
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()


def keep_largest(a: np.ndarray) -> np.ndarray:
    """Zero every opaque island except the biggest (stray specks, a second piece the model added)."""
    m = a[..., 3] > 24
    H, W = m.shape
    f = 4  # label on a downsampled grid: fast in pure numpy/python, then upsample the winning label
    sm = m[: H // f * f, : W // f * f].reshape(H // f, f, W // f, f).any(axis=(1, 3))
    lab = np.zeros(sm.shape, np.int32)
    best, best_n, cur = 0, 0, 0
    h, w = sm.shape
    for y0, x0 in zip(*np.nonzero(sm)):
        if lab[y0, x0]:
            continue
        cur += 1
        n, q = 0, deque([(y0, x0)])
        lab[y0, x0] = cur
        while q:
            y, x = q.popleft()
            n += 1
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < h and 0 <= xx < w and sm[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = cur
                    q.append((yy, xx))
        if n > best_n:
            best, best_n = cur, n
    keep = np.zeros((H, W), bool)
    up = np.repeat(np.repeat(lab == best, f, 0), f, 1)
    keep[: up.shape[0], : up.shape[1]] = up
    # dilate one block so the upsampled edge never clips antialiasing
    keep = keep | np.roll(keep, f, 0) | np.roll(keep, -f, 0) | np.roll(keep, f, 1) | np.roll(keep, -f, 1)
    out = a.copy()
    out[..., 3] = np.where(keep, out[..., 3], 0)
    return out


def peel_halo(a: np.ndarray, steps: int, lum: float = 205.0) -> np.ndarray:
    """Strip a white 'sticker' border: repeatedly remove light pixels that touch transparency (stops at the outline)."""
    out = a.copy()
    L = out[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32)
    for _ in range(steps):
        al = out[..., 3] > 24
        clear = ~al
        edge = al & (np.roll(clear, 1, 0) | np.roll(clear, -1, 0) | np.roll(clear, 1, 1) | np.roll(clear, -1, 1))
        kill = edge & (L > lum)
        if not kill.any():
            break
        out[..., 3] = np.where(kill, 0, out[..., 3])
    return out


def open_neck(a: np.ndarray, mode) -> np.ndarray:
    """Clear the dark outline + chin shadow on top of the torso's neck stub. The torso draws OVER the head's neck,
    so that outline would show as a line across the throat; once cleared, the head's own neck shows through.
    mode 'auto': drop top rows until 3 rows in a row have a light centre (skin), capped at 8% of the height;
    an int clears exactly that many rows."""
    H, W = a.shape[:2]
    if str(mode) != "auto":
        n = int(mode)
    else:
        ys = np.nonzero((a[..., 3] > 128).any(axis=1))[0]
        if not len(ys):
            return a
        y, light, n = int(ys[0]), 0, 0
        while y < min(H, ys[0] + int(0.08 * H)):
            xs = np.nonzero(a[y, :, 3] > 128)[0]
            c = a[y, int(xs.mean())] if len(xs) else None
            lum = 0.0 if c is None else float(c[:3] @ np.array([0.299, 0.587, 0.114], np.float32))
            light = light + 1 if (c is not None and c[3] > 250 and lum > 135) else 0
            y += 1
            if light >= 3:
                n = y - 3 - int(ys[0])
                break
        n = int(ys[0]) + n
    out = a.copy()
    out[:n, :, 3] = 0
    if n + 2 <= H:  # feather the cut so it never reads as an edge
        out[n:n + 2, :, 3] *= np.array([[0.35], [0.75]], np.float32)
    return out


def resize(a: np.ndarray, s: float) -> np.ndarray:
    h, w = a.shape[:2]
    nw, nh = max(1, round(w * s)), max(1, round(h * s))
    pm = a.copy()
    pm[..., :3] *= pm[..., 3:4] / 255.0
    o = np.asarray(Image.fromarray(np.clip(pm, 0, 255).astype(np.uint8), "RGBA").resize((nw, nh), Image.LANCZOS)).astype(np.float32)
    al = np.clip(o[..., 3:4], 1e-3, 255) / 255.0
    o[..., :3] = np.where(o[..., 3:4] > 0, np.clip(o[..., :3] / al, 0, 255), 0)
    return o


def widths(m: np.ndarray):
    """Per row: (left, right) of the opaque span, or None."""
    rows = []
    for r in m:
        xs = np.nonzero(r)[0]
        rows.append((int(xs[0]), int(xs[-1])) if len(xs) else None)
    return rows


def cap(m: np.ndarray, end: str):
    """Centre + radius of the round joint cap at the top or bottom end of a vertical piece."""
    H = m.shape[0]
    rows = widths(m)
    band = range(int(H * 0.08), int(H * 0.28)) if end == "top" else range(int(H * 0.72), int(H * 0.92))
    ws = [rows[y][1] - rows[y][0] + 1 for y in band if rows[y]]
    r = float(np.median(ws)) / 2 if ws else H * 0.1
    ys = [y for y in range(H) if rows[y]]
    y = ys[0] + r if end == "top" else ys[-1] - r
    yi = int(min(max(y, 0), H - 1))
    span = rows[yi] or rows[ys[len(ys) // 2]]
    return [ (span[0] + span[1]) / 2, y ], r


def torso_sockets(m: np.ndarray, r_arm: float, r_leg: float, r_neck: float):
    H, W = m.shape
    rows = widths(m)
    ys = [y for y in range(H) if rows[y]]
    top, bot = ys[0], ys[-1]
    cx = float(np.mean([(rows[y][0] + rows[y][1]) / 2 for y in ys]))
    # neck: first opaque row in the centre column, tucked a little under the collar
    col = np.nonzero(m[:, int(cx)])[0]
    neck = [cx, float(col[0]) + r_neck * 0.9 if len(col) else top + 0.06 * H]
    # shoulders: the first row (top 35%) where the torso reaches 92% of its upper-body width
    upper = [y for y in ys if y < top + 0.35 * (bot - top)]
    wmax = max(rows[y][1] - rows[y][0] for y in upper)
    sy = next(y for y in upper if rows[y][1] - rows[y][0] >= 0.92 * wmax)
    l, rgt = rows[sy]
    shoulderR = [l + r_arm * 0.95, sy + r_arm * 0.55]    # character's right = viewer's left
    shoulderL = [rgt - r_arm * 0.95, sy + r_arm * 0.55]
    hy = bot - r_leg * 1.15
    hipR = [cx - r_leg * 1.0, hy]
    hipL = [cx + r_leg * 1.0, hy]
    return {"neck": neck, "shoulderR": shoulderR, "shoulderL": shoulderL, "hipR": hipR, "hipL": hipL}


def parse_xy(specs):
    out = {}
    for s in specs or []:
        n, v = s.split("=", 1)
        out[n.strip()] = [float(t) for t in v.split(",")]
    return out


def parse_num(specs):
    return {s.split("=", 1)[0].strip(): float(s.split("=", 1)[1]) for s in specs or []}


# ------------------------------------------------------------------ matrices (2x3 affine, same maths as limb-rig.js)
def mat_mul(a, b):
    return [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
            a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]]


def T(x, y):
    return [1, 0, 0, 1, x, y]


def R(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [c, s, -s, c, 0, 0]


def world(man, angles, root_xy=None, root_deg=0.0):
    parts, out = man["parts"], {}

    def go(n):
        if n in out:
            return out[n]
        p = parts[n]
        ang = p.get("rest", 0) + angles.get(n, 0)
        if p["parent"]:
            base = mat_mul(go(p["parent"]), T(*p["at"]))
        else:
            base = T(*(root_xy or man["rootAt"]))
            ang += root_deg
        out[n] = mat_mul(mat_mul(base, R(ang)), T(-p["pivot"][0], -p["pivot"][1]))
        return out[n]

    for n in parts:
        go(n)
    return out


def render(man, folder: Path, angles, size=None, bg=(246, 239, 227, 255), marks=False, imgs=None):
    W, H = man["w"], man["h"]
    canvas = Image.new("RGBA", (W, H), bg)
    M = world(man, angles)
    imgs = imgs or {n: Image.open(folder / p["src"]).convert("RGBA") for n, p in man["parts"].items()}
    for n in sorted(man["parts"], key=lambda k: man["parts"][k]["z"]):
        m = M[n]
        # PIL wants the inverse map (output -> input)
        a, b, c, d, e, f = m
        det = a * d - b * c
        inv = [d / det, -c / det, (c * f - d * e) / det, -b / det, a / det, (b * e - a * f) / det]
        layer = imgs[n].transform((W, H), Image.AFFINE, (inv[0], inv[1], inv[2], inv[3], inv[4], inv[5]), Image.BICUBIC)
        canvas.alpha_composite(layer)
    if marks:
        d = ImageDraw.Draw(canvas)
        for n, p in man["parts"].items():
            m = M[n]
            x = m[0] * p["pivot"][0] + m[2] * p["pivot"][1] + m[4]
            y = m[1] * p["pivot"][0] + m[3] * p["pivot"][1] + m[5]
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(226, 60, 74, 255))
    if size:
        canvas.thumbnail(size)
    return canvas


# ------------------------------------------------------------------ commands
def cmd_prompts(a) -> int:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    who = f" The character is {a.who}." if a.who else ""
    style = f" Style lock: {a.style}, same outline weight and flat colours as the reference." if a.style else ""
    items = []
    for f, body in PROMPTS.items():
        items.append({"part": f, "file": f"{a.name}-{f}.png", "reference": Path(a.ref).name,
                      "prompt": f"{body}{who}{style} {ROUND if f != 'torso' else ''} {RULES}".replace("  ", " ")})
    (out / "prompts.json").write_text(json.dumps({"name": a.name, "reference": Path(a.ref).name, "parts": items}, indent=2))
    md = [f"# Limb-rig prompt pack — {a.name}", "",
          f"Attach `{Path(a.ref).name}` (the full-body character, front view, A-pose, flat #00FF00) as the reference "
          "to EVERY generation, one generation per part. Left limbs are mirrored from the right ones by the build, so "
          "the pair always matches. Reject a piece that: has a line/crease across a capsule (the model drew a whole "
          "arm), a white sticker border it can't peel, a hollow green cap, or a second object.", "",
          "```bash", f"python3 tools/limb_rig.py build --src {out.as_posix()} --name {a.name} --out assets/rigs/{a.name}-parts",
          "```", ""]
    for it in items:
        md += [f"## {it['part']} → `{it['file']}`", "", "```text", it["prompt"], "```", ""]
    (out / "prompts.md").write_text("\n".join(md))
    print(f"wrote prompts.md + prompts.json ({len(items)} parts) in {out}")
    return 0


def cmd_build(a) -> int:
    src, out = Path(a.src), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = a.name
    ov_pivot, ov_at, ov_scale = parse_xy(a.pivot), parse_xy(a.at), parse_num(a.scale)
    ov_z, ov_rest = parse_num(a.z), parse_num(a.rest)

    def find(f):
        for ext in ("png", "webp", "jpg"):
            p = src / f"{name}-{f}.{ext}"
            if p.exists():
                return p
        raise SystemExit(f"missing {src}/{name}-{f}.png (see prompts.md)")

    raw = {f: load_part(find(f), a.key, a.peel) for f in PROMPTS}
    torso_h = raw["torso"].shape[0]
    # target scale: torso to --torso px tall, everything else relative to it
    k0 = a.torso / torso_h
    scale = {"torso": k0}
    for f in ("head", "forearm", "shin"):
        scale[f] = PLAN[f]["len"] * a.torso / raw[f].shape[0]
    for f in ("upperArm", "thigh"):
        other, end = PLAN[f]["matchWidth"]
        _, r_other = cap(raw[other][..., 3] > 128, end)
        _, r_self = cap(raw[f][..., 3] > 128, "top")
        scale[f] = (r_other * scale[other]) / r_self
    for f in list(scale):
        scale[f] *= ov_scale.get(f, 1.0)
    img = {f: resize(raw[f], scale[f]) for f in raw}
    if a.open_neck:
        img["torso"] = open_neck(img["torso"], a.open_neck)
    mask = {f: img[f][..., 3] > 128 for f in img}

    # joint geometry
    geo = {}
    for f in ("upperArm", "thigh"):
        (tp, tr), (bp, br) = cap(mask[f], "top"), cap(mask[f], "bottom")
        geo[f] = {"pivot": tp, "r": tr, "distal": bp}
    for f in ("forearm", "shin"):
        tp, tr = cap(mask[f], "top")
        geo[f] = {"pivot": tp, "r": tr}
    # head: neck cap at the bottom
    hp, hr = cap(mask["head"], "bottom")
    geo["head"] = {"pivot": [hp[0], hp[1] - hr * 0.2], "r": hr}
    sock = torso_sockets(mask["torso"], geo["upperArm"]["r"], geo["thigh"]["r"], geo["head"]["r"])
    tmask = mask["torso"]
    ys = np.nonzero(tmask.any(axis=1))[0]
    geo["torso"] = {"pivot": [(sock["hipR"][0] + sock["hipL"][0]) / 2, float(sock["hipR"][1])], **sock}

    files = {}
    for f, im in img.items():
        fn = f"{name}-{f}.webp"
        Image.fromarray(np.clip(im, 0, 255).astype(np.uint8), "RGBA").save(out / fn, "WEBP", quality=a.quality, method=6)
        files[f] = fn
        files[f + "@mirror"] = None

    parts = {}
    for n, spec in SKELETON.items():
        if "mirror" in spec:
            base = SKELETON[spec["mirror"]]
            f = base["file"]
            w = img[f].shape[1]
            fn = f"{name}-{f}-mirror.webp"
            if not files[f + "@mirror"]:
                Image.fromarray(np.clip(img[f][:, ::-1], 0, 255).astype(np.uint8), "RGBA").save(out / fn, "WEBP", quality=a.quality, method=6)
                files[f + "@mirror"] = fn
            g = geo[f]
            pivot = [w - 1 - g["pivot"][0], g["pivot"][1]]
            kind, mirrored = base["kind"], True
        else:
            f, fn, kind, mirrored = spec["file"], files[spec["file"]], spec["kind"], False
            pivot = list(geo[f]["pivot"])
        if spec["parent"] is None:
            at = None
        elif spec["socket"] == "distal":
            pf = SKELETON[spec["parent"]].get("file") or SKELETON[SKELETON[spec["parent"]]["mirror"]]["file"]
            d = geo[pf]["distal"]
            pw = img[pf].shape[1]
            at = [pw - 1 - d[0], d[1]] if "mirror" in SKELETON[spec["parent"]] else list(d)
        else:
            at = list(geo["torso"][spec["socket"]])
        pivot = ov_pivot.get(n, pivot)
        at = ov_at.get(n, at)
        h, w = img[f].shape[:2]
        p = {"src": fn, "pivot": [round(v, 1) for v in pivot], "parent": spec["parent"],
             "z": int(ov_z.get(n, spec["z"])), "size": [w, h], "rest": ov_rest.get(n, spec.get("rest", 0)),
             "kind": kind}
        if at is not None:
            p["at"] = [round(v, 1) for v in at]
        if mirrored:
            p["mirrorOf"] = spec["mirror"]
        parts[n] = p

    # canvas: rest pose bbox + headroom for raised arms / swinging legs
    man = {"version": 2, "mode": "limbs", "name": name, "root": "torso", "w": 10, "h": 10, "rootAt": [0, 0], "parts": parts}
    M = world(man, {})
    xs, ys2 = [], []
    for n, p in parts.items():
        w, h = p["size"]
        for cx, cy in ((0, 0), (w, 0), (0, h), (w, h)):
            m = M[n]
            xs.append(m[0] * cx + m[2] * cy + m[4])
            ys2.append(m[1] * cx + m[3] * cy + m[5])
    x0, x1, y0, y1 = min(xs), max(xs), min(ys2), max(ys2)
    arm = parts["upperArmR"]["size"][1] + parts["forearmR"]["size"][1]
    padx, padtop, padbot = arm * 0.9, arm * 0.35, 8  # room for a horizontal point/reach
    man["w"] = int(math.ceil(x1 - x0 + 2 * padx))
    man["h"] = int(math.ceil(y1 - y0 + padtop + padbot))
    man["rootAt"] = [round(-x0 + padx, 1), round(-y0 + padtop, 1)]
    man["floor"] = round(y1 - y0 + padtop, 1)
    man["hints"] = {"note": "parts drawn separately with round joint caps; any angle stays closed. Joint limits are advisory.",
                    "limits": {"head": [-25, 25], "upperArmR": [-40, 175], "upperArmL": [-175, 40],
                               "forearmR": [-150, 20], "forearmL": [-20, 150],
                               "thighR": [-60, 60], "thighL": [-60, 60], "shinR": [-5, 110], "shinL": [-110, 5]}}
    man["credits"] = "Limb rig by tools/limb_rig.py (Motion Field), parts generated separately by an image model."
    (out / "manifest.json").write_text(json.dumps(man, indent=2))

    # QA: rest pose with pivots, plus extreme poses (the joints must stay closed)
    imgs = {n: Image.open(out / p["src"]).convert("RGBA") for n, p in parts.items()}
    poses = [("rest", {}),
             ("wave", {"upperArmR": 150, "forearmR": -70, "head": -8}),
             ("reach", {"upperArmR": 95, "forearmR": -10, "upperArmL": -95, "forearmL": 10}),
             ("stride", {"thighR": 35, "shinR": 50, "thighL": -30, "shinL": -5, "upperArmR": -25, "upperArmL": -25}),
             ("bend", {"forearmR": -140, "forearmL": 140, "shinR": 100, "shinL": -100, "head": 22})]
    tiles = [render(man, out, ang, size=(360, 520), marks=(lbl == "rest"), imgs=imgs) for lbl, ang in poses]
    sheet = Image.new("RGB", (sum(t.width for t in tiles) + 10 * (len(tiles) + 1), max(t.height for t in tiles) + 30), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    x = 10
    for (lbl, _), t in zip(poses, tiles):
        sheet.paste(t, (x, 26), t)
        d.text((x + 4, 6), lbl, fill=(40, 40, 40))
        x += t.width + 10
    sheet.save(out / "check.png")
    print(f"wrote {len(parts)} parts ({len(img)} drawings + mirrors), manifest.json, check.png in {out}")
    for n, p in parts.items():
        print(f"  {n:10s} z={p['z']:2d} pivot={p['pivot']} at={p.get('at')} size={p['size']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Limb rigs v2: separately generated parts with round joint caps.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prompts", help="write the per-part prompt pack")
    p.add_argument("ref", help="full-body reference (front view, A-pose, flat #00FF00)")
    p.add_argument("--name", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--who", default="")
    p.add_argument("--style", default="")
    p.set_defaults(fn=cmd_prompts)
    p = sub.add_parser("build", help="key, scale, pivot and export a limb rig")
    p.add_argument("--src", required=True, help="folder with <name>-head/torso/upperArm/forearm/thigh/shin.png")
    p.add_argument("--name", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--torso", type=int, default=300, help="torso height in exported px (sets the rig size)")
    p.add_argument("--key", default="auto")
    p.add_argument("--peel", type=int, default=14, help="px of light sticker-border to peel off each piece (0 = off)")
    p.add_argument("--quality", type=int, default=88)
    p.add_argument("--open-neck", default="auto", help="clear the torso neck-stub outline: auto | N rows | 0 = off")
    p.add_argument("--pivot", action="append", help="NAME=x,y in the part's exported px")
    p.add_argument("--at", action="append", help="NAME=x,y in the parent's exported px")
    p.add_argument("--scale", action="append", help="DRAWING=k multiplier (head, torso, upperArm, forearm, thigh, shin)")
    p.add_argument("--z", action="append", help="NAME=z")
    p.add_argument("--rest", action="append", help="NAME=deg")
    p.set_defaults(fn=cmd_build)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
