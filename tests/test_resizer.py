import pytest

from processing.resizer import ImageResizer


@pytest.mark.parametrize("method", list(ImageResizer.METHODS.keys()))
def test_resize_produces_requested_size(sample_image, method):

    result = ImageResizer.resize(sample_image, 10, 15, method)

    assert result.size == (10, 15)


def test_resize_preserves_mode(sample_image):

    result = ImageResizer.resize(sample_image, 10, 10, "Nearest")

    assert result.mode == sample_image.mode
