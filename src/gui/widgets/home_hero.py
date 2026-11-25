"""Decorative layered raised panels for the Home screen using sample-only copy."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPaintEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from src.gui.theme.theme import (
    META_TEXT, MIN_TEXT,
    THEME, ui_font,
)
from .raised_surface import RaisedSurface


class HomeHero(QWidget):
    """Layered illustration of a 3x3 board, sample clue, and status banner."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("homeHero")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setMinimumSize(280, 290)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._board_panel = RaisedSurface()
        self._clue_panel = RaisedSurface()
        self._banner_panel = RaisedSurface("input")
        self._tile = RaisedSurface("card", radius_offset=-3)

    def sizeHint(self) -> QSize:
        return QSize(340, 320)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = float(self.width())
        h = float(self.height())
        if w < 220 or h < 220:
            return

        # Layer 1 (back-top-left): decorative 3x3 mini-board frame (no real puzzle data)
        board_w = min(214.0, w * 0.66)
        board_h = min(192.0, h * 0.62)
        board_rect = QRectF(8.0, 10.0, board_w, board_h)
        self._board_panel.paint(
            painter, board_rect, depth=THEME.geometry.panel_depth,
            fill=THEME.surface, edge=THEME.panel_edge, border=THEME.border,
        )
        self._paint_mini_board(painter, board_rect)

        # Layer 2 (middle-right offset): sample clue panel with comparison rule
        clue_w = min(220.0, w * 0.68)
        clue_h = 92.0
        clue_rect = QRectF(max(44.0, w - clue_w - 10.0), board_rect.top() + board_h * 0.48, clue_w, clue_h)
        self._clue_panel.paint(
            painter, clue_rect, depth=THEME.geometry.panel_depth,
            fill=THEME.surface_raised, edge=THEME.panel_edge, border=THEME.border,
        )
        self._paint_sample_clue(painter, clue_rect)

        # Layer 3 (front-bottom-left offset): sample proved banner
        banner_w = min(216.0, w * 0.68)
        banner_h = 62.0
        banner_y = min(h - banner_h - THEME.geometry.panel_depth - 4.0, clue_rect.bottom() + 14.0)
        banner_rect = QRectF(24.0, max(board_rect.bottom() + 10.0, banner_y), banner_w, banner_h)
        self._banner_panel.paint(
            painter, banner_rect, depth=THEME.geometry.card_depth,
            fill=THEME.innocent, edge=THEME.panel_edge, border=THEME.innocent_border,
        )
        self._paint_sample_banner(painter, banner_rect)

    def _paint_mini_board(self, painter: QPainter, rect: QRectF) -> None:
        mono = ui_font("mono", MIN_TEXT, True)
        painter.setFont(mono)
        painter.setPen(QColor(THEME.text_faint))
        header_rect = QRectF(rect.left() + 14, rect.top() + 10, rect.width() - 28, 16)
        painter.drawText(header_rect, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "3×3 BOARD")
        painter.setPen(QPen(QColor(THEME.border_subtle), 1))
        rule_y = header_rect.bottom() + 4
        painter.drawLine(int(rect.left() + 14), int(rule_y), int(rect.right() - 14), int(rule_y))

        grid = QRectF(rect.left() + 14, rule_y + 8, rect.width() - 28, rect.bottom() - rule_y - 18)
        gap = 7.0
        cw = (grid.width() - gap * 2) / 3.0
        ch = (grid.height() - gap * 2) / 3.0
        for row in range(3):
            for col in range(3):
                tile = QRectF(grid.left() + col * (cw + gap), grid.top() + row * (ch + gap), cw, ch)
                if (row, col) == (0, 0):
                    self._tile.paint(
                        painter, tile, depth=0,
                        fill=THEME.innocent, border=THEME.innocent_border,
                    )
                    self._draw_glyph(painter, tile.center(), "innocent", THEME.innocent_badge_text)
                elif (row, col) == (0, 1):
                    self._tile.paint(
                        painter, tile, depth=0,
                        fill=THEME.criminal, border=THEME.criminal_border,
                    )
                    self._draw_glyph(painter, tile.center(), "criminal", THEME.criminal_badge_text)
                else:
                    depth = THEME.geometry.card_depth / 2
                    raised_tile = tile.adjusted(0, 0, 0, -depth)
                    self._tile.paint(
                        painter, raised_tile, depth=depth,
                        fill=THEME.card_hidden, edge=THEME.card_hidden_edge, border=THEME.border,
                    )

    def _draw_glyph(self, painter: QPainter, center, kind: str, color: str) -> None:
        painter.save()
        painter.translate(center.x() - 4.5, center.y() - 4.5)
        painter.setPen(QPen(QColor(color), 1.3, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        if kind == "criminal":
            path.moveTo(4.5, 0.5)
            path.lineTo(8.5, 4.5)
            path.lineTo(4.5, 8.5)
            path.lineTo(0.5, 4.5)
            path.closeSubpath()
        else:
            path.moveTo(1.0, 4.5)
            path.lineTo(3.5, 7.2)
            path.lineTo(8.2, 2.0)
        painter.drawPath(path)
        painter.restore()

    def _paint_sample_clue(self, painter: QPainter, rect: QRectF) -> None:
        inner = rect.adjusted(14, 10, -14, -10)
        mono = ui_font("mono", MIN_TEXT, True)
        body = ui_font("sans", META_TEXT)
        painter.setFont(mono)
        painter.setPen(QColor(THEME.text_faint))
        painter.drawText(QRectF(inner.left(), inner.top(), inner.width(), 16),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "SAMPLE CLUE · B2")
        painter.setPen(QPen(QColor(THEME.border_subtle), 1))
        painter.drawLine(int(inner.left()), int(inner.top() + 20), int(inner.right()), int(inner.top() + 20))
        painter.setFont(body)
        painter.setPen(QColor(THEME.text))
        painter.drawText(
            QRectF(inner.left(), inner.top() + 26, inner.width(), inner.height() - 36),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
            "Row 2 contains exactly 1 criminal.",
        )
        # Decorative blue/violet comparison swatch line matching highlight language
        swatch_y = inner.bottom() - 4
        painter.setPen(QPen(QColor(THEME.compare_colors[0]), 2, Qt.PenStyle.SolidLine))
        painter.drawLine(int(inner.left()), int(swatch_y), int(inner.left() + 22), int(swatch_y))
        painter.setPen(QPen(QColor(THEME.compare_colors[1]), 2, Qt.PenStyle.DashLine))
        painter.drawLine(int(inner.left() + 30), int(swatch_y), int(inner.left() + 52), int(swatch_y))

    def _paint_sample_banner(self, painter: QPainter, rect: QRectF) -> None:
        inner = rect.adjusted(14, 8, -14, -8)
        painter.setFont(ui_font("mono", MIN_TEXT, True))
        painter.setPen(QColor(THEME.innocent_badge_text))
        painter.drawText(QRectF(inner.left(), inner.top(), inner.width(), 16),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "PROVED · NO GUESSING")
        painter.setFont(ui_font("sans", META_TEXT))
        painter.drawText(
            QRectF(inner.left(), inner.top() + 18, inner.width(), inner.height() - 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Every verdict follows from logic.",
        )
