"""Text-only home navigation and a title that can move without relayout."""
from PySide6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen, QStaticText, QTransform
from PySide6.QtWidgets import QAbstractButton, QSizePolicy, QWidget

from ..theme.theme import MENU_ITEM_TEXT, RETRO_FRINGE, THEME, ui_font


class MenuItem(QAbstractButton):
    move_requested = Signal(int)
    selection_changed = Signal()

    def __init__(self, text: str, *, primary: bool = False) -> None:
        super().__init__()
        self.setText(text)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedWidth(280)
        self.setMinimumHeight(40)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.selected = False
        self.setMouseTracking(True)
        self._primary = primary
        self._pixels = 0
        self._row_height = 40
        self.set_typography(MENU_ITEM_TEXT, self._row_height)

    def sizeHint(self) -> QSize:
        return QSize(280, self._row_height)

    def minimumSizeHint(self) -> QSize:
        return QSize(280, 40)

    def set_typography(self, pixels: int, row_height: int) -> None:
        if row_height != self._row_height:
            self._row_height = row_height
            self.updateGeometry()
        if pixels != self._pixels:
            self._pixels = pixels
            self._font = ui_font("sans", pixels + int(self._primary), bold=self._primary)
            self._marker_font = ui_font("sans", pixels + 4)
            self._marker_offset = QFontMetrics(self._font).horizontalAdvance(self.text()) / 2 + 18
            self.update()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self.selection_changed.emit()

    def mouseMoveEvent(self, event) -> None:
        if self.isEnabled() and not self.hasFocus():
            self.setFocus(Qt.FocusReason.MouseFocusReason)
        super().mouseMoveEvent(event)

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self.selection_changed.emit()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.selection_changed.emit()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.move_requested.emit(-1 if event.key() == Qt.Key.Key_Up else 1)
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if not event.isAutoRepeat():
                self.click()
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        enabled = self.isEnabled()
        selected = enabled and self.selected
        rect = QRectF(self.rect())
        if selected:
            painter.setPen(QPen(QColor(THEME.focus), 1.5))
            radius = THEME.geometry.choice_radius
            painter.drawRoundedRect(rect.adjusted(2, 2, -2, -2), radius, radius)

        painter.setFont(self._font)
        ink = THEME.text_faint if not enabled else THEME.text_muted
        painter.setPen(QColor(THEME.text if selected else ink))
        if self.isDown():
            rect.translate(0, 1)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())
        if selected:
            painter.setFont(self._marker_font)
            painter.setPen(QColor(THEME.focus))
            painter.drawText(rect.translated(-self._marker_offset, 0), Qt.AlignmentFlag.AlignCenter, "‹")
            painter.drawText(rect.translated(self._marker_offset, 0), Qt.AlignmentFlag.AlignCenter, "›")


class MenuTitle(QWidget):
    def __init__(self, text: str, pixels: int) -> None:
        super().__init__()
        self.setAccessibleName(text)
        self._text = QStaticText(text)
        self._text.setTextFormat(Qt.TextFormat.PlainText)
        self._font = None
        self._pixels = 0
        self._tracking = False
        self.set_size(pixels)

    @property
    def text_width(self) -> float:
        return self._text.size().width()

    def fit(self, pixels: int, width: int) -> None:
        font = ui_font("serif", pixels)
        actual = QFontMetrics(font).horizontalAdvance(self.accessibleName())
        if actual > width:
            pixels = max(1, int(pixels * width / actual) - 1)
        self.set_size(pixels)

    def set_size(self, pixels: int) -> None:
        if pixels == self._pixels:
            return
        self._pixels = pixels
        self._font = ui_font("serif", pixels)
        self._text.prepare(QTransform(), self._font)
        self.setFixedHeight(QFontMetrics(self._font).height() + 8)
        self.update()

    def set_tracking(self, tracking: bool) -> None:
        self._tracking = tracking
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setFont(self._font)
        center = QPointF((self.width() - self._text.size().width()) / 2, 4)
        if self._tracking:
            painter.translate(3, 0)
            for offset, color in zip((-2, 2), RETRO_FRINGE):
                painter.setPen(QColor(color))
                painter.drawStaticText(center + QPointF(offset, 0), self._text)
        painter.setPen(QColor(THEME.menu_title))
        painter.drawStaticText(center, self._text)
