"""Window-bounded public character popup with optional inline confirmation."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import Qt, QPoint, QRect, Signal
from PySide6.QtGui import QColor, QHideEvent, QKeyEvent, QPainter, QPaintEvent, QPolygon, QShortcut, QKeySequence
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)
from src.gui.core.models import CellView
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME
from .face_avatar import FaceAvatar


class CharacterPopover(QFrame):
    """Emit requested verdicts; never infer a verdict or expose a hidden clue."""
    verdict_requested = Signal(str, str)
    clue_selected = Signal(object)
    closed = Signal()

    def __init__(self, cell: CellView, faces: Any, settings: Any,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.cell, self.settings = cell, settings
        self._pending: str | None = None
        self._arrow_on_left = True
        self._arrow_y = 52
        self.setObjectName("characterPopover")
        self.setMinimumWidth(300)
        self.setMaximumWidth(370)
        self.setStyleSheet(f"QFrame#characterPopover {{background:{THEME.panel};border:1px solid {THEME.border};border-radius:12px;}}")
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 5)
        color = QColor(THEME.text)
        color.setAlpha(45)
        shadow.setColor(color)
        self.setGraphicsEffect(shadow)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(10)
        self._build_identity(layout, faces)
        self._build_clue(layout)
        self._build_actions(layout)
        self._install_shortcuts()

    def _build_identity(self, layout: QVBoxLayout, faces: Any) -> None:
        avatar = FaceAvatar(faces, self.cell.face_id, self.cell.name, self.cell.status, 96, self)
        layout.addWidget(avatar, alignment=Qt.AlignmentFlag.AlignHCenter)
        coordinate = QLabel(self.cell.coord, self)
        coordinate.setAlignment(Qt.AlignmentFlag.AlignCenter)
        coordinate.setStyleSheet(f"color:{THEME.secondary};font-weight:600;")
        layout.addWidget(coordinate)
        name = QLabel(self.cell.name, self)
        name.setWordWrap(True)
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name.setStyleSheet("font-size:20px;font-weight:700;")
        layout.addWidget(name)
        profession = QLabel(self.cell.profession, self)
        profession.setAlignment(Qt.AlignmentFlag.AlignCenter)
        profession.setWordWrap(True)
        profession.setStyleSheet(f"color:{THEME.secondary};")
        layout.addWidget(profession)
        badge = {"criminal": UI.criminal_badge, "innocent": UI.innocent_badge}.get(self.cell.status, f"? {UI.unknown}")
        status = QLabel(badge, self)
        status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        _, _, background, foreground = THEME.card(self.cell.status)
        if self.cell.status == "hidden":
            background, foreground = THEME.hidden, THEME.secondary
        status.setStyleSheet(f"background:{background};color:{foreground};padding:7px;border-radius:5px;font-weight:700;")
        layout.addWidget(status)

    def _build_clue(self, layout: QVBoxLayout) -> None:
        revealed = self.cell.status != "hidden"
        text = self.cell.clue.text if revealed and self.cell.clue else UI.no_clue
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
        self.highlight_button = QPushButton(UI.highlight_clue, self)
        self.highlight_button.setVisible(revealed and self.cell.clue is not None)
        self.highlight_button.clicked.connect(self._highlight)
        layout.addWidget(self.highlight_button)
        if revealed and self.cell.support:
            support_text = f"Proved by: {', '.join(f'[{s}]' for s in self.cell.support)}"
            support_label = QLabel(support_text, self)
            support_label.setStyleSheet(f"color:{THEME.secondary};font-size:11px;font-style:italic;")
            support_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(support_label)

    def _build_actions(self, layout: QVBoxLayout) -> None:
        row = QHBoxLayout()
        self.criminal_button = QPushButton(f"!  {UI.criminal}", self)
        self.innocent_button = QPushButton(f"✓  {UI.innocent}", self)
        for verdict, button, color in (("criminal", self.criminal_button, THEME.criminal_badge),
                                       ("innocent", self.innocent_button, THEME.innocent_badge)):
            button.setMinimumHeight(42)
            button.setProperty("role", verdict)
            button.setVisible(self.cell.status == "hidden")
            button.setStyleSheet(f"background:{color};color:{THEME.panel};font-weight:700;padding:8px 10px;border-radius:6px;")
            button.clicked.connect(lambda checked=False, choice=verdict: self._choose(choice))
            row.addWidget(button)
        layout.addLayout(row)
        cancel = QPushButton(UI.cancel, self)
        cancel.setProperty("role", "secondary")
        cancel.setFlat(True)
        cancel.clicked.connect(self.close)
        layout.addWidget(cancel)
        if self.cell.status == "hidden":
            self.criminal_button.setFocus()

    def _install_shortcuts(self) -> None:
        for key, verdict in (("C", "criminal"), ("I", "innocent")):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(lambda value=verdict: self._choose(value))

    def _choose(self, verdict: str) -> None:
        if self.cell.status != "hidden":
            return
        if self.settings.get("confirm_before_verdict", False) and self._pending != verdict:
            self._pending = verdict
            self.criminal_button.setText(UI.confirm_verdict.format(verdict=UI.criminal) if verdict == "criminal" else f"!  {UI.criminal}")
            self.innocent_button.setText(UI.confirm_verdict.format(verdict=UI.innocent) if verdict == "innocent" else f"✓  {UI.innocent}")
            return
        self.verdict_requested.emit(self.cell.coord, verdict)
        self.close()

    def _highlight(self) -> None:
        if self.cell.status != "hidden" and self.cell.clue:
            self.clue_selected.emit(self.cell.clue)
            self.close()

    def show_anchored(self, anchor: QWidget) -> None:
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
        self._arrow_y = max(28, min(self.height() - 28, origin.y() + anchor.height() // 2 - top))
        self.move(left, top)
        self.show()
        self.raise_()
        if self.cell.status == "hidden":
            self.criminal_button.setFocus()
        else:
            self.highlight_button.setFocus()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(THEME.border))
        painter.setBrush(QColor(THEME.panel))
        x = 1 if self._arrow_on_left else self.width() - 2
        inside = x + 8 if self._arrow_on_left else x - 8
        painter.drawPolygon(QPolygon([QPoint(x, self._arrow_y), QPoint(inside, self._arrow_y - 8),
                                      QPoint(inside, self._arrow_y + 8)]))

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
        super().hideEvent(event)
        self.closed.emit()
        self.deleteLater()
