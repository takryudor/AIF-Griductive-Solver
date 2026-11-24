"""Shared solid-depth painting and native Qt controls that use it."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QPaintEvent, QPainter, QPainterPath, QPalette, QPen
from PySide6.QtWidgets import QApplication, QFrame, QPushButton, QStyle, QStyleOptionButton, QWidget

from src.gui.theme.theme import (
    BUTTON_DEPTH, DIALOG_DEPTH, ENTER_EASING, PANEL_DEPTH, PANEL_RADIUS, BUTTON_RADIUS,
    PRESS_MS, THEME, motion_duration,
)


class RaisedSurface:
    """Cache a local rounded path and translate it when drawing either layer."""

    def __init__(self, radius: float) -> None:
        self.radius = radius
        self._geometry: tuple[float, float, float, float] | None = None
        self._path = QPainterPath()
        self._edge_path = QPainterPath()

    def paint(
        self, painter: QPainter, face_rect: QRectF, *, depth: float = 0.0,
        fill: QColor | str | None = None, edge: QColor | str | None = None,
        border: QColor | str | None = None, border_width: float = 1.0,
        border_style: Qt.PenStyle = Qt.PenStyle.SolidLine,
    ) -> None:
        width, height = face_rect.width(), face_rect.height()
        inset = border_width / 2
        if width <= 2 * inset or height <= 2 * inset:
            return
        geometry = (width, height, self.radius, inset)
        if geometry != self._geometry:
            self._geometry = geometry
            radius = max(0.0, min(self.radius, width / 2 - inset, height / 2 - inset))
            self._path = QPainterPath()
            self._path.addRoundedRect(QRectF(inset, inset, width - 2 * inset, height - 2 * inset), radius, radius)
            self._edge_path = QPainterPath()
            self._edge_path.addRoundedRect(QRectF(0, 0, width, height), radius + inset, radius + inset)

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(face_rect.x(), face_rect.y())
        if depth > 0 and edge is not None:
            painter.translate(0, depth)
            painter.fillPath(self._edge_path, QColor(edge))
            painter.translate(0, -depth)
        if fill is not None:
            painter.fillPath(self._path, QColor(fill))
        if border is not None:
            painter.strokePath(self._path, QPen(QColor(border), border_width, border_style))
        painter.restore()


class RaisedPanel(QFrame):
    """A stationary solid-depth surface for panels and transient containers."""

    def __init__(
        self, parent: QWidget | None = None, flags: Qt.WindowType = Qt.WindowType.Widget, *,
        depth: int = PANEL_DEPTH, radius: float = PANEL_RADIUS,
    ) -> None:
        super().__init__(parent, flags)
        self.depth = depth
        self._surface = RaisedSurface(radius)
        self.setProperty("raisedSurface", True)

    def surface_colors(self) -> tuple[str, str]:
        if self.depth == DIALOG_DEPTH:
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
        self._surface = RaisedSurface(BUTTON_RADIUS)
        self._focus = RaisedSurface(BUTTON_RADIUS)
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
        return super().sizeHint() + QSize(0, BUTTON_DEPTH + 4)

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

    def _set_offset(self, offset: float) -> None:
        self._offset = offset
        self.update()

    def _sync_offset(self, animate: bool = True) -> None:
        self._press_animation.stop()
        if not self.isEnabled():
            self._set_offset(0.0)
            return
        latched = self.property("role") == "auto" and self.isChecked()
        offset = float(BUTTON_DEPTH - 1) if (self.isDown() or latched) else -float(self._hovered)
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

    def _colors(self) -> tuple[str, str, str, str]:
        if not self.isEnabled():
            return THEME.disabled, THEME.button_edge, THEME.border, THEME.text_faint
        role = self.property("role")
        if role == "secondary" or (role == "auto" and not self.isChecked()):
            fill = THEME.secondary_hover if self._hovered and not self.isDown() else THEME.button
            return fill, THEME.button_edge, THEME.border, THEME.text
        if role in ("criminal", "innocent"):
            fill, border, _, text = THEME.card(role)
            return fill, THEME.button_edge, border, text
        fill = THEME.primary_hover if self._hovered and not self.isDown() else THEME.accent
        return fill, THEME.accent_edge, THEME.accent_border, THEME.on_accent

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        fill, edge, border, text = self._colors()
        inset = self._face_inset
        depth = BUTTON_DEPTH - self._offset if self.isEnabled() else 0
        face = QRectF(self.rect()).adjusted(inset, inset, -inset, -BUTTON_DEPTH - inset)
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
