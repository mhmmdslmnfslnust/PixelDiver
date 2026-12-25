from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDockWidget

from ui.layout import Layout


class DockLayoutManager:
    """Owns the three dockable panels (Controls, Original Image,
    Processed Preview) and the four named arrangements they can be put
    into. Kept separate from MainWindow because arranging docks is a
    distinct concern from everything else a main window does (menus,
    rendering, file I/O) - this class only ever touches dock geometry,
    never image or settings state.

    QDockWidget's own API (addDockWidget, splitDockWidget, etc.) lives
    on QMainWindow, not on the dock widgets themselves, so this manager
    is constructed with the window it arranges docks on rather than
    being a widget itself.
    """

    def __init__(self, window, controls_panel, original_viewer, processed_viewer):

        self._window = window

        window.setDockNestingEnabled(True)

        self.controls_dock = QDockWidget("Controls", window)
        self.controls_dock.setObjectName("dock_controls")
        self.controls_dock.setWidget(controls_panel)

        self.original_dock = QDockWidget("Original Image", window)
        self.original_dock.setObjectName("dock_original")
        self.original_dock.setWidget(original_viewer)

        self.processed_dock = QDockWidget("Processed Preview", window)
        self.processed_dock.setObjectName("dock_processed")
        self.processed_dock.setWidget(processed_viewer)

        self._controls_panel = controls_panel
        self.current_layout = None

    ######################################################

    def all_docks(self):
        return (self.controls_dock, self.original_dock, self.processed_dock)

    ######################################################

    def apply_layout(self, name):

        window = self._window

        for dock in self.all_docks():
            window.removeDockWidget(dock)
            dock.setFloating(False)
            dock.show()

        if name == Layout.STACKED:

            self._controls_panel.set_orientation(vertical=True)
            window.addDockWidget(Qt.LeftDockWidgetArea, self.controls_dock)
            window.addDockWidget(Qt.RightDockWidgetArea, self.original_dock)
            window.splitDockWidget(
                self.original_dock, self.processed_dock, Qt.Vertical
            )

        elif name == Layout.COMPARE_TABS:

            self._controls_panel.set_orientation(vertical=True)
            window.addDockWidget(Qt.LeftDockWidgetArea, self.controls_dock)
            window.addDockWidget(Qt.RightDockWidgetArea, self.original_dock)
            window.tabifyDockWidget(self.original_dock, self.processed_dock)
            self.processed_dock.raise_()

        elif name == Layout.CONTROLS_ON_TOP:

            self._controls_panel.set_orientation(vertical=False)
            window.addDockWidget(Qt.TopDockWidgetArea, self.controls_dock)
            window.addDockWidget(Qt.BottomDockWidgetArea, self.original_dock)
            window.splitDockWidget(
                self.original_dock, self.processed_dock, Qt.Horizontal
            )

        else:  # Layout.SIDE_BY_SIDE (the default)

            self._controls_panel.set_orientation(vertical=True)
            window.addDockWidget(Qt.LeftDockWidgetArea, self.controls_dock)
            window.addDockWidget(Qt.RightDockWidgetArea, self.original_dock)
            window.splitDockWidget(
                self.original_dock, self.processed_dock, Qt.Horizontal
            )

        self.current_layout = name
