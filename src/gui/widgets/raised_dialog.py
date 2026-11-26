"""Frameless solid-depth modal dialogs with a clean parent-window scrim."""
from __future__ import annotations

import os
from typing import Any

from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtGui import QColor, QKeyEvent, QPaintEvent, QPainter
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from src.gui.theme.theme import NORMAL_MS, THEME
from .motion import SurfaceFade
from .raised_surface import RaisedPanel


class _DialogScrim(QWidget):
    """Dim the parent window while a modal RaisedDialog is open."""

    def __init__(self, host: QWidget) -> None:
        super().__init__(host)
        self._host = host
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setGeometry(host.rect())
        host.installEventFilter(self)
        self.show()
        self.raise_()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._host and event.type() == QEvent.Type.Resize:
            self.setGeometry(self._host.rect())
            self.raise_()
        return super().eventFilter(watched, event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        color = QColor(THEME.scrim)
        color.setAlphaF(0.42)
        painter.fillRect(self.rect(), color)

    def dismiss(self) -> None:
        if self._host is not None:
            try:
                self._host.removeEventFilter(self)
            except RuntimeError:
                pass
        self.hide()
        self.setParent(None)
        self.deleteLater()


class RaisedDialog(QDialog):
    """Frameless translucent dialog with a themed surface and parent scrim."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        settings: Any = None,
        panel_name: str = "raisedDialogPanel",
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._scrim: _DialogScrim | None = None
        self._translucent = os.environ.get("GRIDUCTIVE_NO_TRANSLUCENT") != "1"
        self.setModal(True)
        if self._translucent:
            self.setWindowFlags(
                Qt.WindowType.Dialog
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.NoDropShadowWindowHint
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            if not self.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground):
                self._translucent = False
                self.setWindowFlags(Qt.WindowType.Dialog)
        else:
            self.setWindowFlags(Qt.WindowType.Dialog)

        outer = QVBoxLayout(self)
        outer.setSpacing(0)

        self.panel = RaisedPanel(self, level="dialog")
        self.panel.setObjectName(panel_name)
        outer.addWidget(self.panel)
        self._sync_surface()
        self._fade = SurfaceFade(self, settings, NORMAL_MS)
        self.finished.connect(self._remove_scrim)

    def _sync_surface(self) -> None:
        margin = self.panel.depth if self._translucent else 0
        self.layout().setContentsMargins(margin, margin, margin, margin)

    def apply_theme(self) -> None:
        before = self.layout().contentsMargins().bottom()
        self._sync_surface()
        if self.isVisible() and before != self.layout().contentsMargins().bottom():
            self._center_on_parent()
        if self._scrim is not None:
            self._scrim.update()

    def _attach_scrim(self) -> None:
        self._remove_scrim()
        parent = self.parentWidget()
        host = parent.window() if parent is not None else None
        if host is not None and host.isVisible():
            self._scrim = _DialogScrim(host)

    def _remove_scrim(self, *_args: object) -> None:
        scrim = self._scrim
        self._scrim = None
        if scrim is not None:
            scrim.dismiss()

    def _center_on_parent(self) -> None:
        parent = self.parentWidget()
        host = parent.window() if parent is not None else None
        if host is None or not host.isVisible():
            return
        self.adjustSize()
        origin = host.mapToGlobal(QPoint(0, 0))
        x = origin.x() + (host.width() - self.width()) // 2
        y = origin.y() + (host.height() - self.height()) // 2
        self.move(x, y)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._attach_scrim()
        self._center_on_parent()
        self.raise_()
        self._fade.show(0.65)

    def hideEvent(self, event) -> None:
        self._fade.finish()
        self._remove_scrim()
        super().hideEvent(event)

    def closeEvent(self, event) -> None:
        self._fade.finish()
        self._remove_scrim()
        super().closeEvent(event)

    def apply_settings(self) -> None:
        self._fade.finish()
        self.update()
        if self._scrim is not None:
            self._scrim.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            event.accept()
            return
        super().keyPressEvent(event)
