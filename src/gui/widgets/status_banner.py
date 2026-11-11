"""A readable status result that always combines text with color."""
from __future__ import annotations
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME


class StatusBanner(QFrame):
    """Show controller-provided outcomes without interpreting puzzle state."""
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("statusBanner")
        self.setMinimumHeight(85)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 10, 13, 10)
        layout.setSpacing(3)
        self.title_label = QLabel(self)
        self.title_label.setStyleSheet("font-weight:700;font-size:11px;")
        self.message_label = QLabel(self)
        self.message_label.setWordWrap(True)
        self.message_label.setStyleSheet("font-size:11px;")
        layout.addWidget(self.title_label)
        layout.addWidget(self.message_label)
        self.outcome = "info"
        self.show_status("info", UI.ready)

    def show_status(self, outcome: str, message: str) -> None:
        self.outcome = outcome
        background, text = THEME.banner(outcome)
        self.setStyleSheet(f"QFrame#statusBanner {{background:{background};border-radius:8px;}} QLabel {{color:{text};background:transparent;}}")
        icon = {"ACCEPTED": "✓", "NOT_PROVABLE": "?", "CONTRADICTED": "!",
                "SOLVED": "✓", "INCONSISTENT": "!"}.get(outcome, "i")
        title = outcome if outcome != "info" else UI.investigation
        self.title_label.setText(f"{icon}  {title}")
        self.message_label.setText(message)
        self.message_label.setToolTip(message)
