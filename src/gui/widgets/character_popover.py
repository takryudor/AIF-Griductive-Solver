"""Window-bounded public character popup with optional inline confirmation."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import Qt, QPoint, QPointF, QRect, QRectF, Signal
from PySide6.QtGui import QColor, QHideEvent, QKeyEvent, QPainter, QPaintEvent, QPolygonF, QShortcut, QKeySequence
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget
from src.gui.core.models import CellView
from src.gui.core.clue_text import clue_text
from src.gui.core.strings import UI
from src.gui.theme.theme import FAST_MS, THEME, ui_font
from .face_avatar import FaceAvatar
from .motion import SurfaceFade
from .raised_surface import RaisedButton, RaisedPanel


class CharacterPopover(RaisedPanel):
    """Emit requested verdicts; never infer a verdict or expose a hidden clue."""
    verdict_requested = Signal(str, str)
    clue_selected = Signal(object)
    closed = Signal()
    _arrow_width = 8

    def __init__(self, cell: CellView, faces: Any, settings: Any,
                 parent: QWidget | None = None, *, allow_verdicts: bool = True) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.NoDropShadowWindowHint, level="dialog")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.cell, self.settings = cell, settings
        self._allow_verdicts = allow_verdicts
        self._pending: str | None = None
        self._arrow_on_left = True
        self._arrow_y = 52
        self.setObjectName("characterPopover")
        self.setMinimumWidth(300)
        self.setMaximumWidth(370)
        self._fade = SurfaceFade(self, settings, FAST_MS)
        layout = QVBoxLayout(self)
        self.set_face_margins(24, 16, 24, 16)
        layout.setSpacing(8)
        self._build_identity(layout, faces)
        self._build_clue(layout)
        self._build_actions(layout)
        self._install_shortcuts()

    def _build_identity(self, layout: QVBoxLayout, faces: Any) -> None:
        avatar = FaceAvatar(faces, self.cell.face_id, self.cell.name, self.cell.status, 72, self)
        layout.addWidget(avatar, alignment=Qt.AlignmentFlag.AlignHCenter)
        coordinate = QLabel(self.cell.coord, self)
        coordinate.setAlignment(Qt.AlignmentFlag.AlignCenter)
        coordinate.setObjectName("metaLabel")
        coordinate.setFont(ui_font("mono", 12))
        layout.addWidget(coordinate)
        name = QLabel(self.cell.name, self)
        name.setWordWrap(True)
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name.setObjectName("dialogTitle")
        layout.addWidget(name)
        profession = QLabel(UI.profession(self.cell.profession).upper(), self)
        profession.setAlignment(Qt.AlignmentFlag.AlignCenter)
        profession.setWordWrap(True)
        profession.setObjectName("metaLabel")
        profession.setFont(ui_font("mono", 12))
        layout.addWidget(profession)
        badge = {"criminal": UI.criminal_badge, "innocent": UI.innocent_badge}.get(self.cell.status, f"? {UI.unknown}")
        self.status = QLabel(badge, self)
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.apply_theme()
        layout.addWidget(self.status)

    def apply_theme(self) -> None:
        _, _, background, foreground = THEME.card(self.cell.status)
        if self.cell.status == "hidden":
            background, foreground = THEME.hidden, THEME.secondary
        self.status.setStyleSheet(
            f"background:{background};color:{foreground};padding:4px 12px;"
            f"border-radius:{THEME.geometry.input_radius}px;font-weight:700;"
        )

    def _build_clue(self, layout: QVBoxLayout) -> None:
        revealed = self.cell.status != "hidden"
        text = clue_text(self.cell.clue) if revealed and self.cell.clue else UI.no_clue
        self.clue_label = QLabel(text if revealed else "", self)
        self.clue_label.setWordWrap(True)
        self.clue_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.clue_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.clue_label)
        scroll.setMinimumHeight(65)
        scroll.setMaximumHeight(185)
        scroll.setVisible(revealed)
        self.clue_label.setVisible(revealed)
        layout.addWidget(scroll)
        self.highlight_button = RaisedButton(UI.highlight_clue, self, settings=self.settings)
        self.highlight_button.setProperty("role", "secondary")
        self.highlight_button.setVisible(revealed and self.cell.clue is not None)
        self.highlight_button.clicked.connect(self._highlight)
        layout.addWidget(self.highlight_button)
        if revealed and self.cell.support:
            support_text = f"{UI.support}: {', '.join(f'[{s}]' for s in self.cell.support)}"
            support_label = QLabel(support_text, self)
            support_label.setObjectName("muted")
            support_label.setWordWrap(True)
            support_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(support_label)

    def _build_actions(self, layout: QVBoxLayout) -> None:
        can_verdict = self.cell.status == "hidden" and self._allow_verdicts
        row = QHBoxLayout()
        self.criminal_button = RaisedButton(UI.criminal, self, settings=self.settings)
        self.innocent_button = RaisedButton(UI.innocent, self, settings=self.settings)
        for verdict, button in (("criminal", self.criminal_button), ("innocent", self.innocent_button)):
            button.setMinimumHeight(42)
            button.setProperty("role", verdict)
            button.setVisible(can_verdict)
            button.setEnabled(can_verdict)
            button.clicked.connect(lambda checked=False, choice=verdict: self._choose(choice))
            row.addWidget(button)
        layout.addLayout(row)
        self.cancel_button = RaisedButton(UI.cancel, self, settings=self.settings)
        self.cancel_button.setProperty("role", "secondary")
        self.cancel_button.clicked.connect(self.close)
        layout.addWidget(self.cancel_button)
        if can_verdict:
            self.criminal_button.setFocus()

    def _install_shortcuts(self) -> None:
        for key, verdict in (("C", "criminal"), ("I", "innocent")):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(lambda value=verdict: self._choose(value))

    def _choose(self, verdict: str) -> None:
        if self.cell.status != "hidden" or not self._allow_verdicts:
            return
        if self.settings.get("confirm_before_verdict", False) and self._pending != verdict:
            self._pending = verdict
            self.criminal_button.setText(UI.confirm_verdict.format(verdict=UI.criminal) if verdict == "criminal" else UI.criminal)
            self.innocent_button.setText(UI.confirm_verdict.format(verdict=UI.innocent) if verdict == "innocent" else UI.innocent)
            return
        self.verdict_requested.emit(self.cell.coord, verdict)
        self.close()

    def _highlight(self) -> None:
        if self.cell.status != "hidden" and self.cell.clue:
            self.clue_selected.emit(self.cell.clue)
            self.close()

    def place(self, anchor: QWidget) -> None:
        window = anchor.window()
        bounds = QRect(window.mapToGlobal(QPoint(8, 8)), window.size()).adjusted(0, 0, -16, -16)
        self.setMaximumHeight(max(300, bounds.height()))
        self.adjustSize()
        origin = anchor.mapToGlobal(QPoint(0, 0))
        right = origin.x() + anchor.width() + 10
        self._arrow_on_left = right + self.width() <= bounds.right()
        left = right if self._arrow_on_left else origin.x() - self.width() - 10
        left = max(bounds.left(), min(left, bounds.right() - self.width()))
        top = max(bounds.top(), min(origin.y() - 20, bounds.bottom() - self.height()))
        self._arrow_y = max(28, min(self.height() - self.depth - 28, origin.y() + anchor.height() // 2 - top))
        self.move(left, top)
        self.update()

    def show_anchored(self, anchor: QWidget) -> None:
        self.place(anchor)
        self.show()
        self.raise_()
        self._fade.show(.75)
        if self.cell.status == "hidden" and self._allow_verdicts:
            self.criminal_button.setFocus()
        elif self.highlight_button.isVisible():
            self.highlight_button.setFocus()
        else:
            self.cancel_button.setFocus()

    def face_rect(self) -> QRectF:
        return super().face_rect().adjusted(self._arrow_width, 0, -self._arrow_width, 0)

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        fill, border = self.surface_colors()
        x = .5 if self._arrow_on_left else self.width() - .5
        inside = x + self._arrow_width if self._arrow_on_left else x - self._arrow_width
        arrow = QPolygonF([QPointF(inside, self._arrow_y - 8), QPointF(x, self._arrow_y),
                           QPointF(inside, self._arrow_y + 8)])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(fill))
        painter.drawPolygon(arrow)
        painter.setPen(QColor(border))
        painter.drawPolyline(arrow)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            event.accept()
        elif event.key() in (Qt.Key.Key_C, Qt.Key.Key_I):
            self._choose("criminal" if event.key() == Qt.Key.Key_C else "innocent")
            event.accept()
        else:
            super().keyPressEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:
        self._fade.finish()
        super().hideEvent(event)
        self.closed.emit()
        self.deleteLater()
