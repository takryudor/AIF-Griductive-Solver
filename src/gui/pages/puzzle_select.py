"""Preset selection and reproducible custom-game controls."""
from __future__ import annotations
import secrets
from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QFormLayout, QHBoxLayout, QLineEdit, QSlider, QSpinBox, QVBoxLayout, QWidget
from .common import AppPage, make_button, make_label, panel
from ..core.settings_store import SettingsStore
from ..core.settings_store import BOUNDS
from ..core.strings import UI
from ..theme import THEME

class GridPreview(QWidget):
    def __init__(self, size: int = 3, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.size = size
        self.setMinimumSize(100, 100)
        self.setMaximumHeight(180)

    def set_size(self, size: int) -> None:
        self.size = size
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height()) - 12
        unit = side / self.size
        x, y = (self.width() - side) / 2, (self.height() - side) / 2
        painter.setPen(QPen(QColor(THEME.border), 1))
        for row in range(self.size):
            for col in range(self.size):
                painter.setBrush(QColor(THEME.innocent if row == col else THEME.background))
                painter.drawRoundedRect(int(x + col * unit + 2), int(y + row * unit + 2), int(unit - 4), int(unit - 4), 4, 4)

class PuzzleSelect(AppPage):
    start_requested = Signal(int, str, str)
    load_requested = Signal()

    def __init__(self, settings: SettingsStore, parent: QWidget | None = None) -> None:
        super().__init__(UI.puzzle_select, parent)
        self.settings = settings
        self.body.addLayout(self._presets())
        self.body.addWidget(self._custom(), 1)
        self.seed.textChanged.connect(lambda value: self.settings.set("seed", value))
        self.difficulty.currentTextChanged.connect(lambda value: self.settings.set("default_difficulty", value.lower()))

    def _presets(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(14)
        for size, difficulty in ((3, "easy"), (4, "medium"), (5, "hard")):
            frame = panel()
            layout = QVBoxLayout(frame)
            layout.setContentsMargins(16, 12, 16, 14)
            layout.addWidget(GridPreview(size))
            title = f"{size}×{size} · {getattr(UI, difficulty)}"
            layout.addWidget(make_label(title, "sectionTitle"))
            count = max(1, round(size * size * {"easy": .3, "medium": .2, "hard": .1}[difficulty]))
            layout.addWidget(make_label(UI.revealed_count.format(count=count), "muted"))
            button = make_button(UI.play)
            button.clicked.connect(lambda checked=False, n=size, d=difficulty: self.start_requested.emit(n, str(self.settings.get("seed", "42")), d))
            layout.addWidget(button)
            row.addWidget(frame)
        frame = panel()
        layout = QVBoxLayout(frame)
        layout.addStretch()
        button = make_button(UI.load_file, "secondary")
        button.clicked.connect(self.load_requested)
        layout.addWidget(button)
        layout.addStretch()
        row.addWidget(frame)
        return row

    def _custom(self):
        frame = panel()
        row = QHBoxLayout(frame)
        row.setContentsMargins(22, 18, 22, 18)
        form = QFormLayout()
        form.setSpacing(12)
        form.addRow(make_label(UI.custom_game, "sectionTitle"))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(*BOUNDS["default_size"])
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
        self.difficulty = QComboBox()
        self.difficulty.addItems([UI.easy, UI.medium, UI.hard])
        self.difficulty.setCurrentText(str(self.settings.get("default_difficulty", "easy")).title())
        form.addRow(UI.difficulty, self.difficulty)
        self.seed = QLineEdit(str(self.settings.get("seed", "42")))
        random_button = make_button(UI.random, "secondary")
        random_button.clicked.connect(lambda: self.seed.setText(str(secrets.randbelow(10**9))))
        seed_row = QHBoxLayout()
        seed_row.addWidget(self.seed)
        seed_row.addWidget(random_button)
        form.addRow(UI.seed, seed_row)
        start = make_button(UI.start)
        start.clicked.connect(self._start)
        form.addRow(start)
        row.addLayout(form, 2)
        preview = QVBoxLayout()
        self.preview = GridPreview(self.size_spin.value())
        self.count = make_label("", "sectionTitle")
        preview.addWidget(self.preview)
        preview.addWidget(self.count)
        row.addLayout(preview, 1)
        self.size_spin.valueChanged.connect(self._size_changed)
        self._size_changed(self.size_spin.value())
        return frame

    def _size_changed(self, size: int) -> None:
        self.preview.set_size(size)
        self.count.setText(UI.residents.format(count=size * size, size=size))
        self.settings.set("default_size", size)

    def sync_settings(self) -> None:
        blockers = [QSignalBlocker(widget) for widget in (self.size_spin, self.size_slider, self.difficulty, self.seed)]
        size = int(self.settings.get("default_size", 3))
        self.size_spin.setValue(size)
        self.size_slider.setValue(size)
        self.difficulty.setCurrentText(str(self.settings.get("default_difficulty", "easy")).title())
        self.seed.setText(str(self.settings.get("seed", "42")))
        self.preview.set_size(size)
        self.count.setText(UI.residents.format(count=size * size, size=size))
        del blockers

    def _start(self) -> None:
        self.settings.set("seed", self.seed.text())
        difficulty = self.difficulty.currentText().lower()
        self.settings.set("default_difficulty", difficulty)
        self.start_requested.emit(self.size_spin.value(), self.seed.text(), difficulty)
