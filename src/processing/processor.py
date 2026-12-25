from dataclasses import dataclass

from processing.resizer import ImageResizer
from processing.grid_renderer import GridRenderer
from processing.auto_palette import AutoPaletteGenerator
from processing.reduction_method import ReductionMethod
from processing.quantizer import ColorQuantizer
from processing.dither_method import DitherMethod
from processing.color_space import ColorSpace


@dataclass
class ProcessResult:
    image: object
    palette_used: object  # models.palette.Palette, or None if no reduction ran
    pre_grid_image: object  # `image` before the grid overlay, for color stats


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
        dither_method=DitherMethod.NONE,
        color_space=ColorSpace.RGB,
        show_grid=False,
        cell_size=20,
        palette_reduction=True,
    ):
        """
        `palette`, when given, is a models.palette.Palette (so its
        PaletteColor name/code survive into the result for the color
        usage legend) - not a plain list of RGB tuples.
        """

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

            active_palette = AutoPaletteGenerator.generate(

                image,
                colour_count,
                reduction_method,
            )

        if active_palette is not None and active_palette.colors:

            rgb_values = [colour.rgb for colour in active_palette.colors]

            image = ColorQuantizer.quantize(

                image,

                rgb_values,

                dither_method,

                color_space,

            )

        else:

            active_palette = None

        pre_grid_image = image

        # Step 3 - Grid

        if show_grid:

            image = GridRenderer.render(
                image,
                cell_size=cell_size
            )

        return ProcessResult(
            image=image,
            palette_used=active_palette,
            pre_grid_image=pre_grid_image,
        )
