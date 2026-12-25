from processing.processor import ImageProcessor
from processing.reduction_method import ReductionMethod
from processing.dither_method import DitherMethod


def test_process_resizes(sample_image):

    result = ImageProcessor.process(
        sample_image, 10, 12, "Nearest", palette_reduction=False
    )

    assert result.image.size == (10, 12)
    assert result.palette_used is None


def test_process_with_custom_palette_returns_palette_used(sample_image, sample_palette):

    result = ImageProcessor.process(
        sample_image,
        10,
        10,
        "Nearest",
        palette=sample_palette,
        reduction_method=ReductionMethod.CUSTOM_PALETTE,
        palette_reduction=True,
    )

    assert result.palette_used is sample_palette

    used_colors = set(result.image.getdata())
    assert used_colors.issubset(set(sample_palette.rgb_values()))


def test_process_with_automatic_reduction_returns_generated_palette(sample_image):

    result = ImageProcessor.process(
        sample_image,
        10,
        10,
        "Nearest",
        reduction_method=ReductionMethod.MEDIAN_CUT,
        colour_count=4,
        palette_reduction=True,
    )

    assert result.palette_used is not None
    assert len(result.palette_used.colors) <= 4


def test_process_without_grid_leaves_pre_grid_image_same_size(sample_image):

    result = ImageProcessor.process(
        sample_image, 10, 10, "Nearest", show_grid=False, palette_reduction=False
    )

    assert result.pre_grid_image.size == result.image.size


def test_process_with_grid_scales_up_and_keeps_pre_grid_image(sample_image):

    result = ImageProcessor.process(
        sample_image,
        10,
        10,
        "Nearest",
        show_grid=True,
        cell_size=5,
        palette_reduction=False,
    )

    assert result.pre_grid_image.size == (10, 10)
    assert result.image.size == (50, 50)


def test_process_applies_dithering(sample_image, sample_palette):

    result = ImageProcessor.process(
        sample_image,
        20,
        20,
        "Nearest",
        palette=sample_palette,
        reduction_method=ReductionMethod.CUSTOM_PALETTE,
        palette_reduction=True,
        dither_method=DitherMethod.FLOYD_STEINBERG,
    )

    used_colors = set(result.image.getdata())
    assert used_colors.issubset(set(sample_palette.rgb_values()))
