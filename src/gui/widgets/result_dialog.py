"""Completion summary with actions delegated to the window controller."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME


class ResultDialog(QDialog):
    """Present final statistics and a local record if one is provided."""
    action = Signal(str)

    def __init__(self, stats: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(UI.complete)
        self.setModal(True)
        self.setMinimumWidth(450)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 25, 28, 25)
        layout.setSpacing(16)
        icon = QLabel("✓", self)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"font-size:40px;color:{THEME.primary};")
        layout.addWidget(icon)
        title = QLabel(UI.complete, self)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"font-size:24px;font-weight:700;color:{THEME.menu_title};")
        layout.addWidget(title)
        summary = QLabel(UI.summary.format(time=stats.get("time", "00:00"), moves=stats.get("moves", 0),
            rejected=stats.get("rejected", 0), hints=stats.get("hints", 0)), self)
        summary.setWordWrap(True)
        summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(summary)
        if stats.get("best_time") is not None:
            best = QLabel(UI.best_time.format(size=stats.get("size", ""), time=stats["best_time"]), self)
            best.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(best)
        actions = QGridLayout()
        self.buttons: dict[str, QPushButton] = {}
        for index, (key, title) in enumerate((("again", UI.play_again), ("new", UI.new_puzzle),
                                              ("home", UI.main_menu), ("export", UI.export_trace))):
            button = QPushButton(title, self)
            button.setMinimumHeight(36)
            button.clicked.connect(lambda checked=False, value=key: self._choose(value))
            self.buttons[key] = button
            actions.addWidget(button, index // 2, index % 2)
        layout.addLayout(actions)

    def _choose(self, action: str) -> None:
        self.action.emit(action)
        if action != "export":
            self.accept()
