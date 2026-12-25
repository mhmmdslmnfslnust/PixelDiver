from collections import Counter
from dataclasses import dataclass


@dataclass
class ColorUsage:
    rgb: tuple
    count: int
    name: str = None
    code: str = None


def compute_usage(image, palette=None):
    """
    Counts how many pixels use each color in `image`.

    `palette` is an optional models.palette.Palette: when given, each
    count is labeled with that color's Name/Code from the CSV/generated
    palette, instead of just its raw RGB value. This is what makes the
    color legend useful for physical media (colored pencils, beads,
    etc.) where you need to know how much of each *named* color to use.

    Returns (usage, total_pixels), with usage sorted by count descending.
    """

    image = image.convert("RGB")

    counts = Counter(image.getdata())
    total = sum(counts.values())

    lookup = {}

    if palette is not None:
        for colour in palette.colors:
            lookup[tuple(colour.rgb)] = colour

    usage = []

    for rgb, count in counts.items():

        entry = lookup.get(rgb)

        usage.append(ColorUsage(
            rgb=rgb,
            count=count,
            name=entry.name if entry else None,
            code=entry.code if entry else None,
        ))

    usage.sort(key=lambda u: u.count, reverse=True)

    return usage, total
