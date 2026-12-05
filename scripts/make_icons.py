#!/usr/bin/env python3
"""Rasterize the canonical SVG into every hicolor PNG size (via cairosvg)."""
import os
import shutil

import cairosvg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "packaging", "grab.svg")
OUT = os.path.join(ROOT, "packaging", "hicolor")
SIZES = [16, 24, 32, 48, 64, 96, 128, 256, 512]

svg_dest = os.path.join(OUT, "scalable", "apps", "grab.svg")
os.makedirs(os.path.dirname(svg_dest), exist_ok=True)
shutil.copyfile(SRC, svg_dest)

for n in SIZES:
    d = os.path.join(OUT, f"{n}x{n}", "apps")
    os.makedirs(d, exist_ok=True)
    cairosvg.svg2png(
        url=SRC,
        write_to=os.path.join(d, "grab.png"),
        output_width=n,
        output_height=n,
    )

print("icons written to", OUT)
