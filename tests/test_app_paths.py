import os

from app_paths import app_dir, asset_path, palettes_dir


def test_app_dir_is_absolute():
    assert os.path.isabs(app_dir())


def test_asset_path_finds_the_icon():
    # Resolved relative to the install location, not the process's cwd.
    assert os.path.exists(asset_path("icon.png"))


def test_palettes_dir_finds_the_bundled_palettes():
    assert os.path.isdir(palettes_dir())
    assert "gameboy.csv" in os.listdir(palettes_dir())
