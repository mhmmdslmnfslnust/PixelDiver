import os
import sys


def app_dir():
    """Directory the app is running from: the .exe's folder when frozen
    by PyInstaller, or the project root during normal development.

    User-editable content (the palettes folder) lives here so a packaged
    build can be extended without rebuilding it.
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    src_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(src_dir)


def bundle_dir():
    """Directory holding resources bundled into the app itself (assets).

    Inside a PyInstaller onefile build this is the temporary extraction
    directory (sys._MEIPASS); otherwise it's the same as app_dir().
    """
    if hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return app_dir()


def asset_path(*parts):
    return os.path.normpath(os.path.join(bundle_dir(), "assets", *parts))


def palettes_dir():
    return os.path.normpath(os.path.join(app_dir(), "palettes"))
