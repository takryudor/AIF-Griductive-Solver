"""Small native-Qt layout helpers shared by navigation pages."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from ..core.strings import UI
from ..theme.theme import SPACING, ui_font
from ..widgets.line_icons import line_icon
from ..widgets.raised_surface import RaisedButton, RaisedPanel

def make_label(value: str, role: str = "") -> QLabel:
    widget = QLabel(value.upper() if role == "eyebrow" else value)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(role)
    if role in ("eyebrow", "metaLabel"):
        widget.setFont(ui_font("mono"))
    return widget

def make_button(value: str, role: str = "primary") -> RaisedButton:
    widget = RaisedButton(value)
    widget.setProperty("role", role)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    return widget

def panel() -> RaisedPanel:
    widget = RaisedPanel()
    widget.setObjectName("panel")
    return widget


def editorial_rule() -> QFrame:
    rule = QFrame()
    rule.setObjectName("editorialRule")
    rule.setFixedHeight(1)
    return rule


class AppPage(QWidget):
    back_requested = Signal()

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(SPACING[5], SPACING[4], SPACING[5], SPACING[4])
        self.body.setSpacing(SPACING[3])
        top = QHBoxLayout()
        top.addWidget(make_label(title, "pageTitle"))
        top.addStretch()
        self.back_button = make_button(UI.back, "secondary")
        self.back_button.clicked.connect(self.back_requested)
        top.addWidget(self.back_button)
        self.body.addLayout(top)
        self.body.addWidget(editorial_rule())
        AppPage.apply_theme(self)

    def apply_theme(self) -> None:
        self.back_button.setIcon(line_icon("back"))
