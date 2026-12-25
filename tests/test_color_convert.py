import numpy as np

from processing.color_convert import rgb_to_oklab, rgb_to_oklab_scalar


def test_oklab_black_is_zero_lightness():
    lab = rgb_to_oklab(np.array([[0, 0, 0]]))
    assert abs(lab[0, 0]) < 1e-6


def test_oklab_white_is_full_lightness():
    lab = rgb_to_oklab(np.array([[255, 255, 255]]))
    assert abs(lab[0, 0] - 1.0) < 1e-3


def test_oklab_grayscale_is_achromatic():
    lab = rgb_to_oklab(np.array([[0, 0, 0], [255, 255, 255], [128, 128, 128]]))
    assert np.allclose(lab[:, 1], 0, atol=1e-6)
    assert np.allclose(lab[:, 2], 0, atol=1e-6)


def test_scalar_and_vectorized_oklab_agree():
    """The per-pixel scalar path and the batch numpy path must produce
    the same result - they're used interchangeably depending on palette
    size (see quantizer.py's _NUMPY_PALETTE_THRESHOLD)."""

    colors = [(0, 0, 0), (255, 255, 255), (128, 64, 200), (10, 200, 30)]

    vectorized = rgb_to_oklab(np.array(colors))

    for i, color in enumerate(colors):
        scalar = rgb_to_oklab_scalar(color)
        assert np.allclose(scalar, vectorized[i], atol=1e-6)
