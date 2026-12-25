import pytest

from processing.auto_palette import AutoPaletteGenerator
from processing.reduction_method import ReductionMethod


@pytest.mark.parametrize(
    "method", [ReductionMethod.MEDIAN_CUT, ReductionMethod.OCTREE]
)
def test_generate_returns_at_most_requested_colors(sample_image, method):

    palette = AutoPaletteGenerator.generate(sample_image, 8, method)

    assert 0 < len(palette.colors) <= 8


def test_generated_colors_are_valid_rgb(sample_image):

    palette = AutoPaletteGenerator.generate(
        sample_image, 4, ReductionMethod.MEDIAN_CUT
    )

    for colour in palette.colors:
        assert len(colour.rgb) == 3
        assert all(0 <= channel <= 255 for channel in colour.rgb)
