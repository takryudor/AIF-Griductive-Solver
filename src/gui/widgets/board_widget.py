"""A bounded, centered grid with explicit labels and keyboard navigation."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import Qt, QRect, Signal, QSize
from PySide6.QtGui import QColor, QHideEvent, QMouseEvent, QPaintEvent, QPainter, QPen, QPixmap, QResizeEvent
from PySide6.QtWidgets import QWidget, QSizePolicy
from src.gui.core.coords import format_coord, parse_coord
from src.gui.core.models import ClueView, PublicState
from src.gui.theme.theme import FONT_SCALES, META_TEXT, SPACING, THEME, ui_font
from .card_widget import CardWidget


class BoardWidget(QWidget):
    """Own and rebuild cards without retaining old widgets or signal closures."""
    card_activated = Signal(str)
    background_clicked = Signal()

    def __init__(self, faces: Any, settings: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.faces, self.settings = faces, settings
        self.cards: dict[str, CardWidget] = {}
        self._hint_target: str | None = None
        self.size_n = 0
        self._identity: tuple[Any, ...] | None = None
        self._grid_rect = QRect()
        self._theme = THEME.current
        self._backdrop: QPixmap | None = None
        self._backdrop_key: tuple[int, int, float, str] | None = None
        self._label_font = ui_font("mono", META_TEXT)
        self._sync_label_font()
        self.setMinimumSize(0, 0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    @property
    def has_highlight(self) -> bool:
        return self._hint_target is not None or any(
            card.highlighted or card.owner_marked for card in self.cards.values()
        )

    def sizeHint(self) -> QSize:
        return QSize(760, 600)

    def render_board(self, state: PublicState, force: bool = False) -> None:
        identity = (state.puzzle_name, state.size, tuple((c.coord, c.name, c.face_id) for c in state.cells))
        interactive = state.terminal is None
        if force or self._identity != identity:
            self._clear_cards()
            self.size_n = state.size
            tier = "large" if state.size <= 3 else ("medium" if state.size <= 5 else "compact")
            for cell in state.cells:
                card = CardWidget(cell, self.faces, self.settings, tier, self)
                card.set_interactive(interactive)
                card.activated.connect(self.card_activated)
                card.navigate.connect(self._navigate)
                self.cards[cell.coord] = card
                card.show()
            self._identity = identity
            self._position_cards()
        else:
            # Settle older effects before starting another reveal during Auto Solve.
            if any(self.cards[cell.coord].cell.status == "hidden" and cell.status != "hidden"
                   for cell in state.cells):
                self.cancel_animations()
            for cell in state.cells:
                card = self.cards[cell.coord]
                card.update_cell(cell)
                card.set_interactive(interactive)
        self.update()

    def _clear_cards(self) -> None:
        self.cancel_animations()
        for card in self.cards.values():
            card.hide()
            card.activated.disconnect()
            card.navigate.disconnect()
            card.setParent(None)
            card.deleteLater()
        self.cards.clear()
        if hasattr(self.faces, "clear_scaled"):
            self.faces.clear_scaled()

    def _position_cards(self) -> None:
        if not self.size_n:
            return
        count = self.size_n
        label = SPACING[4]
        gap = SPACING[0] if count >= 5 else SPACING[1]
        width = max(1, (self.width() - label - gap * count) // count)
        height = max(1, (self.height() - label - gap * count) // count)
        width, height = min(270, width), min(270, height)
        if count <= 3:
            width = min(width, int(height * 1.08))
        used_w, used_h = width * count + gap * (count - 1), height * count + gap * (count - 1)
        left = label + max(0, (self.width() - label - used_w) // 2)
        top = label + max(0, (self.height() - label - used_h) // 2)
        self._grid_rect = QRect(left, top, used_w, used_h)
        for coord, card in self.cards.items():
            column, row = parse_coord(coord, count)
            card.setGeometry(left + column * (width + gap), top + row * (height + gap), width, height)
        self.update()

    def highlight_clue(self, clue: ClueView) -> None:
        self.highlight_clues((clue,))

    def highlight_clues(self, clues: tuple[ClueView, ...]) -> None:
        targets = {coord for clue in clues for coord in clue.region}
        owners = {clue.owner for clue in clues}
        regions = ()
        if len(clues) == 1 and clues[0].type == "COMPARE_COUNT" and len(clues[0].regions) == 2:
            regions = tuple(set(coords) for coords in clues[0].regions)
        for coord, card in self.cards.items():
            membership = tuple(index for index, region in enumerate(regions) if coord in region)
            card.set_highlighted(bool(membership) or coord in targets, membership)
            card.set_owner(coord in owners)
        self._sync_dimming()

    def clear_highlight(self) -> None:
        self._hint_target = None
        for card in self.cards.values():
            card.set_highlighted(False)
            card.set_owner(False)
            card.set_dimmed(False)
            card.clear_pulse()

    def set_hint_target(self, coord: str | None) -> None:
        if self._hint_target != coord:
            self._hint_target = coord
            self._sync_dimming()

    def _sync_dimming(self) -> None:
        active = self.has_highlight
        for coord, card in self.cards.items():
            relevant = card.highlighted or card.owner_marked or coord == self._hint_target
            card.set_dimmed(active and not relevant)

    def pulse_cell(self, coord: str) -> None:
        if coord in self.cards:
            self.cards[coord].pulse()

    def shake_cell(self, coord: str) -> None:
        if coord in self.cards:
            self.cards[coord].shake()

    def _sync_label_font(self) -> None:
        scale = FONT_SCALES.get(str(self.settings.get("font_scale", "normal")).lower(), 1.0)
        self._label_font = ui_font("mono", round(META_TEXT * scale))

    def apply_settings(self) -> None:
        if self._theme is not THEME.current:
            if hasattr(self.faces, "clear_scaled"):
                self.faces.clear_scaled()
            self._theme = THEME.current
        self._sync_label_font()
        for card in self.cards.values():
            card.apply_settings()
        self.update()

    def cancel_animations(self) -> None:
        for card in self.cards.values():
            card.cancel_animations()

    def _navigate(self, coord: str, dx: int, dy: int) -> None:
        c_idx, r_idx = parse_coord(coord, self.size_n)
        column = max(0, min(self.size_n - 1, c_idx + dx))
        row = max(0, min(self.size_n - 1, r_idx + dy))
        target = self.cards.get(format_coord(column, row))
        if target:
            target.setFocus(Qt.FocusReason.OtherFocusReason)

    def _ensure_backdrop(self) -> QPixmap:
        w, h = max(1, self.width()), max(1, self.height())
        dpr = max(1.0, float(self.devicePixelRatioF()))
        key = (w, h, dpr, THEME.current.name)
        if self._backdrop is not None and self._backdrop_key == key:
            return self._backdrop
        pixmap = QPixmap(round(w * dpr), round(h * dpr))
        pixmap.setDevicePixelRatio(dpr)
        pixmap.fill(QColor(THEME.bg) if THEME.is_dark else Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        dot = QColor(THEME.border_subtle)
        dot.setAlphaF(0.28 if THEME.is_dark else 0.42)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dot)
        step = 18
        for y in range(step // 2, h, step):
            for x in range(step // 2, w, step):
                painter.drawEllipse(x - 1, y - 1, 2, 2)
        painter.end()
        self._backdrop = pixmap
        self._backdrop_key = key
        return pixmap

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self.cards:
            return
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._ensure_backdrop())
        tick_pen = QPen(QColor(THEME.border_subtle), 1.0)
        text_pen = QPen(QColor(THEME.text_faint))
        painter.setFont(self._label_font)
        for index in range(self.size_n):
            column_card = self.cards.get(f"{chr(65 + index)}1")
            row_card = self.cards.get(f"A{index + 1}")
            if column_card:
                painter.setPen(text_pen)
                painter.drawText(QRect(column_card.x(), self._grid_rect.top() - 25,
                                       column_card.width(), 18), Qt.AlignmentFlag.AlignCenter, chr(65 + index))
                painter.setPen(tick_pen)
                cx = column_card.x() + column_card.width() // 2
                painter.drawLine(cx, self._grid_rect.top() - 5, cx, self._grid_rect.top() - 1)
            if row_card:
                painter.setPen(text_pen)
                painter.drawText(QRect(self._grid_rect.left() - 26, row_card.y(), 18,
                                       row_card.height()), Qt.AlignmentFlag.AlignCenter, str(index + 1))
                painter.setPen(tick_pen)
                ry = row_card.y() + row_card.height() // 2
                painter.drawLine(self._grid_rect.left() - 5, ry, self._grid_rect.left() - 1, ry)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.cancel_animations()
        self._position_cards()
        if hasattr(self.faces, "clear_scaled"):
            self.faces.clear_scaled()

    def hideEvent(self, event: QHideEvent) -> None:
        super().hideEvent(event)
        self.cancel_animations()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.background_clicked.emit()
        super().mouseReleaseEvent(event)
