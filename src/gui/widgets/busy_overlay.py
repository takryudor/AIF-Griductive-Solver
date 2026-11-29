"""A lightweight GUI-thread spinner over the game surface."""
from __future__ import annotations
from typing import Any

from PySide6.QtCore import Qt, QRectF, QTimer
from PySide6.QtGui import QColor, QPaintEvent, QPainter, QPen
from PySide6.QtWidgets import QWidget
from src.gui.core.strings import UI
from src.gui.theme.theme import BODY_TEXT, FONT_SCALES, NORMAL_MS, THEME, motion_duration, ui_font
from .raised_surface import RaisedSurface


class BusyOverlay(QWidget):
    """Showing is delayed by the controller; painting never blocks a worker."""
    def __init__(self, parent: QWidget | None = None, *, settings: Any = None) -> None:
        super().__init__(parent)
        self._angle = 0
        self._surface = RaisedSurface()
        self.settings = settings
        self._label_font = self._scaled_font()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.hide()

    def _advance(self) -> None:
        self._angle = (self._angle + 16) % 360
        self.update()

    def showEvent(self, event: object) -> None:
        super().showEvent(event)
        self.apply_settings()
        self.raise_()

    def hideEvent(self, event: object) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def _scaled_font(self):
        key = str(self.settings.get("font_scale", "normal")).lower() if self.settings is not None else "normal"
        return ui_font("sans", round(BODY_TEXT * FONT_SCALES.get(key, 1.0)))

    def apply_settings(self) -> None:
        self._label_font = self._scaled_font()
        self._timer.stop()
        duration = motion_duration(self.settings, NORMAL_MS)
        if self.isVisible() and duration:
            self._timer.start(max(16, duration // 8))
        else:
            self._angle = 0
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scrim = QColor(THEME.scrim)
        scrim.setAlphaF(.18)
        painter.fillRect(self.rect(), scrim)
        center = self.rect().center()
        panel = QRectF(center.x() - 105, center.y() - 57, 210, 114)
        self._surface.paint(painter, panel, depth=THEME.geometry.dialog_depth, fill=THEME.surface_raised,
                            edge=THEME.panel_edge, border=THEME.text_faint)
        painter.setPen(QPen(QColor(THEME.focus), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(QRectF(center.x() - 13, center.y() - 33, 26, 26), -self._angle * 16, 260 * 16)
        painter.setPen(QColor(THEME.text))
        painter.setFont(self._label_font)
        painter.drawText(panel.adjusted(10, 55, -10, -10), Qt.AlignmentFlag.AlignCenter, UI.thinking)
