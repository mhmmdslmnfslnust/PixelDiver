import numpy as np

from processing.dither_method import DitherMethod
from processing.reduction_method import ReductionMethod


class Goal:
    """Plain-language answers to "what's this image for?" - the thing
    that actually determines a good setting (a hand-traced craft
    project wants very different settings from a retro game sprite)
    far more than anything derivable from the pixels alone."""

    PHYSICAL_CRAFT = "Physical craft (pencils, cross-stitch, beads...)"
    RETRO_GAME = "Retro game look"
    FLAT_ILLUSTRATION = "Flat illustration / logo"
    GENERAL_PIXEL_ART = "General pixel art"

    ALL = (PHYSICAL_CRAFT, RETRO_GAME, FLAT_ILLUSTRATION, GENERAL_PIXEL_ART)


class DetailLevel:

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"

    ALL = (LOW, MEDIUM, HIGH)


# The colour-count combo box only offers these values.
_COLOUR_OPTIONS = (1, 2, 4, 8, 16, 32, 64, 128, 256)

_SIZE_BY_GOAL_AND_DETAIL = {
    Goal.PHYSICAL_CRAFT: dict(zip(DetailLevel.ALL, (16, 32, 64))),
    Goal.RETRO_GAME: dict(zip(DetailLevel.ALL, (16, 32, 48))),
    Goal.FLAT_ILLUSTRATION: dict(zip(DetailLevel.ALL, (24, 48, 96))),
    Goal.GENERAL_PIXEL_ART: dict(zip(DetailLevel.ALL, (32, 64, 128))),
}

_COLOUR_TARGET_BY_DETAIL = dict(zip(DetailLevel.ALL, (8, 16, 32)))


def _nearest_colour_option(target):
    return min(_COLOUR_OPTIONS, key=lambda option: abs(option - target))


def _analyze_image(image, sample_size=150):
    """Cheap, synchronous analysis of the source image: how many
    distinct colors it uses, how much fine detail/edges it has, and
    how saturated it is. Feeds the rules below - it does not decide
    what "good" means on its own."""

    sample = image.convert("RGB")
    sample.thumbnail((sample_size, sample_size))

    unique_colors = len(set(sample.getdata()))

    gray = np.asarray(sample.convert("L"), dtype=float)
    gy, gx = np.gradient(gray)
    edge_density = float(np.mean(np.hypot(gx, gy) > 25))

    return {
        "unique_colors": unique_colors,
        "edge_density": edge_density,
    }


def suggest_settings(image, *, goal, detail_level, available_palettes, max_size=512):
    """A starting-point set of controls for `image`, given a plain
    answer to "what's this for?" and "how much detail do you want?".

    This is a small set of hand-written rules informed by cheap image
    analysis, not a trained model - there's no labelled dataset of
    "correct" settings to learn from, and no attempt to pretend
    otherwise. It is meant to save a new user the trial-and-error of
    discovering, say, that dithering makes hand-tracing harder, or
    that a 256-colour target is pointless on a 12-colour logo. Every
    value it picks can be changed afterward exactly like any other
    control.
    """

    stats = _analyze_image(image)
    explanation = []

    long_side = _SIZE_BY_GOAL_AND_DETAIL[goal][detail_level]
    width, height = image.size
    scale = long_side / max(width, height)
    out_width = max(5, min(max_size, round(width * scale)))
    out_height = max(5, min(max_size, round(height * scale)))

    explanation.append(
        f"Size set to about {out_width}x{out_height}px for a "
        f"'{detail_level.lower()}' detail level."
    )

    colour_target = min(
        _COLOUR_TARGET_BY_DETAIL[detail_level], stats["unique_colors"]
    )
    colour_count = _nearest_colour_option(colour_target)

    perceptual_matching = True
    palette_reduction = True
    palette_name = ""
    dither_method = DitherMethod.NONE
    show_grid = False
    resize_method = "Lanczos"
    reduction_method = ReductionMethod.OCTREE

    if goal == Goal.PHYSICAL_CRAFT:

        show_grid = True
        dither_method = DitherMethod.NONE
        explanation.append(
            "Dithering left off and the grid turned on - both make the "
            "result easier to recreate by hand, one cell at a time."
        )

        named_palette = next(
            (n for n in available_palettes if "basic" in n.lower()), None
        )
        if named_palette:
            reduction_method = ReductionMethod.CUSTOM_PALETTE
            palette_name = named_palette
            explanation.append(
                f"Using the '{named_palette}' palette, since physical "
                "media usually means working from a fixed, named set "
                "of colors rather than an auto-generated one."
            )
        else:
            reduction_method = ReductionMethod.OCTREE
            explanation.append(
                f"No obviously-named palette was found, so colours are "
                f"auto-picked ({colour_count}) instead - consider adding "
                "a CSV palette that matches your actual pencils/beads."
            )

    elif goal == Goal.RETRO_GAME:

        dither_method = DitherMethod.BAYER_4X4
        resize_method = "Nearest"
        explanation.append(
            "Ordered (Bayer) dithering used instead of Floyd-Steinberg - "
            "it tiles into a regular pattern that reads as 'retro' "
            "rather than noisy."
        )

        retro_palette = next(
            (n for n in available_palettes
             if n.lower() in ("gameboy", "pico8")),
            None,
        )
        if retro_palette:
            reduction_method = ReductionMethod.CUSTOM_PALETTE
            palette_name = retro_palette
            explanation.append(
                f"Using the '{retro_palette}' palette for an authentic "
                "limited colour set."
            )
        else:
            colour_count = min(colour_count, 16)
            reduction_method = ReductionMethod.OCTREE
            explanation.append(
                f"No built-in retro palette was found, so colours are "
                f"auto-limited to {colour_count}."
            )

    elif goal == Goal.FLAT_ILLUSTRATION:

        dither_method = DitherMethod.NONE
        reduction_method = ReductionMethod.OCTREE

        if stats["unique_colors"] <= 32:
            colour_count = _nearest_colour_option(stats["unique_colors"])
            explanation.append(
                f"This image already uses about {stats['unique_colors']} "
                "colours, so the target was set close to that instead "
                "of reducing it further."
            )

        explanation.append(
            "Dithering left off, since flat illustration/logo art "
            "usually looks worse with texture added to it."
        )

    else:  # Goal.GENERAL_PIXEL_ART

        reduction_method = (
            ReductionMethod.OCTREE
            if stats["edge_density"] > 0.12
            else ReductionMethod.MEDIAN_CUT
        )
        explanation.append(
            f"{reduction_method} automatic colour reduction picked "
            "based on how much fine detail this image has."
        )

        if colour_count <= 32:
            dither_method = DitherMethod.FLOYD_STEINBERG
            explanation.append(
                "Floyd-Steinberg dithering turned on - at this few "
                "colours it noticeably smooths out banding in photos."
            )

    explanation.append(
        "Perceptual (Oklab) colour matching turned on for a "
        "closer-looking match than plain RGB distance."
    )

    return {
        "width": out_width,
        "height": out_height,
        "resize_method": resize_method,
        "palette_reduction": palette_reduction,
        "reduction_method": reduction_method,
        "palette_name": palette_name,
        "colour_count": colour_count,
        "perceptual_matching": perceptual_matching,
        "dither_method": dither_method,
        "show_grid": show_grid,
        "explanation": explanation,
    }
