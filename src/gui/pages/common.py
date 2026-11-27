"""Small native-Qt layout helpers shared by navigation pages."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from ..core.strings import UI
from ..theme.theme import SPACING, THEME, motion_duration, ui_font
from ..widgets.line_icons import line_icon
from ..widgets.page_backdrop import PageBackdrop
from ..widgets.raised_surface import RaisedButton, RaisedPanel
from ..widgets.retro_overlay import RetroOverlay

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


class MenuPage(QWidget):
    """Retro backdrop shared by the pages accessible from Home."""

    def __init__(self, parent=None, *, settings=None, full_vhs: bool = False) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self._menu_settings = settings
        self._full_vhs = full_vhs
        self._backdrop = PageBackdrop()
        self.retro_overlay = RetroOverlay(self, full_vhs=full_vhs)

    def sync_retro(self) -> None:
        settings = self._menu_settings
        preference = settings is None or settings.get("retro_effect", True)
        enabled = preference and THEME.is_dark and motion_duration(settings, 100) > 0
        visible = self.isVisible() and not self.window().isMinimized()
        self.retro_overlay.set_state(page_visible=visible, enabled=enabled)
        self.update()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.sync_retro()

    def hideEvent(self, event) -> None:
        self.retro_overlay.set_state(page_visible=False, enabled=False)
        super().hideEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        if self._full_vhs and self.retro_overlay.isVisible():
            if not self.retro_overlay.paint_backdrop(painter):
                painter.fillRect(event.rect(), QColor(THEME.bg))
        else:
            self._backdrop.paint(self, painter, event.rect(), texture=self._full_vhs or not self.retro_overlay.capture_suppressed)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.retro_overlay.setGeometry(self.rect())


class AppPage(MenuPage):
    back_requested = Signal()

    def __init__(self, title: str, parent: QWidget | None = None, *, settings=None) -> None:
        super().__init__(parent, settings=settings)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(SPACING[5], SPACING[3], SPACING[5], SPACING[4])
        outer.setSpacing(SPACING[3])
        header = QGridLayout()
        for column in (0, 2):
            header.setColumnMinimumWidth(column, 112)
            header.setColumnStretch(column, 1)
        header.setColumnStretch(1, 3)
        identity = QVBoxLayout()
        identity.setSpacing(SPACING[0])
        identity.addWidget(make_label(UI.course, "eyebrow"), alignment=Qt.AlignmentFlag.AlignHCenter)
        identity.addWidget(make_label(title, "menuPageTitle"), alignment=Qt.AlignmentFlag.AlignHCenter)
        header.addLayout(identity, 0, 1)
        self.back_button = make_button(UI.back, "secondary")
        self.back_button.clicked.connect(self.back_requested)
        header.addWidget(self.back_button, 0, 2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop)
        outer.addLayout(header)

        content = QWidget(self)
        content.setMaximumWidth(1160)
        self.body = QVBoxLayout(content)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(SPACING[3])
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(content, 1)
        row.addStretch()
        outer.addLayout(row, 1)
        AppPage.apply_theme(self)

    def apply_theme(self) -> None:
        self.back_button.setIcon(line_icon("back"))
        self.sync_retro()
