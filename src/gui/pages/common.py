"""Small native-Qt layout helpers shared by navigation pages."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from ..core.strings import UI

def make_label(value: str, role: str = "") -> QLabel:
    widget = QLabel(value)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(role)
    return widget

def make_button(value: str, role: str = "primary") -> QPushButton:
    widget = QPushButton(value)
    widget.setProperty("role", role)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    return widget

def panel() -> QFrame:
    widget = QFrame()
    widget.setObjectName("panel")
    return widget

class AppPage(QWidget):
    back_requested = Signal()

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(32, 24, 32, 24)
        self.body.setSpacing(18)
        top = QHBoxLayout()
        top.addWidget(make_label(title, "pageTitle"))
        top.addStretch()
        self.back_button = make_button(UI.back, "secondary")
        self.back_button.clicked.connect(self.back_requested)
        top.addWidget(self.back_button)
        self.body.addLayout(top)
