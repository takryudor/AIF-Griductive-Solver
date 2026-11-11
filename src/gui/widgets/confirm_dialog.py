"""A consistently styled confirmation dialog for controller-owned actions."""
from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME


class ConfirmDialog(QDialog):
    """Return Accepted only when the user explicitly confirms."""
    def __init__(self, title: str = UI.discard_title, message: str = UI.discard_message,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(380)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(16)
        heading = QLabel(title, self)
        heading.setWordWrap(True)
        heading.setStyleSheet(f"font-size:19px;font-weight:700;color:{THEME.menu_title};")
        layout.addWidget(heading)
        body = QLabel(message, self)
        body.setWordWrap(True)
        layout.addWidget(body)
        row = QHBoxLayout()
        row.addStretch()
        self.cancel_button = QPushButton(UI.cancel, self)
        self.cancel_button.setProperty("role", "secondary")
        self.confirm_button = QPushButton(UI.confirm, self)
        self.confirm_button.setStyleSheet(f"background:{THEME.primary};color:{THEME.panel};")
        self.cancel_button.clicked.connect(self.reject)
        self.confirm_button.clicked.connect(self.accept)
        self.cancel_button.setDefault(True)
        row.addWidget(self.cancel_button)
        row.addWidget(self.confirm_button)
        layout.addLayout(row)
