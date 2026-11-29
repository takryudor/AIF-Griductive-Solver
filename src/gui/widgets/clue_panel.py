"""Keyboard-selectable public clues with extensible type chips."""
from __future__ import annotations
from typing import Any

from PySide6.QtCore import QEvent, QItemSelectionModel, QObject, Qt, QTimer, Signal, QSize
from PySide6.QtGui import QColor, QResizeEvent
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QVBoxLayout, QWidget)
from src.gui.core.models import ClueView
from src.gui.core.clue_text import clue_text
from src.gui.core.strings import UI
from src.gui.theme.theme import NORMAL_MS, SPACING, THEME, motion_duration, ui_font
from .panel_header import PanelHeader


class _ClueRow(QWidget):
    def __init__(self, clue: ClueView, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)
        header = QHBoxLayout()
        owner = QLabel(clue.owner, self)
        owner.setObjectName("metaLabel")
        owner.setFont(ui_font("mono", 11, True))
        chip = QLabel(clue.type, self)
        chip.setObjectName("metaLabel")
        chip.setFont(ui_font("mono", 11))
        header.addWidget(owner)
        header.addWidget(chip)
        header.addStretch()
        layout.addLayout(header)
        self.body = QLabel(clue_text(clue), self)
        self.body.setWordWrap(True)
        self.body.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.body)
        if clue.type == "COMPARE_COUNT" and len(clue.regions) == 2:
            legend = QHBoxLayout()
            for index, (label, color) in enumerate(zip((UI.left_region, UI.right_region), THEME.compare_colors)):
                sample = QFrame(self)
                sample.setFixedSize(14, 2)
                pattern = "solid" if index == 0 else "dashed"
                sample.setStyleSheet(f"border-top:2px {pattern} {color};")
                legend.addWidget(sample)
                marker = QLabel(label, self)
                marker.setObjectName("muted")
                marker.setStyleSheet(f"color:{color};")
                legend.addWidget(marker)
            legend.addStretch()
            layout.addLayout(legend)


class CluePanel(QFrame):
    """Display public clues and the legend for comparison regions."""
    clue_selected = Signal(object)
    cleared = Signal()

    def __init__(self, parent: QWidget | None = None, *, settings: Any = None) -> None:
        super().__init__(parent)
        self.setObjectName("cluePanel")
        self._clues: dict[str, ClueView] = {}
        self._items: dict[str, QListWidgetItem] = {}
        self.selected_ids: tuple[str, ...] = ()
        self._tooltips = True
        self._settings = settings
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._clear_flash)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACING[1])
        self.header = PanelHeader(UI.clues, self)
        self.count_badge = QLabel("0", self)
        self.count_badge.setObjectName("metaLabel")
        self.count_badge.setFont(ui_font("mono", 11))
        self.header.add_action(self.count_badge)
        layout.addWidget(self.header)
        help_label = QLabel(UI.clue_help, self)
        help_label.setWordWrap(True)
        help_label.setObjectName("muted")
        layout.addWidget(help_label)
        self.list_widget = QListWidget(self)
        self.list_widget.setFrameShape(QFrame.Shape.NoFrame)
        self.list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_widget.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list_widget.viewport().installEventFilter(self)
        self.list_widget.itemClicked.connect(self._item_activated)
        self.list_widget.itemActivated.connect(self._item_activated)
        layout.addWidget(self.list_widget, 1)

        self.empty_box = QFrame(self)
        self.empty_box.setObjectName("emptyStateCard")
        empty_layout = QVBoxLayout(self.empty_box)
        empty_layout.setContentsMargins(SPACING[2], SPACING[2], SPACING[2], SPACING[2])
        empty_layout.setSpacing(SPACING[0])
        self.empty_title = QLabel("", self.empty_box)
        self.empty_title.setObjectName("eyebrow")
        self.empty_title.setFont(ui_font("mono", 11, True))
        self.empty_hint = QLabel("", self.empty_box)
        self.empty_hint.setObjectName("muted")
        self.empty_hint.setWordWrap(True)
        empty_layout.addWidget(self.empty_title)
        empty_layout.addWidget(self.empty_hint)
        layout.addWidget(self.empty_box)
        self._sync_empty_state(0)

    def _sync_empty_state(self, count: int) -> None:
        self.count_badge.setText(str(count))
        if count == 0:
            self.empty_title.setText(UI.no_clues)
            self.empty_hint.setText(
                UI.uncover
            )
            self.empty_box.setVisible(True)
        elif count <= 2:
            self.empty_title.setText(UI.next_deduction)
            self.empty_hint.setText(
                UI.inspect
            )
            self.empty_box.setVisible(True)
        else:
            self.empty_box.setVisible(False)

    def render_clues(self, clues: list[ClueView], *, force: bool = False) -> None:
        if not force and list(self._clues.values()) == clues:
            return
        new_ids = {clue.id for clue in clues} - set(self._clues)
        previous = self.selected_ids
        self.list_widget.clear()
        self._clues = {clue.id: clue for clue in clues}
        self._items.clear()
        for clue in clues:
            item = QListWidgetItem(self.list_widget)
            item.setData(Qt.ItemDataRole.UserRole, clue.id)
            item.setToolTip(clue_text(clue) if self._tooltips else "")
            row = _ClueRow(clue)
            self.list_widget.setItemWidget(item, row)
            self._items[clue.id] = item
        self._sync_empty_state(len(clues))
        self._resize_rows()
        self.select_clues(previous)
        self._flash_timer.stop()
        if new_ids:
            latest = next(clue.id for clue in reversed(clues) if clue.id in new_ids)
            if not self.selected_ids:
                self.list_widget.scrollToItem(self._items[latest])
            duration = motion_duration(self._settings, NORMAL_MS)
            if duration:
                self._items[latest].setBackground(QColor(THEME.surface_raised))
                self._flash_timer.start(duration)

    def _resize_rows(self) -> None:
        width = max(80, self.list_widget.viewport().width() - 2)
        for item in self._items.values():
            row = self.list_widget.itemWidget(item)
            row.setFixedWidth(width)
            row.layout().activate()
            height = max(64, row.layout().heightForWidth(width))
            item.setSizeHint(QSize(width, height))

    def _clear_flash(self) -> None:
        for item in self._items.values():
            item.setBackground(QColor())

    def activate_clue(self, clue_id: str) -> None:
        if clue_id not in self._clues:
            return
        if self.selected_ids == (clue_id,):
            self.clear_selection()
            self.cleared.emit()
        else:
            self.select_clue(clue_id)
            self.clue_selected.emit(self._clues[clue_id])

    def select_clue(self, clue_id: str) -> None:
        self.select_clues((clue_id,))

    def select_clues(self, clue_ids: tuple[str, ...]) -> None:
        self.selected_ids = tuple(dict.fromkeys(cid for cid in clue_ids if cid in self._items))
        self.list_widget.clearSelection()
        self.list_widget.setCurrentRow(-1)
        if self.selected_ids:
            first = min((self._items[cid] for cid in self.selected_ids), key=self.list_widget.row)
            self.list_widget.setCurrentItem(first, QItemSelectionModel.SelectionFlag.NoUpdate)
            for clue_id in self.selected_ids:
                self._items[clue_id].setSelected(True)
            self.list_widget.scrollToItem(first)

    def clear_selection(self) -> None:
        self.select_clues(())

    def apply_settings(self, tooltips: bool) -> None:
        self._tooltips = tooltips
        self._flash_timer.stop()
        self._clear_flash()
        for clue_id, item in self._items.items():
            item.setToolTip(clue_text(self._clues[clue_id]) if tooltips else "")

    def update_theme(self) -> None:
        """Refresh inline region legends for the active palette."""
        self.render_clues(list(self._clues.values()), force=True)

    def _item_activated(self, item: QListWidgetItem) -> None:
        self.activate_clue(item.data(Qt.ItemDataRole.UserRole))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._resize_rows()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Resize:
            self._resize_rows()
        return super().eventFilter(watched, event)
