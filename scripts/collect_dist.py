"""Finish a PyInstaller build: copy the editable palettes/ folder and a
couple of docs next to the produced PixelDiver.exe, so a downloaded
build is immediately usable and still extensible without rebuilding.

Run after: pyinstaller --clean pixeldiver.spec
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def main():
    exe = DIST / "PixelDiver.exe"
    if not exe.exists():
        print(f"error: {exe} not found - run pyinstaller first", file=sys.stderr)
        sys.exit(1)

    dest_palettes = DIST / "palettes"
    shutil.rmtree(dest_palettes, ignore_errors=True)
    shutil.copytree(ROOT / "palettes", dest_palettes)

    for doc in ("README.md", "LICENSE"):
        src = ROOT / doc
        if src.exists():
            shutil.copy2(src, DIST / doc)

    print(f"done: {DIST}")


if __name__ == "__main__":
    main()
