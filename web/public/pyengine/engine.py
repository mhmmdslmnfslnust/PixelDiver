"""
Browser-facing entry point for the Pyodide engine. Everything below
this module (processing/, models/) is byte-for-byte the real desktop
source, synced by scripts/sync-pyengine.mjs - this file's only job is
translating between "a base64 PNG string and a JSON options string"
(the simplest, most robust boundary to cross from JS) and the real
ImageProcessor.process() call.
"""

import base64
import io
import json

from PIL import Image

from processing.processor import ImageProcessor
from models.palette import Palette, PaletteColor


def _decode_image(image_b64):
    return Image.open(io.BytesIO(base64.b64decode(image_b64))).convert("RGB")


def _encode_image(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def _build_palette(palette_colors):
    if not palette_colors:
        return None

    colors = [
        PaletteColor(i + 1, c.get("name") or f"Colour {i + 1}", c.get("code") or "", tuple(c["rgb"]))
        for i, c in enumerate(palette_colors)
    ]
    return Palette("palette", colors)


def process_image_b64(image_b64, options_json):
    """options_json: a JSON object with the same fields as
    processing.processor.ImageProcessor.process's keyword arguments,
    plus "palette_colors" (a list of {name, code, rgb} dicts, or null).
    Returns a JSON string: {"image_b64": ..., "palette_used": [...]}.
    """

    options = json.loads(options_json)

    image = _decode_image(image_b64)
    palette = _build_palette(options.get("palette_colors"))

    result = ImageProcessor.process(
        image,
        options["width"],
        options["height"],
        options["resize_method"],
        palette=palette,
        reduction_method=options["reduction_method"],
        colour_count=options["colour_count"],
        dither_method=options["dither_method"],
        color_space=options["color_space"],
        show_grid=options["show_grid"],
        cell_size=options["cell_size"],
        palette_reduction=options["palette_reduction"],
    )

    palette_used = (
        [{"name": c.name, "code": c.code, "rgb": list(c.rgb)} for c in result.palette_used.colors]
        if result.palette_used is not None
        else None
    )

    return json.dumps({
        "image_b64": _encode_image(result.image),
        "pre_grid_image_b64": _encode_image(result.pre_grid_image),
        "palette_used": palette_used,
    })
