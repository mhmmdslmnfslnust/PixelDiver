from PIL import Image
from processing.reduction_method import ReductionMethod
from models.palette import Palette
from models.palette import PaletteColor


class AutoPaletteGenerator:

    @staticmethod
    def generate(
        image,
        colour_count,
        reduction_method,
    ):

        image = image.convert("RGB")

        if reduction_method == ReductionMethod.MEDIAN_CUT:

            quantize_method = Image.Quantize.MEDIANCUT

        elif reduction_method == ReductionMethod.OCTREE:

            quantize_method = Image.Quantize.FASTOCTREE

        else:

            quantize_method = Image.Quantize.MEDIANCUT

        quantized = image.quantize(
            colors=colour_count,
            method=quantize_method
        )

        palette_data = quantized.getpalette()

        used = quantized.getcolors()

        colours = []

        for _, palette_index in used:

            i = palette_index * 3

            rgb = (

                palette_data[i],

                palette_data[i + 1],

                palette_data[i + 2]

            )

            colours.append(

                PaletteColor(

                    id=len(colours) + 1,

                    name=f"Colour {len(colours) + 1}",

                    code=f"A{len(colours) + 1}",

                    rgb=rgb

                )

            )

        return Palette(

            name=f"Automatic ({colour_count})",

            colors=colours

        )