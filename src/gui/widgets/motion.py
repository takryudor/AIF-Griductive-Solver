"""Cancelable opacity transitions for transient Qt surfaces."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject, QPropertyAnimation, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

from src.gui.theme.theme import (
    CRT_BLACK, CRT_FADE_MS, CRT_FLARE, CRT_FLASH_MS, CRT_HOLD_MS, CRT_LINE, CRT_OFF_MS, CRT_TRANSITION_MS,
    ENTER_EASING, motion_duration,
)


class SurfaceFade(QObject):
    def __init__(self, widget: QWidget, settings: Any, duration: int) -> None:
        super().__init__(widget)
        self.widget = widget
        self.settings = settings
        self.duration = duration
        self.animation: QPropertyAnimation | None = None
        self.effect: QGraphicsOpacityEffect | None = None

    def show(self, start_opacity: float = 0.0) -> None:
        self.finish()
        duration = motion_duration(self.settings, self.duration)
        if not duration or not self.widget.isVisible():
            return

        effect = QGraphicsOpacityEffect(self.widget)
        effect.setOpacity(start_opacity)
        self.widget.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(duration)
        animation.setEasingCurve(ENTER_EASING)
        animation.setStartValue(start_opacity)
        animation.setEndValue(1.0)
        animation.finished.connect(self.finish)
        self.effect, self.animation = effect, animation
        animation.start()

    def finish(self) -> None:
        if self.animation is not None:
            self.animation.stop()
            self.animation.deleteLater()
            self.animation = None
        if self.effect is not None:
            if self.widget.graphicsEffect() is self.effect:
                self.widget.setGraphicsEffect(None)
            self.effect = None


class CRTTransition(QWidget):
    """Collapse a snapshot of the previous page, then reveal the live page."""
    completed = Signal()

    completed = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("crtTransition")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._source = QPixmap()
        self._animation = QVariantAnimation(self)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.valueChanged.connect(self.update)
        self._animation.finished.connect(self._on_finished)
        self._flare = QPainterPath()
        self._flare.moveTo(-1.0, 0.0)
        for x, y in ((-.12, -.18), (0, -1), (.12, -.18), (1, 0),
                     (.12, .18), (0, 1), (-.12, .18)):
            self._flare.lineTo(x, y)
        self._flare.closeSubpath()
        self.hide()

    def start(self, source: QPixmap, duration: int) -> None:
        self.finish()
        self._source = source
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self._animation.setDuration(duration)
        self._animation.start()

    def _on_finished(self) -> None:
        self.finish()
        self.completed.emit()

    def finish(self) -> None:
        self._animation.stop()
        self.hide()
        self._source = QPixmap()

    def paintEvent(self, event) -> None:
        elapsed = float(self._animation.currentValue()) * CRT_TRANSITION_MS
        fade_start = CRT_OFF_MS + CRT_HOLD_MS
        painter = QPainter(self)
        black = QColor(CRT_BLACK)

        if elapsed >= fade_start:
            progress = (elapsed - fade_start) / CRT_FADE_MS
            black.setAlphaF(1.0 - progress ** 2 * (3.0 - 2.0 * progress))
            painter.fillRect(event.rect(), black)
            return

        painter.fillRect(event.rect(), black)
        collapse_end = CRT_OFF_MS - CRT_FLASH_MS
        if elapsed < collapse_end:
            collapse = elapsed / collapse_end
            height = max(2.0, self.height() * (1.0 - collapse ** 2))
            target = QRectF(0, (self.height() - height) / 2, self.width(), height)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(target, self._source, QRectF(self._source.rect()))
        elif elapsed < CRT_OFF_MS:
            self._paint_flash(painter, (elapsed - collapse_end) / CRT_FLASH_MS)

    def _paint_flash(self, painter: QPainter, progress: float) -> None:
        center_x, center_y = self.width() / 2, self.height() / 2
        strength = 1.0 - progress ** 2
        half_width = center_x * strength
        white = QColor(CRT_LINE)
        white.setAlphaF(strength)
        painter.fillRect(QRectF(center_x - half_width, center_y - 1, 2 * half_width, 2), white)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(center_x, center_y)
        painter.scale(26 * strength, 14 * strength)
        halo = QColor(CRT_FLARE)
        halo.setAlphaF(0.34 * strength)
        painter.fillPath(self._flare, halo)
        painter.scale(.44, .68)
        painter.fillPath(self._flare, white)
