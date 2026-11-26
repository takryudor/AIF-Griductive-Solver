"""Shared solid-depth painting and native Qt controls that use it."""
from __future__ import annotations

from typing import Any, Literal

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QPaintEvent, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QApplication, QFrame, QPushButton, QStyle, QStyleOptionButton, QWidget

from src.gui.theme.theme import (
    ENTER_EASING, PRESS_MS, THEME, motion_duration,
)


class RaisedSurface:
    """Cache a local rounded path and translate it when drawing either layer."""

    def __init__(
        self, kind: Literal["card", "panel", "input", "button"] = "panel", *, radius_offset: int = 0,
    ) -> None:
        self._kind = kind
        self._radius_offset = radius_offset
        self._geometry: tuple[float, float, float, float] | None = None
        self._path = QPainterPath()
        self._edge_path = QPainterPath()

    @property
    def radius(self) -> float:
        return max(0, getattr(THEME.geometry, f"{self._kind}_radius") + self._radius_offset)

    def paint(
        self, painter: QPainter, face_rect: QRectF, *, depth: float = 0.0,
        fill: QColor | str | None = None, edge: QColor | str | None = None,
        border: QColor | str | None = None, border_width: float | None = None,
        border_style: Qt.PenStyle | None = None,
    ) -> None:
        geometry_tokens = THEME.geometry
        if border_width is None:
            border_width = geometry_tokens.border_width
        radius = self.radius
        width, height = face_rect.width(), face_rect.height()
        inset = border_width / 2
        if width <= 2 * inset or height <= 2 * inset:
            return
        geometry = (width, height, radius, inset)
        if geometry != self._geometry:
            self._geometry = geometry
            radius = max(0.0, min(radius, width / 2 - inset, height / 2 - inset))
            self._path = QPainterPath()
            self._path.addRoundedRect(QRectF(inset, inset, width - 2 * inset, height - 2 * inset), radius, radius)
            self._edge_path = QPainterPath()
            self._edge_path.addRoundedRect(QRectF(0, 0, width, height), radius + inset, radius + inset)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(face_rect.x(), face_rect.y())
        if depth > 0 and edge is not None and geometry_tokens.panel_depth:
            painter.translate(0, depth)
            painter.fillPath(self._edge_path, QColor(edge))
            painter.translate(0, -depth)
        if fill is not None:
            painter.fillPath(self._path, QColor(fill))
        if border is not None:
            painter.strokePath(self._path, QPen(QColor(border), border_width, border_style or geometry_tokens.border_style))
        painter.restore()


class RaisedPanel(QFrame):
    """A stationary solid-depth surface for panels and transient containers."""

    def __init__(
        self, parent: QWidget | None = None, flags: Qt.WindowType = Qt.WindowType.Widget, *,
        level: Literal["panel", "dialog", "flat"] = "panel", kind: Literal["panel", "input"] = "panel",
    ) -> None:
        super().__init__(parent, flags)
        self._level = level
        self._surface = RaisedSurface(kind)
        self._face_margins: tuple[int, int, int, int] | None = None
        self.setProperty("raisedSurface", True)

    @property
    def depth(self) -> int:
        if self._level == "flat":
            return 0
        return getattr(THEME.geometry, f"{self._level}_depth")

    def set_face_margins(self, left: int, top: int, right: int, bottom: int) -> None:
        self._face_margins = left, top, right, bottom
        self._sync_margins()

    def _sync_margins(self) -> None:
        if self._face_margins is not None:
            left, top, right, bottom = self._face_margins
            self.layout().setContentsMargins(left, top, right, bottom + self.depth)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange:
            self._sync_margins()

    def surface_colors(self) -> tuple[str, str]:
        if self._level == "dialog":
            return THEME.surface_raised, THEME.text_faint
        return THEME.surface, THEME.border

    def face_rect(self) -> QRectF:
        return QRectF(self.rect()).adjusted(0, 0, 0, -self.depth)

    def paintEvent(self, event: QPaintEvent) -> None:
        fill, border = self.surface_colors()
        painter = QPainter(self)
        self._surface.paint(
            painter, self.face_rect(),
            depth=self.depth, fill=fill, edge=THEME.panel_edge, border=border,
        )


class RaisedButton(QPushButton):
    """Paint the tactile face while Qt handles activation, labels and shortcuts."""

    _face_inset = 4
    _focus_outset = 3  # A one-pixel stroke with two clear pixels next to the face.
    _keyboard_focus_reasons = (
        Qt.FocusReason.TabFocusReason,
        Qt.FocusReason.BacktabFocusReason,
        Qt.FocusReason.ShortcutFocusReason,
    )

    def __init__(self, text: str, parent: QWidget | None = None, *, settings: Any = None) -> None:
        super().__init__(text, parent)
        self.setProperty("raisedButton", True)
        self._settings = settings
        self._surface = RaisedSurface("button")
        self._focus = RaisedSurface("button")
        self._offset = 0.0
        self._hovered = False
        self._keyboard_focus = False
        self._press_animation = QVariantAnimation(self)
        self._press_animation.setEasingCurve(ENTER_EASING)
        self._press_animation.valueChanged.connect(self._set_offset)
        self.pressed.connect(self._sync_offset)
        self.released.connect(self._sync_offset)
        self.toggled.connect(lambda checked: self._sync_offset())

    def sizeHint(self) -> QSize:
        return super().sizeHint() + QSize(0, THEME.geometry.button_depth + 4)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._hovered = True
        if not self.isDown():
            self._sync_offset()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._hovered = False
        if not self.isDown():
            self._sync_offset()

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self._keyboard_focus = event.reason() in self._keyboard_focus_reasons
        self.update()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        if self._keyboard_focus:
            self._keyboard_focus = False
            self.update()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._hovered = False
        self._keyboard_focus = False
        self._press_animation.stop()
        self._set_offset(0.0)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.Type.EnabledChange, QEvent.Type.StyleChange):
            self._sync_offset(animate=False)
            self.updateGeometry()

    def _set_offset(self, offset: float) -> None:
        self._offset = offset
        self.update()

    def _sync_offset(self, animate: bool = True) -> None:
        self._press_animation.stop()
        depth = THEME.geometry.button_depth
        if not self.isEnabled() or not depth:
            self._set_offset(0.0)
            return
        latched = self.property("role") == "auto" and self.isChecked()
        offset = float(depth - 1) if (self.isDown() or latched) else -float(self._hovered)
        settings = self._settings
        if settings is None:
            settings = getattr(self.window(), "preferences", None)
        duration = motion_duration(settings, PRESS_MS) if animate and not self.isDown() else 0
        if duration and self._offset != offset:
            self._press_animation.setDuration(duration)
            self._press_animation.setStartValue(self._offset)
            self._press_animation.setEndValue(offset)
            self._press_animation.start()
        else:
            self._set_offset(offset)

    def _colors(self) -> tuple[str | QColor, str, str | QColor, str]:
        if not self.isEnabled():
            return THEME.disabled, THEME.button_edge, THEME.border, THEME.text_faint
        role = self.property("role")
        noir = THEME.surface_style == "noir"
        down = self.isDown()
        hover = self._hovered and not down
        if role == "secondary" or (role == "auto" and not self.isChecked()):
            fill = THEME.secondary_pressed if noir and down else THEME.secondary_hover if hover else THEME.button
            border = THEME.text_faint if noir and hover else THEME.border
            return fill, THEME.button_edge, border, THEME.text
        if role in ("criminal", "innocent", "hint"):
            if role == "hint":
                fill, border, text = THEME.not_provable, THEME.hint, THEME.text
            else:
                fill, border, _, text = THEME.card(role)
            if noir:
                color = QColor(fill)
                if down:
                    fill = color.darker(120)
                elif hover:
                    fill = color.lighter(120)
                    border = QColor(border).lighter(120)
            return fill, THEME.button_edge, border, text
        fill = THEME.primary_pressed if noir and down else THEME.primary_hover if hover else THEME.accent
        border = THEME.on_accent if noir and down else THEME.accent_border
        return fill, THEME.accent_edge, border, THEME.on_accent

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        fill, edge, border, text = self._colors()
        inset = self._face_inset
        base_depth = THEME.geometry.button_depth
        depth = base_depth - self._offset if self.isEnabled() else 0
        face = QRectF(self.rect()).adjusted(inset, inset, -inset, -base_depth - inset)
        face.translate(0, self._offset)
        self._surface.paint(painter, face, depth=depth, fill=fill, edge=edge, border=border)
        if self.hasFocus() and self._keyboard_focus and self.isEnabled():
            outset = self._focus_outset
            # Keep the bottom of the ring clear of the solid edge.
            ring = face.adjusted(-outset, -outset, outset, depth + outset)
            self._focus.paint(painter, ring, border=THEME.focus)

        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.rect = face.toRect()
        option.state &= ~QStyle.StateFlag.State_Sunken
        option.palette.setColor(QPalette.ColorRole.ButtonText, QColor(text))
        # Passing no widget avoids QSS replacing our role colors for the label.
        QApplication.style().drawControl(QStyle.ControlElement.CE_PushButtonLabel, option, painter)
