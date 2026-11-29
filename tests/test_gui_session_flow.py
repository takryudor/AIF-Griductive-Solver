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


@pytest.mark.parametrize("language", ["en", "vi"])
def test_saved_confirmation_preference_does_not_block_first_verdict_click(window, language):
    window.settings.set("confirm_before_verdict", True)
    window.settings.set("language", language)

    play_verdict(window, "A2", "innocent", "CONTRADICTED")
    play_verdict(window, "A2", "criminal", "ACCEPTED")


def card_face_color(window, coord):
    card = window.game.board.cards[coord]
    image = card.grab().toImage()
    return image.pixelColor(image.width() // 4, image.height() // 2)


def test_selecting_clue_dims_only_unrelated_cards(window):
    before = card_face_color(window, "C3")
    target_before = card_face_color(window, "A2")
    owner_before = card_face_color(window, "A1")

    window.game.clues.activate_clue("clue_A1")

    assert card_face_color(window, "C3").value() < before.value()
    assert card_face_color(window, "A2") == target_before
    assert card_face_color(window, "A1") == owner_before
    window._escape()
    assert card_face_color(window, "C3") == before


def test_hint_dims_other_cards_and_clears_when_used(window):
    before = card_face_color(window, "C3")
    target_before = card_face_color(window, "A2")

    window.game.toolbar.buttons["hint"].click()
    wait_for(lambda: not window.controller.busy)

    assert window.game.hint_overlay.active
    assert card_face_color(window, "C3").value() < before.value()
    assert card_face_color(window, "A2") == target_before
    play_verdict(window, "A2", "criminal", "ACCEPTED")
    assert not window.game.hint_overlay.active
    window._escape()
    assert card_face_color(window, "C3") == before


def test_hint_and_step_show_both_clues_for_seed_161108617(window):
    window._start_new(5, "161108617", "hard")
    wait_for(lambda: not window.controller.busy, timeout=25)
    assert window.controller.state.solved_count == 2

    window.game.toolbar.buttons["hint"].click()
    wait_for(lambda: not window.controller.busy)

    assert len(window.game.clues.list_widget.selectedItems()) == 2
    banner = window.game.banner.message_label.text()
    assert ". Combine the clues at " in banner
    assert all(coord in banner for coord in ("D5", "E3", "A5"))
    bright = {coord for coord, card in window.game.board.cards.items() if not card._dimmed}
    assert bright == {"E3", "A5", "D5", "A2"}
    assert window.controller.state.solved_count == 2

    window.settings.set("language", "vi")
    QApplication.processEvents()
    vi_banner = window.game.banner.message_label.text()
    assert "Kết hợp manh mối ở các ô " in vi_banner
    assert all(coord in vi_banner for coord in ("D5", "E3", "A5"))
    assert {coord for coord, card in window.game.board.cards.items() if not card._dimmed} == {"E3", "A5", "D5", "A2"}
    window.settings.set("language", "en")
    QApplication.processEvents()

    window.game.toolbar.buttons["step"].click()
    wait_for(lambda: not window.controller.busy)
    assert len(window.game.clues.list_widget.selectedItems()) == 2
    assert window.controller.state.solved_count == 3
    window.game.clues.activate_clue("clue-E3")
    assert len(window.game.clues.list_widget.selectedItems()) == 1
    window._escape()
    assert not window.game.clues.list_widget.selectedItems()
    assert not any(card._dimmed for card in window.game.board.cards.values())


def test_play_again_after_auto_solve_accepts_verdict_buttons(window, monkeypatch):
    initial = window.controller.state
    window.controller.auto_timer.setInterval(1)
    window.game.toolbar.auto_button.click()
    wait_for(lambda: window.result_dialog is not None and not window.controller.busy)
    assert not any(card._dimmed for card in window.game.board.cards.values())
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


def test_language_switch_from_pause_preserves_game_and_vietnamese_glyphs(window, tmp_path):
    from PySide6.QtGui import QFontMetrics
    from src.gui.pages.settings_page import SettingsPanel
    from src.gui.core.clue_text import clue_text
    from src.gui.theme.theme import ui_font

    window.load_puzzle(PUZZLES / "5x5" / "puzzle_5x5_03.json")
    wait_for(lambda: not window.controller.busy)
    window.controller.manual_step()
    wait_for(lambda: not window.controller.busy)
    state = window.controller.state
    entries = window.game.trace.entries
    window.game.toolbar.buttons["menu"].click()
    window.game.paused_overlay.buttons["settings"].click()
    dialog = window._settings_dialog
    dialog.findChild(SettingsPanel).controls["language"].buttons()[1].click()
    QApplication.processEvents()

    assert dialog.windowTitle() == "Cài đặt"
    assert window.home.buttons["play"].text() == "Chơi"
    assert window.controller.state == window.game.state == state
    assert window.game.trace.entries == entries
    assert window.game.paused_overlay.isVisible()
    assert SettingsStore(tmp_path / "settings.ini").get("language") == "vi"
    assert [button.text() for button in window.select.difficulty.buttons()] == ["Dễ", "Trung bình", "Khó"]
    assert window.select.difficulty.current_value() == "easy"
    for role in ("sans", "serif", "mono"):
        metrics = QFontMetrics(ui_font(role))
        assert all(metrics.inFont(c) for c in "ĂÂĐÊÔƠƯăâđêôơưẮằẾễỘờỨựỲỹ")
    vi_clues = [clue_text(c) for c in state.revealed_clues]
    dialog.accept()
    window.settings.set("language", "en")
    assert window.home.buttons["play"].text() == "Play"
    assert vi_clues != [clue_text(c) for c in state.revealed_clues]
    assert window.controller.state == state


def test_terminal_state_locks_menu_pause_cards_and_popover(window):
    from dataclasses import replace

    # 1. Verify SOLVED terminal locks menu actions and pause hint button.
    window.controller.auto_timer.setInterval(1)
    window.game.toolbar.auto_button.click()
    wait_for(lambda: window.result_dialog is not None and not window.controller.busy)
    window.result_dialog.close()
    QApplication.processEvents()
    assert window.controller.state.terminal == "SOLVED"
    for key in ("hint", "auto", "step"):
        assert not window.actions[key].isEnabled()
    assert window.actions["restart"].isEnabled()
    assert not window.game.paused_overlay.buttons["hint"].isEnabled()

    # Revealed cards remain clickable to inspect clues.
    revealed_card = window.game.board.cards["A1"]
    QTest.mouseClick(revealed_card, Qt.MouseButton.LeftButton, pos=revealed_card.rect().center())
    assert window.game.is_popover_open
    window.game.close_popover()

    # 2. Verify INCONSISTENT terminal with hidden cards locks hidden card & popover verdicts.
    window.game.toolbar.buttons["restart"].click()
    wait_for(lambda: not window.controller.busy)
    inconsistent = replace(window.controller.state, terminal="INCONSISTENT")
    window.controller.state = inconsistent
    window._state_changed(inconsistent)
    for key in ("hint", "auto", "step"):
        assert not window.actions[key].isEnabled()
    assert not window.game.paused_overlay.buttons["hint"].isEnabled()

    hidden_card = window.game.board.cards["A2"]
    assert not hidden_card._interactive
    assert hidden_card.cursor().shape() == Qt.CursorShape.ArrowCursor
    QTest.mouseClick(hidden_card, Qt.MouseButton.LeftButton, pos=hidden_card.rect().center())
    assert not window.game.is_popover_open

    # Direct show_popover on hidden card at terminal still disables verdict buttons & C/I keys.
    window.game.show_popover("A2")
    assert window.game.is_popover_open
    popup = window.game.popover
    assert not popup.criminal_button.isVisible()
    assert not popup.innocent_button.isVisible()
    verdicts = []
    popup.verdict_requested.connect(lambda c, v: verdicts.append((c, v)))
    QTest.keyClick(popup, Qt.Key.Key_C)
    QTest.keyClick(popup, Qt.Key.Key_I)
    assert verdicts == []
    window.game.close_popover()


def test_watch_auto_waits_for_crt_transition_before_starting(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = SettingsStore(tmp_path / "crt_settings.ini")
    settings.set("reduced_motion", False)
    settings.set("animation_ms", 40)
    view = MainWindow(settings=settings)
    view._confirm_discard = lambda: True
    view.resize(1100, 720)
    view.show()
    try:
        view.home.buttons["watch"].click()
        app.processEvents()
        view.select.start_button.click()
        wait_for(lambda: not view.controller.busy)
        assert view._crt_transition.isVisible()
        assert not view.controller.auto_timer.isActive()
        wait_for(lambda: not view._crt_transition.isVisible() and view.controller.auto_timer.isActive())
        assert view.current_page == "game"
        view.controller.stop_auto()
    finally:
        view._closing = True
        view.close()
        app.processEvents()


def test_failed_load_from_select_restores_select_page(tmp_path):
    app = QApplication.instance() or QApplication([])
    settings = SettingsStore(tmp_path / "load_err.ini")
    settings.set("reduced_motion", True)
    view = MainWindow(settings=settings)
    view.show()
    try:
        view.home.buttons["play"].click()
        assert view.current_page == "select"
        broken = tmp_path / "broken.json"
        broken.write_text("{not-valid", encoding="utf-8")
        view.load_puzzle(broken)
        wait_for(lambda: view._error_dialog is not None and not view.controller.busy)
        assert view.current_page == "select"
        assert view._back_pages == ["home"]
        view._error_dialog.reject()
    finally:
        view._closing = True
        view.close()
        app.processEvents()


def test_retro_overlay_cache_tracks_theme_and_empty_fallback(window):
    from PySide6.QtGui import QImage, QPainter
    from src.gui.theme.theme import DARK_THEME, LIGHT_THEME, THEME, set_active_theme
    from src.gui.widgets.retro_overlay import RetroOverlay

    previous = THEME.current
    try:
        overlay = RetroOverlay(window.home, full_vhs=True)
        overlay.resize(0, 0)
        image = QImage(32, 32, QImage.Format.Format_ARGB32)
        painter = QPainter(image)
        assert overlay.paint_backdrop(painter) is False

        set_active_theme(DARK_THEME)
        overlay.resize(64, 48)
        assert overlay.paint_backdrop(painter) is True
        dark_key = overlay._vignette_key
        assert dark_key is not None and dark_key[3] == DARK_THEME.bg

        set_active_theme(LIGHT_THEME)
        assert overlay.paint_backdrop(painter) is True
        assert overlay._vignette_key[3] == LIGHT_THEME.bg
        assert overlay._vignette_key != dark_key
        painter.end()
        overlay.deleteLater()
    finally:
        set_active_theme(previous)


def test_font_scale_syncs_board_busy_overlay_and_status_banner(window):
    window.settings.set("font_scale", "small")
    QApplication.processEvents()
    small_board = window.game.board._label_font.pixelSize()
    small_busy = window.game.busy_overlay._label_font.pixelSize()
    small_banner = window.game.banner.title_label.font().pixelSize()

    window.settings.set("font_scale", "large")
    QApplication.processEvents()
    assert window.game.board._label_font.pixelSize() > small_board
    assert window.game.busy_overlay._label_font.pixelSize() > small_busy
    assert window.game.banner.title_label.font().pixelSize() > small_banner


def test_shortcuts_dialog_is_tracked_separately_from_error_dialog(window):
    window._show_shortcuts()
    assert window._shortcuts_dialog is not None
    assert window._error_dialog is None
    shortcuts_box = window._shortcuts_dialog

    window._show_error("Sample error")
    assert window._error_dialog is not None
    assert window._shortcuts_dialog is shortcuts_box
    assert window._error_dialog is not shortcuts_box

    window._error_dialog.reject()
    assert window._error_dialog is None
    assert window._shortcuts_dialog is shortcuts_box

    shortcuts_box.reject()
    assert window._shortcuts_dialog is None


def test_language_switch_preserves_banner_updates_shortcuts_and_disconnects_old_panel(tmp_path, monkeypatch):
    from src.gui.core.strings import UI
    from src.gui.pages.settings_page import SettingsPanel

    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    calls = []
    original_load = SettingsPanel._load

    def spy_load(panel, *args):
        calls.append((id(panel), args))
        return original_load(panel, *args)

    monkeypatch.setattr(SettingsPanel, "_load", spy_load)

    settings = SettingsStore(tmp_path / "lang_settings.ini")
    settings.set("reduced_motion", True)
    window = MainWindow(settings=settings)
    window._confirm_discard = lambda: True
    window.show()
    try:
        window.load_puzzle(PUZZLE)
        wait_for(lambda: not window.controller.busy)

        window._hint()
        wait_for(lambda: not window.controller.busy)
        en_banner = window.game.banner.message_label.text()
        assert en_banner != UI.ready

        window._show_shortcuts()
        shortcuts_box = window._shortcuts_dialog
        assert shortcuts_box is not None
        assert shortcuts_box.windowTitle() == "Keyboard Shortcuts"

        old_page_panel_id = id(window.settings_page.panel)
        window.game.toolbar.buttons["menu"].click()
        window.game.paused_overlay.buttons["settings"].click()
        dialog = window._settings_dialog
        old_panel = dialog.findChild(SettingsPanel)
        old_panel_id = id(old_panel)

        old_panel.controls["language"].buttons()[1].click()
        QApplication.processEvents()

        assert window.game.banner.message_label.text() != UI.ready
        assert window.game.banner.message_label.text() != en_banner
        assert "suy luận" in window.game.banner.message_label.text().lower()
        assert shortcuts_box.windowTitle() == "Phím tắt"
        assert "Phím mũi tên" in shortcuts_box.text()

        calls.clear()
        window.settings.set("tooltips", False)
        QApplication.processEvents()
        assert [args for pid, args in calls if pid in (old_panel_id, old_page_panel_id)] == []

        # Verify Vietnamese trace log contains proved role and support clues.
        dialog.accept()
        shortcuts_box.reject()
        window.game.paused_overlay.buttons["resume"].click()
        window.controller.manual_step()
        wait_for(lambda: not window.controller.busy)
        last_trace = window.game.trace.entries[-1]["message"]
        assert "Đã xác nhận" in last_trace
        assert ("TỘI PHẠM" in last_trace or "VÔ TỘI" in last_trace)
        assert "căn cứ:" in last_trace

        window.settings.set("language", "en")
        QApplication.processEvents()
        assert "proved" in window.game.banner.message_label.text() or "→" in window.game.banner.message_label.text()
    finally:
        window._closing = True
        window.close()
        app.processEvents()
