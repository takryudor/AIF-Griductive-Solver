"""Preset selection and reproducible custom-game controls."""
from __future__ import annotations
import secrets
from PySide6.QtCore import QRectF, QSignalBlocker, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QComboBox, QFormLayout, QFrame, QHBoxLayout, QLineEdit, QSizePolicy, QSlider, QSpinBox, QStyle,
    QStyleOptionComboBox, QStylePainter, QVBoxLayout, QWidget,
)
from .common import AppPage, make_button, make_label, panel
from ..core.settings_store import BOUNDS, SettingsStore
from ..core.strings import UI
from ..theme.theme import SPACING, THEME
from ..widgets.line_icons import line_icon


class _DifficultyComboBox(QComboBox):
    def paintEvent(self, event) -> None:
        # Paint the native frame and arrow, then center the selected label.
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        painter = QStylePainter(self)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        rect = self.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option,
                                           QStyle.SubControl.SC_ComboBoxEditField, self)
        text = option.fontMetrics.elidedText(option.currentText, Qt.TextElideMode.ElideRight, rect.width())
        painter.drawItemText(rect, Qt.AlignmentFlag.AlignCenter, option.palette, self.isEnabled(),
                             text, QPalette.ColorRole.ButtonText)


class GridPreview(QWidget):
    def __init__(self, size: int = 3, revealed: int = 0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.size = size
        self.revealed = revealed
        self.setFixedHeight(112)

    def set_size(self, size: int) -> None:
        self.size = size
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height()) - SPACING[2]
        unit = side / self.size
        x, y = (self.width() - side) / 2, (self.height() - side) / 2
        for row in range(self.size):
            for col in range(self.size):
                face_up = row == col and row < self.revealed
                painter.setPen(QPen(QColor(THEME.focus if face_up else THEME.border), 1))
                painter.setBrush(QColor(THEME.surface_raised if face_up else THEME.card_hidden))
                rect = QRectF(x + col * unit + 2, y + row * unit + 2, unit - 4, unit - 4)
                radius = THEME.geometry.input_radius
                painter.drawRoundedRect(rect, radius, radius)


class PuzzleSelect(AppPage):
    start_requested = Signal(int, str, str)
    load_requested = Signal()

    def __init__(self, settings: SettingsStore, parent: QWidget | None = None) -> None:
        super().__init__(UI.puzzle_select, parent, settings=settings)
        self.settings = settings
        self.body.addLayout(self._presets())
        self.body.addWidget(self._custom())
        self.body.addStretch()
        self.seed.textChanged.connect(lambda value: self.settings.set("seed", value))
        self.difficulty.currentTextChanged.connect(lambda value: self.settings.set("default_difficulty", value.lower()))
        self.apply_theme()

    def _presets(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(SPACING[3])
        for size, difficulty in ((3, "easy"), (4, "medium"), (5, "hard")):
            frame = panel()
            layout = QVBoxLayout(frame)
            frame.set_face_margins(SPACING[3], SPACING[2], SPACING[3], SPACING[3])
            layout.setSpacing(SPACING[1])
            title = f"{size}×{size} · {getattr(UI, difficulty)}"
            layout.addWidget(make_label(title, "sectionTitle"))
            count = max(1, round(size * size * {"easy": .3, "medium": .2, "hard": .1}[difficulty]))
            layout.addWidget(make_label(UI.revealed_count.format(count=count), "muted"))
            layout.addWidget(GridPreview(size, count))
            button = make_button(UI.play, "secondary")
            button.setAccessibleName(f"{UI.play} {title}")
            button.clicked.connect(lambda checked=False, n=size, d=difficulty: self.start_requested.emit(n, str(self.settings.get("seed", "42")), d))
            layout.addWidget(button)
            row.addWidget(frame, 1)
        return row

    def _custom(self) -> QFrame:
        frame = panel()
        row = QHBoxLayout(frame)
        frame.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        frame.set_face_margins(*(SPACING[3],) * 4)
        row.setSpacing(SPACING[4])
        form = QFormLayout()
        form.setSpacing(SPACING[1])
        form.addRow(make_label(UI.custom_game, "sectionTitle"))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(*BOUNDS["default_size"])
        self.size_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.size_spin.setValue(int(self.settings.get("default_size", 3)))
        self.size_slider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(*BOUNDS["default_size"])
        self.size_slider.setValue(self.size_spin.value())
        self.size_spin.valueChanged.connect(self.size_slider.setValue)
        self.size_slider.valueChanged.connect(self.size_spin.setValue)
        sizes = QHBoxLayout()
        sizes.addWidget(self.size_slider)
        sizes.addWidget(self.size_spin)
        form.addRow(UI.grid_size, sizes)
        self.difficulty = _DifficultyComboBox()
        self.difficulty.addItems([UI.easy, UI.medium, UI.hard])
        for index in range(self.difficulty.count()):
            self.difficulty.setItemData(index, Qt.AlignmentFlag.AlignCenter, Qt.ItemDataRole.TextAlignmentRole)
        self.difficulty.setCurrentText(str(self.settings.get("default_difficulty", "easy")).title())
        form.addRow(UI.difficulty, self.difficulty)
        self.seed = QLineEdit(str(self.settings.get("seed", "42")))
        self.seed.setAlignment(Qt.AlignmentFlag.AlignCenter)
        random_button = make_button(UI.random, "secondary")
        random_button.clicked.connect(lambda: self.seed.setText(str(secrets.randbelow(10**9))))
        seed_row = QHBoxLayout()
        seed_row.addWidget(self.seed)
        seed_row.addWidget(random_button)
        form.addRow(UI.seed, seed_row)
        buttons = QHBoxLayout()
        buttons.setSpacing(SPACING[1])
        self.start_button = make_button(UI.start)
        self.start_button.clicked.connect(self._start)
        self.load_button = make_button(UI.load_file, "secondary")
        self.load_button.clicked.connect(self.load_requested)
        buttons.addWidget(self.start_button)
        buttons.addWidget(self.load_button)
        form.addRow(buttons)
        row.addLayout(form, 2)
        preview = QVBoxLayout()
        self.preview = GridPreview(self.size_spin.value())
        self.count = make_label("", "metaLabel")
        self.count.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview.addStretch()
        preview.addWidget(self.preview)
        preview.addWidget(self.count)
        preview.addStretch()
        row.addLayout(preview, 1)
        self.size_spin.valueChanged.connect(self._size_changed)
        self._size_changed(self.size_spin.value())
        return frame

    def _size_changed(self, size: int) -> None:
        self.preview.set_size(size)
        self.count.setText(UI.residents.format(count=size * size, size=size).upper())
        self.settings.set("default_size", size)

    def sync_settings(self) -> None:
        blockers = [QSignalBlocker(widget) for widget in (self.size_spin, self.size_slider, self.difficulty, self.seed)]
        size = int(self.settings.get("default_size", 3))
        self.size_spin.setValue(size)
        self.size_slider.setValue(size)
        self.difficulty.setCurrentText(str(self.settings.get("default_difficulty", "easy")).title())
        self.seed.setText(str(self.settings.get("seed", "42")))
        self.preview.set_size(size)
        self.count.setText(UI.residents.format(count=size * size, size=size).upper())
        del blockers

    def _start(self) -> None:
        self.settings.set("seed", self.seed.text())
        difficulty = self.difficulty.currentText().lower()
        self.settings.set("default_difficulty", difficulty)
        self.start_requested.emit(self.size_spin.value(), self.seed.text(), difficulty)

    def apply_theme(self) -> None:
        super().apply_theme()
        self.start_button.setIcon(line_icon("play", accent_button=True))
        self.load_button.setIcon(line_icon("load"))
        for preview in self.findChildren(GridPreview):
            preview.update()
