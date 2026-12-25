import json
from dataclasses import dataclass, asdict, fields


PROJECT_FORMAT = "pixeldiver-project"
PROJECT_VERSION = 1


@dataclass
class ProjectState:
    """
    Everything needed to reproduce a PixelDiver result: a reference to
    the source image (not its pixels - this is a recipe, not a copy)
    plus every control's value. Lets users save/share/compare parameter
    combinations, per the README's own "there is rarely a single best
    configuration" philosophy.
    """

    image_path: str
    width: int
    height: int
    lock_aspect_ratio: bool
    resize_method: str
    palette_reduction: bool
    reduction_method: str
    palette_name: str
    colour_count: int
    perceptual_matching: bool
    dither_method: str
    show_grid: bool
    cell_size: int


def save(path, state: ProjectState):

    payload = {
        "format": PROJECT_FORMAT,
        "version": PROJECT_VERSION,
        **asdict(state),
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def load(path) -> ProjectState:

    with open(path, encoding="utf-8") as f:
        payload = json.load(f)

    if payload.get("format") != PROJECT_FORMAT:
        raise ValueError("Not a PixelDiver project file.")

    known_fields = {f.name for f in fields(ProjectState)}
    missing = known_fields - payload.keys()

    if missing:
        raise ValueError(f"Project file is missing field(s): {', '.join(sorted(missing))}")

    return ProjectState(**{name: payload[name] for name in known_fields})
