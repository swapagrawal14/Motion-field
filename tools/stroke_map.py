#!/usr/bin/env python3
"""Make the reveal map for a generated brush stroke, so it can draw itself along its own path.

    python3 tools/stroke_map.py recipes/stroke-reveal/art/stroke.webp            # -> stroke.map.png beside it
    python3 tools/stroke_map.py art/stroke.webp --from right --out art/stroke.map.png

The stroke itself is a raster: ask an image model for ONE continuous line on flat #00FF00 (it must not
cross or touch itself), key it with tools/cast_cut.py to a transparent WebP. This tool walks the stroke's
alpha from one end to the other (geodesic distance inside the line, so it follows the bends, not the
straight line) and writes a grayscale PNG the same size: 0 at the start, 255 at the far end. At runtime
assets/stroke-reveal.js shows every stroke pixel whose map value is below the current progress, with a
soft leading edge, so the line paints itself exactly the way it was drawn. No SVG, no path data.

--from picks which end starts the draw: left (default), right, top or bottom.
Needs: numpy, Pillow.
"""
from __future__ import annotations

import argparse
import heapq
import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image
except ImportError:  # pragma: no cover
    sys.exit("stroke_map.py needs numpy and Pillow: pip install numpy pillow")

STEPS = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
         (-1, -1, 1.4142), (-1, 1, 1.4142), (1, -1, 1.4142), (1, 1, 1.4142)]


def geodesic(mask: np.ndarray, start: tuple[int, int]) -> np.ndarray:
    """Dijkstra over the stroke pixels (8-connected). Unreachable pixels stay inf."""
    h, w = mask.shape
    dist = np.full(mask.shape, np.inf, dtype=np.float64)
    dist[start] = 0.0
    heap = [(0.0, start[0], start[1])]
    while heap:
        d, y, x = heapq.heappop(heap)
        if d > dist[y, x]:
            continue
        for dy, dx, c in STEPS:
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and mask[ny, nx]:
                nd = d + c
                if nd < dist[ny, nx]:
                    dist[ny, nx] = nd
                    heapq.heappush(heap, (nd, ny, nx))
    return dist


def largest_component(mask: np.ndarray) -> np.ndarray:
    seen = np.zeros_like(mask)
    best = None
    ys, xs = np.nonzero(mask)
    for y, x in zip(ys, xs):
        if seen[y, x]:
            continue
        d = geodesic(mask & ~seen, (y, x))
        comp = np.isfinite(d)
        seen |= comp
        if best is None or comp.sum() > best.sum():
            best = comp
    return best if best is not None else mask


def farthest(dist: np.ndarray) -> tuple[int, int]:
    d = np.where(np.isfinite(dist), dist, -1)
    return tuple(int(v) for v in np.unravel_index(int(np.argmax(d)), d.shape))


def build_map(src: Path, end: str = "left", work: int = 420) -> Image.Image:
    im = Image.open(src).convert("RGBA")
    W, H = im.size
    s = min(1.0, work / max(W, H))
    w, h = max(2, round(W * s)), max(2, round(H * s))
    alpha = np.asarray(im.getchannel("A").resize((w, h), Image.BILINEAR)) > 72
    if not alpha.any():
        raise SystemExit(f"{src}: no opaque pixels — key the stroke first (tools/cast_cut.py)")
    mask = largest_component(alpha)

    # the two ends of the line: farthest-from-anywhere, then farthest from that
    seed = tuple(int(v) for v in np.argwhere(mask)[0])
    a = farthest(geodesic(mask, seed))
    da = geodesic(mask, a)
    b = farthest(da)
    pick = {"left": lambda p: p[1], "right": lambda p: -p[1], "top": lambda p: p[0], "bottom": lambda p: -p[0]}[end]
    start = a if pick(a) <= pick(b) else b
    dist = da if start == a else geodesic(mask, start)

    finite = np.isfinite(dist)
    norm = np.zeros(mask.shape, dtype=np.float64)
    norm[finite] = dist[finite] / max(1e-6, dist[finite].max())
    # grow values a few pixels past the edge so the anti-aliased rim of the full-size stroke has a value
    filled, known = norm.copy(), finite.copy()
    for _ in range(6):
        acc = np.zeros_like(filled); cnt = np.zeros_like(filled)
        for dy, dx, _c in STEPS:
            sh_v = np.roll(np.roll(filled, dy, 0), dx, 1)
            sh_k = np.roll(np.roll(known, dy, 0), dx, 1)
            acc += np.where(sh_k, sh_v, 0); cnt += sh_k
        grow = (~known) & (cnt > 0)
        filled[grow] = acc[grow] / cnt[grow]
        known |= grow
    filled[~known] = 1.0
    small = Image.fromarray(np.clip(filled * 255 + 0.5, 0, 255).astype(np.uint8), "L")
    return small.resize((W, H), Image.BILINEAR)


def main() -> int:
    ap = argparse.ArgumentParser(description="Reveal map (0 = start of line, 255 = end) for a raster brush stroke.")
    ap.add_argument("stroke", help="keyed transparent stroke (WebP/PNG)")
    ap.add_argument("--out", help="output PNG (default: <stroke stem>.map.png beside it)")
    ap.add_argument("--from", dest="end", default="left", choices=["left", "right", "top", "bottom"])
    a = ap.parse_args()
    src = Path(a.stroke)
    out = Path(a.out) if a.out else src.with_name(src.stem + ".map.png")
    m = build_map(src, a.end)
    m.save(out, optimize=True)
    print(f"{out}  {m.width}x{m.height}  {out.stat().st_size/1024:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
