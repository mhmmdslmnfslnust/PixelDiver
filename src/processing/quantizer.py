import numpy as np
from PIL import Image

from processing.dither_method import DitherMethod
from processing.color_space import ColorSpace


# --- Oklab conversion (Björn Ottosson's formulas, CC0) -----------------
#
# A perceptually-uniform color space: Euclidean distance in Oklab tracks
# how different two colors actually *look* far better than Euclidean
# distance in raw sRGB does, especially for saturated and dark colors.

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


class ColorQuantizer:

    @staticmethod
    def color_distance(c1, c2):

        return (
            (c1[0] - c2[0]) ** 2 +
            (c1[1] - c2[1]) ** 2 +
            (c1[2] - c2[2]) ** 2
        )

    @classmethod
    def nearest_color(cls, color, palette):

        best = palette[0]
        best_distance = cls.color_distance(color, best)

        for candidate in palette[1:]:

            distance = cls.color_distance(color, candidate)

            if distance < best_distance:
                best = candidate
                best_distance = distance

        return best

    #######################################################

    @staticmethod
    def clamp(value):

        return max(0, min(255, round(value)))

    #######################################################

    @classmethod
    def quantize(
        cls,
        image,
        palette,
        dither_method=DitherMethod.NONE,
        color_space=ColorSpace.RGB,
    ):

        image = image.convert("RGB")

        if dither_method == DitherMethod.FLOYD_STEINBERG:
            return cls._floyd_steinberg(image, palette, color_space)

        if dither_method == DitherMethod.ATKINSON:
            return cls._atkinson(image, palette, color_space)

        if dither_method == DitherMethod.BAYER_2X2:
            return cls._ordered_dither(image, palette, color_space, size=2)

        if dither_method == DitherMethod.BAYER_4X4:
            return cls._ordered_dither(image, palette, color_space, size=4)

        return cls._nearest_quantization(image, palette, color_space)

    #######################################################
    # Vectorized nearest-color lookup, shared by every method below.
    #######################################################

    @staticmethod
    def _project(values, color_space):

        if color_space == ColorSpace.OKLAB:
            return rgb_to_oklab(values)

        return np.asarray(values, dtype=np.float64)

    @classmethod
    def _nearest_indices(cls, pixels_flat, palette_arr, color_space):
        """
        pixels_flat: (N, 3) float array of 0-255 RGB values (may be
        slightly out of range, e.g. from dithering error/ordered-dither
        offsets - that's fine, only relative distance matters).
        palette_arr: (P, 3) array of 0-255 RGB palette colors.
        Returns: (N,) array of indices into palette_arr.
        """

        p = cls._project(pixels_flat, color_space)
        pal = cls._project(palette_arr, color_space)

        p_sq = np.sum(p ** 2, axis=1, keepdims=True)
        pal_sq = np.sum(pal ** 2, axis=1)
        cross = p @ pal.T

        distances = p_sq - 2 * cross + pal_sq

        return np.argmin(distances, axis=1)

    #######################################################

    @classmethod
    def _nearest_quantization(cls, image, palette, color_space):

        width, height = image.size

        pixels = np.asarray(image, dtype=np.float64).reshape(-1, 3)
        pal = np.asarray(palette, dtype=np.float64)

        indices = cls._nearest_indices(pixels, pal, color_space)

        quantized = pal[indices].astype(np.uint8).reshape(height, width, 3)

        return Image.fromarray(quantized, "RGB")

    #######################################################
    # Ordered (Bayer) dithering - a fixed per-pixel threshold pattern is
    # added before matching, instead of diffusing error between pixels.
    # Fully vectorized, unlike the error-diffusion methods below.
    #######################################################

    _BAYER = {
        2: np.array([[0, 2], [3, 1]], dtype=np.float64),
        4: np.array([
            [0, 8, 2, 10],
            [12, 4, 14, 6],
            [3, 11, 1, 9],
            [15, 7, 13, 5],
        ], dtype=np.float64),
    }

    @classmethod
    def _ordered_dither(cls, image, palette, color_space, size, spread=40):

        width, height = image.size

        base = cls._BAYER[size]
        n = size * size

        # Normalize to roughly [-0.5, 0.5), then scale to an RGB offset.
        threshold = (base + 0.5) / n - 0.5

        reps_y = height // size + 1
        reps_x = width // size + 1

        tiled = np.tile(threshold, (reps_y, reps_x))[:height, :width]

        offset = (tiled * spread)[:, :, None]

        pixels = np.asarray(image, dtype=np.float64)
        perturbed = np.clip(pixels + offset, 0, 255)

        pal = np.asarray(palette, dtype=np.float64)

        indices = cls._nearest_indices(
            perturbed.reshape(-1, 3), pal, color_space
        )

        quantized = pal[indices].astype(np.uint8).reshape(height, width, 3)

        return Image.fromarray(quantized, "RGB")

    #######################################################
    # Error-diffusion dithering. Inherently sequential (each pixel's
    # output depends on corrections from already-processed neighbors),
    # so this stays a plain per-pixel Python loop - the slowest path in
    # the pipeline, but the one place where that trade-off is justified.
    #######################################################

    # Below this palette size, a plain Python loop over every candidate
    # beats numpy (whose fixed per-call overhead dominates for tiny
    # arrays); above it, numpy's O(N) broadcast wins decisively. Measured
    # by direct benchmark at a 300x300 canvas: at N=256, Python ~26s vs
    # numpy ~3s; at N=16, Python ~1.6s vs numpy ~2.4s. ~24 is the
    # crossover.
    _NUMPY_PALETTE_THRESHOLD = 24

    @classmethod
    def _palette_lookup(cls, palette, color_space):
        """Returns (palette_list, projected_list, projected_array).
        projected_array is only built (once per call, not per pixel)
        when the palette is large enough for numpy to pay off; otherwise
        it's None and the pure-Python path is used instead."""

        pal = list(palette)

        if color_space == ColorSpace.OKLAB:
            projected = [rgb_to_oklab_scalar(c) for c in pal]
        else:
            projected = pal

        projected_array = (
            np.asarray(projected, dtype=np.float64)
            if len(pal) > cls._NUMPY_PALETTE_THRESHOLD
            else None
        )

        return pal, projected, projected_array

    @classmethod
    def _nearest_in_space(cls, color, pal, projected, projected_array, color_space):

        point = (
            rgb_to_oklab_scalar(color) if color_space == ColorSpace.OKLAB
            else color
        )

        if projected_array is not None:

            diff = projected_array - point

            distances = diff[:, 0] ** 2 + diff[:, 1] ** 2 + diff[:, 2] ** 2

            return pal[int(np.argmin(distances))]

        best_index = 0
        best_distance = None

        for index, candidate in enumerate(projected):

            dx = point[0] - candidate[0]
            dy = point[1] - candidate[1]
            dz = point[2] - candidate[2]

            distance = dx * dx + dy * dy + dz * dz

            if best_distance is None or distance < best_distance:
                best_distance = distance
                best_index = index

        return pal[best_index]

    #######################################################

    @classmethod
    def _floyd_steinberg(cls, image, palette, color_space):

        pixels = image.load()
        width, height = image.size

        pal, projected, projected_array = cls._palette_lookup(palette, color_space)

        for y in range(height):

            for x in range(width):

                old = pixels[x, y]

                new = cls._nearest_in_space(old, pal, projected, projected_array, color_space)

                pixels[x, y] = new

                error = (
                    old[0] - new[0],
                    old[1] - new[1],
                    old[2] - new[2]
                )

                cls._add_error(pixels, x + 1, y, width, height, error, 7 / 16)
                cls._add_error(pixels, x - 1, y + 1, width, height, error, 3 / 16)
                cls._add_error(pixels, x, y + 1, width, height, error, 5 / 16)
                cls._add_error(pixels, x + 1, y + 1, width, height, error, 1 / 16)

        return image

    #######################################################

    @classmethod
    def _atkinson(cls, image, palette, color_space):
        """
        Atkinson dithering: like Floyd-Steinberg, but only 6/8 of the
        error is spread (to 6 neighbors, 1/8 each); the rest is simply
        dropped. That deliberate loss gives Atkinson its characteristic
        higher-contrast, less "muddy" look.
        """

        pixels = image.load()
        width, height = image.size

        pal, projected, projected_array = cls._palette_lookup(palette, color_space)

        for y in range(height):

            for x in range(width):

                old = pixels[x, y]

                new = cls._nearest_in_space(old, pal, projected, projected_array, color_space)

                pixels[x, y] = new

                error = (
                    old[0] - new[0],
                    old[1] - new[1],
                    old[2] - new[2]
                )

                for dx, dy in (
                    (1, 0), (2, 0),
                    (-1, 1), (0, 1), (1, 1),
                    (0, 2),
                ):
                    cls._add_error(
                        pixels, x + dx, y + dy, width, height, error, 1 / 8
                    )

        return image

    #######################################################

    @classmethod
    def _add_error(
        cls,
        pixels,
        x,
        y,
        width,
        height,
        error,
        factor
    ):

        if x < 0 or y < 0:
            return

        if x >= width or y >= height:
            return

        r, g, b = pixels[x, y]

        pixels[x, y] = (

            cls.clamp(r + error[0] * factor),

            cls.clamp(g + error[1] * factor),

            cls.clamp(b + error[2] * factor)

        )
