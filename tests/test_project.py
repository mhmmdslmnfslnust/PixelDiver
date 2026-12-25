import pytest

from models import project as project_io


def make_state(**overrides):

    defaults = dict(
        image_path="C:/images/cat.png",
        width=100,
        height=80,
        lock_aspect_ratio=True,
        resize_method="Lanczos",
        palette_reduction=True,
        reduction_method="Custom Palette",
        palette_name="basic",
        colour_count=32,
        perceptual_matching=False,
        dither_method="Floyd-Steinberg",
        show_grid=False,
        cell_size=20,
    )
    defaults.update(overrides)

    return project_io.ProjectState(**defaults)


def test_save_and_load_round_trip(tmp_path):

    state = make_state()
    path = tmp_path / "project.diver"

    project_io.save(str(path), state)
    loaded = project_io.load(str(path))

    assert loaded == state


def test_save_writes_json_with_format_marker(tmp_path):

    state = make_state()
    path = tmp_path / "project.diver"

    project_io.save(str(path), state)

    import json
    payload = json.loads(path.read_text(encoding="utf-8"))

    assert payload["format"] == project_io.PROJECT_FORMAT
    assert payload["version"] == project_io.PROJECT_VERSION
    assert payload["palette_name"] == "basic"


def test_load_rejects_non_project_file(tmp_path):

    path = tmp_path / "not_a_project.diver"
    path.write_text('{"format": "something-else"}', encoding="utf-8")

    with pytest.raises(ValueError):
        project_io.load(str(path))


def test_load_rejects_missing_fields(tmp_path):

    path = tmp_path / "incomplete.diver"
    path.write_text(
        '{"format": "pixeldiver-project", "version": 1, "width": 10}',
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        project_io.load(str(path))
