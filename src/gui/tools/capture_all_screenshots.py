"""Generate all required report-ready screenshots in Light and Dark themes."""
from __future__ import annotations
import argparse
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
from .smoke_gui import write_inconsistent_puzzle

PUZZLES = Path(__file__).resolve().parents[3] / "data" / "puzzles"


def wait_for(predicate, timeout: float = 10) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise TimeoutError("Wait timed out.")
        QTest.qWait(20)


def capture(widget, name: str, output: Path, *, settle: bool = True) -> Path:
    if settle:
        QTest.qWait(50)
    return save_screenshot(widget, output / f"{name}.png")


def run_theme_screenshots(window: MainWindow, theme: str, output: Path, fixtures: Path,
                          *, include_retro: bool = False) -> None:
    logging.info("--- Capturing screenshots for %s theme ---", theme.upper())
    window.settings.set("theme", theme)
    QTest.qWait(60)

    for page, name in (("home", "home"), ("select", "puzzle-select"), ("settings", "settings"),
                       ("howto", "how-to-play"), ("about", "about")):
        window.show_page(page)
        capture(window, f"{name}-{theme}", output)

    window.show_page("home")
    capture_minimum_window(window, f"home-minimum-{theme}", output)
    original = window.size()
    for width, height in ((1920, 1080), (2560, 1440)):
        window.resize(width, height)
        capture(window, f"home-{width}x{height}-{theme}", output)
    window.resize(original)
    if include_retro:
        window.settings.set("reduced_motion", False)
        QApplication.processEvents()
        assert window.home.retro_overlay.isVisible()
        save_screenshot(window, output / "home-retro-dark.png", include_retro=True)
        window.settings.set("reduced_motion", True)

    # 4. Game 3x3 mid-game
    window.load_puzzle(PUZZLES / "3x3" / "puzzle_3x3_01.json")
    wait_for(lambda: not window.controller.busy)
    assert window.controller.state.puzzle_name == "puzzle_3x3_01"
    for coord, verdict, outcome in (("B1", "criminal", "NOT_PROVABLE"),
                                    ("A2", "innocent", "CONTRADICTED"),
                                    ("A2", "criminal", "ACCEPTED")):
        assert window.controller.apply_verdict(coord, verdict)
        wait_for(lambda: not window.controller.busy)
        assert window.game.banner.outcome == outcome
        capture(window, f"{outcome.lower().replace('_', '-')}-{theme}", output)

    capture(window, f"game-3x3-{theme}", output)
    clue = window.controller.state.revealed_clues[0]
    window.game.clear_highlight()
    window.game.clues.activate_clue(clue.id)
    assert window.game.board.has_highlight
    capture(window, f"highlight-3x3-{theme}", output)
    window.game.clear_highlight()

    # Exercise the real Hint action, then freeze its pulse at peak intensity.
    window.settings.set("reduced_motion", False)
    assert window.controller.hint()
    wait_for(lambda: not window.controller.busy)
    hint_card = next(card for card in window.game.board.cards.values() if "_pulse" in card._animations)
    hint_card._animations["_pulse"].pause()
    hint_card._animation_frame("_pulse", 0.5)
    if window.game.hint_overlay.active:
        window.game.hint_overlay._anim.stop()
        window.game.hint_overlay._progress = 1.0
        window.game.hint_overlay.update()
    capture(window, f"hint-pulse-{theme}", output, settle=False)
    hint_card.clear_pulse()
    window.settings.set("reduced_motion", True)
    window.game.clear_highlight()

    capture_minimum_window(window, f"game-3x3-minimum-{theme}", output)

    # 5. Popovers on 3x3 board
    state = window.controller.state
    # Popover on hidden card
    hidden_cell = next(c for c in state.cells if c.status == "hidden")
    window.game.show_popover(hidden_cell.coord)
    assert window.game.is_popover_open
    QTest.qWait(50)
    capture(window, f"popover-hidden-{theme}", output)
    window.game.close_popover()
    QTest.qWait(30)

    # Popover on revealed/proved card
    revealed_cell = next((c for c in state.cells if c.support), next(c for c in state.cells if c.status != "hidden"))
    window.game.show_popover(revealed_cell.coord)
    assert window.game.is_popover_open
    QTest.qWait(50)
    capture(window, f"popover-revealed-{theme}", output)
    window.game.close_popover()
    QTest.qWait(30)

    # 6. Pause menu
    window._toggle_pause()
    assert window.pause_open
    QTest.qWait(50)
    capture(window, f"pause-{theme}", output)
    window._resume()
    assert not window.pause_open
    QTest.qWait(30)

    # Required report boards, with a public clue region highlighted.
    for size in (4, 5):
        window.load_puzzle(PUZZLES / f"{size}x{size}" / f"puzzle_{size}x{size}_01.json")
        wait_for(lambda: not window.controller.busy)
        assert window.controller.state.size == size
        capture(window, f"game-{size}x{size}-{theme}", output)
        capture_minimum_window(window, f"game-{size}x{size}-minimum-{theme}", output)
        clue = window.controller.state.revealed_clues[0]
        window.game.clear_highlight()
        window.game.clues.activate_clue(clue.id)
        assert window.game.board.has_highlight
        capture(window, f"highlight-{size}x{size}-{theme}", output)

    window.load_puzzle(PUZZLES / "extensions" / "puzzle_ext_parity_3x3_01.json")
    wait_for(lambda: not window.controller.busy)
    parity = next(clue for clue in window.controller.state.revealed_clues if clue.type == "PARITY")
    window.game.clues.activate_clue(parity.id)
    assert window.game.board.has_highlight
    capture(window, f"parity-{theme}", output)

    path, verdict = write_inconsistent_puzzle(fixtures, "A2")
    window.load_puzzle(path)
    wait_for(lambda: not window.controller.busy)
    assert window.controller.apply_verdict("A2", verdict)
    wait_for(lambda: not window.controller.busy)
    assert window.controller.state.terminal == "INCONSISTENT"
    assert window.game.banner.outcome == "INCONSISTENT"
    capture(window, f"inconsistent-{theme}", output)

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
    assert window.game.board.has_highlight
    capture(window, f"compare-count-overlap-{theme}", output)

    # Auto Solve and its result on the same official puzzle.
    window.controller.set_delay(200)
    window.controller.toggle_auto()
    assert window.controller.auto_timer.isActive()
    capture(window, f"auto-solve-{theme}", output)
    wait_for(lambda: window.controller.state.terminal == "SOLVED", timeout=8)
    wait_for(lambda: window.result_dialog is not None and window.result_dialog.isVisible(), timeout=5)
    QTest.qWait(60)
    capture(window, f"result-{theme}", output)
    if window.result_dialog:
        window.result_dialog.reject()
        window.result_dialog = None
    QTest.qWait(30)


def capture_minimum_window(window: MainWindow, name: str, output: Path) -> None:
    original = window.size()
    window.resize(window.minimumSize().expandedTo(window.minimumSizeHint()))
    capture(window, name, output)
    window.resize(original)


def run_theme_toggle_verification(window: MainWindow, output: Path) -> None:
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
    capture(window, "theme-toggle-before-dark", output)

    # Record state details before toggle
    state_before = window.controller.state
    time_before = window.controller.stats.elapsed

    # Toggle theme to Light
    window.toggle_theme()
    QTest.qWait(60)
    assert not THEME.current.is_dark, "Expected theme to toggle to Light"

    # Capture AFTER (Light)
    capture(window, "theme-toggle-after-light", output)

    # Verify state and timer are preserved
    state_after = window.controller.state
    assert state_before.size == state_after.size
    assert len(state_before.cells) == len(state_after.cells)
    assert [c.status for c in state_before.cells] == [c.status for c in state_after.cells]
    assert window.controller.stats.elapsed >= time_before
    logging.info("Mid-game theme toggle verified: game state, timer, and board preserved intact.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("screenshots"))
    parser.add_argument("--include-retro", action="store_true", help="Also export home-retro-dark.png")
    options = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")

    with tempfile.TemporaryDirectory(prefix="griductive-shots-") as folder:
        fixtures = Path(folder)
        settings = SettingsStore(fixtures / "settings.ini")
        settings.set("reduced_motion", True)
        window = MainWindow(settings=settings)
        window._confirm_discard = lambda: True
        window.resize(1280, 800)
        window.show()

        # Capture Dark theme first
        run_theme_screenshots(window, "dark", options.output_dir, fixtures, include_retro=options.include_retro)

        # Capture Light theme
        run_theme_screenshots(window, "light", options.output_dir, fixtures)

        # Capture mid-game toggle transition
        run_theme_toggle_verification(window, options.output_dir)

        window.close()
        window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    logging.info("All screenshots successfully captured!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
