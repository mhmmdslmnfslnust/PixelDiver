import pytest

from processing.palette import PaletteManager


def test_load_csv_parses_colors(palette_csv):

    manager = PaletteManager()
    manager.load(palette_csv)

    palette = manager.get("sample")

    assert palette is not None
    assert [c.name for c in palette.colors] == ["Black", "White", "Red"]
    assert palette.colors[2].rgb == (255, 0, 0)
    assert palette.colors[2].code == "RED"


def test_palette_name_comes_from_filename(palette_csv):

    manager = PaletteManager()
    manager.load(palette_csv)

    # palette_csv fixture writes to a file named sample.csv
    assert "sample" in manager.names()


def test_load_missing_file_raises():

    manager = PaletteManager()

    with pytest.raises(OSError):
        manager.load("this/path/does/not/exist.csv")


def test_rgb_list(sample_palette):

    assert PaletteManager.rgb_list(sample_palette) == [
        (0, 0, 0), (255, 255, 255), (255, 0, 0), (0, 255, 0)
    ]
