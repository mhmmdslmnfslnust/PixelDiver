from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QRadioButton,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

from processing.settings_advisor import DetailLevel, Goal, suggest_settings


class SuggestSettingsDialog(QDialog):
    """A short wizard: answer what the image is for and how much detail
    you want, and PixelDiver fills in starting settings based on that
    plus a quick look at the image itself. See settings_advisor.py for
    exactly how - it's a small set of hand-written rules, not anything
    trained, and is explained in plain language before it's applied."""

    _GOAL_OPTIONS = (
        (Goal.PHYSICAL_CRAFT,
         "Physical recreation (colored pencils, cross-stitch, beads...)"),
        (Goal.RETRO_GAME, "Retro game look"),
        (Goal.FLAT_ILLUSTRATION,
         "Flat illustration / logo (already simple colors)"),
        (Goal.GENERAL_PIXEL_ART, "General pixel art"),
    )

    _DETAIL_OPTIONS = (
        (DetailLevel.LOW, "Low (chunky, fast to recreate)"),
        (DetailLevel.MEDIUM, "Medium"),
        (DetailLevel.HIGH, "High (more pixels, more detail)"),
    )

    def __init__(self, parent, image, available_palettes):
        super().__init__(parent)

        self.setWindowTitle("Suggest Settings")
        self.setMinimumWidth(440)

        self._image = image
        self._available_palettes = available_palettes
        self.result_settings = None

        layout = QVBoxLayout(self)

        intro = QLabel(
            "Answer two quick questions and PixelDiver will suggest "
            "starting settings based on your image. It's a best guess "
            "from a handful of simple rules, not magic - tweak anything "
            "afterward."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        goal_box = QGroupBox("What's this for?")
        goal_layout = QVBoxLayout()
        goal_box.setLayout(goal_layout)

        self._goal_buttons = QButtonGroup(self)
        for index, (value, label) in enumerate(self._GOAL_OPTIONS):
            radio = QRadioButton(label)
            radio.setProperty("value", value)
            radio.setChecked(index == 0)
            self._goal_buttons.addButton(radio, index)
            goal_layout.addWidget(radio)

        layout.addWidget(goal_box)

        detail_box = QGroupBox("How much detail do you want?")
        detail_layout = QHBoxLayout()
        detail_box.setLayout(detail_layout)

        self._detail_buttons = QButtonGroup(self)
        for index, (value, label) in enumerate(self._DETAIL_OPTIONS):
            radio = QRadioButton(label)
            radio.setProperty("value", value)
            radio.setChecked(index == 1)
            self._detail_buttons.addButton(radio, index)
            detail_layout.addWidget(radio)

        layout.addWidget(detail_box)

        suggest_button = QPushButton("Suggest Settings")
        suggest_button.clicked.connect(self._on_suggest)
        layout.addWidget(suggest_button)

        self._explanation = QTextEdit()
        self._explanation.setReadOnly(True)
        self._explanation.setPlaceholderText(
            'Click "Suggest Settings" above to see a recommendation here.'
        )
        self._explanation.setMaximumHeight(150)
        layout.addWidget(self._explanation)

        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Apply
            | QDialogButtonBox.StandardButton.Cancel
        )
        self._apply_button = self._buttons.button(
            QDialogButtonBox.StandardButton.Apply
        )
        self._apply_button.setEnabled(False)
        self._apply_button.clicked.connect(self.accept)
        self._buttons.rejected.connect(self.reject)
        layout.addWidget(self._buttons)

    ######################################################

    def _selected_goal(self):
        button = self._goal_buttons.checkedButton()
        return button.property("value") if button else Goal.GENERAL_PIXEL_ART

    def _selected_detail(self):
        button = self._detail_buttons.checkedButton()
        return button.property("value") if button else DetailLevel.MEDIUM

    ######################################################

    def _on_suggest(self):

        self.result_settings = suggest_settings(
            self._image,
            goal=self._selected_goal(),
            detail_level=self._selected_detail(),
            available_palettes=self._available_palettes,
        )

        self._explanation.setPlainText(
            "\n".join(
                f"- {line}" for line in self.result_settings["explanation"]
            )
        )

        self._apply_button.setEnabled(True)
