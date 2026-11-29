"""Non-blocking modal-style in-game pause overlay."""
from __future__ import annotations
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPaintEvent, QPainter
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel,
                               QSpinBox, QVBoxLayout, QWidget)
from src.gui.core.settings_store import BOUNDS
from src.gui.core.strings import UI
from src.gui.theme.theme import NORMAL_MS, THEME
from .motion import SurfaceFade
from .raised_surface import RaisedButton, RaisedPanel


class PauseMenu(QWidget):
    """A child scrim; the window controller owns timer and auto-solve pausing."""
    action = Signal(str)
    size_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None, *, settings: Any = None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.buttons: dict[str, RaisedButton] = {}
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(32, 24, 32, 24)
        outer.addStretch()
        self.panel = RaisedPanel(self, level="dialog")
        self.panel.setObjectName("pausePanel")
        self.panel.setMaximumWidth(500)
        self._fade = SurfaceFade(self.panel, settings, NORMAL_MS)
        layout = QVBoxLayout(self.panel)
        self.panel.set_face_margins(24, 24, 24, 24)
        layout.setSpacing(12)
        title = QLabel(UI.pause_title, self.panel)
        title.setObjectName("dialogTitle")
        layout.addWidget(title)
        self._build_buttons(layout)
        self._build_size(layout)
        outer.addWidget(self.panel, alignment=Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch()
        self.hide()

    def _build_buttons(self, layout: QVBoxLayout) -> None:
        resume = RaisedButton(UI.resume, self.panel, settings=self.settings)
        resume.setMinimumHeight(38)
        resume.clicked.connect(lambda: self.action.emit("resume"))
        self.buttons["resume"] = resume
        layout.addWidget(resume)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        entries = (("restart", UI.restart), ("hint", UI.hint), ("new", UI.new_puzzle),
                   ("settings", UI.settings), ("howto", UI.how_to), ("screenshot", UI.screenshot),
                   ("export", UI.export_trace), ("home", UI.main_menu), ("quit", UI.quit))
        for index, (key, title) in enumerate(entries):
            button = RaisedButton(title, self.panel, settings=self.settings)
            button.setProperty("role", "secondary")
            button.setMinimumHeight(33)
            button.clicked.connect(lambda checked=False, action=key: self.action.emit(action))
            self.buttons[key] = button
            grid.addWidget(button, index // 2, index % 2)
        layout.addLayout(grid)

    def _build_size(self, layout: QVBoxLayout) -> None:
        row = QHBoxLayout()
        row.addWidget(QLabel(UI.grid_size, self.panel))
        self.size_spin = QSpinBox(self.panel)
        self.size_spin.setRange(*BOUNDS["default_size"])
        self.size_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.size_spin.setValue(3)
        row.addWidget(self.size_spin)
        change = RaisedButton(UI.change_size, self.panel, settings=self.settings)
        change.clicked.connect(lambda: self.size_changed.emit(self.size_spin.value()))
        self.buttons["size"] = change
        row.addWidget(change)
        layout.addLayout(row)

    def set_size(self, size: int) -> None:
        self.size_spin.setValue(size)

    def set_terminal(self, terminal: bool) -> None:
        self.buttons["hint"].setEnabled(not terminal)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        color = QColor(THEME.scrim)
        color.setAlphaF(.45)
        painter.fillRect(self.rect(), color)

    def showEvent(self, event: object) -> None:
        super().showEvent(event)
        self.buttons["resume"].setFocus(Qt.FocusReason.OtherFocusReason)
        self._fade.show(.65)

    def hideEvent(self, event: object) -> None:
        self._fade.finish()
        super().hideEvent(event)

    def apply_settings(self) -> None:
        self._fade.finish()
        self.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.action.emit("resume")
            event.accept()
        else:
            super().keyPressEvent(event)

    def focusNextPrevChild(self, forward: bool) -> bool:
        controls = [button for button in self.buttons.values() if button.isVisible() and button.isEnabled()]
        controls.append(self.size_spin)
        focused = self.focusWidget()
        current = next((index for index, control in enumerate(controls)
                        if control is focused or control.isAncestorOf(focused)), -1) if focused else -1
        target = (current + (1 if forward else -1)) % len(controls)
        controls[target].setFocus(Qt.FocusReason.TabFocusReason)
        return True
