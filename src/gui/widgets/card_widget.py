"""Responsive painted character cards; all actions leave through Qt signals."""
from __future__ import annotations
import math
from typing import Any
from PySide6.QtCore import Qt, QRectF, QVariantAnimation, Signal, QSize
from PySide6.QtGui import QColor, QFont, QKeyEvent, QMouseEvent, QPaintEvent, QPainter, QPen
from PySide6.QtWidgets import QWidget, QSizePolicy, QLabel
from src.gui.core.models import CellView
from src.gui.core.strings import UI
from src.gui.theme.theme import THEME


class CardWidget(QWidget):
    """Render only public cell data, including privacy-safe tooltips."""
    activated = Signal(str)
    navigate = Signal(str, int, int)

    def __init__(self, cell: CellView, faces: Any, settings: Any, tier: str = "large",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cell, self.faces, self.settings, self.tier = cell, faces, settings, tier
        self.highlighted = self.owner_marked = False
        self.dev_forced: str | None = None
        self._flip = 1.0
        self._pulse = self._shake = 0.0
        self._animations: dict[str, QVariantAnimation] = {}
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setMinimumSize(0, 0)
        self.setAccessibleName(f"{cell.coord} {cell.name} {self._badge()}")
        self.card_clue = QLabel(self)
        self.card_clue.setObjectName("cardClue")
        self.card_clue.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.card_clue.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.card_clue.setWordWrap(True)
        self.apply_settings()
        if hasattr(faces, "reloaded"):
            faces.reloaded.connect(self.update)

    def sizeHint(self) -> QSize:
        return QSize(180, 210)

    def _badge(self) -> str:
        return {"criminal": UI.criminal_badge, "innocent": UI.innocent_badge}.get(
            self.cell.status, UI.hidden_badge)

    def apply_settings(self) -> None:
        text = f"{self.cell.coord} · {self.cell.name}\n{self.cell.profession}\n{self._badge()}"
        if self.cell.status != "hidden" and self.cell.clue:
            text += f"\n\n{self.cell.clue.text}"
        self.setToolTip(text if self.settings.get("tooltips", True) else "")
        if self.cell.status != "hidden":
            if self.cell.clue:
                clue_text = self.cell.clue.text
                display_text = clue_text if clue_text.startswith(self.cell.coord) else f"{self.cell.coord}: {clue_text}"
                self.card_clue.setText(display_text)
                self.card_clue.setToolTip(self.cell.clue.text if self.settings.get("tooltips", True) else "")
            else:
                self.card_clue.setText(self.cell.coord)
                self.card_clue.setToolTip("")
        else:
            self.card_clue.setText(UI.clue_hidden)
            self.card_clue.setToolTip(UI.clue_hidden if self.settings.get("tooltips", True) else "")
        color = THEME.secondary_for(self.cell.status)
        font_size = 7 if self.tier == "compact" or self.height() < 80 else (8 if self.tier == "medium" or self.height() < 130 else 9)
        self.card_clue.setStyleSheet(f"color:{color};font-size:{font_size}px;background:transparent;border:none;")
        self._update_clue_layout()
        if self.settings.get("reduced_motion", False):
            for attribute in tuple(self._animations):
                self._stop_animation(attribute)
        self.update()

    def resizeEvent(self, event: Any) -> None:
        super().resizeEvent(event)
        self._update_clue_layout()

    def _update_clue_layout(self) -> None:
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return
        if self.tier == "medium":
            face_size = max(20, min(64, h - 59, int(w * .38)))
            name_y = max(16, 17 + (face_size - 28) // 2)
            clue_y = max(17 + face_size, name_y + 26) + 2
            badge_height = 19
        else:
            compact = self.tier == "compact"
            face_size = max(17, min(44 if compact else 96, h - (44 if compact else 108), w - 25))
            name_y = (6 if compact else 12) + face_size + (1 if compact else 2)
            clue_y = name_y + (12 if compact else 34) + 2
            badge_height = 15 if compact else 21
        clue_h = h - badge_height - 10 - clue_y
        self.card_clue.setVisible(clue_h >= 10)
        self.card_clue.setGeometry(8, clue_y, max(1, w - 16), max(1, clue_h))

    def update_cell(self, cell: CellView) -> None:
        revealed = self.cell.status == "hidden" and cell.status != "hidden"
        self.cell = cell
        self.setAccessibleName(f"{cell.coord} {cell.name} {self._badge()}")
        self.apply_settings()
        if revealed:
            self._animate("_flip", int(self.settings.get("animation_ms", 250)))
        self.update()

    def set_highlighted(self, highlighted: bool) -> None:
        self.highlighted = highlighted
        self.update()

    def set_owner(self, owner: bool) -> None:
        self.owner_marked = owner
        self.update()

    def set_dev_forced(self, status: str | None) -> None:
        if self.dev_forced != status:
            self.dev_forced = status
            self.update()

    def pulse(self) -> None:
        self._animate("_pulse", max(400, int(self.settings.get("animation_ms", 250)) * 3))

    def shake(self) -> None:
        self._animate("_shake", int(self.settings.get("animation_ms", 250)))

    def clear_pulse(self) -> None:
        self._stop_animation("_pulse")

    def _stop_animation(self, attribute: str) -> None:
        animation = self._animations.pop(attribute, None)
        if animation:
            animation.stop()
            animation.deleteLater()
        setattr(self, attribute, 1.0 if attribute == "_flip" else 0.0)
        self.update()

    def _animate(self, attribute: str, duration: int) -> None:
        if self.settings.get("reduced_motion", False) or duration <= 0:
            return
        previous = self._animations.pop(attribute, None)
        if previous:
            previous.stop()
            previous.deleteLater()
        animation = QVariantAnimation(self)
        animation.setDuration(duration)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.valueChanged.connect(lambda value: self._animation_frame(attribute, value))
        animation.finished.connect(lambda: self._animation_done(attribute, animation))
        self._animations[attribute] = animation
        animation.start()

    def _animation_frame(self, attribute: str, value: float) -> None:
        setattr(self, attribute, value)
        self.update()

    def _animation_done(self, attribute: str, animation: QVariantAnimation) -> None:
        setattr(self, attribute, 1.0 if attribute == "_flip" else 0.0)
        self._animations.pop(attribute, None)
        animation.deleteLater()
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(math.sin(self._shake * math.pi * 6) * (1 - self._shake) * 5, 0)
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(max(.04, abs(math.cos(self._flip * math.pi))), 1)
        painter.translate(-self.width() / 2, -self.height() / 2)
        background, border, _, _ = THEME.card(self.cell.status)
        width = 4 if self.highlighted else 1.3
        border = THEME.highlight if self.highlighted else border
        rect = QRectF(3, 3, self.width() - 6, self.height() - 6)
        if self.highlighted:
            glow = QColor(THEME.glow)
            glow.setAlpha(110)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(glow, 8))
            painter.drawRoundedRect(rect, 10, 10)
        painter.setBrush(QColor(background))
        painter.setPen(QPen(QColor(border), width))
        painter.drawRoundedRect(rect, 10 if self.tier != "compact" else 7, 10)
        self._paint_content(painter)
        self._paint_markers(painter, rect)

    def _font(self, points: float, bold: bool = False) -> QFont:
        font = QFont(self.font())
        scale = {"small": .9, "large": 1.12}.get(self.settings.get("font_scale", "normal"), 1.0)
        font.setPointSizeF(max(6.0, points * scale))
        font.setBold(bold)
        return font

    def _text(self, painter: QPainter, text: str, rect: QRectF, points: float,
              bold: bool = False, color: str | None = None, center: bool = True) -> None:
        painter.setFont(self._font(points, bold))
        painter.setPen(QColor(color if color is not None else THEME.text))
        text = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(rect.width()))
        alignment = Qt.AlignmentFlag.AlignVCenter
        alignment |= Qt.AlignmentFlag.AlignHCenter if center else Qt.AlignmentFlag.AlignLeft
        painter.drawText(rect, alignment, text)

    def _paint_content(self, painter: QPainter) -> None:
        width, height = self.width(), self.height()
        compact = self.tier == "compact"
        if self.tier == "medium":
            self._paint_medium(painter)
            return
        badge_height = 15 if compact else 21
        top = 6 if compact else 12
        reserved = 44 if compact else 108
        face_size = max(17, min(44 if compact else 96, height - reserved, width - 25))
        face_x = (width - face_size) // 2
        painter.drawPixmap(face_x, top, self.faces.pixmap(
            self.cell.face_id, self.cell.name, face_size, self.cell.status))
        coord_width = min(30, width * .35)
        self._text(painter, self.cell.coord, QRectF(9, 6, coord_width, 14),
                   7 if compact else 8.5, True, THEME.secondary_for(self.cell.status), False)
        name_y = top + face_size + (1 if compact else 2)
        self._text(painter, self.cell.name, QRectF(7, name_y, width - 14, 12 if compact else 18),
                   7.3 if compact else 10.5, True)
        if not compact:
            self._text(painter, self.cell.profession, QRectF(8, name_y + 18, width - 16, 16),
                       8, color=THEME.secondary_for(self.cell.status))
        self._paint_badge(painter, badge_height)
        if compact and self.cell.clue and self.cell.status != "hidden":
            self._text(painter, "≡", QRectF(width - 18, 5, 12, 13), 9, True, THEME.primary)

    def _paint_medium(self, painter: QPainter) -> None:
        width, height = self.width(), self.height()
        face_size = max(20, min(64, height - 59, int(width * .38)))
        painter.drawPixmap(9, 17, self.faces.pixmap(
            self.cell.face_id, self.cell.name, face_size, self.cell.status))
        self._text(painter, self.cell.coord, QRectF(9, 4, 30, 13), 7.3, True, THEME.secondary_for(self.cell.status), False)
        left = face_size + 17
        name_y = max(16, 17 + (face_size - 28) // 2)
        self._text(painter, self.cell.name, QRectF(left, name_y, width - left - 7, 15),
                   8.2 if height < 110 else 9.5, True, center=False)
        self._text(painter, self.cell.profession, QRectF(left, name_y + 15, width - left - 7, 11),
                   6.7 if height < 110 else 7.3, color=THEME.secondary_for(self.cell.status), center=False)
        self._paint_badge(painter, 19)

    def _paint_badge(self, painter: QPainter, height: int) -> None:
        _, _, background, foreground = THEME.card(self.cell.status)
        if self.cell.status == "hidden":
            background, foreground = THEME.hidden, THEME.secondary_for(self.cell.status)
        margin = 6 if self.tier == "compact" else 10
        rect = QRectF(margin, self.height() - height - 7, self.width() - margin * 2, height)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(background))
        painter.drawRoundedRect(rect, 4, 4)
        size = 6.1 if self.tier == "compact" else (7 if self.width() < 115 else 8)
        self._text(painter, self._badge(), rect.adjusted(1, 0, -1, 0), size, True, foreground)

    def _paint_markers(self, painter: QPainter, rect: QRectF) -> None:
        if self.dev_forced and self.cell.status == "hidden":
            dev_col = THEME.criminal_border if self.dev_forced == "criminal" else THEME.innocent_border
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(dev_col), 2, Qt.PenStyle.DashLine))
            painter.drawRoundedRect(rect.adjusted(2, 2, -2, -2), 8, 8)
            tag_text = "[C]" if self.dev_forced == "criminal" else "[I]"
            tag_w = 24
            tag_rect = QRectF(self.width() - tag_w - 6, 6, tag_w, 14)
            painter.setBrush(QColor(dev_col))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(tag_rect, 3, 3)
            painter.setFont(self._font(6.5, bold=True))
            painter.setPen(QColor("#ffffff"))
            painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, tag_text)
        if self.owner_marked:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(THEME.owner))
            painter.drawEllipse(QRectF(self.width() - 15, self.height() - 15, 8, 8))
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(THEME.focus), 2, Qt.PenStyle.DashLine))
            painter.drawRoundedRect(rect.adjusted(4, 4, -4, -4), 7, 7)
        if self._pulse:
            color = QColor(THEME.hint)
            color.setAlphaF(max(0.0, math.sin(self._pulse * math.pi)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(color, 4))
            painter.drawRoundedRect(rect.adjusted(2, 2, -2, -2), 9, 9)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.activated.emit(self.cell.coord)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        directions = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
                      Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}
        if event.key() in directions:
            self.navigate.emit(self.cell.coord, *directions[event.key()])
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activated.emit(self.cell.coord)
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    def focusInEvent(self, event: Any) -> None:
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event: Any) -> None:
        super().focusOutEvent(event)
        self.update()
