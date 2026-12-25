import os

from PySide6.QtCore import Qt, QTimer, QSettings
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QBoxLayout,
    QDockWidget,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QWidget,
    QVBoxLayout,
    QSlider,
    QSpinBox,
    QComboBox,
    QCheckBox,
    QDialog,
    QProgressDialog,
)

from ui.image_viewer import ImageViewer
from ui.legend_dialog import ColorLegendDialog
from ui.background_task import RenderQueue
from ui.layout import Layout
from ui.suggest_settings_dialog import SuggestSettingsDialog
from models.image_document import ImageDocument
from models import project as project_io

from processing.processor import ImageProcessor
from processing.palette import PaletteManager
from processing.reduction_method import ReductionMethod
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

# The working canvas (the Width/Height controls, not the export scale) is
# capped here rather than left unbounded. Rendering runs off the UI thread
# now, so this is no longer about keeping the window from freezing - it's
# about keeping a *live* preview, well, live: Floyd-Steinberg/Atkinson
# dithering is an inherently sequential per-pixel loop, and benchmarks
# show it scales roughly with pixel count squared (e.g. a 256-color
# palette: ~3s at 300x300, ~12s at 500x500, ~65s at 1000x1000). 512 keeps
# worst-case dithered renders in the "a few seconds, status bar says so"
# range rather than the "watch a progress bar for a minute" range. This
# limit is about the pixel-art grid you're designing, not your final
# output size - export scale (File > Export Image) enlarges the result
# afterwards without re-running the pipeline.
MAX_CANVAS_SIZE = 512

IMAGE_FILE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.webp)"

# Qt's own QWIDGETSIZE_MAX, used to clear a max-width/height constraint
# set for one layout orientation when switching to another. Not exposed
# by PySide6, so it's hardcoded here (it's a stable, documented value).
QWIDGETSIZE_MAX = (1 << 24) - 1

# Some Windows font/DPI combinations give QSpinBox and QComboBox a
# default height too short for their own text (e.g. "50 px" or
# "Nearest" rendering clipped at the top/bottom). Every such field in
# the controls panel gets this minimum height explicitly rather than
# trusting the platform style's size hint.
FIELD_MIN_HEIGHT = 28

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

        self.aspect_ratio = 1.0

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
            index = self.palette_dropdown.findText(last_palette)
            if index >= 0:
                self.palette_dropdown.setCurrentIndex(index)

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

        if self.palette_dropdown.currentText():
            self.settings.setValue(
                "palette/last_name", self.palette_dropdown.currentText()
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
        self.aspect_ratio = width / height

        self._set_dimensions(*self._fit_to_canvas(width, height))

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
        panels_menu.addAction(self.controls_dock.toggleViewAction())
        panels_menu.addAction(self.original_dock.toggleViewAction())
        panels_menu.addAction(self.processed_dock.toggleViewAction())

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

        settings = dialog.result_settings

        self.resize_method.setCurrentText(settings["resize_method"])
        self.palette_checkbox.setChecked(settings["palette_reduction"])
        self.reduction_method.setCurrentText(settings["reduction_method"])

        if settings["palette_name"]:
            index = self.palette_dropdown.findText(settings["palette_name"])
            if index >= 0:
                self.palette_dropdown.setCurrentIndex(index)

        self.colour_count.setCurrentText(str(settings["colour_count"]))
        self.perceptual_checkbox.setChecked(settings["perceptual_matching"])
        self.dither_method.setCurrentText(settings["dither_method"])
        self.grid_checkbox.setChecked(settings["show_grid"])

        self._set_dimensions(settings["width"], settings["height"])

        # Re-syncs every control's enabled state for the new values, and
        # schedules a render reflecting all of them together.
        self.reduction_method_changed()

        self.statusBar().showMessage("Suggested settings applied.")

    ######################################################

    def _create_layout(self):

        self._build_controls_panel()
        self._build_image_panels()
        self._build_docks()

        self._drop_overlay = QLabel("Drop image to open", self)
        self._drop_overlay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._drop_overlay.setStyleSheet("""
            background-color: rgba(20, 20, 20, 190);
            color: white;
            font-size: 22px;
            font-weight: bold;
        """)
        self._drop_overlay.hide()

        ##################################################
        # Signals
        ##################################################

        self.width_slider.valueChanged.connect(self._width_changed)
        self.width_spin.valueChanged.connect(self._width_changed)

        self.height_slider.valueChanged.connect(self._height_changed)
        self.height_spin.valueChanged.connect(self._height_changed)

        self.reduction_method.currentTextChanged.connect(
            self.reduction_method_changed
        )

        self.colour_count.currentTextChanged.connect(
            self.update_preview
        )

        self.resize_method.currentTextChanged.connect(
            self.update_preview
        )

        self.palette_checkbox.stateChanged.connect(
            self.palette_reduction_changed
        )

        self.palette_dropdown.currentTextChanged.connect(
            self.update_preview
        )

        self.perceptual_checkbox.stateChanged.connect(
            self.update_preview
        )

        self.dither_method.currentTextChanged.connect(
            self.update_preview
        )

        self.grid_checkbox.stateChanged.connect(
            self.update_preview
        )

        self.cell_size_slider.valueChanged.connect(
            self.cell_size_changed
        )

    ######################################################
    # Controls panel: built from QGroupBox sections inside a QBoxLayout
    # whose direction (top-to-bottom for a sidebar, left-to-right for a
    # top bar) is switched per layout preset - see _set_controls_orientation.
    ######################################################

    def _build_controls_panel(self):

        self._controls_box_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom)

        self._controls_box_layout.addWidget(self._build_resize_group())
        self._controls_box_layout.addWidget(self._build_colour_group())
        self._controls_box_layout.addWidget(self._build_dither_group())
        self._controls_box_layout.addWidget(self._build_grid_group())
        self._controls_box_layout.addStretch()

        self.controls_panel = QWidget()
        self.controls_panel.setLayout(self._controls_box_layout)

        for field in (
            self.controls_panel.findChildren(QSpinBox)
            + self.controls_panel.findChildren(QComboBox)
        ):
            field.setMinimumHeight(FIELD_MIN_HEIGHT)

    ######################################################

    def _build_resize_group(self):

        group = QGroupBox("Resize")
        controls = QVBoxLayout()
        group.setLayout(controls)

        controls.addWidget(QLabel("Width"))

        width_row = QHBoxLayout()

        self.width_slider = QSlider(Qt.Horizontal)
        self.width_slider.setRange(5, MAX_CANVAS_SIZE)
        self.width_slider.setValue(50)

        self.width_spin = QSpinBox()
        self.width_spin.setRange(5, MAX_CANVAS_SIZE)
        self.width_spin.setValue(50)
        self.width_spin.setSuffix(" px")
        self.width_spin.setToolTip("Output width, in pixels.")

        width_row.addWidget(self.width_slider)
        width_row.addWidget(self.width_spin)

        controls.addLayout(width_row)

        controls.addSpacing(15)

        controls.addWidget(QLabel("Height"))

        height_row = QHBoxLayout()

        self.height_slider = QSlider(Qt.Horizontal)
        self.height_slider.setRange(5, MAX_CANVAS_SIZE)
        self.height_slider.setValue(50)

        self.height_spin = QSpinBox()
        self.height_spin.setRange(5, MAX_CANVAS_SIZE)
        self.height_spin.setValue(50)
        self.height_spin.setSuffix(" px")
        self.height_spin.setToolTip("Output height, in pixels.")

        height_row.addWidget(self.height_slider)
        height_row.addWidget(self.height_spin)

        controls.addLayout(height_row)

        controls.addSpacing(20)

        self.lock_ratio = QCheckBox("Lock Aspect Ratio")
        self.lock_ratio.setChecked(True)
        self.lock_ratio.setToolTip(
            "Keep width and height proportional to the original image."
        )

        controls.addWidget(self.lock_ratio)

        controls.addSpacing(20)

        controls.addWidget(QLabel("Resize Method"))

        self.resize_method = QComboBox()

        self.resize_method.addItems([
            "Nearest",
            "Bilinear",
            "Bicubic",
            "Lanczos"
        ])

        self.resize_method.setToolTip(
            "How pixels are blended when resizing.\n"
            "Nearest: blocky/retro. Lanczos: smoothest."
        )

        controls.addWidget(self.resize_method)

        controls.addStretch()

        return group

    ######################################################

    def _build_colour_group(self):

        group = QGroupBox("Colour Reduction")
        controls = QVBoxLayout()
        group.setLayout(controls)

        self.reduction_method = QComboBox()

        self.reduction_method.addItems([

            ReductionMethod.CUSTOM_PALETTE,

            ReductionMethod.MEDIAN_CUT,

            ReductionMethod.OCTREE

        ])

        self.reduction_method.setToolTip(
            "Custom Palette: restrict colors to a chosen palette.\n"
            "Median Cut / Octree: automatically pick colors from the image."
        )

        controls.addWidget(self.reduction_method)

        ####################################################
        # NUMBER OF COLOURS
        ####################################################

        controls.addSpacing(15)

        controls.addWidget(QLabel("Colours"))

        self.colour_count = QComboBox()

        self.colour_count.addItems([

            "1",
            "2",
            "4",
            "8",
            "16",
            "32",
            "64",
            "128",
            "256"

        ])

        self.colour_count.setCurrentText("32")

        self.colour_count.setEnabled(False)

        self.colour_count.setToolTip(
            "Target number of colors for automatic reduction."
        )

        controls.addWidget(self.colour_count)

        controls.addSpacing(20)

        self.palette_checkbox = QCheckBox(
            "Enable Palette Reduction"
        )
        self.palette_checkbox.setToolTip(
            "Reduce the image to a limited set of colors, either a "
            "custom palette or an automatically generated one."
        )

        controls.addWidget(self.palette_checkbox)

        self.palette_dropdown = QComboBox()
        self.palette_dropdown.setToolTip(
            "Palette loaded from a CSV file in the 'palettes' folder."
        )

        controls.addWidget(self.palette_dropdown)

        self.perceptual_checkbox = QCheckBox(
            "Perceptual Colour Matching (Oklab)"
        )
        self.perceptual_checkbox.setToolTip(
            "Match colors by how different they look to the eye, not "
            "just raw RGB distance. Usually a better match, a little "
            "slower."
        )

        controls.addWidget(self.perceptual_checkbox)

        controls.addStretch()

        return group

    ######################################################

    def _build_dither_group(self):

        group = QGroupBox("Dithering")
        controls = QVBoxLayout()
        group.setLayout(controls)

        self.dither_method = QComboBox()
        self.dither_method.addItems(list(DitherMethod.ALL))
        self.dither_method.setToolTip(
            "Floyd-Steinberg / Atkinson: scatter color error between "
            "neighboring pixels.\n"
            "Ordered (Bayer): a fixed repeating pattern instead - more "
            "predictable, tiles cleanly."
        )

        controls.addWidget(self.dither_method)

        controls.addStretch()

        return group

    ######################################################

    def _build_grid_group(self):

        group = QGroupBox("Grid")
        controls = QVBoxLayout()
        group.setLayout(controls)

        self.grid_checkbox = QCheckBox("Show Grid")
        self.grid_checkbox.setToolTip(
            "Draw gridlines around each pixel - useful when tracing "
            "the result by hand."
        )

        controls.addWidget(self.grid_checkbox)

        controls.addSpacing(10)

        controls.addWidget(QLabel("Cell Size"))

        self.cell_size_slider = QSlider(Qt.Horizontal)

        self.cell_size_slider.setRange(5, 40)
        self.cell_size_slider.setValue(20)
        self.cell_size_slider.setToolTip(
            "Grid spacing in pixels. This does not affect export size - "
            "that is set in the Export dialog."
        )

        controls.addWidget(self.cell_size_slider)

        self.cell_size_label = QLabel("20 px")

        controls.addWidget(self.cell_size_label)

        controls.addStretch()

        return group

    ######################################################
    # Controls panel orientation: a vertical sidebar in most layouts,
    # a horizontal strip for the "Controls on Top" layout. QBoxLayout
    # lets the direction change without rebuilding or reparenting any
    # of the group boxes.
    ######################################################

    def _set_controls_orientation(self, vertical):

        if vertical:
            self._controls_box_layout.setDirection(
                QBoxLayout.Direction.TopToBottom
            )
            self.controls_panel.setMaximumWidth(260)
            self.controls_panel.setMaximumHeight(QWIDGETSIZE_MAX)
        else:
            self._controls_box_layout.setDirection(
                QBoxLayout.Direction.LeftToRight
            )
            self.controls_panel.setMaximumWidth(QWIDGETSIZE_MAX)
            self.controls_panel.setMaximumHeight(230)

    ######################################################
    # Image panels
    ######################################################

    def _build_image_panels(self):

        self.original_label = ImageViewer("Original Image")
        self.processed_label = ImageViewer("Processed Preview")

    ######################################################
    # Dock widgets: wrapping the controls panel and both image panels
    # in QDockWidgets (instead of a fixed layout) lets the window be
    # rearranged like Unity's/Blender's panel system - dragged into new
    # positions, floated, tabbed, or hidden - rather than only offering
    # the one arrangement the app shipped with. _apply_layout then
    # arranges them into a handful of sensible starting points.
    ######################################################

    def _build_docks(self):

        self.setDockNestingEnabled(True)

        self.controls_dock = QDockWidget("Controls", self)
        self.controls_dock.setObjectName("dock_controls")
        self.controls_dock.setWidget(self.controls_panel)

        self.original_dock = QDockWidget("Original Image", self)
        self.original_dock.setObjectName("dock_original")
        self.original_dock.setWidget(self.original_label)

        self.processed_dock = QDockWidget("Processed Preview", self)
        self.processed_dock.setObjectName("dock_processed")
        self.processed_dock.setWidget(self.processed_label)

    ######################################################
    # Layout presets
    ######################################################

    def _apply_layout(self, name):

        for dock in (
            self.controls_dock, self.original_dock, self.processed_dock
        ):
            self.removeDockWidget(dock)
            dock.setFloating(False)
            dock.show()

        if name == Layout.STACKED:

            self._set_controls_orientation(vertical=True)
            self.addDockWidget(Qt.LeftDockWidgetArea, self.controls_dock)
            self.addDockWidget(Qt.RightDockWidgetArea, self.original_dock)
            self.splitDockWidget(
                self.original_dock, self.processed_dock, Qt.Vertical
            )

        elif name == Layout.COMPARE_TABS:

            self._set_controls_orientation(vertical=True)
            self.addDockWidget(Qt.LeftDockWidgetArea, self.controls_dock)
            self.addDockWidget(Qt.RightDockWidgetArea, self.original_dock)
            self.tabifyDockWidget(self.original_dock, self.processed_dock)
            self.processed_dock.raise_()

        elif name == Layout.CONTROLS_ON_TOP:

            self._set_controls_orientation(vertical=False)
            self.addDockWidget(Qt.TopDockWidgetArea, self.controls_dock)
            self.addDockWidget(Qt.BottomDockWidgetArea, self.original_dock)
            self.splitDockWidget(
                self.original_dock, self.processed_dock, Qt.Horizontal
            )

        else:  # Layout.SIDE_BY_SIDE (the default)

            self._set_controls_orientation(vertical=True)
            self.addDockWidget(Qt.LeftDockWidgetArea, self.controls_dock)
            self.addDockWidget(Qt.RightDockWidgetArea, self.original_dock)
            self.splitDockWidget(
                self.original_dock, self.processed_dock, Qt.Horizontal
            )

        self._current_layout = name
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
    # Width / height - slider and spin box stay in sync, and
    # optionally cascade to the other dimension when the aspect
    # ratio is locked.
    ######################################################

    @staticmethod
    def _fit_to_canvas(width, height, max_size=MAX_CANVAS_SIZE):
        """Scales (width, height) down to fit within max_size on both
        sides, preserving aspect ratio (never upscales)."""

        scale = min(1.0, max_size / width, max_size / height)

        return (
            max(5, round(width * scale)),
            max(5, round(height * scale)),
        )

    ######################################################

    def _set_dimensions(self, width, height):
        """Sets both dimensions directly (e.g. on image load), with no
        aspect-ratio cascading, then refreshes the preview immediately."""

        for widget in (
            self.width_slider, self.width_spin,
            self.height_slider, self.height_spin,
        ):
            widget.blockSignals(True)

        self.width_slider.setValue(width)
        self.width_spin.setValue(width)
        self.height_slider.setValue(height)
        self.height_spin.setValue(height)

        for widget in (
            self.width_slider, self.width_spin,
            self.height_slider, self.height_spin,
        ):
            widget.blockSignals(False)

        self._render_preview()

    ######################################################

    def _width_changed(self, value):

        self.width_slider.blockSignals(True)
        self.width_spin.blockSignals(True)
        self.width_slider.setValue(value)
        self.width_spin.setValue(value)
        self.width_slider.blockSignals(False)
        self.width_spin.blockSignals(False)

        if self.lock_ratio.isChecked():

            height = max(5, min(round(value / self.aspect_ratio), MAX_CANVAS_SIZE))

            self.height_slider.blockSignals(True)
            self.height_spin.blockSignals(True)
            self.height_slider.setValue(height)
            self.height_spin.setValue(height)
            self.height_slider.blockSignals(False)
            self.height_spin.blockSignals(False)

        self.update_preview()

    ######################################################

    def _height_changed(self, value):

        self.height_slider.blockSignals(True)
        self.height_spin.blockSignals(True)
        self.height_slider.setValue(value)
        self.height_spin.setValue(value)
        self.height_slider.blockSignals(False)
        self.height_spin.blockSignals(False)

        if self.lock_ratio.isChecked():

            width = max(5, min(round(value * self.aspect_ratio), MAX_CANVAS_SIZE))

            self.width_slider.blockSignals(True)
            self.width_spin.blockSignals(True)
            self.width_slider.setValue(width)
            self.width_spin.setValue(width)
            self.width_slider.blockSignals(False)
            self.width_spin.blockSignals(False)

        self.update_preview()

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

        self.palette_dropdown.blockSignals(True)

        current = self.palette_dropdown.currentText()

        self.palette_dropdown.clear()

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

        for name in self.palette_manager.names():

            palette = self.palette_manager.get(name)

            self.palette_dropdown.addItem(
                self._palette_icon(palette), name
            )

        index = self.palette_dropdown.findText(current)

        if index >= 0:
            self.palette_dropdown.setCurrentIndex(index)

        has_palettes = bool(self.palette_manager.names())

        self.palette_dropdown.setEnabled(has_palettes)

        if not has_palettes:
            self.palette_checkbox.setChecked(False)

        self.palette_checkbox.setEnabled(has_palettes)

        self.palette_checkbox.setToolTip(
            "Reduce the image to a limited set of colors."
            if has_palettes else
            "No palettes found. Add a CSV file to the 'palettes' folder, "
            "then use Palette > Reload Palettes."
        )

        self.palette_dropdown.blockSignals(False)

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

        self.aspect_ratio = width / height

        self._set_dimensions(*self._fit_to_canvas(width, height))

        self.statusBar().showMessage(
            f"{filename} ({width} x {height})"
        )

    ######################################################

    def palette_reduction_changed(self):

        self.reduction_method_changed()

    ######################################################
    def reduction_method_changed(self):
        automatic = (
            self.reduction_method.currentText()
            != ReductionMethod.CUSTOM_PALETTE
        )

        enabled = self.palette_checkbox.isChecked()

        self.reduction_method.setEnabled(enabled)

        self.palette_dropdown.setEnabled(
            enabled
            and not automatic
            and bool(self.palette_manager.names())
        )

        self.colour_count.setEnabled(
            enabled and automatic
        )

        self.dither_method.setEnabled(enabled)
        self.perceptual_checkbox.setEnabled(enabled)

        self.update_preview()

    ######################################################

    def cell_size_changed(self, value):

        self.cell_size_label.setText(f"{value} px")

        self.update_preview()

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
            width=self.width_slider.value(),
            height=self.height_slider.value(),
            lock_aspect_ratio=self.lock_ratio.isChecked(),
            resize_method=self.resize_method.currentText(),
            palette_reduction=self.palette_checkbox.isChecked(),
            reduction_method=self.reduction_method.currentText(),
            palette_name=self.palette_dropdown.currentText(),
            colour_count=int(self.colour_count.currentText()),
            perceptual_matching=self.perceptual_checkbox.isChecked(),
            dither_method=self.dither_method.currentText(),
            show_grid=self.grid_checkbox.isChecked(),
            cell_size=self.cell_size_slider.value(),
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
        self.aspect_ratio = width / height

        self.lock_ratio.setChecked(state.lock_aspect_ratio)
        self.resize_method.setCurrentText(state.resize_method)

        self._set_dimensions(state.width, state.height)

        self.palette_checkbox.setChecked(state.palette_reduction)
        self.reduction_method.setCurrentText(state.reduction_method)

        palette_index = self.palette_dropdown.findText(state.palette_name)
        if palette_index >= 0:
            self.palette_dropdown.setCurrentIndex(palette_index)

        self.colour_count.setCurrentText(str(state.colour_count))
        self.perceptual_checkbox.setChecked(state.perceptual_matching)
        self.dither_method.setCurrentText(state.dither_method)
        self.grid_checkbox.setChecked(state.show_grid)
        self.cell_size_slider.setValue(state.cell_size)

        # Re-syncs every control's enabled state for the restored values,
        # and schedules a render reflecting all of them together.
        self.reduction_method_changed()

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

        palette = None

        if (
            self.palette_checkbox.isChecked()
            and self.palette_dropdown.currentText()
        ):
            palette = self.palette_manager.get(
                self.palette_dropdown.currentText()
            )

        color_space = (
            ColorSpace.OKLAB
            if self.perceptual_checkbox.isChecked()
            else ColorSpace.RGB
        )

        # Capture every input up front: `work()` runs on another thread,
        # so it must not touch widgets (or `self.document`) itself.
        original = self.document.original
        width = self.width_slider.value()
        height = self.height_slider.value()
        resize_method = self.resize_method.currentText()
        reduction_method = self.reduction_method.currentText()
        colour_count = int(self.colour_count.currentText())
        palette_reduction = self.palette_checkbox.isChecked()
        dither_method = self.dither_method.currentText()
        show_grid = self.grid_checkbox.isChecked()
        cell_size = self.cell_size_slider.value()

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
