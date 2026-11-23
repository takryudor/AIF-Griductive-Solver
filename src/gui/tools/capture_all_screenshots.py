"""Generate all required report-ready screenshots in Light and Dark themes."""
from __future__ import annotations
import logging
from pathlib import Path
import tempfile
import time
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from ..core.settings_store import SettingsStore
from ..main_window import MainWindow
from ..services.screenshots import save_screenshot
from ..theme.theme import THEME

PUZZLES = Path(__file__).resolve().parents[3] / "data" / "puzzles"


def wait_for(predicate, timeout: float = 10) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise TimeoutError("Wait timed out.")
        QTest.qWait(20)


def capture(widget, name: str) -> Path:
    QTest.qWait(50)
    out_dir = Path("screenshots")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{name}.png"
    save_screenshot(widget, target)
    logging.info("Saved %s", target)
    return target


def run_theme_screenshots(window: MainWindow, theme: str) -> None:
    logging.info("--- Capturing screenshots for %s theme ---", theme.upper())
    window.settings.set("theme", theme)
    QTest.qWait(60)

    # 1. Home page
    window.show_page("home")
    QTest.qWait(40)
    capture(window, f"home-{theme}")

    # 2. Puzzle Select page
    window.show_page("select")
    QTest.qWait(40)
    capture(window, f"puzzle-select-{theme}")

    # 3. Settings page
    window.show_page("settings")
    QTest.qWait(40)
    capture(window, f"settings-{theme}")

    # 4. Game 3x3 mid-game
    window.load_puzzle(PUZZLES / "3x3" / "puzzle_3x3_01.json")
    wait_for(lambda: not window.controller.busy)
    assert window.controller.state.puzzle_name == "puzzle_3x3_01"
    for coord, verdict, outcome in (("B1", "criminal", "NOT_PROVABLE"),
                                    ("A2", "innocent", "CONTRADICTED")):
        assert window.controller.apply_verdict(coord, verdict)
        wait_for(lambda: not window.controller.busy)
        assert window.game.banner.outcome == outcome
        capture(window, f"{outcome.lower().replace('_', '-')}-{theme}")

    # Take one auto step to prove a card
    window.controller.step()
    wait_for(lambda: not window.controller.busy)
    QTest.qWait(50)
    capture(window, f"game-3x3-{theme}")
    clue = window.controller.state.revealed_clues[0]
    window.game.clear_highlight()
    window.game.clues.activate_clue(clue.id)
    assert window.game.board.has_highlight
    capture(window, f"highlight-3x3-{theme}")
    window.game.clear_highlight()

    # 5. Popovers on 3x3 board
    state = window.controller.state
    # Popover on hidden card
    hidden_cell = next(c for c in state.cells if c.status == "hidden")
    window.game.show_popover(hidden_cell.coord)
    assert window.game.is_popover_open
    QTest.qWait(50)
    capture(window, f"popover-hidden-{theme}")
    window.game.close_popover()
    QTest.qWait(30)

    # Popover on revealed/proved card
    revealed_cell = next((c for c in state.cells if c.support), next(c for c in state.cells if c.status != "hidden"))
    window.game.show_popover(revealed_cell.coord)
    assert window.game.is_popover_open
    QTest.qWait(50)
    capture(window, f"popover-revealed-{theme}")
    window.game.close_popover()
    QTest.qWait(30)

    # 6. Pause menu
    window._toggle_pause()
    assert window.pause_open
    QTest.qWait(50)
    capture(window, f"pause-{theme}")
    window._resume()
    assert not window.pause_open
    QTest.qWait(30)

    # Required report boards, with a public clue region highlighted.
    for size in (4, 5):
        window.load_puzzle(PUZZLES / f"{size}x{size}" / f"puzzle_{size}x{size}_01.json")
        wait_for(lambda: not window.controller.busy)
        assert window.controller.state.size == size
        capture(window, f"game-{size}x{size}-{theme}")
        clue = window.controller.state.revealed_clues[0]
        window.game.clear_highlight()
        window.game.clues.activate_clue(clue.id)
        assert window.game.board.has_highlight
        capture(window, f"highlight-{size}x{size}-{theme}")

    # Comparison clue with an overlap and a two-color legend.
    window.load_puzzle(PUZZLES / "extensions" / "puzzle_ext_compare_3x3_01.json")
    wait_for(lambda: not window.controller.busy)
    while True:
        comparison = next((clue for clue in window.controller.state.revealed_clues
                           if clue.type == "COMPARE_COUNT"
                           and set(clue.regions[0]) & set(clue.regions[1])), None)
        if comparison is not None:
            break
        assert window.controller.step()
        wait_for(lambda: not window.controller.busy)
        assert window.controller.state.terminal is None
    window.game.clear_highlight()
    window.game.clues.activate_clue(comparison.id)
    capture(window, f"compare-count-overlap-{theme}")

    # Auto Solve and its result on the same official puzzle.
    window.controller.set_delay(200)
    window.controller.toggle_auto()
    assert window.controller.auto_timer.isActive()
    capture(window, f"auto-solve-{theme}")
    wait_for(lambda: window.controller.state.terminal == "SOLVED", timeout=8)
    wait_for(lambda: window.result_dialog is not None and window.result_dialog.isVisible(), timeout=5)
    QTest.qWait(60)
    capture(window, f"result-{theme}")
    if window.result_dialog:
        window.result_dialog.reject()
        window.result_dialog = None
    QTest.qWait(30)


def run_theme_toggle_verification(window: MainWindow) -> None:
    logging.info("--- Capturing Mid-Game Theme Toggle (Before & After) ---")
    window.settings.set("theme", "dark")
    QTest.qWait(50)
    window._start_new(3, "42", "easy")
    wait_for(lambda: window.controller.state is not None and not window.controller.busy)
    window.controller.step()
    wait_for(lambda: not window.controller.busy)
    # Focus / select card A2
    if "A2" in window.game.board.cards:
        window.game.board.cards["A2"].setFocus()
    QTest.qWait(50)

    # Capture BEFORE (Dark)
    capture(window, "theme-toggle-before-dark")

    # Record state details before toggle
    state_before = window.controller.state
    time_before = window.controller.stats.elapsed

    # Toggle theme to Light
    window.toggle_theme()
    QTest.qWait(60)
    assert not THEME.current.is_dark, "Expected theme to toggle to Light"

    # Capture AFTER (Light)
    capture(window, "theme-toggle-after-light")

    # Verify state and timer are preserved
    state_after = window.controller.state
    assert state_before.size == state_after.size
    assert len(state_before.cells) == len(state_after.cells)
    assert [c.status for c in state_before.cells] == [c.status for c in state_after.cells]
    assert window.controller.stats.elapsed >= time_before
    logging.info("Mid-game theme toggle verified: game state, timer, and board preserved intact.")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")

    with tempfile.TemporaryDirectory(prefix="griductive-shots-") as folder:
        settings = SettingsStore(Path(folder) / "settings.ini")
        settings.set("reduced_motion", True)
        window = MainWindow(settings=settings)
        window._confirm_discard = lambda: True
        window.resize(1280, 800)
        window.show()

        # Capture Dark theme first
        run_theme_screenshots(window, "dark")

        # Capture Light theme
        run_theme_screenshots(window, "light")

        # Capture mid-game toggle transition
        run_theme_toggle_verification(window)

        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    logging.info("All screenshots successfully captured!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
