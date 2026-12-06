#!/usr/bin/env python3
"""House rule check: NO SVG anywhere in a built site (Motion Field, by Dr. Swapnil Agrawal).

Usage: python3 tools/no_svg.py <site-dir-or-file> [...]
Fails (exit 1) on: .svg files, <svg> tags, image/svg data URIs, url(...svg), .svg references,
SVG filters/masks (feTurbulence, <mask>, <clipPath>), and JS that creates SVG elements
(createElementNS with the SVG namespace). Every asset must be a raster image (WebP/PNG/JPG/AVIF),
generated with an image model, or a properly licensed image from the internet, or real CSS/canvas.
"""
import re, sys, pathlib
PAT = re.compile(r"<svg\b|image/svg|\.svg\b|w3\.org/2000/svg|feTurbulence|<clipPath\b|<mask\b", re.I)
TEXT = {".html", ".htm", ".css", ".js", ".mjs", ".jsx", ".tsx", ".ts", ".json", ".vue", ".svelte", ".md"}
def scan(root):
    bad = []
    p = pathlib.Path(root)
    files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file() and ".git" not in f.parts]
    for f in files:
        if f.suffix.lower() == ".svg":
            bad.append(f"{f}: SVG file"); continue
        if f.suffix.lower() in TEXT - {".md"}:
            for i, line in enumerate(f.read_text(errors="ignore").splitlines(), 1):
                if PAT.search(line):
                    bad.append(f"{f}:{i}: {line.strip()[:100]}")
    return bad
if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    bad = [b for a in sys.argv[1:] for b in scan(a)]
    for b in bad: print("SVG ✗", b)
    print("no_svg: FAIL" if bad else "no_svg: PASS (zero SVG)")
    sys.exit(1 if bad else 0)
