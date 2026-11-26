"""Transparent non-blocking amber connector linking a hint clue to its target cell."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QPaintEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from src.gui.theme.theme import ENTER_EASING, NORMAL_MS, THEME, motion_duration


class HintConnectorOverlay(QWidget):
    """Draw a thin amber curve with end dots from a public clue to the hinted card."""

    def __init__(self, parent: QWidget, *, settings: Any = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._source: QWidget | None = None
        self._target: QWidget | None = None
        self._source_rect_fn = None
        self._progress = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setEasingCurve(ENTER_EASING)
        self._anim.valueChanged.connect(self._on_frame)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.hide()

    @property
    def active(self) -> bool:
        return self.isVisible() and self._target is not None

    def show_connection(
        self,
        source: QWidget | None,
        target: QWidget | None,
        *,
        source_rect_fn=None,
    ) -> None:
        self._anim.stop()
        if target is None or not target.isVisible():
            self.clear()
            return
        self._source = source
        self._target = target
        self._source_rect_fn = source_rect_fn
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        duration = motion_duration(self._settings, NORMAL_MS)
        self.show()
        self.raise_()
        if duration:
            self._progress = 0.0
            self._anim.setDuration(duration)
            self._anim.setStartValue(0.0)
            self._anim.setEndValue(1.0)
            self._anim.start()
        else:
            self._progress = 1.0
            self.update()

    def clear(self) -> None:
        self._anim.stop()
        self._source = None
        self._target = None
        self._source_rect_fn = None
        self._progress = 0.0
        if self.isVisible():
            self.hide()

    def apply_settings(self) -> None:
        if self.active and motion_duration(self._settings, NORMAL_MS) == 0:
            self._anim.stop()
            self._progress = 1.0
        if self.isVisible():
            self.update()

    def _on_frame(self, value: float) -> None:
        self._progress = float(value)
        self.update()

    def _widget_rect(self, widget: QWidget) -> QRectF:
        host = self.parentWidget()
        if host is not None and host.isAncestorOf(widget):
            top_left = widget.mapTo(host, QPoint(0, 0)) - self.pos()
        else:
            top_left = self.mapFromGlobal(widget.mapToGlobal(QPoint(0, 0)))
        return QRectF(top_left.x(), top_left.y(), widget.width(), widget.height())

    def _endpoints(self) -> tuple[QPointF, QPointF, QRectF] | None:
        if self._target is None:
            return None
        try:
            if not self._target.isVisible():
                return None
            target_rect = self._widget_rect(self._target).adjusted(6, 6, -6, -8)
        except RuntimeError:
            return None

        src_rect: QRectF | None = None
        if self._source_rect_fn is not None:
            try:
                src_rect = self._source_rect_fn(self)
            except RuntimeError:
                src_rect = None
        if src_rect is None and self._source is not None:
            try:
                if self._source.isVisible():
                    src_rect = self._widget_rect(self._source).adjusted(6, 6, -6, -8)
            except RuntimeError:
                src_rect = None
        if src_rect is None:
            return None

        s_center = src_rect.center()
        t_center = target_rect.center()
        dx = t_center.x() - s_center.x()
        dy = t_center.y() - s_center.y()
        if abs(dx) >= abs(dy):
            start = QPointF(src_rect.right() if dx >= 0 else src_rect.left(), s_center.y())
            end = QPointF(target_rect.left() if dx >= 0 else target_rect.right(), t_center.y())
        else:
            start = QPointF(s_center.x(), src_rect.bottom() if dy >= 0 else src_rect.top())
            end = QPointF(t_center.x(), target_rect.top() if dy >= 0 else target_rect.bottom())
        return start, end, target_rect

    def paintEvent(self, event: QPaintEvent) -> None:
        if self._target is None:
            return
        try:
            if not self._target.isVisible():
                return
            target_rect = self._widget_rect(self._target).adjusted(5, 5, -5, -7)
        except RuntimeError:
            self.clear()
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        amber = QColor(THEME.hint)

        # Target amber spotlight ring (never coral)
        ring_pen = QPen(amber, 2.2)
        painter.setPen(ring_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        radius = THEME.geometry.card_radius
        painter.drawRoundedRect(target_rect, radius, radius)

        endpoints = self._endpoints()
        if endpoints is None:
            return
        start, end, _ = endpoints
        mid = QPointF((start.x() + end.x()) / 2.0, (start.y() + end.y()) / 2.0)
        dx = end.x() - start.x()
        dy = end.y() - start.y()
        # Subtle perpendicular lift so horizontal/vertical connectors stay distinct from borders.
        dist = max(1.0, (dx * dx + dy * dy) ** 0.5)
        lift = min(28.0, dist * 0.14)
        ctrl = QPointF(mid.x() - dy / dist * lift, mid.y() + dx / dist * lift)

        full_path = QPainterPath(start)
        full_path.quadTo(ctrl, end)

        t = max(0.0, min(1.0, self._progress))
        if t < 1.0:
            # De Casteljau split of quadratic Bezier at parameter t
            p01 = QPointF(start.x() + (ctrl.x() - start.x()) * t, start.y() + (ctrl.y() - start.y()) * t)
            p12 = QPointF(ctrl.x() + (end.x() - ctrl.x()) * t, ctrl.y() + (end.y() - ctrl.y()) * t)
            tip = QPointF(p01.x() + (p12.x() - p01.x()) * t, p01.y() + (p12.y() - p01.y()) * t)
            partial = QPainterPath(start)
            partial.quadTo(p01, tip)
            draw_path = partial
            end_dot = tip
        else:
            draw_path = full_path
            end_dot = end

        # Thin backdrop halo in window bg keeps the connector legible across card borders.
        painter.setPen(QPen(QColor(THEME.bg), 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(draw_path)
        painter.setPen(QPen(amber, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(draw_path)

        # Endpoint dots
        painter.setPen(QPen(QColor(THEME.bg), 1.5))
        painter.setBrush(amber)
        painter.drawEllipse(start, 4.0, 4.0)
        painter.drawEllipse(end_dot, 4.0, 4.0)
