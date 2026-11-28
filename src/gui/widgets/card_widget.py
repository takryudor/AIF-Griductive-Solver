"""Responsive painted character cards; all actions leave through Qt signals."""
from __future__ import annotations

import math
from functools import cache, lru_cache
from typing import Any

from PySide6.QtCore import Qt, QRectF, QVariantAnimation, Signal, QSize
from PySide6.QtGui import (
    QColor, QEnterEvent, QFont, QFontMetrics, QKeyEvent, QMouseEvent, QPaintEvent,
    QPainter, QPainterPath, QPen, QResizeEvent, QTextLayout, QTextOption,
)
from PySide6.QtWidgets import QWidget, QSizePolicy

from src.gui.core.models import CellView
from src.gui.core.clue_text import clue_text
from src.gui.core.strings import UI
from src.gui.theme.theme import (
    BODY_TEXT, ENTER_EASING, FLIP_EASING, FLIP_MS, META_TEXT, MIN_TEXT,
    NORMAL_MS, PRESS_MS, SECTION_TEXT, SPACING, THEME, font_family, motion_duration, ui_font,
)
from .raised_surface import RaisedSurface



@lru_cache(maxsize=128)
def _badge_font(label: str, size: int, width: int, family: str) -> QFont:
    font = ui_font("mono", size, False)
    if QFontMetrics(font).horizontalAdvance(label) <= width:
        return font
    font = QFont(font)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.0)
    while QFontMetrics(font).horizontalAdvance(label) > width and font.pixelSize() > 1:
        font.setPixelSize(font.pixelSize() - 1)
    return font


@cache
def _status_icon(status: str) -> QPainterPath:
    path = QPainterPath()
    if status == "criminal":
        path.moveTo(5, 0)
        path.lineTo(10, 5)
        path.lineTo(5, 10)
        path.lineTo(0, 5)
        path.closeSubpath()
        path.moveTo(5, 2.7)
        path.lineTo(5, 5.5)
        path.moveTo(5, 7.3)
        path.lineTo(5, 7.5)
    else:
        path.moveTo(0.5, 5)
        path.lineTo(3.7, 8)
        path.lineTo(9.5, 2)
    return path


@lru_cache(maxsize=128)
def _dossier_corners(width: float, height: float) -> QPainterPath:
    """Corner marks remain visible in grayscale and turn with the face."""
    inset = 2.5
    tick = min(6.0, (width - 2 * inset) / 4, (height - 2 * inset) / 4)
    path = QPainterPath()
    if tick > 0:
        for x, dx in ((inset, tick), (width - inset, -tick)):
            for y, dy in ((inset, tick), (height - inset, -tick)):
                path.moveTo(x + dx, y)
                path.lineTo(x, y)
                path.lineTo(x, y + dy)
    return path


class CardWidget(QWidget):
    """Render only public cell data, including privacy-safe tooltips."""

    activated = Signal(str)
    navigate = Signal(str, int, int)

    def __init__(self, cell: CellView, faces: Any, settings: Any, tier: str = "large",
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cell, self.faces, self.settings, self.tier = cell, faces, settings, tier
        self.highlighted = self.owner_marked = self._hovered = False
        self._dimmed = False
        self._interactive = True
        self.highlight_regions: tuple[int, ...] = ()
        self._flip_from: CellView | None = None
        self._flip = 1.0
        self._pulse = self._shake = self._press = 0.0
        self._animations: dict[str, QVariantAnimation] = {}
        self._surface = RaisedSurface("card")
        self._highlight_outline = RaisedSurface("card")
        self._focus_outline = RaisedSurface("card", radius_offset=3)
        self._comparison_outline = RaisedSurface("card", radius_offset=-SPACING[0])
        self._hint_outline = RaisedSurface("card", radius_offset=-2)
        self._motion_duration = motion_duration(settings, FLIP_MS)
        self._theme = THEME.current
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._sync_cursor()
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.setMinimumSize(0, 0)
        self.apply_settings()
        if hasattr(faces, "reloaded"):
            faces.reloaded.connect(self.update)

    def sizeHint(self) -> QSize:
        return QSize(180, 210)

    @property
    def _visible_cell(self) -> CellView:
        if self._flip_from is not None and self._flip < 0.5:
            return self._flip_from
        return self.cell

    def _sync_description(self) -> None:
        cell = self._visible_cell
        badge = {"criminal": UI.criminal_badge, "innocent": UI.innocent_badge}.get(
            cell.status, UI.hidden_badge)
        self.setAccessibleName(f"{cell.coord} {cell.name} {badge}")
        text = f"{cell.coord} · {cell.name}\n{UI.profession(cell.profession)}\n{badge}"
        if cell.status != "hidden" and cell.clue:
            text += f"\n\n{clue_text(cell.clue)}"
        self.setToolTip(text if self.settings.get("tooltips", True) else "")

    def apply_settings(self) -> None:
        duration = motion_duration(self.settings, FLIP_MS)
        if self._theme is not THEME.current or self._motion_duration != duration:
            self.cancel_animations()
            self._theme = THEME.current
            self._motion_duration = duration
        self._sync_description()
        self.update()

    def _sync_cursor(self) -> None:
        clickable = self.cell.status != "hidden" or self._interactive
        self.setCursor(Qt.CursorShape.PointingHandCursor if clickable else Qt.CursorShape.ArrowCursor)

    def set_interactive(self, interactive: bool) -> None:
        if self._interactive == interactive:
            return
        self._interactive = interactive
        if not interactive and self.cell.status == "hidden":
            self._stop_animation("_press")
            self._press = 0.0
        self._sync_cursor()
        self.update()

    def update_cell(self, cell: CellView) -> None:
        if self.cell == cell:
            return
        previous = self.cell
        self.cancel_animations()
        self.cell = cell
        duration = motion_duration(self.settings, FLIP_MS)
        if previous.status == "hidden" and cell.status != "hidden" and duration:
            self._flip_from = previous
            self._animate("_flip", duration)
        self._sync_cursor()
        self._sync_description()
        self.update()

    def set_highlighted(self, highlighted: bool, regions: tuple[int, ...] = ()) -> None:
        if (self.highlighted, self.highlight_regions) != (highlighted, regions):
            self.highlighted, self.highlight_regions = highlighted, regions
            self.update()

    def set_owner(self, owner: bool) -> None:
        if self.owner_marked != owner:
            self.owner_marked = owner
            self.update()

    def set_dimmed(self, dimmed: bool) -> None:
        if self._dimmed != dimmed:
            self._dimmed = dimmed
            self.update()

    def pulse(self) -> None:
        self._animate("_pulse", motion_duration(self.settings, NORMAL_MS))

    def shake(self) -> None:
        self._animate("_shake", motion_duration(self.settings, NORMAL_MS))

    def clear_pulse(self) -> None:
        self._stop_animation("_pulse")

    def cancel_animations(self) -> None:
        for attribute in tuple(self._animations):
            self._stop_animation(attribute)
        if self._press:
            self._press = 0.0
            self.update()

    def _stop_animation(self, attribute: str) -> None:
        animation = self._animations.pop(attribute, None)
        if animation is not None:
            animation.stop()
            animation.valueChanged.disconnect()
            animation.finished.disconnect()
            animation.deleteLater()
        if attribute == "_flip":
            self._flip = 1.0
            self._flip_from = None
            self._sync_description()
        elif attribute != "_press":
            setattr(self, attribute, 0.0)
        self.update()

    def _animate(self, attribute: str, duration: int, *, start: float = 0.0, end: float = 1.0) -> None:
        if attribute in self._animations or not duration:
            self._stop_animation(attribute)
        if not duration:
            if attribute == "_press":
                self._animation_frame(attribute, end)
            return
        animation = QVariantAnimation(self)
        animation.setDuration(duration)
        animation.setEasingCurve(FLIP_EASING if attribute == "_flip" else ENTER_EASING)
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.valueChanged.connect(lambda value: self._animation_frame(attribute, value))
        animation.finished.connect(lambda: self._stop_animation(attribute))
        self._animations[attribute] = animation
        self._animation_frame(attribute, start)
        animation.start()

    def _animation_frame(self, attribute: str, value: float) -> None:
        previous = self._visible_cell
        setattr(self, attribute, value)
        if previous is not self._visible_cell:
            self._sync_description()
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        flip_width = abs(1.0 - 2.0 * self._flip)
        cell = self._visible_cell
        card_depth = THEME.geometry.card_depth
        hidden = cell.status == "hidden"
        can_act = self.isEnabled() and self._interactive
        raised = hidden and can_act and card_depth > 0
        dossier = hidden and THEME.surface_style == "noir"
        short = self.height() < 92
        top = (4 if raised else 3) if short else 6
        bottom = 8 if raised else (3 if short else 6)
        rect = QRectF(self.rect()).adjusted(6, top, -6, -bottom)
        if flip_width == 0 or rect.isEmpty():
            return
        pulse = math.sin(self._pulse * math.pi)
        pulse_scale = 1.0 - 0.035 * pulse
        shake = math.sin(self._shake * math.tau * 3) * (1 - self._shake) * 4

        painter = QPainter(self)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        center = rect.center()
        painter.translate(center.x() + shake, center.y())
        painter.scale(flip_width * pulse_scale, pulse_scale)
        painter.translate(-center)

        depth = 0.0
        if raised:
            lift = -1 if self._hovered else 0
            offset = lift + (card_depth - 1 - lift) * self._press
            # The base settles as the hidden side turns edge-on, before swapping faces.
            taper = flip_width ** 2 * (3 - 2 * flip_width)
            rect.translate(0, offset * taper)
            depth = (card_depth - offset) * taper
        background, border, _, foreground = THEME.card(cell.status)
        if dossier and can_act:
            if self._press:
                background = THEME.hidden_pressed
            if self._hovered:
                border = THEME.focus
        edge = QColor(THEME.card_hidden_edge).darker(170) if self._dimmed else THEME.card_hidden_edge
        self._surface.paint(painter, rect, depth=depth, fill=background, edge=edge, border=border)
        if dossier:
            self._paint_dossier_corners(painter, rect)
        self._paint_content(painter, rect, cell, foreground)
        if self._dimmed:
            shade = QColor(Qt.GlobalColor.black)
            shade.setAlphaF(0.42)
            self._surface.paint(painter, rect, fill=shade, border=shade)
        self._paint_markers(painter, rect, pulse, depth)

    def _paint_dossier_corners(self, painter: QPainter, rect: QRectF) -> None:
        painter.save()
        painter.translate(rect.topLeft())
        painter.strokePath(_dossier_corners(rect.width(), rect.height()), QPen(QColor(THEME.hidden_border), 1))
        painter.restore()

    def _font(self, role: str, size: int, bold: bool = False) -> QFont:
        scale = {"small": .9, "large": 1.12}.get(self.settings.get("font_scale", "normal"), 1.0)
        return ui_font(role, round(size * scale), bold)

    def _text(self, painter: QPainter, content: str, rect: QRectF, font: QFont,
              color: str, align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignHCenter) -> None:
        if rect.isEmpty():
            return
        painter.setFont(font)
        painter.setPen(QColor(color))
        text = QFontMetrics(font).elidedText(content, Qt.TextElideMode.ElideRight, int(rect.width()))
        painter.drawText(rect, align | Qt.AlignmentFlag.AlignVCenter, text)

    def _paint_content(self, painter: QPainter, rect: QRectF, cell: CellView, foreground: str) -> None:
        gap, padding = SPACING[:2]
        short = self.height() < 92
        compact = self.tier == "compact" or rect.width() < 112 or rect.height() < 110
        hidden = cell.status == "hidden"
        inset = 2 if short else (gap if compact else padding)
        bounds = rect.adjusted(inset, inset, -inset, -inset)
        if bounds.isEmpty():
            return
        painter.save()
        painter.setClipRect(bounds)
        mono = self._font("mono", MIN_TEXT if compact else META_TEXT)
        name_size = META_TEXT if short else (BODY_TEXT if compact or not hidden else SECTION_TEXT)
        name_font = self._font("sans", name_size, bold=True)
        row_padding = 0 if short else 1
        meta_height = QFontMetrics(mono).height() + row_padding
        name_height = QFontMetrics(name_font).height() + row_padding
        meta = THEME.text_faint if hidden else foreground
        coord = QRectF(bounds.left(), bounds.top(), bounds.width(), meta_height)
        self._text(painter, cell.coord, coord, mono, meta, Qt.AlignmentFlag.AlignLeft)
        if hidden:
            name_top = bounds.bottom() - name_height - meta_height
            # On short cards the top-left coordinate leaves space beside it for the portrait.
            face_top = bounds.top() if short else coord.bottom() + gap
            face_size = int(min(100, bounds.width() * .66, name_top - face_top - gap))
            if face_size > 0:
                x = bounds.center().x() - face_size / 2
                y = face_top + (name_top - gap - face_top - face_size) / 2
                painter.drawPixmap(round(x), round(y), self.faces.pixmap(
                    cell.face_id, cell.name, face_size, cell.status))
            name = QRectF(bounds.left(), name_top, bounds.width(), name_height)
            self._paint_identity(painter, cell, name, name_font, mono, meta_height, THEME.text, meta)
        else:
            label_left = coord.left() + QFontMetrics(mono).horizontalAdvance(cell.coord) + gap
            label = QRectF(label_left, coord.top(), coord.right() - label_left, meta_height)
            self._paint_status(painter, cell.status, label, mono.pixelSize(), meta)

            row_gap = 0 if short else gap
            header_top = coord.bottom() + row_gap
            face_size = int(min(58, bounds.width() * .25, bounds.height() * .29))
            header_height = max(face_size, name_height + meta_height)
            if face_size > 0:
                painter.drawPixmap(round(bounds.left()), round(header_top + (header_height - face_size) / 2),
                                   self.faces.pixmap(cell.face_id, cell.name, face_size, cell.status))
            name_left = bounds.left() + face_size + gap
            name_top = header_top + (header_height - name_height - meta_height) / 2
            name = QRectF(name_left, name_top, bounds.right() - name_left, name_height)
            self._paint_identity(painter, cell, name, name_font, mono, meta_height, foreground, meta,
                                 Qt.AlignmentFlag.AlignLeft)
            clue_top = header_top + header_height + row_gap
            clue_bounds = QRectF(bounds.left(), clue_top, bounds.width(), bounds.bottom() - clue_top)
            if cell.clue:
                self._paint_clue(painter, clue_text(cell.clue), clue_bounds, foreground, compact)
        painter.restore()

    def _paint_status(self, painter: QPainter, status: str, rect: QRectF, font_size: int, color: str) -> None:
        icon_size = 10
        gap = SPACING[0]
        text_width = int(rect.width()) - icon_size - gap - 1
        if text_width <= 0:
            return
        label = getattr(UI, status, status).upper()
        font = _badge_font(label, font_size, text_width, font_family("mono"))
        left = rect.right() - QFontMetrics(font).horizontalAdvance(label)
        painter.setFont(font)
        painter.setPen(QColor(color))
        painter.drawText(rect, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, label)

        painter.save()
        painter.translate(left - gap - icon_size, rect.center().y() - icon_size / 2)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(color), 1.25, Qt.PenStyle.SolidLine,
                           Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(_status_icon(status))
        painter.restore()

    def _paint_identity(self, painter: QPainter, cell: CellView, name: QRectF, name_font: QFont,
                        mono: QFont, meta_height: int, color: str, meta: str,
                        align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignHCenter) -> None:
        occupation = QRectF(name.left(), name.bottom(), name.width(), meta_height)
        self._text(painter, cell.name, name, name_font, color, align)
        self._text(painter, UI.profession(cell.profession).upper(), occupation, mono, meta, align)

    def _paint_clue(self, painter: QPainter, text: str, rect: QRectF, color: str, compact: bool) -> None:
        if not text or rect.width() <= 0 or rect.height() <= 0:
            return
        font = self._font("sans", MIN_TEXT if compact else BODY_TEXT)
        line_height = QFontMetrics(font).height()
        if rect.height() < line_height:
            font = QFont(ui_font("sans", MIN_TEXT, False))
            line_height = QFontMetrics(font).height()
            while rect.height() < line_height and font.pixelSize() > 7:
                font.setPixelSize(font.pixelSize() - 1)
                line_height = QFontMetrics(font).height()
        line_count = max(1, int(rect.height() // line_height)) if line_height > 0 else 1
        if line_count == 1 and line_height > rect.height():
            line_height = rect.height()

        text = " ".join(text.split())
        layout = QTextLayout(text, font)
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option)
        layout.beginLayout()
        lines = []
        for index in range(line_count):
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(rect.width())
            start = line.textStart()
            if index == line_count - 1:
                lines.append(text[start:])
            else:
                lines.append(text[start:start + line.textLength()].strip())
        layout.endLayout()

        y = rect.center().y() - len(lines) * line_height / 2
        for line in lines:
            self._text(painter, line, QRectF(rect.left(), y, rect.width(), line_height), font, color)
            y += line_height

    def _paint_markers(self, painter: QPainter, rect: QRectF, pulse: float, depth: float = 0.0) -> None:
        gap = SPACING[0]
        if self.highlighted and not self.highlight_regions:
            self._highlight_outline.paint(painter, rect, border=THEME.highlight, border_width=2)
        for layer, region in enumerate(self.highlight_regions):
            style = Qt.PenStyle.SolidLine if region == 0 else Qt.PenStyle.DashLine
            inset = layer * gap
            bounds = rect.adjusted(inset, inset, -inset, -inset)
            surface = self._comparison_outline if layer else self._highlight_outline
            surface.paint(painter, bounds, border=THEME.compare_colors[region],
                          border_width=2, border_style=style)
        if pulse > 0.1:
            inset = 2 + gap * len(self.highlight_regions)
            bounds = rect.adjusted(inset, inset, -inset, -inset)
            self._hint_outline.paint(painter, bounds, border=THEME.hint, border_width=2)
        if self.hasFocus():
            bounds = rect.adjusted(-3, -3, 3, depth + 3)
            self._focus_outline.paint(painter, bounds, border=THEME.focus, border_width=1.5)
        if self.owner_marked:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(THEME.owner))
            painter.drawEllipse(QRectF(rect.right() - 2.5, rect.bottom() - THEME.geometry.card_radius - 5, 5, 5))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.cancel_animations()

    def enterEvent(self, event: QEnterEvent) -> None:
        super().enterEvent(event)
        self._hovered = True
        self.update()

    def leaveEvent(self, event: Any) -> None:
        super().leaveEvent(event)
        self._hovered = False
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.cell.status == "hidden" and self._interactive:
            self._animate("_press", motion_duration(self.settings, PRESS_MS), start=self._press)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and (self._press or "_press" in self._animations):
            self._animate("_press", motion_duration(self.settings, PRESS_MS), start=self._press, end=0.0)
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            if self.cell.status == "hidden" and not self._interactive:
                event.accept()
                return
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
            if self.cell.status != "hidden" or self._interactive:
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
