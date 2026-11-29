"""The signal-only investigation workspace, assembled from reusable views."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QHideEvent, QPainter, QResizeEvent
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QVBoxLayout, QWidget
from src.gui.core.models import ClueView, PublicState
from src.gui.theme.theme import SPACING
from src.gui.widgets.board_widget import BoardWidget
from src.gui.widgets.busy_overlay import BusyOverlay
from src.gui.widgets.character_popover import CharacterPopover
from src.gui.widgets.clue_panel import CluePanel
from src.gui.widgets.hint_overlay import HintConnectorOverlay
from src.gui.widgets.pause_menu import PauseMenu
from src.gui.widgets.page_backdrop import PageBackdrop
from src.gui.widgets.raised_surface import RaisedPanel
from src.gui.widgets.status_banner import StatusBanner
from src.gui.widgets.toolbar import ToolbarWidget
from src.gui.widgets.trace_log import TraceLog
from .common import editorial_rule


class GamePage(QWidget):
    """Render immutable public snapshots and emit user intent to the controller."""
    verdict_requested = Signal(str, str)
    popover_opened = Signal()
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
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self._backdrop = PageBackdrop()
        self.state: PublicState | None = None
        self.popover: CharacterPopover | None = None
        self._busy = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        header_row = QHBoxLayout()
        header_row.setContentsMargins(SPACING[3], SPACING[2], SPACING[3], 0)
        self.toolbar = ToolbarWidget(settings, self)
        header_row.addWidget(self.toolbar)
        layout.addLayout(header_row)
        self._build_workspace(layout)
        self.hint_overlay = HintConnectorOverlay(self, settings=settings)
        self.paused_overlay = PauseMenu(self, settings=settings)
        self.busy_overlay = BusyOverlay(self, settings=settings)
        self._wire_views()
        self.apply_settings()

    def _build_workspace(self, layout: QVBoxLayout) -> None:
        body = QHBoxLayout()
        body.setContentsMargins(SPACING[3], SPACING[2], SPACING[3], SPACING[3])
        body.setSpacing(SPACING[3])
        board_column = QVBoxLayout()
        board_column.setSpacing(SPACING[1])
        self.board_stage = QHBoxLayout()
        self.board_stage.setSpacing(SPACING[2])
        self.board = BoardWidget(self.faces, self.settings, self)
        self.board_stage.addWidget(self.toolbar.rail_panel, 0)
        self.board_stage.addWidget(self.board, 1)
        board_column.addLayout(self.board_stage, 1)
        self.bottom_bar = QHBoxLayout()
        self.bottom_bar.setSpacing(SPACING[1])
        self.bottom_bar.addWidget(self.toolbar.actions_panel, 1)
        board_column.addLayout(self.bottom_bar)
        body.addLayout(board_column, 3)
        self.side_panel = RaisedPanel(self)
        self.side_panel.setObjectName("investigationNotes")
        self.side_panel.setMinimumWidth(285)
        self.side_panel.setMaximumWidth(352)
        notes = QVBoxLayout(self.side_panel)
        padding = SPACING[2]
        self.side_panel.set_face_margins(padding, padding, padding, padding)
        notes.setSpacing(SPACING[2])
        self.clues = CluePanel(self.side_panel, settings=self.settings)
        self.clues.list_widget.setMinimumHeight(70)
        self.banner = StatusBanner(self.side_panel, settings=self.settings, depth=0)
        self.trace = TraceLog(self.side_panel, settings=self.settings)
        self.trace.text.setMinimumHeight(65)
        notes.addWidget(self.clues, 4)
        notes.addWidget(self.banner)
        notes.addWidget(editorial_rule())
        notes.addWidget(self.trace, 3)
        body.addWidget(self.side_panel, 1)
        layout.addLayout(body, 1)
        self._rail_vertical: bool | None = None
        self._sync_responsive_rail()

    def _sync_responsive_rail(self) -> None:
        vertical = self.width() >= 1080 or self.width() == 0
        if vertical == self._rail_vertical:
            return
        self._rail_vertical = vertical
        self.toolbar.set_rail_orientation(vertical)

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
            self.clear_hint_connector()
            self.board.clear_highlight()
        else:
            self.clear_hint_connector()
        self.state = state
        if state.terminal is not None and self.popover is not None and self.popover.cell.status == "hidden":
            self.close_popover()
        self.board.render_board(state)
        self.clues.render_clues(state.revealed_clues)
        self.toolbar.update_state(state)
        self.paused_overlay.set_size(state.size)
        self.paused_overlay.set_terminal(state.terminal is not None)
        if self.clues.selected_ids:
            self.board.highlight_clues(self.supporting_clues(self.clues.selected_ids))

    def show_popover(self, coord: str) -> None:
        if self._busy or self.paused_overlay.isVisible() or coord not in self.board.cards:
            return
        self.popover_opened.emit()
        self.clear_hint_connector()
        self.close_popover()
        card = self.board.cards[coord]
        card.cancel_animations()
        allow_verdicts = self.state is not None and self.state.terminal is None
        popup = CharacterPopover(card.cell, self.faces, self.settings, self, allow_verdicts=allow_verdicts)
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
        self.clear_hint_connector()
        self.board.highlight_clue(clue)
        self.clues.select_clue(clue.id)
        self.clue_selected.emit(clue)

    def clear_highlight(self) -> None:
        self.clear_hint_connector()
        self.board.clear_highlight()
        self.clues.clear_selection()
        self.clear_requested.emit()

    def supporting_clues(self, clue_ids: tuple[str, ...]) -> tuple[ClueView, ...]:
        if self.state is None:
            return ()
        return tuple(clue for clue in self.state.revealed_clues if clue.id in clue_ids)

    def select_support(self, clue_ids: tuple[str, ...], target_coord: str | None = None) -> tuple[ClueView, ...]:
        self.clear_hint_connector()
        clues = self.supporting_clues(clue_ids)
        self.clues.select_clues(tuple(clue.id for clue in clues))
        self.board.highlight_clues(clues)
        if target_coord in self.board.cards:
            self.board.set_hint_target(target_coord)
            self.board.pulse_cell(target_coord)
        return clues

    def show_hint_connector(self, clue_ids: tuple[str, ...], target_coord: str | None) -> None:
        if not target_coord or target_coord not in self.board.cards:
            self.clear_hint_connector()
            return
        clues = self.select_support(clue_ids, target_coord)
        source = self.board.cards.get(clues[0].owner) if len(clues) == 1 else None
        self.hint_overlay.show_connection(source, self.board.cards[target_coord])

    def clear_hint_connector(self) -> None:
        self.hint_overlay.clear()
        self.board.set_hint_target(None)

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.toolbar.set_busy(busy)
        self.board.setEnabled(not busy)
        if busy:
            self.clear_hint_connector()
            self.close_popover()
        else:
            self.busy_overlay.hide()

    def show_pause(self) -> None:
        self.clear_hint_connector()
        self.close_popover()
        self.paused_overlay.setGeometry(self.rect())
        self.paused_overlay.show()
        self.paused_overlay.raise_()

    def hide_pause(self) -> None:
        self.paused_overlay.hide()

    def apply_settings(self, *, preserve_popover: bool = False) -> None:
        self.update_theme()
        self.toolbar.apply_settings()
        self.board.apply_settings()
        self.clues.apply_settings(bool(self.settings.get("tooltips", True)))
        self.banner.update_theme()
        self.hint_overlay.apply_settings()
        self.paused_overlay.apply_settings()
        self.busy_overlay.apply_settings()
        if not preserve_popover:
            self.close_popover()
        elif self.popover is not None:
            self.popover.apply_theme()
            anchor = self.board.cards.get(self.popover.cell.coord)
            if anchor is not None:
                self.popover.place(anchor)

    def update_theme(self) -> None:
        self.clues.update_theme()
        self.banner.update_theme()

    def set_presentation(self, enabled: bool) -> None:
        self.toolbar.set_presentation(enabled)

    def paintEvent(self, event) -> None:
        self._backdrop.paint(self, QPainter(self), event.rect())

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._sync_responsive_rail()
        self.hint_overlay.setGeometry(self.rect())
        self.paused_overlay.setGeometry(self.rect())
        self.busy_overlay.setGeometry(self.rect())
        self.close_popover()

    def hideEvent(self, event: QHideEvent) -> None:
        self.clear_hint_connector()
        self.close_popover()
        super().hideEvent(event)
