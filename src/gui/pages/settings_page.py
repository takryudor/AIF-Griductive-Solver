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
from ..theme.theme import SPACING
from ..widgets.segmented_control import SegmentedControl, ToggleSwitch


class SettingsPanel(QWidget):
    def __init__(self, settings: SettingsStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.controls: dict[str, QWidget] = {}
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
        frame.set_face_margins(*(SPACING[4],) * 4)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.form.setHorizontalSpacing(SPACING[3])
        self.form.setVerticalSpacing(SPACING[2])
        self.form.addRow(make_label(UI.appearance_controls, "eyebrow"))
        self._choice("language", UI.language, ("en", "vi"))
        self._choice("theme", UI.theme, ("system", "light", "dark"))
        self._choice("font_scale", UI.font_scale, ("small", "normal", "large"))
        self._animation_speed()
        self.form.addRow(UI.auto_delay, self._spin("auto_delay", step=100, suffix=" ms"))
        self._check("reduced_motion", UI.reduced_motion)
        self._check("retro_effect", UI.retro_effect)
        self._check("tooltips", UI.tooltips)
        self._check("confirm_before_verdict", UI.confirm_before)
        self._check("presentation_default", UI.presentation_default)
        self.form.addRow(editorial_rule())
        self.form.addRow(make_label(UI.puzzle_defaults, "eyebrow"))
        self.form.addRow(UI.default_size, self._spin("default_size", step=1))
        self._choice("default_difficulty", UI.default_difficulty, ("easy", "medium", "hard"))
        if os.environ.get("GRIDUCTIVE_DEV") == "1":
            self.form.addRow(make_label(UI.developer, "eyebrow"))
            self.form.addRow(UI.latency, self._spin("latency_ms", step=100))
        reset = make_button(UI.reset, "secondary")
        reset.clicked.connect(self.settings.reset)
        self.form.addRow(reset)
        return frame

    def _animation_speed(self) -> None:
        row = QHBoxLayout()
        row.setSpacing(SPACING[1])
        presets = SegmentedControl(((UI.off, 0), (UI.fast, 125), (UI.normal, 250), (UI.slow, 500)))
        spin = self._spin("animation_ms", step=25, suffix=" ms")
        spin.setMinimumWidth(92)
        presets.value_changed.connect(self._select_animation_preset)
        self._speed_presets = presets
        row.addWidget(presets, 1)
        row.addWidget(spin)
        self.form.addRow(UI.animation_speed, row)

    def _select_animation_preset(self, value: int) -> None:
        # Off uses the existing motion flag so the last nonzero duration is retained.
        if value == 0:
            self.settings.set("reduced_motion", True)
        else:
            self.settings.set("animation_ms", value)
            if self.settings.get("reduced_motion"):
                self.settings.set("reduced_motion", False)

    def _records(self) -> QFrame:
        frame = panel()
        layout = QVBoxLayout(frame)
        frame.set_face_margins(*(SPACING[4],) * 4)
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

    def _spin(self, key: str, *, step: int, suffix: str = "") -> QSpinBox:
        widget = QSpinBox()
        widget.setRange(*BOUNDS[key])
        widget.setSingleStep(step)
        widget.setSuffix(suffix)
        widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        widget.valueChanged.connect(lambda value: self.settings.set(key, value))
        self.controls[key] = widget
        return widget

    def _check(self, key: str, title: str) -> None:
        widget = ToggleSwitch(title, settings=self.settings)
        widget.toggled.connect(lambda value: self.settings.set(key, value))
        self.controls[key] = widget
        self.form.addRow(widget)

    def _choice(self, key: str, title: str, values: tuple[str, ...]) -> None:
        if key == "language":
            names = {"en": "English", "vi": "Tiếng Việt"}
            options = tuple((names[value], value) for value in values)
        else:
            options = tuple((getattr(UI, value), value) for value in values)
        widget = SegmentedControl(options)
        widget.value_changed.connect(lambda value: self.settings.set(key, value))
        self.controls[key] = widget
        self.form.addRow(title, widget)

    def _load(self, key: str = "", _value: object = None) -> None:
        reload_all = key in ("", "reset")
        stop_motion = key in ("reset", "reduced_motion") and self.settings.get("reduced_motion")
        for name, widget in self.controls.items():
            if stop_motion and isinstance(widget, ToggleSwitch):
                widget.finish_motion()
            if not reload_all and name != key:
                continue
            current = self.settings.get(name)
            if isinstance(widget, ToggleSwitch):
                if widget.isChecked() != bool(current):
                    with QSignalBlocker(widget):
                        widget.setChecked(bool(current))
            elif isinstance(widget, QSpinBox):
                with QSignalBlocker(widget):
                    widget.setValue(int(current))
            elif isinstance(widget, SegmentedControl):
                widget.set_value(str(current).lower() if name == "theme" else current)
        if reload_all or key in ("animation_ms", "reduced_motion"):
            duration = 0 if self.settings.get("reduced_motion") else int(self.settings.get("animation_ms", 250))
            self._speed_presets.set_value(duration)
        if reload_all:
            self.refresh_best()

    def refresh_best(self) -> None:
        for size, label in zip(range(2, 8), self.best_labels):
            best = self.settings.best_time(size)
            label.setText(UI.best_time.format(size=size, time=f"{best:.1f}s" if best is not None else UI.no_record))


class SettingsPage(AppPage):
    def __init__(self, settings: SettingsStore, parent: QWidget | None = None) -> None:
        super().__init__(UI.settings, parent, settings=settings)
        self.panel = SettingsPanel(settings)
        self.body.addWidget(self.panel, 1)
