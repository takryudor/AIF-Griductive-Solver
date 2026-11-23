"""Keyboard-selectable public clues with extensible type chips."""
from __future__ import annotations
from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal, QSize
from PySide6.QtGui import QColor, QResizeEvent
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QVBoxLayout, QWidget)
from src.gui.core.models import ClueView
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME


class _ClueRow(QWidget):
    def __init__(self, clue: ClueView, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 9, 10, 9)
        layout.setSpacing(5)
        header = QHBoxLayout()
        owner = QLabel(f"[{clue.owner}]", self)
        owner.setStyleSheet(f"color:{THEME.owner};font-weight:700;")
        chip = QLabel(clue.type, self)
        chip.setStyleSheet(f"background:{THEME.background};color:{THEME.secondary};border:none;border-radius:3px;padding:2px 5px;font-size:9px;")
        header.addWidget(owner)
        header.addWidget(chip)
        header.addStretch()
        layout.addLayout(header)
        self.body = QLabel(clue.text, self)
        self.body.setWordWrap(True)
        self.body.setStyleSheet("font-size:11px;")
        layout.addWidget(self.body)
        if clue.type == "COMPARE_COUNT" and len(clue.regions) == 2:
            legend = QHBoxLayout()
            for label, color in zip(("Left region", "Right region"), THEME.compare_colors):
                marker = QLabel(label, self)
                marker.setStyleSheet(f"color:{color};font-weight:700;font-size:10px;")
                legend.addWidget(marker)
            legend.addStretch()
            layout.addLayout(legend)


class CluePanel(QFrame):
    """Display public clues and the legend for comparison regions."""
    clue_selected = Signal(object)
    cleared = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("cluePanel")
        self._clues: dict[str, ClueView] = {}
        self._items: dict[str, QListWidgetItem] = {}
        self.selected_id: str | None = None
        self._tooltips = True
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(self._clear_flash)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)
        title = QLabel(UI.clues, self)
        title.setStyleSheet("font-size:17px;font-weight:700;")
        help_label = QLabel(UI.clue_help, self)
        help_label.setWordWrap(True)
        help_label.setStyleSheet(f"font-size:10px;color:{THEME.secondary};")
        layout.addWidget(title)
        layout.addWidget(help_label)
        self.list_widget = QListWidget(self)
        self.list_widget.setFrameShape(QFrame.Shape.NoFrame)
        self.list_widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_widget.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.list_widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list_widget.setStyleSheet(f"QListWidget {{background:{THEME.panel};border:none;}} QListWidget::item {{padding:0;border-bottom:1px solid {THEME.border};}} QListWidget::item:selected {{background:{THEME.background};color:{THEME.text};}}")
        self.list_widget.viewport().installEventFilter(self)
        self.list_widget.itemClicked.connect(self._item_activated)
        self.list_widget.itemActivated.connect(self._item_activated)
        layout.addWidget(self.list_widget, 1)

    def render_clues(self, clues: list[ClueView], *, force: bool = False) -> None:
        if not force and list(self._clues.values()) == clues:
            return
        new_ids = {clue.id for clue in clues} - set(self._clues)
        previous = self.selected_id
        self.list_widget.clear()
        self._clues = {clue.id: clue for clue in clues}
        self._items.clear()
        for clue in clues:
            item = QListWidgetItem(self.list_widget)
            item.setData(Qt.ItemDataRole.UserRole, clue.id)
            item.setToolTip(clue.text if self._tooltips else "")
            row = _ClueRow(clue)
            self.list_widget.setItemWidget(item, row)
            self._items[clue.id] = item
        self._resize_rows()
        self.selected_id = previous if previous in self._clues else None
        if self.selected_id:
            self.list_widget.setCurrentItem(self._items[self.selected_id])
        if new_ids:
            latest = next(clue.id for clue in reversed(clues) if clue.id in new_ids)
            self.list_widget.scrollToItem(self._items[latest])
            self._items[latest].setBackground(QColor(THEME.background))
            self._flash_timer.start(900)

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
            item.setBackground(QColor(THEME.panel))

    def activate_clue(self, clue_id: str) -> None:
        if clue_id not in self._clues:
            return
        if clue_id == self.selected_id:
            self.clear_selection()
            self.cleared.emit()
        else:
            self.select_clue(clue_id)
            self.clue_selected.emit(self._clues[clue_id])

    def select_clue(self, clue_id: str | None) -> None:
        self.selected_id = clue_id if clue_id in self._clues else None
        if self.selected_id:
            item = self._items[self.selected_id]
            self.list_widget.setCurrentItem(item)
            self.list_widget.scrollToItem(item)
        else:
            self.list_widget.clearSelection()

    def clear_selection(self) -> None:
        self.selected_id = None
        self.list_widget.clearSelection()
        self.list_widget.setCurrentRow(-1)

    def apply_settings(self, tooltips: bool) -> None:
        self._tooltips = tooltips
        for clue_id, item in self._items.items():
            item.setToolTip(self._clues[clue_id].text if tooltips else "")

    def update_theme(self) -> None:
        """Re-apply list widget and help label colors after a theme switch."""
        self.list_widget.setStyleSheet(
            f"QListWidget {{background:{THEME.panel};border:none;}} "
            f"QListWidget::item {{padding:0;border-bottom:1px solid {THEME.border};}} "
            f"QListWidget::item:selected {{background:{THEME.background};color:{THEME.text};}}"
        )
        # Rebuild all rows so chip / owner colors update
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
