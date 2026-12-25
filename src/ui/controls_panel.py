from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from processing.dither_method import DitherMethod
from processing.reduction_method import ReductionMethod

# The working canvas (the Width/Height controls, not the export scale) is
# capped here rather than left unbounded. Rendering runs off the UI thread,
# so this is no longer about keeping the window from freezing - it's about
# keeping a *live* preview, well, live: Floyd-Steinberg/Atkinson dithering
# is an inherently sequential per-pixel loop, and benchmarks show it scales
# roughly with pixel count squared (e.g. a 256-color palette: ~3s at
# 300x300, ~12s at 500x500, ~65s at 1000x1000). 512 keeps worst-case
# dithered renders in the "a few seconds, status bar says so" range rather
# than the "watch a progress bar for a minute" range. This limit is about
# the pixel-art grid being designed, not the final output size - export
# scale (File > Export Image) enlarges the result afterwards without
# re-running the pipeline.
MAX_CANVAS_SIZE = 512

# Some Windows font/DPI combinations give QSpinBox and QComboBox a default
# height too short for their own text (e.g. "50 px" or "Nearest" rendering
# clipped at the top/bottom). Every such field gets this minimum height
# explicitly rather than trusting the platform style's size hint.
FIELD_MIN_HEIGHT = 28

# Qt's own QWIDGETSIZE_MAX, used to clear a max-width/height constraint set
# for one orientation when switching to the other. Not exposed by PySide6,
# so it's hardcoded here (it's a stable, documented value).
_QWIDGETSIZE_MAX = (1 << 24) - 1


class ControlsPanel(QWidget):
    """Every image-processing setting PixelDiver exposes, as one
    self-contained widget: four QGroupBox sections (Resize, Colour
    Reduction, Dithering, Grid) inside a QBoxLayout whose direction
    switches between a vertical sidebar and a horizontal top bar (see
    set_orientation) depending on the main window's chosen layout.

    This widget owns its own internal consistency - keeping width/height
    proportional when the aspect ratio is locked, enabling/disabling
    fields that only apply to certain choices - and reports outward with
    a single `changed` signal plus `get_values()`/`set_values()`, rather
    than exposing that bookkeeping to whoever embeds it.
    """

    # Emitted whenever any control changes in a way that should trigger
    # a new preview render. The main window debounces this itself.
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        # Set by the main window whenever a new image is loaded; used to
        # keep width/height proportional while "Lock Aspect Ratio" is on.
        self.aspect_ratio = 1.0

        self._box_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom)

        self._box_layout.addWidget(self._build_resize_group())
        self._box_layout.addWidget(self._build_colour_group())
        self._box_layout.addWidget(self._build_dither_group())
        self._box_layout.addWidget(self._build_grid_group())
        self._box_layout.addStretch()

        self.setLayout(self._box_layout)

        for field in self.findChildren(QSpinBox) + self.findChildren(QComboBox):
            field.setMinimumHeight(FIELD_MIN_HEIGHT)

        self._connect_signals()

    ######################################################
    # Group construction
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
            ReductionMethod.OCTREE,
        ])

        self.reduction_method.setToolTip(
            "Custom Palette: restrict colors to a chosen palette.\n"
            "Median Cut / Octree: automatically pick colors from the image."
        )

        controls.addWidget(self.reduction_method)

        controls.addSpacing(15)

        controls.addWidget(QLabel("Colours"))

        self.colour_count = QComboBox()

        self.colour_count.addItems([
            "1", "2", "4", "8", "16", "32", "64", "128", "256"
        ])

        self.colour_count.setCurrentText("32")
        self.colour_count.setEnabled(False)
        self.colour_count.setToolTip(
            "Target number of colors for automatic reduction."
        )

        controls.addWidget(self.colour_count)

        controls.addSpacing(20)

        self.palette_checkbox = QCheckBox("Enable Palette Reduction")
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

        self.perceptual_checkbox = QCheckBox("Perceptual Colour Matching (Oklab)")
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
    # Internal consistency: aspect-ratio cascading, enable/disable
    # cascades, and the cell-size label - all purely about keeping this
    # panel's own widgets self-consistent, independent of anything the
    # main window does with the resulting values.
    ######################################################

    def _connect_signals(self):

        self.width_slider.valueChanged.connect(self._width_changed)
        self.width_spin.valueChanged.connect(self._width_changed)
        self.height_slider.valueChanged.connect(self._height_changed)
        self.height_spin.valueChanged.connect(self._height_changed)

        self.resize_method.currentTextChanged.connect(self._emit_changed)

        self.reduction_method.currentTextChanged.connect(
            self._reduction_method_changed
        )
        self.palette_checkbox.stateChanged.connect(
            self._reduction_method_changed
        )

        self.colour_count.currentTextChanged.connect(self._emit_changed)
        self.palette_dropdown.currentTextChanged.connect(self._emit_changed)
        self.perceptual_checkbox.stateChanged.connect(self._emit_changed)
        self.dither_method.currentTextChanged.connect(self._emit_changed)
        self.grid_checkbox.stateChanged.connect(self._emit_changed)

        self.cell_size_slider.valueChanged.connect(self._cell_size_changed)

    def _emit_changed(self, *_):
        self.changed.emit()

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

        self.changed.emit()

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

        self.changed.emit()

    def _reduction_method_changed(self, *_):

        automatic = (
            self.reduction_method.currentText() != ReductionMethod.CUSTOM_PALETTE
        )
        enabled = self.palette_checkbox.isChecked()

        self.reduction_method.setEnabled(enabled)
        self.palette_dropdown.setEnabled(
            enabled and not automatic and self.palette_dropdown.count() > 0
        )
        self.colour_count.setEnabled(enabled and automatic)
        self.dither_method.setEnabled(enabled)
        self.perceptual_checkbox.setEnabled(enabled)

        self.changed.emit()

    def _cell_size_changed(self, value):
        self.cell_size_label.setText(f"{value} px")
        self.changed.emit()

    def sync_enabled_state(self):
        """Re-applies the enable/disable cascade without changing any
        value - call after the available palette list changes (e.g.
        palettes reloaded), so stale enabled/disabled states don't
        linger."""

        self._reduction_method_changed()

    ######################################################
    # Orientation: a vertical sidebar in most layouts, a horizontal
    # strip for the "Controls on Top" layout. QBoxLayout lets the
    # direction change without rebuilding or reparenting any widgets.
    ######################################################

    def set_orientation(self, vertical):

        if vertical:
            self._box_layout.setDirection(QBoxLayout.Direction.TopToBottom)
            self.setMaximumWidth(260)
            self.setMaximumHeight(_QWIDGETSIZE_MAX)
        else:
            self._box_layout.setDirection(QBoxLayout.Direction.LeftToRight)
            self.setMaximumWidth(_QWIDGETSIZE_MAX)
            self.setMaximumHeight(230)

    ######################################################
    # Palette dropdown contents (populated by the main window, which
    # owns the PaletteManager / palette folder scanning)
    ######################################################

    def set_available_palettes(self, items):
        """items: list of (name, QIcon) pairs, in display order."""

        current = self.palette_dropdown.currentText()

        self.palette_dropdown.blockSignals(True)
        self.palette_dropdown.clear()

        for name, icon in items:
            self.palette_dropdown.addItem(icon, name)

        index = self.palette_dropdown.findText(current)
        if index >= 0:
            self.palette_dropdown.setCurrentIndex(index)

        has_palettes = bool(items)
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

        self.sync_enabled_state()

    ######################################################
    # Bulk value access - used by project save/load, Suggest Settings,
    # and render dispatch, so none of them need to enumerate every
    # widget themselves.
    ######################################################

    def get_values(self):

        return {
            "width": self.width_slider.value(),
            "height": self.height_slider.value(),
            "lock_aspect_ratio": self.lock_ratio.isChecked(),
            "resize_method": self.resize_method.currentText(),
            "palette_reduction": self.palette_checkbox.isChecked(),
            "reduction_method": self.reduction_method.currentText(),
            "palette_name": self.palette_dropdown.currentText(),
            "colour_count": int(self.colour_count.currentText()),
            "perceptual_matching": self.perceptual_checkbox.isChecked(),
            "dither_method": self.dither_method.currentText(),
            "show_grid": self.grid_checkbox.isChecked(),
            "cell_size": self.cell_size_slider.value(),
        }

    def set_values(self, values):
        """Applies every recognized key present in `values`; unknown
        keys (e.g. a project file's `image_path`) and missing keys are
        both fine - this is used with both a full ProjectState and a
        partial Suggest Settings result."""

        if "width" in values and "height" in values:
            self.set_dimensions(values["width"], values["height"])

        if "lock_aspect_ratio" in values:
            self.lock_ratio.setChecked(values["lock_aspect_ratio"])

        if "resize_method" in values:
            self.resize_method.setCurrentText(values["resize_method"])

        if "palette_reduction" in values:
            self.palette_checkbox.setChecked(values["palette_reduction"])

        if "reduction_method" in values:
            self.reduction_method.setCurrentText(values["reduction_method"])

        if values.get("palette_name"):
            index = self.palette_dropdown.findText(values["palette_name"])
            if index >= 0:
                self.palette_dropdown.setCurrentIndex(index)

        if "colour_count" in values:
            self.colour_count.setCurrentText(str(values["colour_count"]))

        if "perceptual_matching" in values:
            self.perceptual_checkbox.setChecked(values["perceptual_matching"])

        if "dither_method" in values:
            self.dither_method.setCurrentText(values["dither_method"])

        if "show_grid" in values:
            self.grid_checkbox.setChecked(values["show_grid"])

        if "cell_size" in values:
            self.cell_size_slider.setValue(values["cell_size"])

        self.sync_enabled_state()

    def set_dimensions(self, width, height):
        """Sets both dimensions directly (e.g. on image load), with no
        aspect-ratio cascading and no `changed` signal - the caller
        decides when to actually trigger a render."""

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

    @staticmethod
    def fit_to_canvas(width, height, max_size=MAX_CANVAS_SIZE):
        """Scales (width, height) down to fit within max_size on both
        sides, preserving aspect ratio (never upscales)."""

        scale = min(1.0, max_size / width, max_size / height)

        return (
            max(5, round(width * scale)),
            max(5, round(height * scale)),
        )
