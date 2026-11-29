"""Export deterministic snapshots of both card reveals in Light and Dark."""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
import tempfile

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from ..core.models import CellView, ClueView, Status
from ..core.settings_store import SettingsStore
from ..services.face_repository import FaceRepository
from ..services.screenshots import save_screenshot
from ..theme.theme import THEME, set_active_theme
from ..widgets.card_widget import CardWidget


def capture_reveal(output: Path, faces: FaceRepository, settings: SettingsStore,
                   theme: str, status: Status) -> None:
    scene = QWidget()
    scene.resize(224, 204)
    palette = scene.palette()
    palette.setColor(QPalette.ColorRole.Window, QColor(THEME.background))
    scene.setPalette(palette)
    scene.setAutoFillBackground(True)

    hidden = CellView("A2", "Diana", "Nurse", "face_04")
    clue = ClueView("clue_A2", "A2", "EXACTLY", "Cột A có đúng 1 Tội phạm.")
    card = CardWidget(hidden, faces, settings, parent=scene)
    card.setGeometry(12, 12, 200, 180)
    scene.show()
    card.clearFocus()
    card.update_cell(replace(hidden, status=status, clue=clue))
    card._animations["_flip"].pause()

    # Set the paint progress directly so Qt's clock cannot move the frame.
    for progress in (0, 0.25, 0.5, 0.75, 1):
        card._animation_frame("_flip", progress)
        save_screenshot(scene, output / f"{theme}-{status}-{progress:.2f}.png")

    scene.close()
    scene.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("frames"))
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")

    with tempfile.TemporaryDirectory(prefix="griductive-frames-") as folder:
        settings = SettingsStore(Path(folder) / "settings.ini")
        faces = FaceRepository()
        for theme in ("dark", "light"):
            set_active_theme(theme)
            faces.clear_scaled()
            for status in ("innocent", "criminal"):
                capture_reveal(args.output_dir, faces, settings, theme, status)

    print(f"Captured 20 card frames in {args.output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
