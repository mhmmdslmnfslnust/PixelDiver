import random

import pytest
from PIL import Image

from models.palette import Palette, PaletteColor


@pytest.fixture
def sample_image():
    """A small, deterministic RGB test image - a gradient plus some
    solid blocks, enough variety to exercise resizing/quantization
    without depending on any file on disk."""

    image = Image.new("RGB", (40, 40))
    pixels = image.load()

    rng = random.Random(0)

    for y in range(40):
        for x in range(40):
            if x < 20 and y < 20:
                pixels[x, y] = (255, 0, 0)
            elif x >= 20 and y < 20:
                pixels[x, y] = (0, 255, 0)
            else:
                v = int(255 * x / 40)
                pixels[x, y] = (v, v, rng.randint(0, 255))

    return image


@pytest.fixture
def sample_palette():
    """A small Palette with distinct Name/Code per color, matching the
    shape real CSV-loaded palettes have."""

    colors = [
        PaletteColor(1, "Black", "BLK", (0, 0, 0)),
        PaletteColor(2, "White", "WHT", (255, 255, 255)),
        PaletteColor(3, "Red", "RED", (255, 0, 0)),
        PaletteColor(4, "Green", "GRN", (0, 255, 0)),
    ]

    return Palette("sample", colors)


@pytest.fixture
def palette_csv(tmp_path):
    """Writes a small valid palette CSV to a temp file and returns its
    path, for testing PaletteManager's actual file-loading code path."""

    path = tmp_path / "sample.csv"

    path.write_text(
        "ID,Name,Code,R,G,B\n"
        "1,Black,BLK,0,0,0\n"
        "2,White,WHT,255,255,255\n"
        "3,Red,RED,255,0,0\n",
        encoding="utf-8",
    )

    return str(path)
