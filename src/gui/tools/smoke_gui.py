"""Offscreen navigation/media smoke: python -m src.gui.tools.smoke_gui."""
from __future__ import annotations
import logging
from pathlib import Path
import tempfile
import time
from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from ..core.settings_store import SettingsStore
from ..main_window import MainWindow
from ..services.screenshots import save_screenshot


def wait_for(predicate, timeout: float = 5) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise TimeoutError("The GUI smoke check timed out.")
        QTest.qWait(10)


def capture(window: MainWindow, name: str) -> None:
    QTest.qWait(40)
    save_screenshot(window, Path("screenshots") / f"{name}.png")


def games(window: MainWindow) -> None:
    for size in (2, 3, 5, 7):
        window._start_new(size, "42", "easy")
        wait_for(lambda: not window.controller.busy)
        assert window.controller.state and window.controller.state.size == size
        for width, height, suffix in ((1280, 800, ""), (1000, 680, "-min")):
            window.resize(width, height)
            QTest.qWait(30)
            assert all(window.game.board.rect().contains(card.geometry()) for card in window.game.board.cards.values())
            capture(window, f"game-{size}x{size}{suffix}")
        window.resize(1280, 800)
        QTest.qWait(40)
        state = window.controller.state
        for status in ("hidden", "revealed"):
            cell = next(c for c in state.cells if (c.status == "hidden") == (status == "hidden"))
            window.game.show_popover(cell.coord)
            assert window.game.is_popover_open
            QTest.qWait(20)
            assert window.game.is_popover_open
            capture(window, f"popover-{status}-{size}x{size}")
            window.game.close_popover()
        window._toggle_pause()
        assert window.controller.stats.paused and not window.controller.auto_timer.isActive()
        capture(window, f"pause-{size}x{size}")
        window._resume()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    with tempfile.TemporaryDirectory(prefix="griductive-smoke-") as folder:
        settings = SettingsStore(Path(folder) / "settings.ini")
        settings.set("reduced_motion", True)
        window = MainWindow(settings=settings)
        window._confirm_discard = lambda: True
        window.show()
        capture(window, "home")
        window.show_page("select")
        capture(window, "puzzle-select")
        games(window)
        for name in ("howto", "settings", "about"):
            window.show_page(name)
            capture(window, name)
        window.show_page("game")
        window.settings.set("font_scale", "large")
        window.resize(1000, 680)
        capture(window, "game-7x7-large-font")
        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    logging.info("GUI smoke checks and screenshot exports completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
