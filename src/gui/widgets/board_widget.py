"""A bounded, centered grid with explicit labels and keyboard navigation."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import Qt, QRect, Signal, QSize
from PySide6.QtGui import QColor, QMouseEvent, QPaintEvent, QPainter, QResizeEvent
from PySide6.QtWidgets import QWidget, QSizePolicy
from src.gui.core.coords import format_coord, parse_coord
from src.gui.core.models import PublicState
from src.gui.theme.theme import THEME
from .card_widget import CardWidget


class BoardWidget(QWidget):
    """Own and rebuild cards without retaining old widgets or signal closures."""
    card_activated = Signal(str)
    background_clicked = Signal()

    def __init__(self, faces: Any, settings: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.faces, self.settings = faces, settings
        self.cards: dict[str, CardWidget] = {}
        self.size_n = 0
        self._identity: tuple[Any, ...] | None = None
        self._grid_rect = QRect()
        self.setMinimumSize(0, 0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    @property
    def has_highlight(self) -> bool:
        return any(card.highlighted or card.owner_marked for card in self.cards.values())

    def sizeHint(self) -> QSize:
        return QSize(760, 600)

    def render_board(self, state: PublicState, force: bool = False) -> None:
        identity = (state.puzzle_name, state.size, tuple((c.coord, c.name, c.face_id) for c in state.cells))
        if force or self._identity != identity:
            self._clear_cards()
            self.size_n = state.size
            tier = "large" if state.size <= 3 else ("medium" if state.size <= 5 else "compact")
            for cell in state.cells:
                card = CardWidget(cell, self.faces, self.settings, tier, self)
                card.activated.connect(self.card_activated)
                card.navigate.connect(self._navigate)
                self.cards[cell.coord] = card
                card.show()
            self._identity = identity
            self._position_cards()
        else:
            for cell in state.cells:
                if cell.coord in self.cards:
                    self.cards[cell.coord].update_cell(cell)
        self._update_dev_overlay(state)
        self.update()

    def _update_dev_overlay(self, state: PublicState) -> None:
        import os
        dev_active = (os.environ.get("GRIDUCTIVE_DEV") == "1")
        show_forced = dev_active and bool(self.settings.get("show_forced_cells", False))
        if not show_forced:
            for card in self.cards.values():
                card.set_dev_forced(None)
            return
        from src.gui.mock.mock_entailment import compute_entailment
        revealed_verdicts = {c.coord: c.status for c in state.cells if c.status != "hidden"}
        forced_map, inc, _ = compute_entailment(state.revealed_clues, revealed_verdicts, state.size)
        for coord, card in self.cards.items():
            if card.cell.status == "hidden":
                card.set_dev_forced(forced_map.get(coord))
            else:
                card.set_dev_forced(None)

    def _clear_cards(self) -> None:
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
        label = 24
        gap = 5 if count >= 6 else 8
        width = max(1, (self.width() - label - 10 - gap * (count - 1)) // count)
        height = max(1, (self.height() - label - 10 - gap * (count - 1)) // count)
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

    def highlight_cells(self, coords: list[str]) -> None:
        targets = set(coords)
        for coord, card in self.cards.items():
            card.set_highlighted(coord in targets)

    def clear_highlight(self) -> None:
        for card in self.cards.values():
            card.set_highlighted(False)
            card.set_owner(False)
            card.clear_pulse()

    def mark_owner(self, coord: str | None) -> None:
        for identifier, card in self.cards.items():
            card.set_owner(identifier == coord)

    def pulse_cell(self, coord: str) -> None:
        if coord in self.cards:
            self.cards[coord].pulse()

    def shake_cell(self, coord: str) -> None:
        if coord in self.cards:
            self.cards[coord].shake()

    def apply_settings(self) -> None:
        for card in self.cards.values():
            card.apply_settings()

    def _navigate(self, coord: str, dx: int, dy: int) -> None:
        c_idx, r_idx = parse_coord(coord, self.size_n)
        column = max(0, min(self.size_n - 1, c_idx + dx))
        row = max(0, min(self.size_n - 1, r_idx + dy))
        target = self.cards.get(format_coord(column, row))
        if target:
            target.setFocus(Qt.FocusReason.OtherFocusReason)

    def paintEvent(self, event: QPaintEvent) -> None:
        if not self.cards:
            return
        painter = QPainter(self)
        painter.setPen(QColor(THEME.secondary))
        font = painter.font()
        font.setBold(True)
        font.setPointSizeF(8.5)
        painter.setFont(font)
        for index in range(self.size_n):
            column_card = self.cards.get(f"{chr(65 + index)}1")
            row_card = self.cards.get(f"A{index + 1}")
            if column_card:
                painter.drawText(QRect(column_card.x(), self._grid_rect.top() - 23,
                                       column_card.width(), 20), Qt.AlignmentFlag.AlignCenter, chr(65 + index))
            if row_card:
                painter.drawText(QRect(self._grid_rect.left() - 23, row_card.y(), 20,
                                       row_card.height()), Qt.AlignmentFlag.AlignCenter, str(index + 1))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._position_cards()
        if hasattr(self.faces, "clear_scaled"):
            self.faces.clear_scaled()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.background_clicked.emit()
        super().mouseReleaseEvent(event)
