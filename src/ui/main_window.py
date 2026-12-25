import os
from dataclasses import asdict

from PySide6.QtCore import Qt, QTimer, QSettings
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QDialog,
    QProgressDialog,
)

from ui.image_viewer import ImageViewer
from ui.legend_dialog import ColorLegendDialog
from ui.background_task import RenderQueue
from ui.layout import Layout
from ui.controls_panel import ControlsPanel
from ui.dock_layout import DockLayoutManager
from ui.suggest_settings_dialog import SuggestSettingsDialog
from models.image_document import ImageDocument
from models import project as project_io

from processing.processor import ImageProcessor
from processing.palette import PaletteManager
from processing.dither_method import DitherMethod
from processing.color_space import ColorSpace
from processing.color_stats import compute_usage
from export.image_exporter import ImageExporter
from ui.export_dialog import ExportDialog
from app_paths import asset_path, palettes_dir


# How long to wait, after the last control change, before the preview is
# actually reprocessed. Keeps dragging a slider from re-running the whole
# pipeline on every single intermediate value.
PREVIEW_DEBOUNCE_MS = 120

# Above this many distinct colors, the color legend stops being useful
# (and building a table that large would be slow), so it's refused.
MAX_LEGEND_COLORS = 512

IMAGE_FILE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.webp)"

ICON_PATH = asset_path("icon.png")

ABOUT_TEXT = """\
<h3>PixelDiver</h3>
<p>Turn any photo into pixel art, with a workflow built for both digital
pixel art and real-world recreation (colored pencils, beads, etc.).</p>

<p><b>1. Open an image</b> &mdash; use File &gt; Open Image, drag an image
file onto this window, or launch PixelDiver with a file as an argument.</p>

<p><b>2. Resize</b> &mdash; set the output size in pixels with the Width
and Height controls (lock the aspect ratio to resize proportionally), and
choose a resize algorithm. Nearest looks blocky and retro; Lanczos looks
the smoothest.</p>

<p><b>3. Reduce colors</b> &mdash; enable palette reduction, then either
pick a custom palette (loaded from CSV files in the <i>palettes</i>
folder) to restrict the image to a specific set of colors, or choose an
automatic method (Median Cut / Octree) and a target color count to let
PixelDiver pick colors for you. "Perceptual Colour Matching" picks
visually closer colors than plain RGB distance, at some extra cost.</p>

<p><b>4. Optional extras</b> &mdash; Dithering adds texture that can make
low color counts look smoother (Floyd&ndash;Steinberg and Atkinson scatter
error between pixels; the Ordered/Bayer options use a fixed pattern
instead, which tiles more predictably). The grid overlay draws gridlines
over each pixel, handy if you're tracing the result by hand.</p>

<p><b>5. Colour Legend</b> &mdash; View &gt; Colour Legend lists every
color actually used, with a swatch and pixel count for each - useful for
knowing how much of each color you'll need for a physical recreation.</p>

<p><b>6. Export</b> &mdash; File &gt; Export Image lets you scale the
result up (each pixel becomes an NxN block) before saving, so you get a
crisp, pixel-perfect file suitable for printing or sharing.</p>

<p><b>Layout</b> &mdash; every panel can be dragged, floated, resized, or
tabbed, like in Unity or Blender. View &gt; Layout offers a few preset
arrangements, and View &gt; Reset Layout puts everything back if it gets
jumbled.</p>

<p><b>Not sure where to start?</b> &mdash; Tools &gt; Suggest Settings
asks what the image is for and fills in a starting point based on a
quick look at it. It's a handful of rules of thumb, not magic, so treat
it as a first draft to tweak rather than a final answer.</p>
"""


class MainWindow(QMainWindow):

    def __init__(self, image_path=None):
        super().__init__()

        self.document = ImageDocument()

        self.palette_manager = PaletteManager()

        self.settings = QSettings("PixelDiver", "PixelDiver")

        self.setWindowTitle("PixelDiver")
        self.resize(1400, 750)
        self.setAcceptDrops(True)

        if os.path.exists(ICON_PATH):
            self.setWindowIcon(QIcon(ICON_PATH))

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.timeout.connect(self._render_preview)

        # Dithering especially can take multiple seconds at the working
        # canvas size, so rendering runs on a background thread (a single
        # persistent one - see background_task.py for why not one per
        # render). _render_pending tracks whether a newer render was
        # requested while one was still in flight.
        self._preview_queue = RenderQueue(parent=self)
        self._export_queue = RenderQueue(parent=self)
        self._render_pending = False
        self._render_generation = 0

        self._create_layout()
        self._create_menu()
        self._restore_layout()
        self._restore_window_geometry()

        self.load_palettes()
        self._restore_last_palette()

        self.statusBar().showMessage(
            "Ready - open an image to begin (File > Open, or drag a file in)"
        )

        # Automatically load the file if one was dragged onto the shortcut
        # or passed on the command line.
        if image_path:
            self.load_file_directly(image_path)

    ######################################################
    # Settings persistence
    ######################################################

    def _restore_window_geometry(self):

        geometry = self.settings.value("window/geometry")

        if geometry is not None:
            self.restoreGeometry(geometry)

    ######################################################

    def _restore_last_palette(self):

        last_palette = self.settings.value("palette/last_name", "")

        if last_palette:
            index = self.controls.palette_dropdown.findText(last_palette)
            if index >= 0:
                self.controls.palette_dropdown.setCurrentIndex(index)

    ######################################################

    def _last_open_dir(self):
        return self.settings.value("dirs/open", "")

    def _last_export_dir(self):
        return self.settings.value("dirs/export", "")

    def _last_project_dir(self):
        return self.settings.value("dirs/project", "")

    ######################################################

    def closeEvent(self, event):

        self.settings.setValue("window/geometry", self.saveGeometry())

        if self.controls.palette_dropdown.currentText():
            self.settings.setValue(
                "palette/last_name", self.controls.palette_dropdown.currentText()
            )

        # Bump the generation so a still-running render's result is
        # discarded if it arrives after we've started closing, then shut
        # down the worker threads before the window (and its Qt object
        # tree) goes away.
        self._render_generation += 1

        self._preview_queue.shutdown()
        self._export_queue.shutdown()

        super().closeEvent(event)

    ######################################################
    # Drag and drop
    ######################################################

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            self._drop_overlay.setGeometry(self.rect())
            self._drop_overlay.show()
            self._drop_overlay.raise_()
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self._drop_overlay.hide()

    def dropEvent(self, event):

        self._drop_overlay.hide()

        urls = event.mimeData().urls()

        if not urls:
            return

        path = urls[0].toLocalFile()

        if path:
            self.load_file_directly(path)

    def resizeEvent(self, event):

        if hasattr(self, "_drop_overlay"):
            self._drop_overlay.setGeometry(self.rect())

        super().resizeEvent(event)

    ######################################################

    def load_file_directly(self, file_path):
        """Loads an image without going through the Open File dialog."""

        if not os.path.exists(file_path):
            self.statusBar().showMessage(f"File not found: {file_path}")
            return

        try:
            self.document.load(file_path)
        except Exception as e:
            self._show_load_error(file_path, e)
            return

        self._render_generation += 1

        self.original_label.set_image(file_path)

        width, height = self.document.original.size
        self.controls.aspect_ratio = width / height

        self.controls.set_dimensions(*self.controls.fit_to_canvas(width, height))
        self._render_preview()

        self.statusBar().showMessage(
            f"Loaded: {file_path} ({width} x {height})"
        )

    ######################################################

    def _show_load_error(self, file_path, error):

        QMessageBox.warning(
            self,
            "Could not open image",
            f"PixelDiver could not open this file:\n\n{file_path}\n\n"
            f"({error})",
        )

        self.statusBar().showMessage(f"Failed to load image: {file_path}")

    ######################################################

    def _create_menu(self):

        file_menu = self.menuBar().addMenu("File")
        palette_menu = self.menuBar().addMenu("Palette")
        tools_menu = self.menuBar().addMenu("Tools")
        view_menu = self.menuBar().addMenu("View")
        help_menu = self.menuBar().addMenu("Help")

        open_action = QAction("Open Image...", self)
        open_action.setShortcut("Ctrl+O")
        open_action.setToolTip("Open an image to convert into pixel art.")
        open_action.triggered.connect(self.open_image)

        exit_action = QAction("Exit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)

        export_action = QAction("Export Image...", self)
        export_action.setShortcut("Ctrl+E")
        export_action.setToolTip(
            "Save the processed preview, optionally scaled up."
        )

        reload_palette_action = QAction("Reload Palettes", self)
        reload_palette_action.setShortcut("Ctrl+R")
        reload_palette_action.setToolTip(
            "Re-read every CSV file in the 'palettes' folder, "
            "picking up any you've added or edited."
        )

        legend_action = QAction("Colour Legend...", self)
        legend_action.setShortcut("Ctrl+L")
        legend_action.setToolTip(
            "List every color used in the processed image, with a "
            "pixel count for each."
        )
        legend_action.triggered.connect(self.show_color_legend)

        save_project_action = QAction("Save Project...", self)
        save_project_action.setShortcut("Ctrl+Shift+S")
        save_project_action.setToolTip(
            "Save every current setting (and a reference to the source "
            "image) to a .diver file, so you can reproduce or share it."
        )
        save_project_action.triggered.connect(self.save_project)

        load_project_action = QAction("Open Project...", self)
        load_project_action.setShortcut("Ctrl+Shift+O")
        load_project_action.setToolTip(
            "Load a .diver file and re-open its image with its settings."
        )
        load_project_action.triggered.connect(self.load_project)

        about_action = QAction("About PixelDiver", self)
        about_action.triggered.connect(self.show_about)

        suggest_action = QAction("Suggest Settings...", self)
        suggest_action.setShortcut("Ctrl+G")
        suggest_action.setToolTip(
            "Answer a couple of quick questions and get a starting set "
            "of settings based on this image."
        )
        suggest_action.triggered.connect(self.suggest_settings_wizard)

        reload_palette_action.triggered.connect(self.reload_palettes)
        export_action.triggered.connect(self.export_image)

        file_menu.addAction(open_action)
        file_menu.addAction(export_action)
        file_menu.addSeparator()
        file_menu.addAction(save_project_action)
        file_menu.addAction(load_project_action)
        palette_menu.addAction(reload_palette_action)
        tools_menu.addAction(suggest_action)
        view_menu.addAction(legend_action)
        file_menu.addSeparator()
        file_menu.addAction(exit_action)
        help_menu.addAction(about_action)

        ##################################################
        # View > Layout / Panels - the panels (Controls, Original
        # Image, Processed Preview) can be dragged, floated, or tabbed
        # like Unity's/Blender's; these menus offer a few sensible
        # starting arrangements and a way to get any hidden panel back.
        ##################################################

        view_menu.addSeparator()

        layout_menu = view_menu.addMenu("Layout")
        layout_group = QActionGroup(self)
        layout_group.setExclusive(True)

        self._layout_actions = {}

        for name in Layout.ALL:
            action = QAction(name, self, checkable=True)
            action.setToolTip(Layout.DESCRIPTIONS[name])
            action.triggered.connect(
                lambda checked, n=name: self._apply_layout(n)
            )
            layout_group.addAction(action)
            layout_menu.addAction(action)
            self._layout_actions[action] = name

        panels_menu = view_menu.addMenu("Panels")
        panels_menu.addAction(self.dock_layout.controls_dock.toggleViewAction())
        panels_menu.addAction(self.dock_layout.original_dock.toggleViewAction())
        panels_menu.addAction(self.dock_layout.processed_dock.toggleViewAction())

        reset_layout_action = QAction("Reset Layout", self)
        reset_layout_action.setToolTip(
            "Put every panel back in its default position - handy if "
            "a panel got lost or the window looks jumbled."
        )
        reset_layout_action.triggered.connect(
            lambda: self._apply_layout(Layout.DEFAULT)
        )
        view_menu.addAction(reset_layout_action)

    ######################################################

    def show_about(self):

        QMessageBox.information(self, "About PixelDiver", ABOUT_TEXT)

    ######################################################

    def show_color_legend(self):

        if self.document.pre_grid_image is None:
            self.statusBar().showMessage(
                "Nothing to analyze yet - open an image first."
            )
            return

        usage, total = compute_usage(
            self.document.pre_grid_image, self.document.palette_used
        )

        if len(usage) > MAX_LEGEND_COLORS:
            QMessageBox.information(
                self,
                "Too many colours",
                f"This image currently uses {len(usage)} distinct colours, "
                f"which is too many for a useful legend. Enable palette "
                f"reduction first to bring the color count down.",
            )
            return

        dialog = ColorLegendDialog(usage, total, self)
        dialog.exec()

    ######################################################

    def suggest_settings_wizard(self):

        if self.document.original is None:
            self.statusBar().showMessage(
                "Open an image first, then Tools > Suggest Settings."
            )
            return

        dialog = SuggestSettingsDialog(
            self, self.document.original, self.palette_manager.names()
        )

        if dialog.exec() != QDialog.Accepted or dialog.result_settings is None:
            return

        # set_values() applies every key present and schedules a render
        # reflecting all of them together.
        self.controls.set_values(dialog.result_settings)

        self.statusBar().showMessage("Suggested settings applied.")

    ######################################################

    def _create_layout(self):

        self.controls = ControlsPanel()
        self.controls.changed.connect(self.update_preview)

        self._build_image_panels()

        self.dock_layout = DockLayoutManager(
            self, self.controls, self.original_label, self.processed_label
        )

        self._drop_overlay = QLabel("Drop image to open", self)
        self._drop_overlay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._drop_overlay.setStyleSheet("""
            background-color: rgba(20, 20, 20, 190);
            color: white;
            font-size: 22px;
            font-weight: bold;
        """)
        self._drop_overlay.hide()

    ######################################################
    # Image panels
    ######################################################

    def _build_image_panels(self):

        self.original_label = ImageViewer("Original Image")
        self.processed_label = ImageViewer("Processed Preview")

    ######################################################
    # Layout presets: arranging the docks themselves is
    # DockLayoutManager's job; this wrapper is only responsible for the
    # parts that are the main window's own concern - persisting the
    # choice and keeping the menu's checkmarks in sync.
    ######################################################

    def _apply_layout(self, name):

        self.dock_layout.apply_layout(name)

        self.settings.setValue("ui/layout", name)

        for action, layout_name in self._layout_actions.items():
            action.setChecked(layout_name == name)

    ######################################################

    def _restore_layout(self):

        name = self.settings.value("ui/layout", Layout.DEFAULT)

        if name not in Layout.ALL:
            name = Layout.DEFAULT

        self._apply_layout(name)

    ######################################################

    @staticmethod
    def _palette_icon(palette, width=72, height=16):
        """A small horizontal strip sampling the palette's colors, so
        the dropdown shows what a palette looks like, not just its
        name."""

        colors = [colour.rgb for colour in palette.colors]

        if not colors:
            return QIcon()

        pixmap = QPixmap(width, height)
        painter = QPainter(pixmap)

        sample_count = min(len(colors), width)

        for i in range(sample_count):

            colour = colors[i * len(colors) // sample_count]

            x0 = i * width // sample_count
            x1 = (i + 1) * width // sample_count

            painter.fillRect(x0, 0, max(1, x1 - x0), height, QColor(*colour))

        painter.end()

        return QIcon(pixmap)

    ######################################################
    def load_palettes(self):

        self.palette_manager.palettes.clear()

        palette_folder = palettes_dir()

        if os.path.isdir(palette_folder):

            for filename in sorted(os.listdir(palette_folder)):

                if filename.endswith(".csv"):

                    path = os.path.join(palette_folder, filename)

                    try:
                        self.palette_manager.load(path)
                    except Exception as e:
                        self.statusBar().showMessage(
                            f"Skipped invalid palette '{filename}': {e}"
                        )

        items = [
            (name, self._palette_icon(self.palette_manager.get(name)))
            for name in self.palette_manager.names()
        ]

        self.controls.set_available_palettes(items)

    ######################################################
    def reload_palettes(self):

        self.load_palettes()

        self.update_preview()

        self.statusBar().showMessage(
            f"Palettes reloaded ({len(self.palette_manager.names())} found)."
        )

    ######################################################

    def open_image(self):

        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Open Image",
            self._last_open_dir(),
            IMAGE_FILE_FILTER
        )

        if not filename:
            return

        try:
            self.document.load(filename)
        except Exception as e:
            self._show_load_error(filename, e)
            return

        self._render_generation += 1

        self.settings.setValue("dirs/open", os.path.dirname(filename))

        self.original_label.set_image(filename)

        width, height = self.document.original.size

        self.controls.aspect_ratio = width / height

        self.controls.set_dimensions(*self.controls.fit_to_canvas(width, height))
        self._render_preview()

        self.statusBar().showMessage(
            f"{filename} ({width} x {height})"
        )

    ######################################################
    # Project save/load
    ######################################################

    def save_project(self):

        if self.document.original is None or not self.document.filename:
            self.statusBar().showMessage(
                "Open an image before saving a project."
            )
            return

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Save Project",
            os.path.join(self._last_project_dir(), "project.diver"),
            "PixelDiver Project (*.diver)",
        )

        if not filename:
            return

        state = project_io.ProjectState(
            image_path=os.path.abspath(self.document.filename),
            **self.controls.get_values(),
        )

        try:
            project_io.save(filename, state)
        except Exception as e:
            QMessageBox.warning(
                self,
                "Save failed",
                f"Could not save the project:\n\n{filename}\n\n({e})",
            )
            return

        self.settings.setValue("dirs/project", os.path.dirname(filename))
        self.statusBar().showMessage(f"Project saved: {filename}")

    ######################################################

    def load_project(self):

        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Open Project",
            self._last_project_dir(),
            "PixelDiver Project (*.diver)",
        )

        if not filename:
            return

        try:
            state = project_io.load(filename)
        except Exception as e:
            QMessageBox.warning(
                self,
                "Load failed",
                f"Could not load the project:\n\n{filename}\n\n({e})",
            )
            return

        if not os.path.exists(state.image_path):
            QMessageBox.warning(
                self,
                "Image not found",
                "This project refers to an image that could not be "
                f"found:\n\n{state.image_path}\n\nOpen the image manually, "
                "then re-apply the project's settings yourself.",
            )
            return

        self.settings.setValue("dirs/project", os.path.dirname(filename))

        try:
            self.document.load(state.image_path)
        except Exception as e:
            self._show_load_error(state.image_path, e)
            return

        self._render_generation += 1

        self.original_label.set_image(state.image_path)

        width, height = self.document.original.size
        self.controls.aspect_ratio = width / height

        # set_values() applies every field and schedules a render
        # reflecting all of them together.
        self.controls.set_values(asdict(state))

        self.statusBar().showMessage(f"Project loaded: {filename}")

    ######################################################

    def export_image(self):

        if self.document.processed is None:
            self.statusBar().showMessage(
                "Nothing to export yet - open an image first."
            )
            return

        dialog = ExportDialog(self, image_size=self.document.processed.size)

        if dialog.exec() != QDialog.Accepted:
            return

        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export Image",
            os.path.join(self._last_export_dir(), "output.png"),
            "PNG Image (*.png);;JPEG Image (*.jpg)"
        )

        if not filename:
            return

        image = self.document.processed
        scale = dialog.scale()

        progress = QProgressDialog(
            "Exporting image...", None, 0, 0, self
        )
        progress.setWindowTitle("Export")
        progress.setWindowModality(Qt.WindowModal)
        progress.setMinimumDuration(300)  # don't flash it for fast exports
        progress.setCancelButton(None)

        def work():
            ImageExporter.save(image, filename, scale=scale)
            return filename

        def on_success(saved_path):
            progress.close()
            self.settings.setValue(
                "dirs/export", os.path.dirname(saved_path)
            )
            self.statusBar().showMessage(f"Exported: {saved_path}")

        def on_error(message):
            progress.close()
            QMessageBox.warning(
                self,
                "Export failed",
                f"Could not save the image:\n\n{filename}\n\n({message})",
            )

        self._export_queue.submit(work, on_success=on_success, on_error=on_error)
        progress.exec()

    ######################################################
    # Preview
    ######################################################

    def update_preview(self, *_):
        """Schedules a (debounced) preview refresh."""

        self._preview_timer.start(PREVIEW_DEBOUNCE_MS)

    ######################################################

    def _render_preview(self):
        """
        Entry point for every preview refresh (debounced control changes,
        and the immediate refresh on image load). If a render is already
        in flight, the new request is remembered and runs right after the
        current one finishes, rather than overlapping two renders of the
        same preview.
        """

        if self.document.original is None:
            return

        if self._preview_queue.has_pending():
            self._render_pending = True
            return

        self._dispatch_render()

    ######################################################

    def _dispatch_render(self):

        self._render_pending = False

        # Capture every input up front: `work()` runs on another thread,
        # so it must not touch widgets (or `self.document`) itself.
        values = self.controls.get_values()

        palette = None

        if values["palette_reduction"] and values["palette_name"]:
            palette = self.palette_manager.get(values["palette_name"])

        color_space = (
            ColorSpace.OKLAB
            if values["perceptual_matching"]
            else ColorSpace.RGB
        )

        original = self.document.original
        width = values["width"]
        height = values["height"]
        resize_method = values["resize_method"]
        reduction_method = values["reduction_method"]
        colour_count = values["colour_count"]
        palette_reduction = values["palette_reduction"]
        dither_method = values["dither_method"]
        show_grid = values["show_grid"]
        cell_size = values["cell_size"]

        generation = self._render_generation

        def work():
            return ImageProcessor.process(
                original,
                width,
                height,
                resize_method,
                palette=palette,
                reduction_method=reduction_method,
                colour_count=colour_count,
                palette_reduction=palette_reduction,
                dither_method=dither_method,
                color_space=color_space,
                show_grid=show_grid,
                cell_size=cell_size,
            )

        slow_dither = dither_method in (
            DitherMethod.FLOYD_STEINBERG, DitherMethod.ATKINSON
        )
        if slow_dither and width * height > 300 * 300:
            self.statusBar().showMessage(
                "Processing... (large canvas + dithering can take a "
                "few seconds)"
            )
        else:
            self.statusBar().showMessage("Processing...")

        self._preview_queue.submit(
            work,
            on_success=lambda result: self._on_render_success(generation, result),
            on_error=lambda message: self._on_render_error(generation, message),
        )

    ######################################################

    def _on_render_success(self, generation, result):

        # The source image changed while this render was running -
        # discard it rather than showing a stale/mismatched result.
        if generation != self._render_generation:
            return

        self.document.processed = result.image
        self.document.palette_used = result.palette_used
        self.document.pre_grid_image = result.pre_grid_image

        self.processed_label.set_pil_image(result.image)

        self.statusBar().clearMessage()

        if self._render_pending:
            self._dispatch_render()

    ######################################################

    def _on_render_error(self, generation, message):

        if generation == self._render_generation:
            self.statusBar().showMessage(f"Could not update preview: {message}")

        if self._render_pending:
            self._dispatch_render()
