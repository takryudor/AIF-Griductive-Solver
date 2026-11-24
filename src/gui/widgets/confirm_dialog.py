"""A consistently styled confirmation dialog for controller-owned actions."""
from __future__ import annotations
from typing import Any

from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget
from src.gui.core.strings import UI
from src.gui.theme.theme import DIALOG_DEPTH
from .raised_dialog import RaisedDialog
from .raised_surface import RaisedButton


class ConfirmDialog(RaisedDialog):
    """Return Accepted only when the user explicitly confirms."""
    def __init__(self, title: str = UI.discard_title, message: str = UI.discard_message,
                 parent: QWidget | None = None, *, settings: Any = None) -> None:
        super().__init__(parent, settings=settings, depth=DIALOG_DEPTH, panel_name="confirmPanel")
        self.setObjectName("confirmDialog")
        self.setWindowTitle(title)
        self.setMinimumWidth(396)
        layout = QVBoxLayout(self.panel)
        layout.setContentsMargins(24, 22, 24, 22 + DIALOG_DEPTH)
        layout.setSpacing(16)
        heading = QLabel(title, self.panel)
        heading.setWordWrap(True)
        heading.setObjectName("dialogTitle")
        layout.addWidget(heading)
        body = QLabel(message, self.panel)
        body.setWordWrap(True)
        layout.addWidget(body)
        row = QHBoxLayout()
        row.addStretch()
        self.cancel_button = RaisedButton(UI.cancel, self.panel, settings=settings)
        self.cancel_button.setProperty("role", "secondary")
        self.confirm_button = RaisedButton(UI.confirm, self.panel, settings=settings)
        self.cancel_button.clicked.connect(self.reject)
        self.confirm_button.clicked.connect(self.accept)
        self.confirm_button.setDefault(True)
        row.addWidget(self.cancel_button)
        row.addWidget(self.confirm_button)
        layout.addLayout(row)
