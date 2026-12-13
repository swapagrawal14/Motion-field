#!/usr/bin/env python3
"""House rule check: NO SVG anywhere in a built site (Motion Field, by Dr. Swapnil Agrawal, BDS).

Usage: python3 tools/no_svg.py <site-dir-or-file> [...]
Fails (exit 1) on: .svg files, <svg> tags, image/svg data URIs, url(...svg), .svg references,
SVG filters/masks (feTurbulence and other <fe*> tags, <mask>, <clipPath>, filter url(#...)), the SVG
namespace and JS that creates SVG elements (createElementNS), and SVG path animation
(getTotalLength, pathLength=). Every asset must be a raster image (WebP/PNG/JPG/AVIF),
generated with an image model, or a properly licensed image from the internet, or real CSS/canvas/WebGL.

This file is the single source of the No-SVG patterns: tools/design_lint.py imports SVG_RES and
scan() from here (its --svg-only mode and its full-run `svg` gate), so the two can never disagree.
Markdown and other docs are not scanned: they describe the rule, they are not shipped.
"""
import re, sys, pathlib

SVG_RES = [
    ("inline <svg>", re.compile(r"<\s*svg\b", re.I)),
    (".svg file/ref", re.compile(r"\.svg\b", re.I)),
    ("svg data URI", re.compile(r"image/svg|%3Csvg", re.I)),
    ("svg namespace", re.compile(r"w3\.org/2000/svg|2000/svg", re.I)),
    ("createElementNS", re.compile(r"createElementNS")),
    ("svg filter/mask tag", re.compile(r"<\s*fe[A-Z]\w*|feTurbulence|<\s*clipPath\b|<\s*mask\b", re.I)),
    ("filter url(#)", re.compile(r"url\(\s*['\"]?(?:#|%23)", re.I)),
    ("svg path animation", re.compile(r"getTotalLength|getPointAtLength|\bpathLength\s*=")),
]
# shipped text files only (docs such as .md describe the rule and are skipped)
TEXT = {".html", ".htm", ".css", ".js", ".mjs", ".cjs", ".jsx", ".tsx", ".ts", ".json", ".xml", ".vue", ".svelte"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", "qa", ".venv"}


def hits_in_text(text, where):
    bad = []
    for i, line in enumerate(text.splitlines(), 1):
        for label, rx in SVG_RES:
            if rx.search(line):
                bad.append(f"{where}:{i}: {label}: {line.strip()[:90]}")
                break
    return bad


def scan(root):
    bad = []
    p = pathlib.Path(root)
    files = [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.is_file())
    for f in files:
        if any(part in SKIP_DIRS for part in f.parts):
            continue
        if f.suffix.lower() == ".svg":
            bad.append(f"{f}: SVG file"); continue
        if f.suffix.lower() in TEXT:
            bad += hits_in_text(f.read_text(errors="ignore"), str(f))
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    bad = [b for a in sys.argv[1:] for b in scan(a)]
    for b in bad: print("SVG ✗", b)
    print("no_svg: FAIL" if bad else "no_svg: PASS (zero SVG)")
    sys.exit(1 if bad else 0)
