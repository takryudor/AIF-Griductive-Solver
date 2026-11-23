"""Non-blocking modal-style in-game pause overlay."""
from __future__ import annotations
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPaintEvent, QPainter
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QSpinBox, QVBoxLayout, QWidget)
from src.gui.core.settings_store import BOUNDS
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME


class PauseMenu(QWidget):
    """A child scrim; the window controller owns timer and auto-solve pausing."""
    action = Signal(str)
    size_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.buttons: dict[str, QPushButton] = {}
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(30, 20, 30, 20)
        outer.addStretch()
        self.panel = QFrame(self)
        self.panel.setObjectName("pausePanel")
        self.panel.setMaximumWidth(500)
        self.panel.setStyleSheet(f"QFrame#pausePanel {{background:{THEME.panel};border:1px solid {THEME.border};border-radius:14px;}}")
        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(13)
        title = QLabel(UI.pause_title, self.panel)
        title.setStyleSheet(f"font-size:24px;font-weight:700;color:{THEME.menu_title};")
        layout.addWidget(title)
        self._build_buttons(layout)
        self._build_size(layout)
        outer.addWidget(self.panel, alignment=Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch()
        self.hide()

    def _build_buttons(self, layout: QVBoxLayout) -> None:
        resume = QPushButton(UI.resume, self.panel)
        resume.setMinimumHeight(38)
        resume.setStyleSheet(f"background:{THEME.primary};color:{THEME.panel};font-weight:700;")
        resume.clicked.connect(lambda: self.action.emit("resume"))
        self.buttons["resume"] = resume
        layout.addWidget(resume)
        grid = QGridLayout()
        grid.setHorizontalSpacing(9)
        grid.setVerticalSpacing(8)
        entries = (("restart", UI.restart), ("hint", UI.hint), ("new", UI.new_puzzle),
                   ("settings", UI.settings), ("howto", UI.how_to), ("screenshot", UI.screenshot),
                   ("export", UI.export_trace), ("home", UI.main_menu), ("quit", UI.quit))
        for index, (key, title) in enumerate(entries):
            button = QPushButton(title, self.panel)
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
        self.size_spin.setValue(3)
        row.addWidget(self.size_spin)
        change = QPushButton(UI.change_size, self.panel)
        change.clicked.connect(lambda: self.size_changed.emit(self.size_spin.value()))
        self.buttons["size"] = change
        row.addWidget(change)
        layout.addLayout(row)

    def set_size(self, size: int) -> None:
        self.size_spin.setValue(size)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        color = QColor(THEME.text)
        color.setAlphaF(.45)
        painter.fillRect(self.rect(), color)

    def showEvent(self, event: object) -> None:
        super().showEvent(event)
        self.buttons["resume"].setFocus(Qt.FocusReason.OtherFocusReason)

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
