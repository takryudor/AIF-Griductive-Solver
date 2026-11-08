"""One persisted settings widget shared by the page and pause-menu dialog."""
from __future__ import annotations
import os
from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QCheckBox, QComboBox, QFormLayout, QScrollArea, QSpinBox, QVBoxLayout, QWidget
from .common import AppPage, make_button, make_label, panel
from ..core.settings_store import SettingsStore
from ..core.strings import UI

class SettingsPanel(QWidget):
    def __init__(self, settings: SettingsStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.controls: dict[str, QWidget] = {}
        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        frame = panel()
        self.form = QFormLayout(frame)
        self.form.setContentsMargins(24, 20, 24, 20)
        self.form.setSpacing(12)
        self._add_controls()
        self.best_labels = [make_label("", "muted") for _ in range(6)]
        for label in self.best_labels:
            self.form.addRow(label)
        reset = make_button(UI.reset, "secondary")
        reset.clicked.connect(settings.reset)
        self.form.addRow(reset)
        scroll.setWidget(frame)
        layout.addWidget(scroll)
        settings.changed.connect(self._load)
        self._load()

    def _add_controls(self) -> None:
        self._spin("animation_ms", UI.animation_speed, 80, 1000, 25)
        self._check("reduced_motion", UI.reduced_motion)
        self._choice("font_scale", UI.font_scale, ("small", "normal", "large"))
        self._check("tooltips", UI.tooltips)
        self._check("confirm_before_verdict", UI.confirm_before)
        self._check("presentation_default", UI.presentation_default)
        self._spin("default_size", UI.default_size, 2, 7, 1)
        self._choice("default_difficulty", UI.default_difficulty, ("easy", "medium", "hard"))
        self._choice("theme", UI.theme, ("system", "light", "dark"))
        if os.environ.get("GRIDUCTIVE_DEV") == "1":
            self.form.addRow(make_label(UI.developer, "sectionTitle"))
            self._spin("latency_ms", UI.latency, 0, 30000, 100)
            self._check("show_forced_cells", "Show forced cells")

    def _spin(self, key: str, title: str, low: int, high: int, step: int) -> None:
        widget = QSpinBox()
        widget.setRange(low, high)
        widget.setSingleStep(step)
        widget.valueChanged.connect(lambda value: self.settings.set(key, value))
        self.controls[key] = widget
        self.form.addRow(title, widget)

    def _check(self, key: str, title: str) -> None:
        widget = QCheckBox(title)
        widget.toggled.connect(lambda value: self.settings.set(key, value))
        self.controls[key] = widget
        self.form.addRow(widget)

    def _choice(self, key: str, title: str, values: tuple[str, ...]) -> None:
        widget = QComboBox()
        for value in values:
            widget.addItem(value.title(), value)
        widget.currentIndexChanged.connect(lambda index: self.settings.set(key, widget.itemData(index)))
        self.controls[key] = widget
        self.form.addRow(title, widget)

    def _load(self, key: str = "", value: object = None) -> None:
        for name, widget in self.controls.items():
            blocker = QSignalBlocker(widget)
            current = self.settings.get(name)
            if isinstance(widget, QCheckBox):
                widget.setChecked(bool(current))
            elif isinstance(widget, QSpinBox):
                widget.setValue(int(current))
            elif isinstance(widget, QComboBox):
                widget.setCurrentIndex(widget.findData(current))
            del blocker
        self.refresh_best()

    def refresh_best(self) -> None:
        for size, label in zip(range(2, 8), self.best_labels):
            best = self.settings.best_time(size)
            label.setText(UI.best_time.format(size=size, time=f"{best:.1f}s" if best is not None else UI.no_record))

class SettingsPage(AppPage):
    def __init__(self, settings: SettingsStore, parent: QWidget | None = None) -> None:
        super().__init__(UI.settings, parent)
        self.panel = SettingsPanel(settings)
        self.body.addWidget(self.panel, 1)
