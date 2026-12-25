from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
)


class ExportDialog(QDialog):

    def __init__(self, parent=None, image_size=(0, 0)):

        super().__init__(parent)

        self._image_size = image_size

        self.setWindowTitle("Export")

        layout = QFormLayout(self)

        self.scale_combo = QComboBox()

        scales = [
            1,
            2,
            4,
            8,
            16,
            32,
            64
        ]

        for scale in scales:

            self.scale_combo.addItem(
                f"{scale}×",
                scale
            )

        self.scale_combo.setCurrentIndex(4)

        layout.addRow(
            "Scale:",
            self.scale_combo
        )

        self.size_label = QLabel()
        layout.addRow("Final size:", self.size_label)

        self.scale_combo.currentIndexChanged.connect(self._update_size_label)
        self._update_size_label()

        buttons = QDialogButtonBox(

            QDialogButtonBox.Ok
            |
            QDialogButtonBox.Cancel

        )

        buttons.accepted.connect(self.accept)

        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

    ##################################################

    def _update_size_label(self):

        width, height = self._image_size
        scale = self.scale()

        self.size_label.setText(
            f"{width * scale} x {height * scale} px"
        )

    ##################################################

    def scale(self):

        return self.scale_combo.currentData()
