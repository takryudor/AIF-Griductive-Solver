"""The signal-only investigation workspace, assembled from reusable views."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QHideEvent, QResizeEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from src.gui.core.models import ClueView, PublicState
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME
from src.gui.widgets.board_widget import BoardWidget
from src.gui.widgets.busy_overlay import BusyOverlay
from src.gui.widgets.character_popover import CharacterPopover
from src.gui.widgets.clue_panel import CluePanel
from src.gui.widgets.pause_menu import PauseMenu
from src.gui.widgets.status_banner import StatusBanner
from src.gui.widgets.toolbar import ToolbarWidget
from src.gui.widgets.trace_log import TraceLog


class GamePage(QWidget):
    """Render immutable public snapshots and emit user intent to the controller."""
    verdict_requested = Signal(str, str)
    hint_requested = Signal()
    step_requested = Signal()
    auto_requested = Signal()
    restart_requested = Signal()
    load_requested = Signal()
    menu_requested = Signal()
    clue_selected = Signal(object)
    clear_requested = Signal()
    screenshot_requested = Signal()
    export_requested = Signal()

    def __init__(self, faces: Any, settings: Any, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.faces, self.settings = faces, settings
        self.setObjectName("gamePage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.state: PublicState | None = None
        self.popover: CharacterPopover | None = None
        self._busy = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.toolbar = ToolbarWidget(settings, self)
        layout.addWidget(self.toolbar)
        self._build_workspace(layout)
        self.paused_overlay = PauseMenu(self)
        self.busy_overlay = BusyOverlay(self)
        self._wire_views()
        self.update_theme()
        self.apply_settings()

    def _build_workspace(self, layout: QVBoxLayout) -> None:
        body = QHBoxLayout()
        body.setContentsMargins(15, 14, 18, 16)
        body.setSpacing(18)
        board_column = QVBoxLayout()
        board_column.setSpacing(5)
        self._heading = QLabel(UI.investigation, self)
        self._heading.setObjectName("investigationHeading")
        board_column.addWidget(self._heading)
        self.board = BoardWidget(self.faces, self.settings, self)
        board_column.addWidget(self.board, 1)
        body.addLayout(board_column, 1)
        self.side_panel = QFrame(self)
        self.side_panel.setObjectName("investigationNotes")
        self.side_panel.setMinimumWidth(285)
        self.side_panel.setMaximumWidth(325)
        notes = QVBoxLayout(self.side_panel)
        notes.setContentsMargins(14, 14, 14, 14)
        notes.setSpacing(13)
        self.clues = CluePanel(self.side_panel)
        self.clues.list_widget.setMinimumHeight(70)
        self.banner = StatusBanner(self.side_panel)
        self.trace = TraceLog(self.side_panel)
        self.trace.text.setMinimumHeight(65)
        notes.addWidget(self.clues, 4)
        notes.addWidget(self.banner)
        notes.addWidget(self.trace, 3)
        body.addWidget(self.side_panel)
        layout.addLayout(body, 1)

    def _wire_views(self) -> None:
        for key, signal in (("menu", self.menu_requested), ("load", self.load_requested),
                            ("restart", self.restart_requested), ("hint", self.hint_requested),
                            ("auto", self.auto_requested), ("step", self.step_requested)):
            self.toolbar.buttons[key].clicked.connect(signal)
        self.board.card_activated.connect(self.show_popover)
        self.board.background_clicked.connect(self.clear_highlight)
        self.clues.clue_selected.connect(self.select_clue)
        self.clues.cleared.connect(self.clear_highlight)
        self.trace.export_requested.connect(self.export_requested)

    @property
    def is_popover_open(self) -> bool:
        return self.popover is not None and self.popover.isVisible()

    def render_state(self, state: PublicState) -> None:
        changed_puzzle = self.state is None or (self.state.puzzle_name, self.state.size,
            [(c.coord, c.name) for c in self.state.cells]) != (state.puzzle_name, state.size,
            [(c.coord, c.name) for c in state.cells])
        if changed_puzzle:
            self.close_popover()
            self.board.clear_highlight()
        self.state = state
        self.board.render_board(state)
        self.clues.render_clues(state.revealed_clues)
        self.toolbar.update_state(state)
        self.toolbar.set_busy(self._busy)
        self.paused_overlay.set_size(state.size)
        if self.clues.selected_id:
            clue = next((c for c in state.revealed_clues if c.id == self.clues.selected_id), None)
            if clue:
                self.board.highlight_cells(clue.region)
                self.board.mark_owner(clue.owner)

    def show_popover(self, coord: str) -> None:
        if self._busy or self.paused_overlay.isVisible() or coord not in self.board.cards:
            return
        self.close_popover()
        card = self.board.cards[coord]
        popup = CharacterPopover(card.cell, self.faces, self.settings, self)
        popup.verdict_requested.connect(self.verdict_requested)
        popup.clue_selected.connect(self.select_clue)
        popup.closed.connect(self._popover_closed)
        self.popover = popup
        popup.show_anchored(card)

    def _popover_closed(self) -> None:
        popup = self.sender()
        if not isinstance(popup, CharacterPopover):
            return
        if self.popover is popup:
            self.popover = None
        card = self.board.cards.get(popup.cell.coord)
        if card and not self.paused_overlay.isVisible():
            card.setFocus(Qt.FocusReason.PopupFocusReason)

    def close_popover(self) -> bool:
        if self.popover is None:
            return False
        popup = self.popover
        self.popover = None
        popup.close()
        return True

    def select_clue(self, clue: ClueView) -> None:
        self.board.highlight_cells(clue.region)
        self.board.mark_owner(clue.owner)
        self.clues.select_clue(clue.id)
        self.clue_selected.emit(clue)

    def clear_highlight(self) -> None:
        self.board.clear_highlight()
        self.clues.clear_selection()
        self.clear_requested.emit()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.toolbar.set_busy(busy)
        self.board.setEnabled(not busy)
        if busy:
            self.close_popover()
        else:
            self.busy_overlay.hide()

    def show_pause(self) -> None:
        self.close_popover()
        self.paused_overlay.setGeometry(self.rect())
        self.paused_overlay.show()
        self.paused_overlay.raise_()

    def hide_pause(self) -> None:
        self.paused_overlay.hide()

    def apply_settings(self) -> None:
        self.update_theme()
        self.toolbar.apply_settings()
        self.board.apply_settings()
        self.clues.apply_settings(bool(self.settings.get("tooltips", True)))
        self.close_popover()

    def update_theme(self) -> None:
        """Re-apply all inline theme colors after a theme switch."""
        self.setStyleSheet(f"QWidget#gamePage {{background:{THEME.window};}}")
        self.side_panel.setStyleSheet(
            f"QFrame#investigationNotes {{background:{THEME.panel};border:1px solid {THEME.border};border-radius:10px;}}"
        )
        self.clues.update_theme()

    def set_presentation(self, enabled: bool) -> None:
        self.toolbar.set_presentation(enabled)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.paused_overlay.setGeometry(self.rect())
        self.busy_overlay.setGeometry(self.rect())
        self.close_popover()

    def hideEvent(self, event: QHideEvent) -> None:
        self.close_popover()
        super().hideEvent(event)
