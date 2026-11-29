"""Automated offscreen checks for Phase A fixes and Wave 2 layered GUI widgets."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QEnterEvent, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from src.gui.core.models import CellView, ClueView, PublicState
from src.gui.core.settings_store import SettingsStore
from src.gui.main_window import MainWindow
from src.gui.pages.game_page import GamePage
from src.gui.pages.settings_page import SettingsPanel
from src.gui.services.face_repository import FaceRepository
from src.gui.theme.contrast import contrast_ratio
from src.gui.theme.theme import DARK_THEME, LIGHT_THEME, THEME, set_active_theme
from src.gui.widgets.card_widget import CardWidget
from src.gui.widgets.confirm_dialog import ConfirmDialog
from src.gui.widgets.home_hero import HomeHero
from src.gui.widgets.raised_dialog import _DialogScrim
from src.gui.widgets.result_dialog import ResultDialog
from src.gui.widgets.segmented_control import SegmentedControl, ToggleSwitch
from src.gui.widgets.toolbar import SegmentedProgressBar


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    application.setStyle("Fusion")
    return application


def test_dark_accent_border_meets_outer_surface_contrast():
    for surface in (DARK_THEME.bg, DARK_THEME.surface, DARK_THEME.surface_raised):
        assert contrast_ratio(DARK_THEME.accent_border, surface) >= 3.0
    assert contrast_ratio(DARK_THEME.on_accent, DARK_THEME.accent) >= 7.5


@pytest.mark.parametrize("theme", [DARK_THEME, LIGHT_THEME], ids=lambda t: t.name)
def test_hidden_card_focus_ring_wraps_base_edge(app, theme):
    previous = THEME.current
    set_active_theme(theme)
    host = QWidget()
    pal = host.palette()
    pal.setColor(QPalette.ColorRole.Window, QColor(theme.bg))
    host.setPalette(pal)
    host.setAutoFillBackground(True)
    host.resize(220, 240)
    card = CardWidget(CellView("A1", "Alice", "Doctor", "face_01"), FaceRepository(), {"reduced_motion": True}, parent=host)
    card.setGeometry(20, 15, 180, 210)
    host.show()
    card.setFocus(Qt.FocusReason.TabFocusReason)
    app.processEvents()
    try:
        mid_x = host.width() // 2
        for state in ("rest", "hover", "pressed"):
            if state == "hover":
                mid = card.rect().center()
                app.sendEvent(card, QEnterEvent(QPointF(mid), QPointF(mid), QPointF(mid)))
            elif state == "pressed":
                QTest.mousePress(card, Qt.MouseButton.LeftButton, pos=QPoint(90, 100))
            app.processEvents()
            im = host.grab().toImage()
            edge_ys = [y for y in range(im.height()) if im.pixelColor(mid_x, y) == QColor(theme.card_hidden_edge)]
            focus_ys = [y for y in range(im.height()) if im.pixelColor(mid_x, y) == QColor(theme.focus)]
            assert focus_ys
            if theme.geometry.card_depth > 0:
                assert edge_ys
                # Bottom of focus ring must sit at or below the bottom of the raised edge.
                assert max(focus_ys) > max(edge_ys)
            else:
                assert not edge_ys
    finally:
        host.close()
        set_active_theme(previous)


def test_raised_dialogs_are_frameless_handle_keys_and_clean_scrim(app):
    host = QWidget()
    host.resize(640, 480)
    host.show()
    app.processEvents()
    try:
        confirm = ConfirmDialog(parent=host, settings={"reduced_motion": True})
        assert bool(confirm.windowFlags() & Qt.WindowType.FramelessWindowHint)
        assert bool(confirm.windowFlags() & Qt.WindowType.NoDropShadowWindowHint)
        assert confirm.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        assert confirm.windowTitle()

        confirm.show()
        app.processEvents()
        assert host.findChildren(_DialogScrim)

        QTest.keyClick(confirm, Qt.Key.Key_Escape)
        app.processEvents()
        assert confirm.result() == ConfirmDialog.DialogCode.Rejected
        assert not [s for s in host.findChildren(_DialogScrim) if s.isVisible()]

        confirm2 = ConfirmDialog(parent=host, settings={"reduced_motion": True})
        confirm2.show()
        app.processEvents()
        confirm2.confirm_button.setFocus(Qt.FocusReason.TabFocusReason)
        QTest.keyClick(confirm2, Qt.Key.Key_Return)
        app.processEvents()
        assert confirm2.result() == ConfirmDialog.DialogCode.Accepted
        assert not [s for s in host.findChildren(_DialogScrim) if s.isVisible()]

        result = ResultDialog({"time": "00:05", "moves": 3, "rejected": 0, "hints": 0}, parent=host, settings={"reduced_motion": True})
        assert bool(result.windowFlags() & Qt.WindowType.FramelessWindowHint)
        result.show()
        app.processEvents()
        QTest.keyClick(result, Qt.Key.Key_Escape)
        app.processEvents()
        assert not result.isVisible()
        assert not [s for s in host.findChildren(_DialogScrim) if s.isVisible()]
    finally:
        host.close()


@pytest.mark.parametrize("total", [9, 16, 25])
def test_segmented_progress_bar_segments_fit_bounds(app, total):
    bar = SegmentedProgressBar()
    bar.resize(260, 12)
    bar.setRange(0, total)
    bar.setValue(total // 2)
    rects = bar.segment_rects()
    assert len(rects) == total
    assert rects[0].left() >= 0.0
    assert rects[-1].right() <= bar.width()
    for prev, curr in zip(rects, rects[1:]):
        assert curr.left() > prev.right()
    bar.show()
    app.processEvents()
    assert not bar.grab().isNull()
    bar.close()


def test_hint_connector_is_mouse_transparent_and_clears_on_actions(app, tmp_path: Path):
    settings = SettingsStore(tmp_path / "settings.ini")
    settings.set("reduced_motion", True)
    mw = MainWindow(settings=settings)
    mw.resize(1280, 800)
    mw.show()
    try:
        puzzle = Path(__file__).resolve().parents[1] / "data" / "puzzles" / "3x3" / "puzzle_3x3_01.json"
        mw.controller.load(puzzle)
        mw.show_page("game")
        QTest.qWait(200)
        assert mw.game.hint_overlay.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        assert mw.game.hint_overlay.focusPolicy() == Qt.FocusPolicy.NoFocus

        mw._hint()
        QTest.qWait(200)
        assert mw.game.hint_overlay.active

        mw.game.clear_highlight()
        assert not mw.game.hint_overlay.active

        mw._hint()
        QTest.qWait(200)
        assert mw.game.hint_overlay.active

        mw.controller.restart()
        QTest.qWait(200)
        assert not mw.game.hint_overlay.active
    finally:
        mw._closing = True
        mw.close()


def test_settings_toggle_and_segmented_preserve_store_keys(app, tmp_path: Path):
    store = SettingsStore(tmp_path / "settings.ini")
    panel = SettingsPanel(store)
    panel.show()
    app.processEvents()
    try:
        theme_ctrl = panel.controls["theme"]
        assert isinstance(theme_ctrl, SegmentedControl)
        theme_ctrl.set_value("dark")
        # Simulate user clicking the Light segment button
        light_btn = next(b for b in theme_ctrl.buttons() if b.value == "light")
        light_btn.click()
        assert store.get("theme") == "light"

        rm_ctrl = panel.controls["reduced_motion"]
        assert isinstance(rm_ctrl, ToggleSwitch)
        before = bool(store.get("reduced_motion"))
        rm_ctrl.click()
        assert bool(store.get("reduced_motion")) is (not before)

        # Speed preset syncs animation_ms store key
        assert panel._speed_presets is not None
        fast_btn = next(b for b in panel._speed_presets.buttons() if b.value == 125)
        fast_btn.click()
        assert int(store.get("animation_ms")) == 125
    finally:
        panel.close()


def test_sample_home_hero_stays_available_but_out_of_the_title_menu(app, tmp_path: Path):
    store = SettingsStore(tmp_path / "settings.ini")
    mw = MainWindow(settings=store)
    mw.show()
    app.processEvents()
    try:
        assert mw.home.findChild(HomeHero) is None
        sample = HomeHero()
        assert sample.focusPolicy() == Qt.FocusPolicy.NoFocus
        assert sample.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    finally:
        mw.close()


@pytest.mark.parametrize("theme", [DARK_THEME, LIGHT_THEME], ids=lambda t: t.name)
def test_auto_solve_button_latches_pressed_and_coral_when_running(app, theme):
    previous = THEME.current
    set_active_theme(theme)
    game = GamePage(FaceRepository(), {"reduced_motion": True})
    game.resize(1280, 800)
    game.show()
    app.processEvents()
    try:
        btn = game.toolbar.auto_button
        game.toolbar.set_auto(False)
        app.processEvents()
        assert btn._offset == 0.0
        game.toolbar.set_auto(True)
        app.processEvents()
        assert btn.isChecked()
        expected_offset = max(0.0, float(theme.geometry.button_depth - 1)) if theme.geometry.button_depth > 0 else 0.0
        assert btn._offset == expected_offset
        fill, _, _, _ = btn._colors()
        assert fill == theme.accent
    finally:
        game.close()
        set_active_theme(previous)
