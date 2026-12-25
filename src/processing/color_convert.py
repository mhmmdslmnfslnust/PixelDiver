"""sRGB <-> Oklab conversion (Björn Ottosson's formulas, CC0).

Oklab is a perceptually-uniform color space: Euclidean distance in
Oklab tracks how different two colors actually *look* far better than
Euclidean distance in raw sRGB does, especially for saturated and dark
colors. Kept separate from quantizer.py so that file can stay focused
on quantization/dithering algorithms rather than also being the place
color-space math lives.
"""

import numpy as np

_LINEAR_TO_LMS = np.array([
    [0.4122214708, 0.5363325363, 0.0514459929],
    [0.2119034982, 0.6806995451, 0.1073969566],
    [0.0883024619, 0.2817188376, 0.6299787005],
])

_LMS_TO_OKLAB = np.array([
    [0.2104542553, 0.7936177850, -0.0040720468],
    [1.9779984951, -2.4285922050, 0.4505937099],
    [0.0259040371, 0.7827717662, -0.8086757660],
])


def _srgb_to_linear(c):
    """c is expected in [0, 1]; clipped defensively since callers may
    feed in slightly out-of-gamut values (e.g. ordered-dither offsets
    before clamping), which would otherwise raise invalid-power warnings
    for negative bases."""

    c = np.clip(c, 0.0, 1.0)

    return np.where(
        c <= 0.04045,
        c / 12.92,
        ((c + 0.055) / 1.055) ** 2.4,
    )


def _srgb_to_linear_scalar(c):

    c = max(0.0, min(1.0, c))

    if c <= 0.04045:
        return c / 12.92

    return ((c + 0.055) / 1.055) ** 2.4


def _cbrt_scalar(v):
    return v ** (1 / 3) if v >= 0 else -((-v) ** (1 / 3))


def rgb_to_oklab_scalar(rgb):
    """Pure-Python (no numpy) Oklab conversion for a single (r, g, b)
    0-255 color. Used in the per-pixel error-diffusion loops, where
    numpy's per-call overhead (building tiny arrays 90000+ times) is far
    more expensive than plain Python math - confirmed by benchmark: the
    naive numpy-per-pixel version took 5-14s for a 300x300 image, this
    version is the one actually shipped."""

    r = _srgb_to_linear_scalar(rgb[0] / 255.0)
    g = _srgb_to_linear_scalar(rgb[1] / 255.0)
    b = _srgb_to_linear_scalar(rgb[2] / 255.0)

    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    l_ = _cbrt_scalar(l)
    m_ = _cbrt_scalar(m)
    s_ = _cbrt_scalar(s)

    return (
        0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
        1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
        0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_,
    )


def rgb_to_oklab(rgb):
    """rgb: (N, 3) array of 0-255 values -> (N, 3) array of Oklab values."""

    linear = _srgb_to_linear(np.asarray(rgb, dtype=np.float64) / 255.0)

    lms = linear @ _LINEAR_TO_LMS.T

    # cube root, preserving sign (LMS should be non-negative for valid
    # colors, but guard against tiny negative values from float error).
    lms_cbrt = np.sign(lms) * np.abs(lms) ** (1 / 3)

    return lms_cbrt @ _LMS_TO_OKLAB.T
