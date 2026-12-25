import csv

from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class ColorLegendDialog(QDialog):
    """
    Lists every color actually used in the processed image, with a
    swatch and a pixel count for each - a "how much of each color do I
    need" reference, the same idea cross-stitch/color-by-number tools
    use for a color key.
    """

    def __init__(self, usage, total_pixels, parent=None):

        super().__init__(parent)

        self._usage = usage
        self._total_pixels = total_pixels

        self.setWindowTitle("Colour Legend")
        self.resize(420, 480)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(
            f"<b>{len(usage)}</b> colour(s) used across "
            f"<b>{total_pixels}</b> pixels."
        ))

        table = QTableWidget(len(usage), 4)
        table.setHorizontalHeaderLabels(
            ["Swatch", "Colour", "Pixels", "% of image"]
        )
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QTableWidget.NoEditTriggers)
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)

        for row, entry in enumerate(usage):

            swatch_item = QTableWidgetItem()

            pixmap = QPixmap(24, 24)
            pixmap.fill(QColor(*entry.rgb))
            swatch_item.setIcon(QIcon(pixmap))

            table.setItem(row, 0, swatch_item)

            label = entry.name or (
                "#%02X%02X%02X" % entry.rgb
            )

            if entry.code:
                label = f"{label} ({entry.code})"

            table.setItem(row, 1, QTableWidgetItem(label))

            table.setItem(row, 2, QTableWidgetItem(str(entry.count)))

            percent = (
                100 * entry.count / total_pixels if total_pixels else 0
            )

            table.setItem(row, 3, QTableWidgetItem(f"{percent:.1f}%"))

        layout.addWidget(table)

        buttons = QHBoxLayout()

        export_button = QPushButton("Export as CSV...")
        export_button.clicked.connect(self._export_csv)
        buttons.addWidget(export_button)

        buttons.addStretch()

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.accept)
        buttons.addWidget(close_button)

        layout.addLayout(buttons)

    ##################################################

    def _export_csv(self):

        filename, _ = QFileDialog.getSaveFileName(
            self, "Export Colour Legend", "legend.csv", "CSV File (*.csv)"
        )

        if not filename:
            return

        try:
            with open(filename, "w", newline="", encoding="utf-8") as f:

                writer = csv.writer(f)
                writer.writerow(
                    ["Name", "Code", "R", "G", "B", "Pixels", "Percent"]
                )

                for entry in self._usage:

                    percent = (
                        100 * entry.count / self._total_pixels
                        if self._total_pixels else 0
                    )

                    writer.writerow([
                        entry.name or "",
                        entry.code or "",
                        entry.rgb[0],
                        entry.rgb[1],
                        entry.rgb[2],
                        entry.count,
                        f"{percent:.2f}",
                    ])

        except Exception as e:
            QMessageBox.warning(
                self,
                "Export failed",
                f"Could not save the legend:\n\n{filename}\n\n({e})",
            )
