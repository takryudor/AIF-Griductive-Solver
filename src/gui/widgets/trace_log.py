"""Bounded, timestamped deduction notes with copy/export controls."""
from __future__ import annotations
from datetime import datetime
from typing import Any
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QPlainTextEdit,
                               QVBoxLayout, QWidget)
from src.gui.core.strings import UI
from src.gui.theme.theme import SPACING, ui_font
from .panel_header import PanelHeader
from .raised_surface import RaisedButton


class TraceLog(QFrame):
    """Keep at most 500 plain data records for view and export consumers."""
    export_requested = Signal()
    copy_requested = Signal()

    def __init__(self, parent: QWidget | None = None, *, settings: Any = None) -> None:
        super().__init__(parent)
        self._entries: list[dict[str, Any]] = []
        self._step = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING[1])
        self.header = PanelHeader(UI.trace, self)
        self.copy_button = RaisedButton(UI.copy, self, settings=settings)
        self.export_button = RaisedButton(UI.export, self, settings=settings)
        for button in (self.copy_button, self.export_button):
            button.setProperty("role", "secondary")
            button.setProperty("compact", True)
        self.copy_button.clicked.connect(self.copy_trace)
        self.export_button.clicked.connect(self.export_requested)
        self.header.add_action(self.copy_button)
        self.header.add_action(self.export_button)
        layout.addWidget(self.header)
        self.text = QPlainTextEdit(self)
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(500)
        self.text.setObjectName("traceText")
        self.text.setFont(ui_font("mono", 11))
        layout.addWidget(self.text, 1)

    @property
    def entries(self) -> list[dict[str, Any]]:
        return [dict(entry) for entry in self._entries]

    def record(self, message: str) -> None:
        self._step += 1
        timestamp = datetime.now().astimezone().strftime("%H:%M:%S")
        entry = {"step": self._step, "timestamp": timestamp, "message": message}
        self._entries.append(entry)
        del self._entries[:-500]
        self.text.appendPlainText(f"{self._step:03d}  {timestamp}  {message}")
        scrollbar = self.text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def restore(self, entries: list[dict[str, Any]]) -> None:
        self._entries = entries
        self._step = entries[-1]["step"] if entries else 0
        self.text.setPlainText("\n".join(
            f"{entry['step']:03d}  {entry['timestamp']}  {entry['message']}" for entry in entries
        ))

    def clear(self) -> None:
        self._entries.clear()
        self._step = 0
        self.text.clear()

    def copy_trace(self) -> None:
        QApplication.clipboard().setText(self.text.toPlainText())
        self.copy_requested.emit()
