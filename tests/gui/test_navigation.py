"""Whole-window user journeys, independent of engine and agent packages."""
from pathlib import Path
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest

@pytest.fixture
def window(qtbot, tmp_path):
    from src.gui.core.settings_store import SettingsStore
    from src.gui.main_window import MainWindow
    settings = SettingsStore(tmp_path / 'preferences.ini')
    settings.set('reduced_motion', True)
    settings.set('auto_delay', 100)
    widget = MainWindow(settings=settings)
    widget._confirm_discard = lambda: True
    qtbot.addWidget(widget)
    widget.show()
    yield widget
    if widget.result_dialog:
        widget.result_dialog.reject()
    widget.close()

def start(window, qtbot, size=3):
    window._start_new(size, '42', 'easy')
    qtbot.waitUntil(lambda: window.controller.state is not None and not window.controller.busy)
    assert window.current_page == 'game'

def test_home_custom_navigation_and_all_pages(window, qtbot):
    assert window.current_page == 'home'
    QTest.mouseClick(window.home.buttons['play'], Qt.MouseButton.LeftButton)
    assert window.current_page == 'select'
    window.select.size_spin.setValue(7)
    assert window.select.preview.size == 7
    start(window, qtbot, 7)
    assert len(window.game.board.cards) == 49
    for page in ('howto', 'settings', 'about', 'home'):
        window.show_page(page)
        assert window.current_page == page
        assert window.controller.stats.paused
    assert window.home.buttons['continue'].isVisible()
    window.show_page('game')
    assert not window.controller.stats.paused

def test_keyboard_popover_highlight_pause_precedence(window, qtbot):
    start(window, qtbot)
    state = window.controller.state
    hidden = next(c for c in state.cells if c.status == 'hidden')
    card = window.game.board.cards[hidden.coord]
    card.setFocus()
    QTest.keyClick(card, Qt.Key.Key_Return)
    assert window.game.is_popover_open
    window._escape()
    assert not window.game.is_popover_open
    window.game.select_clue(state.revealed_clues[0])
    window._escape()
    assert not window.game.board.has_highlight
    assert not window.pause_open
    window._escape()
    assert window.pause_open
    assert window.controller.stats.paused
    assert not window.controller.auto_timer.isActive()
    window._escape()
    assert not window.pause_open
    assert not window.controller.stats.paused

def test_automatic_completion_result_and_2x_export(window, qtbot, tmp_path):
    start(window, qtbot, 2)
    window.controller.toggle_auto()
    qtbot.waitUntil(lambda: window.controller.state.terminal == 'SOLVED', timeout=5000)
    assert window.result_dialog and window.result_dialog.isVisible()
    assert window.settings.best_time(2) is not None
    window.result_dialog.reject()
    window.result_dialog = None
    path = tmp_path / 'board.png'
    assert window.save_screenshot(path) == path
    assert QImage(str(path)).width() == window.game.width() * 2
    window._restart()
    qtbot.waitUntil(lambda: not window.controller.busy)
    assert window.controller.state.terminal is None

def test_settings_persist_and_no_clipped_board(window, qtbot, tmp_path):
    for size in (2, 3, 5, 7):
        start(window, qtbot, size)
        for width, height in ((1280, 800), (1000, 680)):
            window.resize(width, height)
            qtbot.wait(30)
            for card in window.game.board.cards.values():
                assert window.game.board.rect().contains(card.geometry())
        assert not window.game.findChildren(__import__('PySide6.QtWidgets', fromlist=['QPushButton']).QPushButton, 'demoSize')
    window.settings.set('font_scale', 'large')
    assert window.settings.get('font_scale') == 'large'

def test_inconsistent_adapter_stops_cleanly(qtbot, tmp_path):
    from dataclasses import replace
    from src.gui.core.settings_store import SettingsStore
    from src.gui.main_window import MainWindow
    from src.gui.mock.mock_backend import MockBackend

    class Inconsistent(MockBackend):
        failed = False
        def get_public_state(self):
            state = super().get_public_state()
            return replace(state, terminal='INCONSISTENT') if self.failed else state
        def auto_solve_step(self):
            self.failed = True
            return None

    settings = SettingsStore(tmp_path / 'inconsistent.ini')
    settings.set('reduced_motion', True)
    widget = MainWindow(backend=Inconsistent(), settings=settings)
    widget._confirm_discard = lambda: True
    qtbot.addWidget(widget)
    widget.show()
    qtbot.waitUntil(lambda: widget.controller.state is not None and not widget.controller.busy)
    assert widget.controller.stats.paused  # Home does not consume session time.
    widget.show_page('game')
    widget.controller.manual_step()
    qtbot.waitUntil(lambda: not widget.controller.busy)
    assert widget.game.banner.outcome == 'INCONSISTENT'
    assert widget.controller.stats.paused
    assert not widget.controller.auto_timer.isActive()
    assert not widget.game.toolbar.buttons['hint'].isEnabled()
    widget.close()

def test_help_has_colored_verdict_examples_and_watch_cancel(window):
    from src.gui.widgets.status_banner import StatusBanner
    assert {banner.outcome for banner in window.howto.findChildren(StatusBanner)} == {'ACCEPTED', 'NOT_PROVABLE', 'CONTRADICTED'}
    window._home_action('watch')
    assert window._pending_auto
    window.show_page('home')
    assert not window._pending_auto
    window.settings.set('font_scale', 'large')
    assert window._font_actions['large'].isChecked()
