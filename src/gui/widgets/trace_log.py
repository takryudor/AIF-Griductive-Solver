"""Bounded, timestamped deduction notes with copy/export controls."""
from __future__ import annotations
from datetime import datetime
from typing import Any
from PySide6.QtCore import Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME


class TraceLog(QFrame):
    """Keep at most 500 plain data records for view and export consumers."""
    export_requested = Signal()
    copy_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._entries: list[dict[str, Any]] = []
        self._step = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)
        heading = QHBoxLayout()
        title = QLabel(UI.trace, self)
        title.setStyleSheet("font-size:14px;font-weight:700;")
        heading.addWidget(title)
        heading.addStretch()
        self.copy_button = QPushButton(UI.copy, self)
        self.export_button = QPushButton(UI.export, self)
        for button in (self.copy_button, self.export_button):
            button.setProperty("role", "secondary")
            button.setStyleSheet("font-size:10px;padding:3px 6px;")
        self.copy_button.clicked.connect(self.copy_trace)
        self.export_button.clicked.connect(self.export_requested)
        heading.addWidget(self.copy_button)
        heading.addWidget(self.export_button)
        layout.addLayout(heading)
        self.text = QPlainTextEdit(self)
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(500)
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPointSizeF(8)
        self.text.setFont(font)
        self.text.setStyleSheet(f"background:{THEME.panel};color:{THEME.secondary};border:1px solid {THEME.border};border-radius:6px;padding:7px;")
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

    def clear(self) -> None:
        self._entries.clear()
        self._step = 0
        self.text.clear()

    def copy_trace(self) -> None:
        QApplication.clipboard().setText(self.text.toPlainText())
        self.copy_requested.emit()
