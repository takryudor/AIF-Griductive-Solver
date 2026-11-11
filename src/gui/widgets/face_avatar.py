"""A reusable circular face supplied by the shared asset repository."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QPaintEvent, QPainter
from PySide6.QtWidgets import QWidget


class FaceAvatar(QWidget):
    """Paint a repository face without owning asset loading or game state."""

    def __init__(self, faces: Any, face_id: str = "", name: str = "?",
                 status: str = "hidden", size: int = 96, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.faces, self.face_id, self.name, self.status = faces, face_id, name, status
        self.setFixedSize(size, size)
        if hasattr(faces, "reloaded"):
            faces.reloaded.connect(self.update)

    def set_face(self, face_id: str, name: str, status: str) -> None:
        self.face_id, self.name, self.status = face_id, name, status
        self.setAccessibleName(name)
        self.update()

    def sizeHint(self) -> QSize:
        return self.size()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height())
        pixmap = self.faces.pixmap(self.face_id, self.name, side, self.status)
        painter.drawPixmap((self.width() - side) // 2, (self.height() - side) // 2, pixmap)
