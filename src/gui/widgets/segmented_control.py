"""Tactile toggle switches and segmented controls for Settings."""
from __future__ import annotations

from math import pi, sin
from typing import Any

from PySide6.QtCore import QEasingCurve, QRectF, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPaintEvent, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QFrame, QHBoxLayout, QSizePolicy, QWidget

from src.gui.theme.theme import (
    FAST_MS, SPACING, THEME, motion_duration,
)


class ToggleSwitch(QAbstractButton):
    """Accessible toggle switch with optional inline label."""

    _keyboard_focus_reasons = (
        Qt.FocusReason.TabFocusReason,
        Qt.FocusReason.BacktabFocusReason,
        Qt.FocusReason.ShortcutFocusReason,
    )

    def __init__(self, text: str = "", parent: QWidget | None = None, *, settings: Any = None) -> None:
        super().__init__(parent)
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._settings = settings
        self._pos = 0.0
        self._keyboard_focus = False
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim.valueChanged.connect(self._set_pos)
        self.toggled.connect(self._on_toggled)

    def sizeHint(self) -> QSize:
        track_w, track_h = 42, 24
        if not self.text():
            return QSize(track_w + 6, track_h + 6)
        fm = QFontMetrics(self.font())
        return QSize(track_w + SPACING[2] + fm.horizontalAdvance(self.text()) + 8, max(track_h + 6, fm.height() + 8))

    def _set_pos(self, value: float) -> None:
        self._pos = float(value)
        self.update()

    def checkStateSet(self) -> None:
        super().checkStateSet()
        if self.signalsBlocked():
            self.finish_motion()

    def finish_motion(self) -> None:
        self._anim.stop()
        self._set_pos(float(self.isChecked()))

    def hideEvent(self, event) -> None:
        self.finish_motion()
        super().hideEvent(event)

    def _on_toggled(self, checked: bool) -> None:
        target = 1.0 if checked else 0.0
        duration = motion_duration(self._settings, FAST_MS)
        if duration and self.isVisible() and self._pos != target:
            self._anim.stop()
            self._anim.setDuration(duration)
            self._anim.setStartValue(self._pos)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self.finish_motion()

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self._keyboard_focus = event.reason() in self._keyboard_focus_reasons
        self.update()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        if self._keyboard_focus:
            self._keyboard_focus = False
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track_w, track_h = 40.0, 22.0
        x = 3.0
        y = (self.height() - track_h) / 2.0
        track = QRectF(x, y, track_w, track_h)
        radius = min(THEME.geometry.pill_radius, track_h / 2.0)

        checked = self.isChecked()
        fill = THEME.accent if checked else THEME.surface_raised
        border = THEME.accent_border if checked else THEME.border
        if not self.isEnabled():
            fill, border = THEME.disabled, THEME.border

        painter.setPen(QPen(QColor(border), 1.0))
        painter.setBrush(QColor(fill))
        painter.drawRoundedRect(track, radius, radius)

        if self.hasFocus() and self._keyboard_focus and self.isEnabled():
            painter.setPen(QPen(QColor(THEME.focus), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(track.adjusted(-2.5, -2.5, 2.5, 2.5), radius + 2.5, radius + 2.5)

        knob_d = 16.0
        travel = track_w - knob_d - 6.0
        knob_x = x + 3.0 + travel * self._pos
        knob_y = y + (track_h - knob_d) / 2.0
        knob_color = THEME.on_accent if checked else THEME.text_faint
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(knob_color))
        stretch = knob_d * 0.12 * sin(pi * self._pos)
        knob = QRectF(knob_x, knob_y, knob_d, knob_d)
        knob = knob.adjusted(-stretch / 2, 0, stretch / 2, 0)
        knob_radius = min(THEME.geometry.pill_radius, knob.height() / 2)
        painter.drawRoundedRect(knob, knob_radius, knob_radius)

        if self.text():
            painter.setFont(self.font())
            painter.setPen(QColor(THEME.text if self.isEnabled() else THEME.text_faint))
            text_x = int(x + track_w + SPACING[2])
            painter.drawText(
                QRectF(text_x, 0, self.width() - text_x, self.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                self.text(),
            )


class _SegmentButton(QAbstractButton):
    _keyboard_focus_reasons = (
        Qt.FocusReason.TabFocusReason,
        Qt.FocusReason.BacktabFocusReason,
        Qt.FocusReason.ShortcutFocusReason,
    )

    def __init__(self, label: str, value: Any, parent: QWidget) -> None:
        super().__init__(parent)
        self.setText(label)
        self.value = value
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._hovered = False
        self._keyboard_focus = False

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        return QSize(fm.horizontalAdvance(self.text()) + 22, max(28, fm.height() + 10))

    def minimumSizeHint(self) -> QSize:
        fm = QFontMetrics(self.font())
        width = fm.horizontalAdvance(self.text()) + 14
        return QSize(width, self.sizeHint().height())

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self._hovered = True
        self.update()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._hovered = False
        self.update()

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self._keyboard_focus = event.reason() in self._keyboard_focus_reasons
        self.update()

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        if self._keyboard_focus:
            self._keyboard_focus = False
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        radius = THEME.geometry.choice_radius
        if self.isChecked():
            fill = THEME.primary_hover if self._hovered else THEME.accent
            fg = THEME.on_accent
            border = THEME.accent_border
            painter.setPen(QPen(QColor(border), 1.0))
            painter.setBrush(QColor(fill))
            painter.drawRoundedRect(rect, radius, radius)
        elif self._hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(THEME.secondary_hover))
            painter.drawRoundedRect(rect, radius, radius)
            fg = THEME.text
        else:
            fg = THEME.text_muted

        if self.hasFocus() and self._keyboard_focus and self.isEnabled():
            painter.setPen(QPen(QColor(THEME.focus), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(-1, -1, 1, 1), radius + 1, radius + 1)

        font = self.font()
        font.setBold(self.isChecked())
        painter.setFont(font)
        painter.setPen(QColor(fg if self.isEnabled() else THEME.text_faint))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self.text())


class SegmentedControl(QFrame):
    """Mutually exclusive coral-accent segmented selector."""

    value_changed = Signal(object)

    def __init__(self, options: tuple[tuple[str, Any], ...], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("segmentedControl")
        self._buttons: list[_SegmentButton] = []
        self._current: Any = None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        for label, value in options:
            btn = _SegmentButton(label, value, self)
            btn.clicked.connect(lambda checked=False, v=value: self._select(v, emit=True))
            self._buttons.append(btn)
            layout.addWidget(btn)

    def current_value(self) -> Any:
        return self._current

    def set_value(self, value: Any) -> None:
        self._select(value, emit=False)

    def _select(self, value: Any, *, emit: bool) -> None:
        matched = False
        for btn in self._buttons:
            is_target = btn.value == value
            btn.setChecked(is_target)
            if is_target:
                matched = True
        changed = self._current != value
        self._current = value if matched else None
        if emit and changed and matched:
            self.value_changed.emit(value)

    def buttons(self) -> list[_SegmentButton]:
        return list(self._buttons)
