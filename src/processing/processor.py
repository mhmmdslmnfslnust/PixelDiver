from processing import palette, palette, reduction_method
from processing.resizer import ImageResizer
from processing.grid_renderer import GridRenderer
from processing.auto_palette import AutoPaletteGenerator
from processing.reduction_method import ReductionMethod
from processing.quantizer import ColorQuantizer

class ImageProcessor:
    """
    Central processing pipeline.

    Every future image operation will happen here.
    """

    @staticmethod
    def process(
        image,
        width,
        height,
        resize_method,
        palette=None,
        reduction_method=ReductionMethod.CUSTOM_PALETTE,
        colour_count=32,
        dithering=False,
        show_grid=False,
        cell_size=20,
        palette_reduction=True,
    ):
        # Step 1 - Resize
        image = ImageResizer.resize(
            image,
            width,
            height,
            resize_method,
        )

        # Step 2 - Palette Reduction
        if not palette_reduction:

            active_palette = None

        elif reduction_method == ReductionMethod.CUSTOM_PALETTE:

            active_palette = palette

        else:

            generated = AutoPaletteGenerator.generate(

                image,
                colour_count,
                reduction_method,
            )

            active_palette = [

                colour.rgb

                for colour in generated.colors

            ]

        if active_palette is not None:

            image = ColorQuantizer.quantize(

                image,

                active_palette,

                dithering,

            )

        # Step 3 - Grid

        if show_grid:

            image = GridRenderer.render(
                image,
                cell_size=cell_size
            )

        return image