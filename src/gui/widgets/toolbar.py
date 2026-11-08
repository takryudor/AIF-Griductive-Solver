"""Compact two-row toolbar with independent action and progress regions."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics, QResizeEvent
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QSizePolicy, QSlider, QSpinBox, QVBoxLayout, QWidget)
from src.gui.core.models import PublicState
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME


class ToolbarWidget(QFrame):
    """Expose action buttons without coupling commands to a controller."""
    speed_changed = Signal(int)

    def __init__(self, settings: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.buttons: dict[str, QPushButton] = {}
        self._puzzle_name = ""
        self._terminal = False
        self.setObjectName("gameToolbar")
        self.setStyleSheet(f"QFrame#gameToolbar {{background:{THEME.panel};border-bottom:1px solid {THEME.border};}}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(19, 11, 19, 10)
        layout.setSpacing(9)
        self._build_actions(layout)
        self._build_progress(layout)
        self.apply_settings()

    def _build_actions(self, layout: QVBoxLayout) -> None:
        row = QHBoxLayout()
        row.setSpacing(7)
        for key, title in (("menu", UI.menu), ("load", UI.load), ("restart", UI.restart),
                           ("hint", UI.hint), ("auto", UI.auto_solve), ("step", UI.step)):
            button = QPushButton(title, self)
            button.setMinimumHeight(32)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setToolTip(title)
            button.setStyleSheet("padding:5px 12px;")
            button.setProperty("role", "auto" if key == "auto" else ("primary" if key == "hint" else "secondary"))
            self.buttons[key] = button
            row.addWidget(button)
        self.buttons["auto"].setCheckable(True)
        self.buttons["auto"].setStyleSheet(f"background:{THEME.auto};color:{THEME.panel};font-weight:600;padding:5px 12px;")
        self.buttons["hint"].setStyleSheet(f"background:{THEME.primary};color:{THEME.panel};font-weight:600;padding:5px 12px;")
        self.theme_button = QPushButton("☀️" if THEME.is_dark else "🌙", self)
        self.theme_button.setMinimumHeight(32)
        self.theme_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.theme_button.setToolTip("Toggle Light/Dark Theme (Ctrl+Shift+D)")
        self.theme_button.setProperty("role", "secondary")
        self.buttons["theme"] = self.theme_button
        row.addWidget(self.theme_button)
        row.addStretch()
        delay_label = QLabel(UI.delay, self)
        delay_label.setStyleSheet(f"font-size:10px;color:{THEME.secondary};")
        row.addWidget(delay_label)
        self.speed_slider = QSlider(Qt.Orientation.Horizontal, self)
        self.speed_slider.setRange(100, 2000)
        self.speed_slider.setSingleStep(100)
        self.speed_slider.setMaximumWidth(130)
        self.speed_slider.setMinimumWidth(65)
        self.speed_slider.setValue(int(self.settings.get("auto_delay", 600)))
        self.speed_spin = QSpinBox(self)
        self.speed_spin.setRange(100, 2000)
        self.speed_spin.setSingleStep(100)
        self.speed_spin.setSuffix(" ms")
        self.speed_spin.setValue(self.speed_slider.value())
        self.speed_slider.valueChanged.connect(self.speed_spin.setValue)
        self.speed_spin.valueChanged.connect(self.speed_slider.setValue)
        self.speed_slider.valueChanged.connect(self.speed_changed)
        row.addWidget(self.speed_slider)
        row.addWidget(self.speed_spin)
        self.delay_label = delay_label
        delay_label.setVisible(False)
        self.speed_slider.setVisible(False)
        self.speed_spin.setVisible(False)
        layout.addLayout(row)

    def _build_progress(self, layout: QVBoxLayout) -> None:
        row = QHBoxLayout()
        row.setSpacing(11)
        self.puzzle_label = QLabel(self)
        self.puzzle_label.setMinimumWidth(80)
        self.puzzle_label.setMaximumWidth(245)
        self.puzzle_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.puzzle_label.setStyleSheet("font-weight:700;font-size:13px;")
        self.size_badge = QLabel(self)
        self.size_badge.setStyleSheet(f"background:{THEME.background};color:{THEME.secondary};padding:3px 7px;border-radius:4px;font-size:10px;")
        self.solved_label = QLabel(UI.solved.format(count=0, total=0), self)
        self.solved_label.setStyleSheet(f"font-size:10px;color:{THEME.secondary};")
        self.progress = QProgressBar(self)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(7)
        self.progress.setMaximumWidth(155)
        self.progress.setMinimumWidth(55)
        self.progress.setStyleSheet(f"QProgressBar {{background:{THEME.progress_track};border:0;border-radius:3px;}} QProgressBar::chunk {{background:{THEME.progress_fill};border-radius:3px;}}")
        self.counters_label = QLabel(self)
        self.counters_label.setStyleSheet(f"font-size:10px;color:{THEME.secondary};")
        self.timer_label = QLabel("00:00", self)
        self.timer_label.setStyleSheet(f"font-size:13px;font-weight:700;color:{THEME.menu_title};")
        row.addWidget(self.puzzle_label, 1)
        row.addWidget(self.size_badge)
        row.addWidget(self.solved_label)
        row.addWidget(self.progress, 1)
        row.addStretch()
        row.addWidget(self.counters_label)
        row.addWidget(self.timer_label)
        layout.addLayout(row)
        self.update_stats({})

    def update_state(self, state: PublicState) -> None:
        self._puzzle_name = state.puzzle_name
        self.puzzle_label.setText(state.puzzle_name)
        self.puzzle_label.setToolTip(state.puzzle_name if self.settings.get("tooltips", True) else "")
        self.size_badge.setText(f"{state.size}×{state.size}")
        self.solved_label.setText(UI.solved.format(count=state.solved_count, total=state.total))
        self.progress.setRange(0, state.total)
        self.progress.setValue(state.solved_count)
        self._terminal = bool(state.terminal)
        self.set_busy(False)
        self._elide_puzzle_name()

    def update_stats(self, stats: dict[str, Any]) -> None:
        self.counters_label.setText(UI.counters.format(moves=stats.get("moves", 0),
            rejected=stats.get("rejected", 0), hints=stats.get("hints", 0)))
        if "time" in stats:
            formatted = str(stats["time"])
        else:
            seconds = int(stats.get("elapsed", 0))
            formatted = f"{seconds // 60:02d}:{seconds % 60:02d}"
        self.timer_label.setText(formatted)

    def set_auto(self, running: bool) -> None:
        self.buttons["auto"].setChecked(running)
        self.buttons["auto"].setText(UI.pause if running else UI.auto_solve)

    def set_busy(self, busy: bool) -> None:
        for key, button in self.buttons.items():
            button.setEnabled(not busy and (key not in ("hint", "step", "auto") or not self._terminal))

    def apply_settings(self) -> None:
        tooltips = self.settings.get("tooltips", True)
        if hasattr(self, "theme_button"):
            self.theme_button.setText("☀️" if THEME.is_dark else "🌙")
        self.buttons["auto"].setStyleSheet(f"background:{THEME.auto};color:{THEME.panel};font-weight:600;padding:5px 12px;")
        self.buttons["hint"].setStyleSheet(f"background:{THEME.primary};color:{THEME.panel};font-weight:600;padding:5px 12px;")
        for button in self.buttons.values():
            button.setToolTip(button.text() if tooltips else "")
        self.puzzle_label.setToolTip(self._puzzle_name if tooltips else "")

    def set_presentation(self, enabled: bool) -> None:
        for key in ("load", "restart"):
            self.buttons[key].setVisible(not enabled)
        self.speed_spin.setVisible(not enabled)

    def _elide_puzzle_name(self) -> None:
        metrics = QFontMetrics(self.puzzle_label.font())
        self.puzzle_label.setText(metrics.elidedText(self._puzzle_name, Qt.TextElideMode.ElideRight,
                                                    max(80, self.puzzle_label.width())))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._elide_puzzle_name()
