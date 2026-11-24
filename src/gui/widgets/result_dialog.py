"""Completion summary with actions delegated to the window controller."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget
from src.gui.core.strings import UI
from src.gui.theme.theme import DIALOG_DEPTH
from .raised_dialog import RaisedDialog
from .raised_surface import RaisedButton


class ResultDialog(RaisedDialog):
    """Present final statistics and a local record if one is provided."""
    action = Signal(str)

    def __init__(self, stats: dict[str, Any], parent: QWidget | None = None, *, settings: Any = None) -> None:
        super().__init__(parent, settings=settings, depth=DIALOG_DEPTH, panel_name="resultPanel")
        self.setObjectName("resultDialog")
        self.setWindowTitle(UI.complete)
        self.setMinimumWidth(466)
        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(24, 24, 24, 24 + DIALOG_DEPTH)
        layout.setSpacing(16)
        title = QLabel(UI.complete, self.panel)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setObjectName("dialogTitle")
        layout.addWidget(title)
        summary = QLabel(UI.summary.format(time=stats.get("time", "00:00"), moves=stats.get("moves", 0),
            rejected=stats.get("rejected", 0), hints=stats.get("hints", 0)), self.panel)
        summary.setWordWrap(True)
        summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(summary)
        if stats.get("best_time") is not None:
            best = QLabel(UI.best_time.format(size=stats.get("size", ""), time=stats["best_time"]), self.panel)
            best.setObjectName("metaLabel")
            best.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(best)
        actions = QGridLayout()
        self.buttons: dict[str, RaisedButton] = {}
        for index, (key, title) in enumerate((("again", UI.play_again), ("new", UI.new_puzzle),
                                              ("home", UI.main_menu), ("export", UI.export_trace))):
            button = RaisedButton(title, self.panel, settings=settings)
            button.setMinimumHeight(36)
            if key != "again":
                button.setProperty("role", "secondary")
            button.clicked.connect(lambda checked=False, value=key: self._choose(value))
            self.buttons[key] = button
            actions.addWidget(button, index // 2, index % 2)
        self.buttons["again"].setDefault(True)
        layout.addLayout(actions)

    def _choose(self, action: str) -> None:
        self.action.emit(action)
        if action != "export":
            self.accept()
