import itertools

import pytest
from PIL import Image

from processing.quantizer import ColorQuantizer
from processing.dither_method import DitherMethod
from processing.color_space import ColorSpace

PALETTE = [(0, 0, 0), (255, 255, 255)]


@pytest.mark.parametrize(
    "method,space",
    itertools.product(DitherMethod.ALL, ColorSpace.ALL),
)
def test_quantize_only_uses_palette_colors(sample_image, method, space):

    result = ColorQuantizer.quantize(
        sample_image, PALETTE, dither_method=method, color_space=space
    )

    assert result.size == sample_image.size

    used = set(result.getdata())
    assert used.issubset(set(PALETTE))


def test_quantize_requires_no_dithering_by_default(sample_image):

    result = ColorQuantizer.quantize(sample_image, PALETTE)

    assert set(result.getdata()).issubset(set(PALETTE))


def test_nearest_quantization_picks_closest_color():
    # A single near-black pixel should map to black, not white.
    image = Image.new("RGB", (1, 1), (10, 10, 10))

    result = ColorQuantizer.quantize(image, PALETTE, DitherMethod.NONE)

    assert result.getpixel((0, 0)) == (0, 0, 0)


def test_large_palette_path_matches_small_palette_path():
    """The implementation dispatches to a different code path above/below
    _NUMPY_PALETTE_THRESHOLD - both must agree on a simple, unambiguous
    case (closest color to pure red)."""

    small_palette = [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
    large_palette = small_palette + [
        (i, i, i) for i in range(0, 255, 5)
    ]  # comfortably above the threshold

    image = Image.new("RGB", (1, 1), (250, 5, 5))

    small_result = ColorQuantizer.quantize(
        image, small_palette, DitherMethod.FLOYD_STEINBERG
    )
    large_result = ColorQuantizer.quantize(
        image, large_palette, DitherMethod.FLOYD_STEINBERG
    )

    assert small_result.getpixel((0, 0)) == (255, 0, 0)
    assert large_result.getpixel((0, 0)) == (255, 0, 0)
