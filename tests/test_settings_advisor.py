import itertools

import pytest

from processing.dither_method import DitherMethod
from processing.settings_advisor import DetailLevel, Goal, suggest_settings


@pytest.mark.parametrize(
    "goal,detail_level", itertools.product(Goal.ALL, DetailLevel.ALL)
)
def test_suggest_settings_returns_valid_values(sample_image, goal, detail_level):

    result = suggest_settings(
        sample_image,
        goal=goal,
        detail_level=detail_level,
        available_palettes=["basic", "gameboy", "pico8"],
    )

    assert 5 <= result["width"] <= 512
    assert 5 <= result["height"] <= 512
    assert result["colour_count"] in (1, 2, 4, 8, 16, 32, 64, 128, 256)
    assert result["dither_method"] in DitherMethod.ALL
    assert result["resize_method"] in ("Nearest", "Bilinear", "Bicubic", "Lanczos")
    assert len(result["explanation"]) > 0


def test_higher_detail_gives_a_larger_canvas(sample_image):

    low = suggest_settings(
        sample_image, goal=Goal.GENERAL_PIXEL_ART, detail_level=DetailLevel.LOW,
        available_palettes=[],
    )
    high = suggest_settings(
        sample_image, goal=Goal.GENERAL_PIXEL_ART, detail_level=DetailLevel.HIGH,
        available_palettes=[],
    )

    assert high["width"] > low["width"]


def test_physical_craft_disables_dithering_and_enables_grid(sample_image):

    result = suggest_settings(
        sample_image, goal=Goal.PHYSICAL_CRAFT, detail_level=DetailLevel.MEDIUM,
        available_palettes=[],
    )

    assert result["dither_method"] == DitherMethod.NONE
    assert result["show_grid"] is True


def test_retro_game_prefers_a_retro_palette_when_available(sample_image):

    result = suggest_settings(
        sample_image, goal=Goal.RETRO_GAME, detail_level=DetailLevel.MEDIUM,
        available_palettes=["basic", "gameboy"],
    )

    assert result["palette_name"] == "gameboy"


def test_retro_game_falls_back_to_automatic_reduction_without_a_retro_palette(sample_image):

    result = suggest_settings(
        sample_image, goal=Goal.RETRO_GAME, detail_level=DetailLevel.MEDIUM,
        available_palettes=["basic"],
    )

    assert result["palette_name"] == ""
    assert result["colour_count"] <= 16
