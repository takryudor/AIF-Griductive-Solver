"""Cache subtle static grain behind Dark pages."""
from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from ..theme.theme import THEME
from .retro_overlay import _make_texture_tiles


class PageBackdrop:
    def __init__(self) -> None:
        self._key = None
        self._pixmap = QPixmap()

    def paint(self, widget: QWidget, painter: QPainter, rect: QRect, *, texture: bool = True) -> None:
        if not THEME.is_dark or not texture:
            painter.fillRect(rect, QColor(THEME.bg))
            return
        dpr = widget.devicePixelRatioF()
        key = (widget.width(), widget.height(), dpr, THEME.bg)
        if key != self._key:
            self._pixmap = QPixmap(round(widget.width() * dpr), round(widget.height() * dpr))
            self._pixmap.setDevicePixelRatio(dpr)
            self._pixmap.fill(QColor(THEME.bg))
            texture_painter = QPainter(self._pixmap)
            texture_painter.setOpacity(0.40)
            texture_painter.drawTiledPixmap(widget.rect(), _make_texture_tiles()[0])
            texture_painter.end()
            self._key = key
        painter.drawPixmap(0, 0, self._pixmap)
