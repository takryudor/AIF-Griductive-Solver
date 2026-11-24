"""Persisted settings shared by the full page and pause-menu dialog."""
from __future__ import annotations

import os

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QBoxLayout, QFormLayout, QFrame, QHBoxLayout, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from .common import AppPage, editorial_rule, make_button, make_label, panel
from ..core.settings_store import BOUNDS, SettingsStore
from ..core.strings import UI
from ..theme.theme import PANEL_DEPTH, SPACING
from ..widgets.segmented_control import SegmentedControl, ToggleSwitch


class SettingsPanel(QWidget):
    def __init__(self, settings: SettingsStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.controls: dict[str, QWidget] = {}
        self._speed_presets: SegmentedControl | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setObjectName("settingsScroll")
        content = QWidget(scroll)
        self.columns = QBoxLayout(QBoxLayout.Direction.TopToBottom, content)
        self.columns.setContentsMargins(0, 0, 0, SPACING[2])
        self.columns.setSpacing(SPACING[3])
        self.columns.addWidget(self._preferences(), 3, Qt.AlignmentFlag.AlignTop)
        self.columns.addWidget(self._records(), 2, Qt.AlignmentFlag.AlignTop)
        self.columns.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(content)
        scroll.viewport().setAutoFillBackground(False)
        content.setAutoFillBackground(False)
        layout.addWidget(scroll)
        settings.changed.connect(self._load)
        self._load()

    def _preferences(self) -> QFrame:
        frame = panel()
        self.form = QFormLayout(frame)
        self.form.setContentsMargins(SPACING[4], SPACING[4], SPACING[4], SPACING[4] + PANEL_DEPTH)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.form.setHorizontalSpacing(SPACING[3])
        self.form.setVerticalSpacing(SPACING[2])
        self.form.addRow(make_label(UI.appearance_controls, "eyebrow"))
        self._choice("theme", UI.theme, ("system", "light", "dark"))
        self._choice("font_scale", UI.font_scale, ("small", "normal", "large"))
        self._animation_speed()
        self._check("reduced_motion", UI.reduced_motion)
        self._check("tooltips", UI.tooltips)
        self._check("confirm_before_verdict", UI.confirm_before)
        self._check("presentation_default", UI.presentation_default)
        self.form.addRow(editorial_rule())
        self.form.addRow(make_label(UI.puzzle_defaults, "eyebrow"))
        self._spin("default_size", UI.default_size, *BOUNDS["default_size"], step=1)
        self._choice("default_difficulty", UI.default_difficulty, ("easy", "medium", "hard"))
        if os.environ.get("GRIDUCTIVE_DEV") == "1":
            self.form.addRow(make_label(UI.developer, "eyebrow"))
            self._spin("latency_ms", UI.latency, 0, 30000, 100)
        reset = make_button(UI.reset, "secondary")
        reset.clicked.connect(self.settings.reset)
        self.form.addRow(reset)
        return frame

    def _animation_speed(self) -> None:
        row = QHBoxLayout()
        row.setSpacing(SPACING[1])
        presets = SegmentedControl((("Off", 0), ("Fast", 125), ("Normal", 250), ("Slow", 500)))
        spin = QSpinBox()
        low, high = BOUNDS["animation_ms"]
        spin.setRange(low, high)
        spin.setSingleStep(25)
        spin.setSuffix(" ms")
        spin.setMinimumWidth(92)
        presets.value_changed.connect(lambda value: self.settings.set("animation_ms", int(value)))
        spin.valueChanged.connect(lambda value: self.settings.set("animation_ms", int(value)))
        self._speed_presets = presets
        self.controls["animation_ms"] = spin
        row.addWidget(presets, 1)
        row.addWidget(spin)
        self.form.addRow(UI.animation_speed, row)

    def _records(self) -> QFrame:
        frame = panel()
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(SPACING[4], SPACING[4], SPACING[4], SPACING[4] + PANEL_DEPTH)
        layout.setSpacing(SPACING[2])
        layout.addWidget(make_label(UI.best_times, "eyebrow"))
        self.best_labels = [make_label("", "muted") for _ in range(6)]
        for label in self.best_labels:
            label.setWordWrap(True)
            layout.addWidget(editorial_rule())
            layout.addWidget(label)
        return frame

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        direction = QBoxLayout.Direction.LeftToRight if event.size().width() >= 720 else QBoxLayout.Direction.TopToBottom
        self.columns.setDirection(direction)

    def _spin(self, key: str, title: str, low: int, high: int, step: int) -> None:
        widget = QSpinBox()
        widget.setRange(low, high)
        widget.setSingleStep(step)
        widget.valueChanged.connect(lambda value: self.settings.set(key, value))
        self.controls[key] = widget
        self.form.addRow(title, widget)

    def _check(self, key: str, title: str) -> None:
        widget = ToggleSwitch(title, settings=self.settings)
        widget.toggled.connect(lambda value: self.settings.set(key, value))
        self.controls[key] = widget
        self.form.addRow(widget)

    def _choice(self, key: str, title: str, values: tuple[str, ...]) -> None:
        widget = SegmentedControl(tuple((value.title(), value) for value in values))
        widget.value_changed.connect(lambda value: self.settings.set(key, value))
        self.controls[key] = widget
        self.form.addRow(title, widget)

    def _load(self, key: str = "", value: object = None) -> None:
        for name, widget in self.controls.items():
            blocker = QSignalBlocker(widget)
            current = self.settings.get(name)
            if isinstance(widget, ToggleSwitch):
                widget.setChecked(bool(current))
            elif isinstance(widget, QSpinBox):
                widget.setValue(int(current))
            elif isinstance(widget, SegmentedControl):
                widget.set_value(current)
            del blocker
        if self._speed_presets is not None:
            blocker = QSignalBlocker(self._speed_presets)
            self._speed_presets.set_value(int(self.settings.get("animation_ms", 250)))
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
