"""
Generates PixelDiver's app icon: a blocky pixel-art water drop, scaled up
from an 8x8 grid with nearest-neighbor so it stays crisp and "on brand"
(the app's own aesthetic) at every size.

Run from the repo root: python scripts/generate_icon.py
"""

import os

from PIL import Image

TRANSPARENT = (0, 0, 0, 0)
LIGHT = (142, 202, 230, 255)   # #8ecae6
MID = (33, 158, 188, 255)      # #219ebc
DARK = (2, 48, 71, 255)        # #023047

_COLORS = {0: TRANSPARENT, 1: LIGHT, 2: MID, 3: DARK}

GRID = [
    [0, 0, 0, 1, 1, 0, 0, 0],
    [0, 0, 1, 1, 1, 1, 0, 0],
    [0, 1, 1, 2, 2, 1, 1, 0],
    [1, 1, 2, 2, 2, 2, 1, 1],
    [1, 2, 2, 3, 3, 2, 2, 1],
    [1, 2, 3, 3, 3, 3, 2, 1],
    [0, 1, 2, 3, 3, 2, 1, 0],
    [0, 0, 1, 2, 2, 1, 0, 0],
]


def build_base_image():

    base = Image.new("RGBA", (8, 8), TRANSPARENT)

    for y, row in enumerate(GRID):
        for x, value in enumerate(row):
            base.putpixel((x, y), _COLORS[value])

    return base


def main():

    base = build_base_image()

    out_dir = os.path.join(os.path.dirname(__file__), "..", "assets")
    os.makedirs(out_dir, exist_ok=True)

    large = base.resize((256, 256), Image.Resampling.NEAREST)
    large.save(os.path.join(out_dir, "icon.png"))

    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    large.save(os.path.join(out_dir, "icon.ico"), sizes=sizes)

    print(f"Wrote {out_dir}/icon.png and icon.ico")


if __name__ == "__main__":
    main()
