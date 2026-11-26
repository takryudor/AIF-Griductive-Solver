"""Original 16-pixel line symbols drawn with Qt paths."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from ..theme.theme import THEME


def _path(name: str) -> QPainterPath:
    path = QPainterPath()

    def line(*points: tuple[float, float]) -> None:
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)

    if name == "menu":
        for y in (4, 8, 12):
            line((3, y), (13, y))
    elif name == "back":
        line((7, 3), (2, 8), (7, 13))
        line((2, 8), (14, 8))
    elif name == "load":
        line((2, 12.5), (2, 4), (6, 4), (8, 6), (14, 6), (14, 12.5), (2, 12.5))
    elif name == "restart":
        path.arcMoveTo(QRectF(3, 3, 10, 10), 155)
        path.arcTo(QRectF(3, 3, 10, 10), 155, -310)
        line((3.4, 2.5), (3.4, 6.2), (7.1, 6.2))
    elif name == "hint":
        path.moveTo(6, 11)
        path.cubicTo(6, 8.6, 4, 9, 4, 6)
        path.cubicTo(4, 0.7, 12, 0.7, 12, 6)
        path.cubicTo(12, 9, 10, 8.6, 10, 11)
        line((6, 11), (10, 11))
        line((7, 13.5), (9, 13.5))
    elif name in ("play", "step"):
        line((4, 3.5), (4, 12.5), (11, 8), (4, 3.5))
        if name == "step":
            line((13.5, 3.5), (13.5, 12.5))
    elif name == "pause":
        line((5.5, 3.5), (5.5, 12.5))
        line((10.5, 3.5), (10.5, 12.5))
    elif name == "sun":
        path.addEllipse(QPointF(8, 8), 3, 3)
        for edge, inner in (
            ((8, 1.5), (8, 3)), ((8, 14.5), (8, 13)), ((1.5, 8), (3, 8)), ((14.5, 8), (13, 8)),
            ((3.4, 3.4), (4.4, 4.4)), ((12.6, 12.6), (11.6, 11.6)),
            ((3.4, 12.6), (4.4, 11.6)), ((12.6, 3.4), (11.6, 4.4)),
        ):
            line(edge, inner)
    elif name == "moon":
        path.moveTo(13.8, 10)
        path.cubicTo(9.2, 11.2, 5.1, 7.2, 6.7, 2.2)
        path.cubicTo(1.2, 3.7, 1.1, 11.6, 6.1, 13.5)
        path.cubicTo(9.3, 14.8, 12.5, 13.1, 13.8, 10)
    return path


def line_icon(name: str, *, accent_button: bool = False, checked: bool = False) -> QIcon:
    """Render theme-aware artwork with sharp high-DPI edges."""
    icon = QIcon()
    path = _path(name)
    colors = {
        QIcon.Mode.Normal: THEME.on_accent if accent_button else THEME.text,
        QIcon.Mode.Disabled: THEME.muted,
    }
    for mode, color in colors.items():
        pixmap = QPixmap(32, 32)
        pixmap.setDevicePixelRatio(2)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(color), 1.35, Qt.PenStyle.SolidLine,
                           Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(path)
        painter.end()
        icon.addPixmap(pixmap, mode, QIcon.State.On if checked else QIcon.State.Off)
    return icon
