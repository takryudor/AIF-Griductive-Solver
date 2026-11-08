"""Regression journeys for modal lifetime, keyboard menus, and settings sync."""
from __future__ import annotations

from pathlib import Path
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog
from shiboken6 import isValid


@pytest.fixture
def shell(qtbot, tmp_path: Path):
    """Use isolated persisted settings and close without interactive prompts."""
    from src.gui.core.settings_store import SettingsStore
    from src.gui.main_window import MainWindow

    settings = SettingsStore(tmp_path / "shell-preferences.ini")
    settings.set("reduced_motion", True)
    settings.set("auto_delay", 100)
    window = MainWindow(settings=settings)
    window._confirm_discard = lambda: True
    qtbot.addWidget(window)
    window.show()
    window.activateWindow()
    qtbot.wait(10)
    yield window
    window.controller.stop_auto()
    if window.result_dialog is not None:
        window.result_dialog.reject()
    if window._error_dialog is not None:
        window._error_dialog.reject()
    if window._settings_dialog is not None:
        window._settings_dialog.reject()
    window.close()


def start(shell, qtbot, size: int = 3) -> None:
    """Start through the shell and wait for serialized backend completion."""
    shell._start_new(size, "42", "easy")
    qtbot.waitUntil(lambda: shell.controller.state is not None and not shell.controller.busy)
    assert shell.current_page == "game"


def test_modal_help_pauses_auto_and_clock_until_dismissed(shell, qtbot):
    start(shell, qtbot, 7)
    shell.controller.toggle_auto()
    assert shell.controller.auto_timer.isActive()
    shell._show_shortcuts()
    qtbot.waitUntil(lambda: shell._error_dialog is not None and shell._error_dialog.isVisible())
    assert shell.controller.stats.paused
    assert not shell.controller.auto_timer.isActive()
    solved = shell.controller.state.solved_count
    elapsed = shell.controller.stats.elapsed
    qtbot.wait(280)
    assert shell.controller.state.solved_count == solved
    assert shell.controller.stats.elapsed == pytest.approx(elapsed, abs=.01)
    shell._error_dialog.reject()
    qtbot.waitUntil(lambda: not shell.controller.stats.paused)


def test_home_and_pause_buttons_accept_space_and_enter(shell, qtbot):
    for key in (Qt.Key.Key_Space, Qt.Key.Key_Return):
        shell.show_page("home")
        play = shell.home.buttons["play"]
        play.setFocus()
        QTest.keyClick(play, key)
        qtbot.waitUntil(lambda: shell.current_page == "select")
    start(shell, qtbot)
    for key in (Qt.Key.Key_Space, Qt.Key.Key_Return):
        shell._toggle_pause()
        assert shell.pause_open
        resume = shell.game.paused_overlay.buttons["resume"]
        resume.setFocus()
        QTest.keyClick(resume, key)
        qtbot.waitUntil(lambda: not shell.pause_open)
        assert not shell.controller.stats.paused


def test_escape_resumes_pause_with_a_selected_clue(shell, qtbot):
    start(shell, qtbot)
    shell.game.select_clue(shell.controller.state.revealed_clues[0])
    assert shell.game.board.has_highlight
    shell._toggle_pause()
    resume = shell.game.paused_overlay.buttons["resume"]
    QTest.keyClick(resume, Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: not shell.pause_open)
    assert not shell.controller.stats.paused


def test_preferences_sync_selection_and_toolbar_without_restarting(shell, qtbot):
    shell.settings.set("default_size", 6)
    shell.settings.set("default_difficulty", "hard")
    shell.settings.set("seed", "a reproducible seed")
    shell.settings.set("auto_delay", 1700)
    shell.show_page("select")
    assert shell.select.size_spin.value() == 6
    assert shell.select.difficulty.currentText().lower() == "hard"
    assert shell.select.seed.text() == "a reproducible seed"
    assert shell.controller.auto_timer.interval() == 1700
    assert shell.game.toolbar.speed_slider.value() == 1700
    assert shell.game.toolbar.speed_spin.value() == 1700
    shell.settings.set("default_size", 4)
    assert shell.select.size_spin.value() == 4
    assert shell.select.preview.size == 4


def test_repeated_modal_settings_are_disposed_after_closing(shell, qtbot):
    from src.gui.pages.settings_page import SettingsPanel

    start(shell, qtbot)
    shell._toggle_pause()
    baseline = len(shell.findChildren(SettingsPanel))
    for _ in range(5):
        shell._pause_settings()
        dialog = shell._settings_dialog
        assert isinstance(dialog, QDialog) and dialog.isVisible()
        assert len(shell.findChildren(SettingsPanel)) == baseline + 1
        dialog.reject()
        qtbot.waitUntil(lambda: not isValid(dialog))
        assert shell._settings_dialog is None
        assert len(shell.findChildren(SettingsPanel)) == baseline
        assert shell.pause_open and shell.controller.stats.paused
