"""Exercise gameplay recovery through user-facing controls."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from src.gui.core.settings_store import SettingsStore
from src.gui.main_window import MainWindow
from src.gui.tools.capture_all_screenshots import wait_for
from src.gui.tools.smoke_gui import PUZZLES
from src.gui.widgets.confirm_dialog import ConfirmDialog


PUZZLE = PUZZLES / "3x3" / "puzzle_3x3_01.json"


@pytest.fixture
def window(tmp_path):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    settings = SettingsStore(tmp_path / "settings.ini")
    settings.set("reduced_motion", True)
    view = MainWindow(settings=settings)
    view._confirm_discard = lambda: True
    view.show()
    view.load_puzzle(PUZZLE)
    wait_for(lambda: not view.controller.busy)
    try:
        yield view
    finally:
        view.close()
        app.processEvents()


def play_verdict(window, coord, verdict, outcome):
    outcomes = []

    def on_verdict(result):
        outcomes.append(result.outcome)

    window.controller.verdict_finished.connect(on_verdict)
    try:
        card = window.game.board.cards[coord]
        QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=card.rect().center())
        assert window.game.popover is not None
        popup = window.game.popover
        button = getattr(popup, f"{verdict}_button")
        QTest.mouseClick(button, Qt.MouseButton.LeftButton, pos=button.rect().center())
        wait_for(lambda: not window.controller.busy)
        assert outcomes == [outcome], (window.controller.paused, window.controller.state.terminal, outcomes)
    finally:
        window.controller.verdict_finished.disconnect(on_verdict)


def test_play_again_after_auto_solve_accepts_verdict_buttons(window, monkeypatch):
    initial = window.controller.state
    window.controller.auto_timer.setInterval(1)
    window.game.toolbar.auto_button.click()
    wait_for(lambda: window.result_dialog is not None and not window.controller.busy)
    result = window.result_dialog
    finished = []
    result.finished.connect(finished.append)

    def cancel_export(*args):
        assert window.controller.paused
        return "", ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", cancel_export)
    result.buttons["export"].click()
    assert result.isVisible() and window.controller.paused
    result.buttons["again"].click()
    wait_for(lambda: not window.controller.busy)
    assert len(finished) == 1
    assert window.result_dialog is None
    assert window.controller.state == initial
    play_verdict(window, "A2", "innocent", "CONTRADICTED")
    play_verdict(window, "A2", "criminal", "ACCEPTED")


@pytest.mark.parametrize("action, page", [("new", "select"), ("howto", "howto")])
def test_escape_from_pause_subpage_returns_to_paused_game(window, action, page):
    window.game.toolbar.buttons["menu"].click()
    window.game.paused_overlay.buttons[action].click()
    assert window.current_page == page
    window._escape()
    assert window.current_page == "game"
    assert window.pause_open and window.controller.paused
    window.game.paused_overlay.buttons["resume"].click()
    play_verdict(window, "A2", "criminal", "ACCEPTED")


def test_failed_watch_load_does_not_start_auto_on_following_restart(window, tmp_path):
    window.show_page("home")
    window.home.buttons["watch"].click()
    broken = tmp_path / "broken.json"
    broken.write_text("{}", encoding="utf-8")
    window.load_puzzle(broken)
    wait_for(lambda: window._error_dialog is not None and not window.controller.busy)
    window._error_dialog.reject()
    window.game.toolbar.buttons["restart"].click()
    wait_for(lambda: not window.controller.busy)
    QTest.qWait(20)
    assert not window.controller.auto_timer.isActive()
    play_verdict(window, "A2", "criminal", "ACCEPTED")


def test_finishing_a_step_while_reading_help_keeps_input_available(window):
    controller = window.controller
    remaining = controller.state.total - controller.state.solved_count
    for _ in range(remaining - 1):
        window.game.toolbar.buttons["step"].click()
        wait_for(lambda: not controller.busy)
    assert controller.state.solved_count == controller.state.total - 1
    window.settings.set("latency_ms", 100)
    window.game.toolbar.buttons["step"].click()
    assert controller.busy
    window.actions["howto"].trigger()
    wait_for(lambda: not controller.busy)
    assert window.current_page == "howto"
    assert controller.state.terminal == "SOLVED"
    assert window.result_dialog is None
    window.howto.back_button.click()
    assert window.current_page == "game"
    assert window.result_dialog is not None and window.result_dialog.isVisible()
    result = window.result_dialog
    window.close()
    assert not result.isVisible()
    assert QApplication.activeModalWidget() is None


def test_opening_a_card_transfers_control_from_auto_solve_to_player(window):
    window.controller.auto_timer.setInterval(2000)
    window.game.toolbar.auto_button.click()
    assert window.controller.auto_timer.isActive()
    card = window.game.board.cards["A2"]
    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=card.rect().center())
    assert window.game.is_popover_open
    assert not window.controller.auto_timer.isActive()
    play_verdict(window, "A2", "criminal", "ACCEPTED")


def test_cancel_restart_confirmation_restores_previous_manual_input(window):
    initial = window.controller.state
    override = window._confirm_discard
    del window._confirm_discard

    def cancel_confirmation():
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, ConfirmDialog) and window.controller.paused
        dialog.reject()

    try:
        QTimer.singleShot(0, cancel_confirmation)
        window.game.toolbar.buttons["restart"].click()
    finally:
        window._confirm_discard = override
    assert window.controller.state == initial
    assert not window.controller.paused
    play_verdict(window, "A2", "criminal", "ACCEPTED")


def test_watch_auto_starts_for_the_selected_puzzle(window):
    window.show_page("home")
    window.home.buttons["watch"].click()
    window.select.start_button.click()
    wait_for(lambda: window.controller.auto_timer.isActive())
    assert window.current_page == "game"
    window.game.toolbar.auto_button.click()
    assert not window.controller.auto_timer.isActive()


def test_back_through_nested_help_returns_to_original_pause_menu(window):
    window.game.toolbar.buttons["menu"].click()
    window.game.paused_overlay.buttons["new"].click()
    window.actions["howto"].trigger()
    assert window.current_page == "howto"
    window.howto.back_button.click()
    assert window.current_page == "select"
    window.select.back_button.click()
    assert window.current_page == "game"
    assert window.pause_open and window.controller.paused
