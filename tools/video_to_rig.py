#!/usr/bin/env python3
"""Video -> smooth frame rig: key an image-to-video clip of a character on green into a rig-player manifest.

    # frames first (24 fps PNGs), e.g. ffmpeg -i kid.mp4 -vf fps=24 frames/f%04d.png
    python3 tools/video_to_rig.py frames/ --name kid-smooth --out assets/rigs/kid-smooth \\
        --seq idle:0-46:loop --seq wave:46-94 --seq jump:108-210 --seq dance:228-318:loop \\
        --neutral 0 --height 400 --drop-shadow

Why: a generated clip is far smoother than 6 hand-picked keyframes, but its raw frames are heavy, its
green is never pure (#6FCC50, not #00FF00), the model paints a soft ground shadow and the odd dust speck.
This tool:
  * keeps unique drawings only: clips animated "on twos" repeat every frame, so take every --step (2)
    source frame and play at --fps (12); consecutive identical drawings collapse to one id (held by repeating it);
  * keys adaptively: m = g - max(r, b), t = m / (S * mk) where mk is the background's own m and S a local
    brightness scale (1 in the open, ~0.8 under the ground shadow), alpha ramps from t=--lo (opaque) to --hi (clear);
    edges are unmixed against S * bg and green spill is clamped (as tools/cast_cut.py does);
  * --drop-shadow finds the painted ground shadow (bottom band, colour cosine > 0.995 to the bg, brightness
    0.35-0.98 of it, opened ~7 px) and keys it away with the rest of the ground;
  * drops connected components < 2% of the largest (dust, sparks), feathers alpha 3 px at clipped frame borders;
  * one union crop for every frame (feet stay anchored, no per-frame recentre), scaled to --height, WebP.

Sequence ranges are 0-based source frame indices (start-end inclusive). Output: <out>/<id>.webp + manifest.json
in the assets/rig-player.js format (frames, sequences{frames,fps,loop}, anchor feet). No SVG anywhere.
Technique credit: Dr. Swapnil Agrawal, BDS (Motion Field).
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

try:
    import numpy as np
    from PIL import Image
    from scipy import ndimage as ndi
except ImportError:  # pragma: no cover
    sys.exit("video_to_rig.py needs numpy, Pillow and scipy: pip install numpy pillow scipy")


def bg_colour(a: np.ndarray) -> np.ndarray:
    """Median of the top-left/top-right border strips (the floor/shadow sits at the bottom)."""
    h = a.shape[0]
    strips = np.concatenate([a[:h // 2, :6].reshape(-1, 3), a[:h // 2, -6:].reshape(-1, 3), a[:6].reshape(-1, 3)])
    return np.median(strips, axis=0)


def shadow_scale(a: np.ndarray, bg: np.ndarray, band: float = 0.30, open_px: int = 7) -> np.ndarray:
    """Local brightness scale S of the background: ~ratio under a painted ground shadow, 1 elsewhere."""
    h, w, _ = a.shape
    S = np.ones((h, w), np.float32)
    y0 = int(h * (1 - band))
    sub = a[y0:]
    dot = (sub * bg).sum(2)
    norm = np.linalg.norm(sub, axis=2) * np.linalg.norm(bg) + 1e-6
    cos = dot / norm
    ratio = (sub.sum(2) / (bg.sum() + 1e-6))
    mask = (cos > 0.995) & (ratio > 0.35) & (ratio < 0.98)
    mask = ndi.binary_opening(mask, structure=np.ones((open_px, open_px), bool))
    if not mask.any():
        return S
    s = np.where(mask, ratio, 1.0).astype(np.float32)
    # extend the shadow scale a few px under the character's edge pixels, then soften
    s = ndi.grey_erosion(s, size=(9, 9))
    s = ndi.gaussian_filter(s, 2.0)
    S[y0:] = np.minimum(1.0, s)
    # blend the band's top edge so there is no seam
    ramp = np.clip(np.arange(h - y0) / 12.0, 0, 1)[:, None]
    S[y0:] = 1.0 - (1.0 - S[y0:]) * ramp
    return S


def key_frame(a: np.ndarray, bg: np.ndarray, lo: float, hi: float, drop_shadow: bool,
              speck: float, feather: int) -> np.ndarray:
    """RGB float -> RGBA uint8 with the green ground (and its shadow) removed."""
    S = shadow_scale(a, bg) if drop_shadow else np.ones(a.shape[:2], np.float32)
    mk = max(1.0, float(bg[1] - max(bg[0], bg[2])))
    m = a[..., 1] - np.maximum(a[..., 0], a[..., 2])
    t = m / (S * mk)
    alpha = 1.0 - np.clip((t - lo) / (hi - lo), 0.0, 1.0)
    # unmix edge pixels against the local background colour
    k = S[..., None] * bg[None, None, :]
    af = np.clip(alpha, 1e-3, 1.0)[..., None]
    rgb = np.clip(np.where(af > 0.995, a, (a - (1 - af) * k) / af), 0, 255)
    semi = alpha < 0.98
    g = rgb[..., 1]
    rgb[..., 1] = np.where(semi, np.minimum(g, np.maximum(rgb[..., 0], rgb[..., 2]) + 12), g)
    alpha = np.where(alpha < 0.04, 0.0, alpha)
    # dust specks: keep components >= speck * largest
    lab, n = ndi.label(alpha > 0.15)
    if n > 1:
        sizes = ndi.sum(np.ones_like(alpha), lab, index=np.arange(1, n + 1))
        keep = np.zeros(n + 1, bool)
        keep[1:] = sizes >= speck * sizes.max()
        solid = keep[lab]
        solid = ndi.binary_dilation(solid, iterations=3)  # keep the soft rim around kept parts
        alpha = np.where(solid, alpha, 0.0)
    # feather where the drawing is clipped by the frame border
    if feather > 0:
        h, w = alpha.shape
        ys = np.minimum(np.arange(h), np.arange(h)[::-1])[:, None]
        xs = np.minimum(np.arange(w), np.arange(w)[::-1])[None, :]
        alpha = alpha * np.clip((np.minimum(ys, xs) + 0.5) / feather, 0, 1)
    rgb = np.where(alpha[..., None] > 0.004, rgb, 0)
    return np.dstack([rgb, alpha * 255]).round().astype(np.uint8)


def _job(args):
    path, lo, hi, drop, speck, feather, bg = args
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)
    if bg is None:
        bg = bg_colour(a)
    return key_frame(a, np.asarray(bg, np.float32), lo, hi, drop, speck, feather)


def parse_seq(s: str):
    parts = s.split(":")
    if len(parts) < 2:
        raise argparse.ArgumentTypeError(f"--seq {s}: want name:start-end[:loop]")
    a, b = (int(v) for v in parts[1].split("-"))
    return parts[0], a, b, len(parts) > 2 and parts[2] == "loop"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("frames", type=Path, help="folder of source PNGs (sorted by name = frame order)")
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seq", type=parse_seq, action="append", required=True, help="name:start-end[:loop] (0-based)")
    ap.add_argument("--neutral", type=int, default=0, help="source index of the rest pose")
    ap.add_argument("--step", type=int, default=2, help="take every Nth source frame (2 = clip animated on twos)")
    ap.add_argument("--fps", type=float, default=12)
    ap.add_argument("--height", type=int, default=400)
    ap.add_argument("--quality", type=int, default=78)
    ap.add_argument("--drop-shadow", action="store_true", help="key the painted ground shadow away")
    ap.add_argument("--lo", type=float, default=0.2)
    ap.add_argument("--hi", type=float, default=0.88)
    ap.add_argument("--speck", type=float, default=0.02)
    ap.add_argument("--feather", type=int, default=3)
    ap.add_argument("--pad", type=int, default=6)
    ap.add_argument("--same", type=float, default=0.6, help="mean abs RGBA diff below which two drawings are one")
    ap.add_argument("--bg", default="auto", help="RRGGBB or auto (median of the upper border)")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()

    files = sorted(p for p in a.frames.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
    if not files:
        sys.exit(f"no frames in {a.frames}")

    def picks(s, e):
        s = s + (s % a.step)  # snap to the drawing grid
        return [i for i in range(s, min(e, len(files) - 1) + 1, a.step)]

    need = sorted({a.neutral, *[i for _, s, e, _ in a.seq for i in picks(s, e)]})
    bg = None if a.bg == "auto" else [int(a.bg.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    if bg is None:
        bg = bg_colour(np.asarray(Image.open(files[a.neutral]).convert("RGB"), dtype=np.float32)).tolist()
    jobs = [(files[i], a.lo, a.hi, a.drop_shadow, a.speck, a.feather, bg) for i in need]
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        keyed = dict(zip(need, ex.map(_job, jobs)))

    # single union crop: feet stay where the clip put them
    union = np.zeros(next(iter(keyed.values())).shape[:2], bool)
    for k in keyed.values():
        union |= k[..., 3] > 20
    ys, xs = np.nonzero(union)
    H, W = union.shape
    x0, x1 = max(0, xs.min() - a.pad), min(W, xs.max() + 1 + a.pad)
    y0, y1 = max(0, ys.min() - a.pad), min(H, ys.max() + 1 + a.pad)
    sc = a.height / (y1 - y0)
    ow, oh = max(1, round((x1 - x0) * sc)), a.height

    # unique drawings: collapse consecutive repeats (in source order) to one id
    a.out.mkdir(parents=True, exist_ok=True)
    ids, last_id, last_small = {}, None, None
    for i in need:
        small = np.asarray(Image.fromarray(keyed[i][y0:y1, x0:x1]).resize((96, 96)), np.float32)
        if last_small is not None and np.abs(small - last_small).mean() < a.same and i - prev <= a.step:
            ids[i] = last_id
        else:
            last_id = "neutral" if i == a.neutral else f"f{i:03d}"
            ids[i] = last_id
            last_small = small
        prev = i
    ids[a.neutral] = "neutral"
    files_out = {}
    for i in need:
        fid = ids[i]
        if fid in files_out:
            continue
        name = f"{a.name}-{fid}.webp"
        im = Image.fromarray(keyed[i][y0:y1, x0:x1], "RGBA").resize((ow, oh), Image.LANCZOS)
        im.save(a.out / name, "WEBP", quality=a.quality, method=6, alpha_quality=90)
        files_out[fid] = name

    seqs = {}
    for name, s, e, loop in a.seq:
        seqs[name] = {"frames": [ids[i] for i in picks(s, e)], "fps": a.fps, "loop": loop}
    man = {
        "version": 1, "name": a.name, "w": ow, "h": oh, "base": files_out["neutral"],
        "frames": {"neutral": files_out["neutral"], **{k: v for k, v in files_out.items() if k != "neutral"}},
        "anchor": "feet", "sequences": seqs,
        "source": {"crop": [int(x0), int(y0), int(x1), int(y1)], "step": a.step, "drawings": len(files_out)},
        "hints": {"blinkEvery": [99, 99], "react": "neutral"},
        "credits": "Video rig by tools/video_to_rig.py (Motion Field), technique by Dr. Swapnil Agrawal, BDS.",
    }
    (a.out / "manifest.json").write_text(json.dumps(man, indent=2))
    total = sum((a.out / f).stat().st_size for f in files_out.values())
    print(f"{a.name}: {len(files_out)} drawings {ow}x{oh}, crop x{x0}-{x1} y{y0}-{y1}, {total / 1e6:.2f} MB -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
