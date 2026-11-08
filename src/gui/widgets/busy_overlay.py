"""A lightweight GUI-thread spinner over the game surface."""
from __future__ import annotations
from PySide6.QtCore import Qt, QRectF, QTimer
from PySide6.QtGui import QColor, QPaintEvent, QPainter, QPen
from PySide6.QtWidgets import QWidget
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME


class BusyOverlay(QWidget):
    """Showing is delayed by the controller; painting never blocks a worker."""
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.setInterval(35)
        self._timer.timeout.connect(self._advance)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.hide()

    def _advance(self) -> None:
        self._angle = (self._angle + 16) % 360
        self.update()

    def showEvent(self, event: object) -> None:
        super().showEvent(event)
        self._timer.start()
        self.raise_()

    def hideEvent(self, event: object) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scrim = QColor(THEME.text)
        scrim.setAlphaF(.18)
        painter.fillRect(self.rect(), scrim)
        center = self.rect().center()
        panel = QRectF(center.x() - 105, center.y() - 57, 210, 114)
        painter.setPen(QPen(QColor(THEME.border), 1))
        painter.setBrush(QColor(THEME.panel))
        painter.drawRoundedRect(panel, 13, 13)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(THEME.primary), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(QRectF(center.x() - 13, center.y() - 33, 26, 26), -self._angle * 16, 260 * 16)
        painter.setPen(QColor(THEME.text))
        painter.drawText(panel.adjusted(10, 55, -10, -10), Qt.AlignmentFlag.AlignCenter, UI.thinking)
