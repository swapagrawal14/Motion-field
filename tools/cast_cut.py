#!/usr/bin/env python3
"""Cut a generated character out of its flat background into a transparent WebP.

    python3 tools/cast_cut.py assets/cast/raw/*.png --out assets/cast --key FF00FF
    python3 tools/cast_cut.py raw/frog.png --out assets/cast --key 00FF00 --max 460 --quality 84
    python3 tools/cast_cut.py raw/frog.png --out assets/cast --key auto     # read the key off the border

Why: image models will not reliably give you a transparent PNG, but they will reliably give you a
character on a solid colour. Key that colour out, unmix the anti-aliased edge (so no magenta or green
fringe), crop to the alpha bounding box and export WebP at 2x the display size. That is the whole
difference between a sticker cast and a cut-out that looks wrong on every background.

--key accepts RRGGBB or "auto" (median of the image border). Magenta and chroma green get a dedicated
"key-ness" matte that survives a slightly off key, a vignette or a haze; any other colour uses RGB distance.
`key_alpha()` (0..255) is reused by tools/rig.py, `key_array()` (alpha 0..1, no crop) by tools/expressions.py.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image
except ImportError:  # pragma: no cover
    sys.exit("cast_cut.py needs numpy and Pillow: pip install numpy pillow")


def border_key(a: np.ndarray) -> tuple[float, float, float]:
    """Median colour of a 4 px frame around the image: the background a model actually painted."""
    edge = np.concatenate([a[:4].reshape(-1, 3), a[-4:].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)])
    return tuple(float(v) for v in np.median(edge, axis=0))


def parse_key(key: str, a: np.ndarray | None = None) -> tuple[float, float, float]:
    if key.lower() == "auto":
        if a is None:
            raise ValueError("auto key needs the image")
        return border_key(a)
    key = key.lstrip("#")
    return tuple(float(int(key[i:i + 2], 16)) for i in (0, 2, 4))


def key_alpha(a: np.ndarray, key: tuple[float, float, float], low: float = 28.0, high: float = 52.0,
              despill: str = "edge") -> np.ndarray:
    """RGB float array -> RGBA float array (0..255) with the key colour removed and edges unmixed."""
    k = np.array(key, dtype=np.float32)
    if key[1] < 90 and key[0] > 150 and key[2] > 150:
        # magenta-ness: min(red, blue) - green. min (not max) matters: coral blush (#f37f73) and pink fur
        # have high red but low blue, and a max(red, blue) score keys them half-transparent.
        m = np.minimum(a[..., 0], a[..., 2]) - a[..., 1]
        alpha = 1.0 - np.clip((m - 60.0) / 60.0, 0.0, 1.0)
        bg = a[m > 150]  # unmix against the background the model actually painted (often #FD22F9)
        if len(bg) > 100:
            k = np.median(bg, axis=0)
    elif key[1] > 150 and key[0] < 140 and key[2] < 140:  # chroma green: g - max(r, b)
        m = a[..., 1] - np.maximum(a[..., 0], a[..., 2])
        alpha = 1.0 - np.clip((m - 70.0) / 70.0, 0.0, 1.0)
        bg = a[m > 160]
        if len(bg) > 100:
            k = np.median(bg, axis=0)
    else:
        dist = np.sqrt(((a - k) ** 2).sum(axis=2))
        alpha = np.clip((dist - low) / high, 0.0, 1.0)

    # edge pixels are a blend of character and key colour: solve for the character colour
    af = np.clip(alpha, 1e-3, 1.0)[..., None]
    unmixed = (a - (1 - af) * k) / af
    rgb = np.clip(np.where(af > 0.995, a, unmixed), 0, 255)
    if key[1] > 150 and key[0] < 140 and key[2] < 140:  # despill: no pixel greener than its red/blue allow
        # "all": glossy/white subjects (a porcelain tooth, chrome, paper) bounce green light everywhere,
        # not only on their edges, so clamp every pixel's green to its red/blue ceiling.
        semi = alpha < 0.98 if despill == "edge" else alpha > 0
        g = rgb[..., 1]
        if despill == "all":  # remove the spill and hand half of it back as neutral light (keeps whites white)
            spill = np.where(semi, np.clip(g - (rgb[..., 0] + rgb[..., 2]) / 2, 0, None), 0)  # average limit: neutral greys stay neutral
            rgb[..., 1] = g - spill
            rgb = np.clip(rgb + spill[..., None] * 0.55, 0, 255)
        else:
            rgb[..., 1] = np.where(semi, np.minimum(g, np.maximum(rgb[..., 0], rgb[..., 2]) + 12), g)
    alpha = np.where(alpha < 0.04, 0.0, alpha)  # kill haze specks
    rgb = np.where(alpha[..., None] > 0.004, rgb, 0)
    return np.dstack([rgb, alpha * 255]).astype(np.float32)


def key_array(im: "Image.Image", key: tuple[float, float, float] | str = (255, 0, 255),
              low: float = 28.0, high: float = 52.0, despill: str = "edge") -> "np.ndarray":
    """Key a flat background out of a character image; return float RGBA (H, W, 4), alpha 0..1.

    No crop, no resize: tools/expressions.py relies on every variant keeping its own canvas.
    """
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    if isinstance(key, str):
        key = parse_key(key, a)
    out = key_alpha(a, key, low, high, despill)
    out[..., 3] /= 255.0
    return out


def key_out(src: Path, dest: Path, key: tuple[float, float, float] | str, max_side: int, quality: int,
            low: float = 28.0, high: float = 52.0, pad_pct: float = 0.03, despill: str = "edge",
            keep_canvas: bool = False) -> tuple[int, int, int]:
    im = Image.open(src).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    if isinstance(key, str):
        key = parse_key(key, a)
    cut = Image.fromarray(key_alpha(a, key, low, high, despill).astype(np.uint8), "RGBA")
    if keep_canvas:  # transparent PNG on the source canvas, e.g. to feed rig.py align
        dest = dest.with_suffix(".png")
        dest.parent.mkdir(parents=True, exist_ok=True)
        cut.save(dest)
        return cut.width, cut.height, dest.stat().st_size
    bbox = cut.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
    if not bbox:
        raise SystemExit(f"{src}: nothing left after keying — is --key the background colour?")
    cut = cut.crop(bbox)

    pad = int(max(cut.size) * pad_pct)
    canvas = Image.new("RGBA", (cut.width + pad * 2, cut.height + pad * 2), (0, 0, 0, 0))
    canvas.alpha_composite(cut, (pad, pad))
    canvas.thumbnail((max_side, max_side), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dest, "WEBP", quality=quality, method=6)
    return canvas.width, canvas.height, dest.stat().st_size


def main() -> int:
    ap = argparse.ArgumentParser(description="Key out a flat background and export a transparent WebP.")
    ap.add_argument("images", nargs="+", help="PNG files to cut out")
    ap.add_argument("--out", default="assets/cast", help="output folder")
    ap.add_argument("--key", default="FF00FF", help="background colour to remove, RRGGBB or auto (default FF00FF)")
    ap.add_argument("--max", type=int, default=460, help="longest side in px (default 460, ~2x display size)")
    ap.add_argument("--quality", type=int, default=84)
    ap.add_argument("--despill", choices=["edge", "all"], default="edge",
                    help="edge (default): unmix green/magenta on edges only; all: clamp spill on every pixel "
                         "(glossy or white subjects that reflect the key)")
    ap.add_argument("--keep-canvas", action="store_true",
                    help="write an uncropped, unresized transparent PNG (input for rig.py align)")
    a = ap.parse_args()

    out = Path(a.out)
    for src in a.images:
        key = a.key if a.key.lower() == "auto" else parse_key(a.key)
        w, h, size = key_out(Path(src), out / (Path(src).stem + ".webp"), key, a.max, a.quality,
                                despill=a.despill, keep_canvas=a.keep_canvas)
        print(f"{Path(src).stem:12} {w}x{h}  {size/1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
