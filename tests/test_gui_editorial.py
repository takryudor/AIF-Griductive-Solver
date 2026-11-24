"""Cover palette contrast and animation cleanup through the GUI entry points."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionSpinBox

from src.gui.core.settings_store import SettingsStore
from src.gui.main_window import MainWindow
from src.gui.theme.contrast import contrast_ratio, indicator_pairs, text_pairs
from src.gui.theme.theme import (
    DARK_THEME, ENTER_EASING, FAST_MS, FLIP_EASING, FLIP_MS, LIGHT_THEME,
    NORMAL_MS, THEME, motion_duration, ui_font,
)
from src.gui.tools.capture_all_screenshots import wait_for


PUZZLE = Path(__file__).resolve().parents[1] / "data/puzzles/3x3/puzzle_3x3_01.json"


@pytest.fixture(scope="session")
def app():
    application = QApplication.instance() or QApplication([])
    application.setStyle("Fusion")
    return application


@pytest.fixture
def window(app, tmp_path):
    previous = THEME.current
    settings = SettingsStore(tmp_path / "gui.ini")
    settings.set("theme", "dark")
    settings.set("animation_ms", 750)
    window = MainWindow(settings=settings)
    window._confirm_discard = lambda: True
    window.show()
    window.load_puzzle(PUZZLE)
    wait_for(lambda: not window.controller.busy)
    yield window
    window.close()
    app.processEvents()
    THEME.set_theme(previous)


@pytest.mark.parametrize("palette", [DARK_THEME, LIGHT_THEME], ids=lambda theme: theme.name)
def test_theme_contrast(palette):
    assert min(contrast_ratio(*pair) for pair in text_pairs(palette)) >= 4.5
    assert min(contrast_ratio(*pair) for pair in indicator_pairs(palette)) >= 3


@pytest.mark.parametrize("role", ["serif", "sans", "mono"])
def test_installed_fonts_cover_vietnamese_at_readable_size(app, role):
    font = ui_font(role, 9)
    assert font.pixelSize() >= 11
    metrics = QFontMetrics(font)
    assert all(metrics.inFont(character) for character in "ăâđêôơưĐấỗỵộ")


def test_theme_change_and_restart_settle_inflight_flips(window):
    board = window.game.board
    assert window.controller.step()
    wait_for(lambda: not window.controller.busy)
    card = board.cards["A2"]
    animation = card._animations["_flip"]
    assert animation.duration() == motion_duration(window.settings, FLIP_MS)
    assert animation.easingCurve().type() == FLIP_EASING

    window.settings.set("theme", "light")
    assert not card._animations
    assert "CRIMINAL" in card.accessibleName()
    assert THEME.current is LIGHT_THEME

    assert window.controller.step()
    wait_for(lambda: not window.controller.busy)
    old_cards = tuple(board.cards.values())
    assert any(card._animations for card in old_cards)
    window._restart()
    assert all(not card._animations for card in old_cards)
    wait_for(lambda: not window.controller.busy)
    assert board.cards["A2"].cell.status == "hidden"


def test_transient_surfaces_respect_motion_and_page_navigation(window):
    window._toggle_pause()
    pause = window.game.paused_overlay
    fade = pause._fade.animation
    assert fade.duration() == motion_duration(window.settings, NORMAL_MS)
    assert fade.easingCurve().type() == ENTER_EASING
    window._resume()
    assert pause._fade.animation is None

    window.game.show_popover("B1")
    popover = window.game.popover
    assert popover._fade.animation.duration() == motion_duration(window.settings, FAST_MS)
    assert not popover.clue_label.isVisible()
    window.game.close_popover()
    assert popover._fade.animation is None

    window.show_page("settings")
    assert window._fade.animation.duration() == motion_duration(window.settings, NORMAL_MS)
    fading_page = window.settings_page
    window.show_page("home")
    assert fading_page.graphicsEffect() is None
    window.settings.set("reduced_motion", True)
    assert window.home.graphicsEffect() is None
    window.show_page("game")
    assert window.game.graphicsEffect() is None

    window.game.banner.show_status("NOT_PROVABLE", "The verdict needs more evidence.")
    assert window.game.banner._fade.animation is None
    window.settings.set("theme", "system")
    assert THEME.current in (DARK_THEME, LIGHT_THEME)
    QTest.qWait(1)


def test_themed_spin_arrows_still_adjust_auto_solve_delay(window):
    spin = window.game.toolbar.speed_spin
    original = spin.value()
    option = QStyleOptionSpinBox()
    spin.initStyleOption(option)
    for arrow, expected in (
        (QStyle.SubControl.SC_SpinBoxUp, original + spin.singleStep()),
        (QStyle.SubControl.SC_SpinBoxDown, original),
    ):
        rect = spin.style().subControlRect(QStyle.ComplexControl.CC_SpinBox, option, arrow, spin)
        assert rect.isValid()
        QTest.mouseClick(spin, Qt.MouseButton.LeftButton, pos=rect.center())
        assert spin.value() == expected
        assert window.controller.auto_timer.interval() == expected
