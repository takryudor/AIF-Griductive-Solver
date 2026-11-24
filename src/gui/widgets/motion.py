"""Cancelable opacity transitions for transient Qt surfaces."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject, QPropertyAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

from src.gui.theme.theme import ENTER_EASING, motion_duration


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
