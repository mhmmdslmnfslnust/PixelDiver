import os

from PySide6.QtCore import Qt, QTimer, QSettings
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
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
)

from ui.image_viewer import ImageViewer
from ui.legend_dialog import ColorLegendDialog
from models.image_document import ImageDocument

from processing.processor import ImageProcessor
from processing.palette import PaletteManager
from processing.reduction_method import ReductionMethod
from processing.dither_method import DitherMethod
from processing.color_space import ColorSpace
from processing.color_stats import compute_usage
from export.image_exporter import ImageExporter
from ui.export_dialog import ExportDialog


# How long to wait, after the last control change, before the preview is
# actually reprocessed. Keeps dragging a slider from re-running the whole
# pipeline on every single intermediate value.
PREVIEW_DEBOUNCE_MS = 120

# Above this many distinct colors, the color legend stops being useful
# (and building a table that large would be slow), so it's refused.
MAX_LEGEND_COLORS = 512

IMAGE_FILE_FILTER = "Images (*.png *.jpg *.jpeg *.bmp *.webp)"

ICON_PATH = os.path.join("assets", "icon.png")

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

        self._create_menu()
        self._create_layout()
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

    ######################################################

    def closeEvent(self, event):

        self.settings.setValue("window/geometry", self.saveGeometry())

        if self.palette_dropdown.currentText():
            self.settings.setValue(
                "palette/last_name", self.palette_dropdown.currentText()
            )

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

        about_action = QAction("About PixelDiver", self)
        about_action.triggered.connect(self.show_about)

        reload_palette_action.triggered.connect(self.reload_palettes)
        export_action.triggered.connect(self.export_image)

        file_menu.addAction(open_action)
        file_menu.addAction(export_action)
        palette_menu.addAction(reload_palette_action)
        view_menu.addAction(legend_action)
        file_menu.addSeparator()
        file_menu.addAction(exit_action)
        help_menu.addAction(about_action)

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

    def _create_layout(self):

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout()

        ##################################################
        # Sidebar
        ##################################################

        controls = QVBoxLayout()

        controls.addWidget(QLabel("<h2>Resize</h2>"))

        controls.addWidget(QLabel("Width"))

        width_row = QHBoxLayout()

        self.width_slider = QSlider(Qt.Horizontal)
        self.width_slider.setRange(5, 300)
        self.width_slider.setValue(50)

        self.width_spin = QSpinBox()
        self.width_spin.setRange(5, 300)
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
        self.height_slider.setRange(5, 300)
        self.height_slider.setValue(50)

        self.height_spin = QSpinBox()
        self.height_spin.setRange(5, 300)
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

        ####################################################
        # COLOUR REDUCTION
        ####################################################

        controls.addSpacing(20)

        controls.addWidget(QLabel("Colour Reduction"))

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

        controls.addStretch()

        ##################################################
        # Palette
        ##################################################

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

        ##################################################
        # Dithering
        ##################################################

        controls.addWidget(QLabel("Dithering"))

        self.dither_method = QComboBox()
        self.dither_method.addItems(list(DitherMethod.ALL))
        self.dither_method.setToolTip(
            "Floyd-Steinberg / Atkinson: scatter color error between "
            "neighboring pixels.\n"
            "Ordered (Bayer): a fixed repeating pattern instead - more "
            "predictable, tiles cleanly."
        )

        controls.addWidget(self.dither_method)

        ##################################################
        # Grid
        ##################################################

        controls.addSpacing(20)

        controls.addWidget(QLabel("Grid"))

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

        sidebar = QWidget()
        sidebar.setMaximumWidth(260)
        sidebar.setLayout(controls)

        ##################################################
        # Images
        ##################################################

        images = QHBoxLayout()

        self.original_label = ImageViewer("Original Image")
        self.processed_label = ImageViewer("Processed Preview")

        images.addWidget(self.original_label)
        images.addWidget(self.processed_label)

        ##################################################

        main_layout.addWidget(sidebar)
        main_layout.addLayout(images)

        central.setLayout(main_layout)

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
    # Width / height - slider and spin box stay in sync, and
    # optionally cascade to the other dimension when the aspect
    # ratio is locked.
    ######################################################

    @staticmethod
    def _fit_to_canvas(width, height, max_size=300):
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

            height = max(5, min(round(value / self.aspect_ratio), 300))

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

            width = max(5, min(round(value * self.aspect_ratio), 300))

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

        palette_folder = "palettes"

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

        try:
            ImageExporter.save(
                self.document.processed,
                filename,
                scale=dialog.scale()
            )
        except Exception as e:
            QMessageBox.warning(
                self,
                "Export failed",
                f"Could not save the image:\n\n{filename}\n\n({e})",
            )
            return

        self.settings.setValue("dirs/export", os.path.dirname(filename))

        self.statusBar().showMessage(
            f"Exported: {filename}"
        )

    ######################################################
    # Preview
    ######################################################

    def update_preview(self, *_):
        """Schedules a (debounced) preview refresh."""

        self._preview_timer.start(PREVIEW_DEBOUNCE_MS)

    ######################################################

    def _render_preview(self):

        if self.document.original is None:
            return

        palette = None

        if (
            self.palette_checkbox.isChecked()
            and self.palette_dropdown.currentText()
        ):
            palette = self.palette_manager.get(
                self.palette_dropdown.currentText()
            )

        width = self.width_slider.value()
        height = self.height_slider.value()

        color_space = (
            ColorSpace.OKLAB
            if self.perceptual_checkbox.isChecked()
            else ColorSpace.RGB
        )

        try:
            result = ImageProcessor.process(
                self.document.original,
                width,
                height,
                self.resize_method.currentText(),
                palette=palette,
                reduction_method=self.reduction_method.currentText(),
                colour_count=int(self.colour_count.currentText()),
                palette_reduction=self.palette_checkbox.isChecked(),
                dither_method=self.dither_method.currentText(),
                color_space=color_space,
                show_grid=self.grid_checkbox.isChecked(),
                cell_size=self.cell_size_slider.value(),
            )
        except Exception as e:
            self.statusBar().showMessage(f"Could not update preview: {e}")
            return

        self.document.processed = result.image
        self.document.palette_used = result.palette_used
        self.document.pre_grid_image = result.pre_grid_image

        self.processed_label.set_pil_image(result.image)
