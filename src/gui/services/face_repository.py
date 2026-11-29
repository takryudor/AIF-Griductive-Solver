"""Manifest-backed circular portraits with bounded caches and safe fallbacks."""
from __future__ import annotations

from collections import OrderedDict
import json
import logging
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPainterPath, QPen, QPixmap

from src.gui.services.resources import resource_path
from src.gui.theme import THEME

LOGGER = logging.getLogger(__name__)
_CACHE_LIMIT = 384


class FaceRepository(QObject):
    """Resolve face ids once, and render portraits only on the GUI thread."""

    reloaded = Signal()

    def __init__(self, root: Path | None = None, parent: QObject | None = None) -> None:
        """Use bundled resources by default or an explicit directory for tests."""
        super().__init__(parent)
        self.root = Path(root) if root is not None else resource_path("assets/faces")
        self._images: dict[str, QImage] = {}
        self._scaled: OrderedDict[tuple[str, str, int, str], QPixmap] = OrderedDict()
        self.reload()

    def reload(self) -> None:
        """Rescan all mapped images and report problems in one aggregate warning."""
        self._images.clear()
        self.clear_scaled()
        problems: list[str] = []
        for entry in self._manifest(problems):
            self._load_entry(entry, problems)
        if problems:
            LOGGER.warning("Face assets: %s", "; ".join(problems))
        self.reloaded.emit()

    def clear_scaled(self) -> None:
        """Invalidate size-dependent pixmaps after a board resize."""
        self._scaled.clear()

    def pixmap(self, face_id: str, name: str, size: int, status: str = "hidden") -> QPixmap:
        """Return a circular portrait, a semantic ring, and a safe placeholder."""
        size = max(1, int(size))
        state = status if status in ("criminal", "innocent") else "hidden"
        key = (face_id, name, size, state)
        if key in self._scaled:
            self._scaled.move_to_end(key)
            return self._scaled[key]
        source = self._images.get(face_id)
        if source is None:
            source = _placeholder(name, max(64, size))
        rendered = _circular(source, size, state)
        self._scaled[key] = rendered
        if len(self._scaled) > _CACHE_LIMIT:
            self._scaled.popitem(last=False)
        return rendered

    def _manifest(self, problems: list[str]) -> list[object]:
        """Treat malformed manifests as an empty repository rather than a crash."""
        try:
            data = json.loads((self.root / "manifest.json").read_text(encoding="utf-8"))
            if not isinstance(data, list):
                raise ValueError("expected a list of face mappings")
            return data
        except (OSError, ValueError) as error:
            problems.append(f"manifest.json ({error})")
            return []

    def _load_entry(self, entry: object, problems: list[str]) -> None:
        """Validate ids, paths, and image decoding while the folder is scanned."""
        if not isinstance(entry, dict):
            problems.append("invalid manifest entry")
            return
        face_id, filename = entry.get("id"), entry.get("file")
        if not isinstance(face_id, str) or not isinstance(filename, str):
            problems.append("manifest entry needs string id and file")
            return
        path = (self.root / filename).resolve()
        if not path.is_relative_to(self.root.resolve()) or face_id in self._images:
            problems.append(f"{face_id}: unsafe path or duplicate id")
            return
        image = QImage(str(path))
        if image.isNull():
            problems.append(f"{face_id}: {filename} missing or corrupt")
            return
        self._images[face_id] = image.convertToFormat(QImage.Format.Format_RGBA8888)


def _placeholder(name: str, size: int) -> QImage:
    """Draw an initial using the platform font and a deterministic palette color."""
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(THEME.placeholder(name)))
    painter.drawEllipse(QRectF(0, 0, size, size))
    font = QFont(QGuiApplication.font())
    font.setPixelSize(max(12, round(size * 0.44)))
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor(THEME.text))
    initial = next((letter.upper() for letter in name if letter.isalnum()), "?")
    painter.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, initial)
    painter.end()
    return image


def _desaturated(image: QImage) -> QImage:
    """Convert RGB to luminance without discarding the source alpha channel."""
    gray = image.convertToFormat(QImage.Format.Format_Grayscale8).convertToFormat(QImage.Format.Format_RGBA8888)
    gray.setAlphaChannel(image.convertToFormat(QImage.Format.Format_Alpha8))
    return gray


def _circular(source: QImage, size: int, state: str) -> QPixmap:
    """Clip a square portrait to a circle and keep the status ring opaque."""
    canvas = QPixmap(size, size)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    width = max(1.0, size * 0.035)
    bounds = QRectF(width / 2, width / 2, size - width, size - width)
    clip = QPainterPath()
    clip.addEllipse(bounds)
    painter.setClipPath(clip)
    if state == "hidden":
        source = _desaturated(source)
        painter.setOpacity(0.45)
    side = min(source.width(), source.height())
    source_rect = QRectF((source.width() - side) / 2, (source.height() - side) / 2, side, side)
    painter.drawImage(bounds, source, source_rect)
    painter.setClipping(False)
    painter.setOpacity(1.0)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    color = {"criminal": THEME.criminal_border, "innocent": THEME.innocent_border}.get(state, THEME.hidden_border)
    painter.setPen(QPen(QColor(color), width))
    painter.drawEllipse(bounds)
    painter.end()
    return canvas
