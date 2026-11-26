"""Report-ready Qt PNG export, independent of screen device-pixel ratio."""
from contextlib import ExitStack
from datetime import datetime
import logging
from pathlib import Path
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QApplication, QWidget

from ..widgets.retro_overlay import RetroOverlay

def _belongs_to(popup: QWidget, widget: QWidget) -> bool:
    current = popup.parentWidget()
    while current is not None:
        if current is widget:
            return True
        current = current.parentWidget()
    return False


def save_screenshot(widget: QWidget, path: Path | None = None, *, include_retro: bool = False) -> Path:
    with ExitStack() as stack:
        if not include_retro:
            for overlay in widget.findChildren(RetroOverlay):
                stack.enter_context(overlay.clean_capture())
        return _save_screenshot(widget, path)


def _save_screenshot(widget: QWidget, path: Path | None) -> Path:
    if path is None:
        path = Path.cwd() / "screenshots" / f"griductive-{datetime.now():%Y%m%d-%H%M%S-%f}.png"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    image = widget.grab().toImage()
    image = image.scaled(QSize(widget.width() * 2, widget.height() * 2),
                         Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    image.setDevicePixelRatio(1)
    painter = QPainter(image)
    for popup in QApplication.topLevelWidgets():
        if popup.isVisible() and popup.windowType() in (Qt.WindowType.Popup, Qt.WindowType.Dialog) and _belongs_to(popup, widget):
            offset = popup.mapToGlobal(QPoint()) - widget.mapToGlobal(QPoint())
            target = QRect(offset.x() * 2, offset.y() * 2, popup.width() * 2, popup.height() * 2)
            painter.drawImage(target, popup.grab().toImage())
    painter.end()
    if not image.save(str(path), "PNG"):
        raise OSError(f"Could not write screenshot: {path}")
    logging.getLogger(__name__).info("Screenshot saved: %s", path)
    return path
