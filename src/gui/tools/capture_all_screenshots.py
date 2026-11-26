"""Generate all required report-ready screenshots in Light and Dark themes."""
from __future__ import annotations
import argparse
import logging
from pathlib import Path
import tempfile
import time
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtGui import QEnterEvent, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGridLayout, QLabel, QWidget

from ..core.settings_store import SettingsStore
from ..main_window import MainWindow
from ..services.screenshots import save_screenshot
from ..theme.stylesheet import build_palette, build_stylesheet
from ..theme.theme import THEME
from ..widgets.confirm_dialog import ConfirmDialog
from ..widgets.raised_surface import RaisedButton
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


def capture_button_states(theme: str, output: Path) -> None:
    scene = QWidget()
    scene.setObjectName("central")
    scene.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    scene.setPalette(build_palette(THEME.current))
    scene.setStyleSheet(build_stylesheet(THEME.current))
    layout = QGridLayout(scene)
    for column, state in enumerate(("Rest", "Hover", "Pressed", "Disabled"), start=1):
        layout.addWidget(QLabel(state), 0, column)
    buttons = []
    for row, role in enumerate(("primary", "secondary"), start=1):
        layout.addWidget(QLabel(role.title()), row, 0)
        for column in range(1, 5):
            button = RaisedButton("Continue", scene, settings={"reduced_motion": True})
            button.setProperty("role", role)
            button.setMinimumWidth(104)
            layout.addWidget(button, row, column)
            buttons.append(button)
    scene.show()
    QApplication.processEvents()
    for group in (buttons[:4], buttons[4:]):
        for button in group:
            QApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
        group[0].clearFocus()
        hover = group[1]
        center = hover.rect().center()
        QApplication.sendEvent(hover, QEnterEvent(QPointF(center), QPointF(hover.mapTo(scene, center)),
                                                QPointF(hover.mapToGlobal(center))))
        group[2].setDown(True)
        group[2]._sync_offset(animate=False)
        group[3].setEnabled(False)
    capture(scene, f"button-states-{theme}", output, settle=False)
    scene.close()
    scene.deleteLater()


def save_grayscale(source: Path) -> None:
    image = QImage(str(source)).convertToFormat(QImage.Format.Format_Grayscale8)
    target = source.with_stem(source.stem + "-grayscale")
    if not image.save(str(target)):
        raise OSError(f"Could not write screenshot: {target}")


def capture_board(window: MainWindow, size: int, theme: str, output: Path) -> None:
    path = capture(window, f"game-{size}x{size}-{theme}", output)
    if theme == "dark":
        save_grayscale(path)


def run_theme_screenshots(window: MainWindow, theme: str, output: Path, fixtures: Path,
                          *, include_retro: bool = False) -> None:
    logging.info("--- Capturing screenshots for %s theme ---", theme.upper())
    window.settings.set("theme", theme)
    QTest.qWait(60)

    for page, name in (("home", "home"), ("select", "puzzle-select"), ("settings", "settings"),
                       ("howto", "how-to-play"), ("about", "about")):
        window.show_page(page)
        capture(window, f"{name}-{theme}", output)

    capture_button_states(theme, output)
    window.activateWindow()
    QApplication.processEvents()
    window.show_page("select")
    for name, control in (("slider", window.select.size_slider), ("spinbox", window.select.size_spin),
                          ("difficulty", window.select.difficulty.buttons()[0])):
        control.setFocus(Qt.FocusReason.TabFocusReason)
        assert control.hasFocus()
        capture(window, f"focus-{name}-{theme}", output)
    window.show_page("home")
    window.home.set_continue(True)
    capture_minimum_window(window, f"home-minimum-{theme}", output)
    window.home.set_continue(False)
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

    capture_board(window, 3, theme, output)
    dialog = ConfirmDialog(parent=window, settings=window.preferences)
    window._open_modal(dialog)
    assert dialog.isVisible()
    capture(window, f"confirm-{theme}", output)
    dialog.reject()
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
        capture_board(window, size, theme, output)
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
    logging.info("--- Verifying live theme switches ---")

    def cycle() -> None:
        for pref in ("dark", "light", "system", "dark", "light"):
            window.settings.set("theme", pref)
            QApplication.processEvents()
            assert THEME.current is window._resolve_theme()
            assert window.home.menu_frame.isVisibleTo(window.home) == (not THEME.is_dark)

    window.show_page("home")
    window.activateWindow()
    QApplication.processEvents()
    focused = window.home.buttons["about"]
    focused.setFocus(Qt.FocusReason.TabFocusReason)
    assert focused.hasFocus()
    cycle()
    assert focused.hasFocus()

    window.settings.set("theme", "dark")
    window._start_new(3, "42", "easy")
    wait_for(lambda: window.controller.state is not None and not window.controller.busy)
    window.controller.step()
    wait_for(lambda: not window.controller.busy)
    state_before = window.controller.state
    capture(window, "theme-toggle-before-dark", output)
    cycle()
    assert window.controller.state is state_before
    capture(window, "theme-toggle-after-light", output)

    hidden = next(cell for cell in state_before.cells if cell.status == "hidden")
    window.game.show_popover(hidden.coord)
    popover = window.game.popover
    cycle()
    assert window.game.popover is popover and popover.isVisible()
    popover.close()

    dialog = ConfirmDialog(parent=window, settings=window.preferences)
    window._open_modal(dialog)
    for pref in ("dark", "light", "system", "dark", "light"):
        window.settings.set("theme", pref)
        QApplication.processEvents()
        depth = THEME.geometry.dialog_depth
        assert dialog.isVisible() and dialog.panel.depth == depth
        assert dialog.panel.layout().contentsMargins().bottom() == 22 + depth
        capture(window, f"theme-toggle-dialog-{pref}", output, settle=False)
    dialog.reject()

    window._toggle_pause()
    window._pause_settings()
    settings_dialog = window._settings_dialog
    for pref in ("dark", "light"):
        window.settings.set("theme", pref)
        QApplication.processEvents()
        assert settings_dialog.isVisible()
        assert settings_dialog.panel.depth == THEME.geometry.dialog_depth
        capture(window, f"pause-settings-{pref}", output, settle=False)
    settings_dialog.reject()
    window._resume()

    # Change theme before the first tick, then again mid-reveal while Auto Solve is active.
    window.settings.set("reduced_motion", False)
    window.settings.set("auto_delay", 650)
    window.settings.set("theme", "dark")
    window.controller.toggle_auto()
    assert window.controller.auto_timer.isActive()
    cycle()
    assert window.controller.auto_timer.isActive()
    wait_for(lambda: any("_flip" in card._animations for card in window.game.board.cards.values()))
    window.settings.set("theme", "dark")
    cycle()
    assert window.controller.auto_timer.isActive()
    assert all(card._surface.radius == THEME.geometry.card_radius for card in window.game.board.cards.values())
    capture(window, "theme-toggle-auto-light", output, settle=False)
    window.controller.toggle_auto()
    logging.info("Live theme switches verified on Home, Game, popover, modal and active Auto Solve.")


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
