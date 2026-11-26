"""Exercise the home menu through the window's normal navigation routes."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QSpinBox

from src.gui.core.settings_store import SettingsStore
from src.gui.main_window import MainWindow
from src.gui.services.screenshots import save_screenshot
from src.gui.widgets.retro_overlay import RetroOverlay


@pytest.fixture
def window(tmp_path):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    settings = SettingsStore(tmp_path / "settings.ini")
    settings.set("theme", "dark")
    main = MainWindow(settings=settings)
    main.show()
    app.processEvents()
    try:
        yield main
    finally:
        main.close()
        app.processEvents()


def test_home_arrow_wrap_skips_unavailable_actions_and_enter_navigates(window):
    buttons = window.home.buttons
    assert buttons["continue"].isHidden()
    buttons["load"].setEnabled(False)
    buttons["play"].setFocus()
    QTest.keyClick(buttons["play"], Qt.Key.Key_Up)
    assert buttons["quit"].hasFocus()
    QTest.keyClick(buttons["quit"], Qt.Key.Key_Down)
    assert buttons["play"].hasFocus()
    QTest.keyClick(buttons["play"], Qt.Key.Key_Down)
    assert buttons["watch"].hasFocus()

    buttons["settings"].setFocus()
    QTest.keyClick(buttons["settings"], Qt.Key.Key_Return)
    assert window.current_page == "settings"


def test_tab_and_space_navigate_with_status_bar_scoped_to_other_pages(window):
    assert window.statusBar().isHidden()
    buttons = window.home.buttons
    buttons["play"].setFocus()
    QTest.keyClick(buttons["play"], Qt.Key.Key_Tab)
    assert buttons["load"].hasFocus()
    buttons["howto"].setFocus()
    QTest.keyClick(buttons["howto"], Qt.Key.Key_Space)
    assert window.current_page == "howto"
    assert window.statusBar().isVisible()
    window.show_page("home")
    assert window.statusBar().isHidden()


def test_retro_setting_defaults_on_and_persists(tmp_path):
    settings = SettingsStore(tmp_path / "settings.ini")
    assert settings.get("retro_effect") is True
    settings.set("retro_effect", False)
    assert SettingsStore(tmp_path / "settings.ini").get("retro_effect") is False
    settings.reset()
    assert settings.get("retro_effect") is True


def test_retro_is_click_through_and_pauses_with_page_and_window(window):
    overlay = window.home.retro_overlay

    def running():
        return tuple(timer.isActive() for timer in overlay.findChildren(QTimer))

    assert overlay.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert overlay.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert any(running())
    point = window.home.buttons["settings"].geometry().center()
    assert window.home.childAt(point) is window.home.buttons["settings"]
    window.showMinimized()
    QApplication.processEvents()
    assert not any(running())
    window.showNormal()
    QApplication.processEvents()
    assert any(running())
    window.hide()
    assert not any(running())
    window.show()
    assert any(running())

    window.show_page("settings")
    assert not overlay.isVisible()
    assert not any(running())
    assert window.settings_page.retro_overlay.isVisible()
    window.show_page("home")
    assert not window.settings_page.retro_overlay.isVisible()
    assert any(running())

    window.settings.set("theme", "light")
    assert not any(running())
    window.settings.set("theme", "dark")
    assert any(running())
    window.settings.set("retro_effect", False)
    assert not any(running())


def test_animation_off_disables_retro_until_a_motion_preset_is_selected(window):
    panel = window.settings_page.panel
    presets = {button.value: button for button in panel._speed_presets.buttons()}
    overlay = window.home.retro_overlay
    assert overlay.isVisible()
    presets[0].click()
    assert not overlay.isVisible()
    assert window.settings.get("retro_effect") is True
    presets[250].click()
    assert overlay.isVisible()


def test_report_capture_omits_retro_and_preserves_runtime_state(window, tmp_path):
    window.settings.set("reduced_motion", True)
    clean_reference = save_screenshot(window, tmp_path / "reference.png")
    window.settings.set("reduced_motion", False)
    overlay = window.home.retro_overlay
    overlay._start_tracking()
    retro = save_screenshot(window, tmp_path / "retro.png", include_retro=True)
    clean = save_screenshot(window, tmp_path / "clean.png")
    assert clean.read_bytes() == clean_reference.read_bytes()
    assert clean.read_bytes() != retro.read_bytes()
    assert overlay.isVisible()
    assert window.home.title._tracking


def test_title_menu_fits_minimum_with_continue_and_large_type(window):
    window.home.set_continue(True)
    window.settings.set("font_scale", "large")
    window.resize(2560, 1440)
    QApplication.processEvents()
    window.resize(window.minimumSize())
    QApplication.processEvents()

    home = window.home
    items = [item for key, item in home.buttons.items() if key != "theme" and item.isVisible()]
    assert window.size().toTuple() == (1000, 680)
    assert len(items) == 8
    assert all(home.rect().contains(item.geometry()) and item.height() >= 40 for item in items)
    for upper, lower in zip(items, items[1:]):
        assert upper.geometry().bottom() < lower.geometry().top()
    for label in home._face_labels:
        assert home.rect().contains(label.geometry())
        assert items[-1].geometry().bottom() < label.geometry().top()

def test_hover_and_keyboard_share_one_home_selection(window):
    window.settings.set("retro_effect", False)
    buttons = window.home.buttons
    buttons["quit"].setFocus(Qt.FocusReason.TabFocusReason)

    def has_frame(item):
        photo = window.grab().toImage()
        ratio = photo.devicePixelRatio()
        point = item.mapTo(window, QPoint(0, item.height() // 2))
        y = round(point.y() * ratio)
        unmarked = photo.pixelColor(round((point.x() + 7) * ratio), y)
        marked = photo.pixelColor(round((point.x() + 2) * ratio), y)
        return marked.red() > unmarked.red() + 30

    assert has_frame(buttons["quit"])
    QTest.mouseMove(buttons["about"], buttons["about"].rect().center())
    assert buttons["about"].hasFocus()
    assert [key for key, item in buttons.items() if getattr(item, "selected", False)] == ["about"]
    assert has_frame(buttons["about"])
    assert not has_frame(buttons["quit"])

    QTest.keyClick(buttons["about"], Qt.Key.Key_Up)
    assert buttons["settings"].hasFocus()
    assert [key for key, item in buttons.items() if getattr(item, "selected", False)] == ["settings"]
    QTest.mouseMove(buttons["about"], buttons["about"].rect().center() + QPoint(1, 0))
    assert buttons["about"].hasFocus()
    QTest.keyClick(buttons["about"], Qt.Key.Key_Return)
    assert window.current_page == "about"


def test_only_menu_routes_have_retro(window, tmp_path):
    for name in ("select", "howto", "settings", "about"):
        window.show_page(name)
        assert window.pages[name].retro_overlay.isVisible()
        assert not any(timer.isActive() for timer in window.pages[name].retro_overlay.findChildren(QTimer))
    clean = save_screenshot(window, tmp_path / "secondary-clean.png")
    with_retro = save_screenshot(window, tmp_path / "secondary-retro.png", include_retro=True)
    assert clean.read_bytes() != with_retro.read_bytes()
    assert window.game.findChild(RetroOverlay) is None
    assert window.game.paused_overlay.findChild(RetroOverlay) is None
    window.settings.set("theme", "light")
    assert not window.about.retro_overlay.isVisible()


def test_about_shows_all_project_member_ids(window):
    window.show_page("about")
    visible_text = " ".join(label.text() for label in window.about.findChildren(QLabel) if label.isVisible())
    for name, student_id in (("Dương Phan Minh Trí", "24120470"), ("Võ Lân Tuấn", "24120240"),
                             ("Phạm Anh Tuấn", "24120238"), ("Võ Nguyễn Việt Hoàng", "24120249"),
                             ("Lê Tấn Dũng", "24120290")):
        assert name in visible_text and student_id in visible_text


def test_text_number_and_choice_fields_use_center_alignment(window):
    horizontal = Qt.AlignmentFlag.AlignHCenter
    assert window.select.seed.alignment() & horizontal
    assert window.select.size_spin.alignment() & horizontal
    assert window.game.paused_overlay.size_spin.alignment() & horizontal
    assert all(spin.alignment() & horizontal for spin in window.settings_page.findChildren(QSpinBox))
    window.resize(window.minimumSize())
    window.show_page("select")
    QApplication.processEvents()
    buttons = window.select.difficulty.buttons()
    assert [b.text() for b in buttons] == ["Easy", "Medium", "Hard"]
    for button in buttons:
        assert button.isVisible()
        assert button.width() >= button.fontMetrics().horizontalAdvance(button.text())
        button.click()
        assert window.settings.get("default_difficulty") == button.text().lower()


def test_animation_presets_fit_the_minimum_settings_page(window):
    window.settings.set("font_scale", "large")
    window.resize(window.minimumSize())
    window.show_page("settings")
    QApplication.processEvents()
    for button in window.settings_page.panel._speed_presets.buttons():
        assert button.width() >= button.fontMetrics().horizontalAdvance(button.text()) + 8


def test_retro_switch_thumb_matches_loaded_preference(window):
    switch = window.settings_page.panel.controls["retro_effect"]
    assert switch.isChecked()
    assert switch._pos == 1.0
    window.settings.set("retro_effect", False)
    assert not switch.isChecked()
    assert switch._pos == 0.0
