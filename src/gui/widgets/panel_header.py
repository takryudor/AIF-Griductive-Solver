"""Unified tracked-mono header bar with hairline divider for layered panels."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from src.gui.theme.theme import SPACING, ui_font


class PanelHeader(QWidget):
    """Panel title bar: uppercase tracked mono label, optional actions, hairline rule."""

    def __init__(self, title: str, parent: QWidget | None = None, *, show_divider: bool = True) -> None:
        super().__init__(parent)
        self.setObjectName("panelHeader")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(SPACING[1])

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACING[0])

        self.title_label = QLabel(title.upper(), self)
        self.title_label.setObjectName("panelHeaderTitle")
        self.title_label.setTextFormat(Qt.TextFormat.PlainText)
        self.title_label.setFont(ui_font("mono", 11, True))
        row.addWidget(self.title_label)
        row.addStretch(1)

        self.actions_layout = QHBoxLayout()
        self.actions_layout.setContentsMargins(0, 0, 0, 0)
        self.actions_layout.setSpacing(SPACING[0])
        row.addLayout(self.actions_layout)
        root.addLayout(row)

        self.divider = QFrame(self)
        self.divider.setObjectName("panelDivider")
        self.divider.setFixedHeight(1)
        self.divider.setVisible(show_divider)
        root.addWidget(self.divider)

    def add_action(self, widget: QWidget) -> None:
        self.actions_layout.addWidget(widget)

    def set_title(self, title: str) -> None:
        self.title_label.setText(title.upper())
