"""Geometry and live restyling of the shared Qt surfaces."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QFontMetrics
from PySide6.QtWidgets import QApplication, QVBoxLayout

from src.gui.core.settings_store import SettingsStore
from src.gui.main_window import MainWindow
from src.gui.theme.theme import DARK_THEME, LIGHT_THEME, THEME, set_active_theme
from src.gui.widgets.confirm_dialog import ConfirmDialog
from src.gui.widgets.raised_surface import RaisedPanel


@pytest.fixture
def window(tmp_path):
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    before = THEME.current
    settings = SettingsStore(tmp_path / "settings.ini")
    settings.set("reduced_motion", True)
    window = MainWindow(settings=settings)
    window.show()
    app.processEvents()
    yield window
    window.close()
    set_active_theme(before)


def test_surface_tokens_and_live_panel_margins(window):
    panel = RaisedPanel(window)
    panel.resize(200, 100)
    QVBoxLayout(panel)
    panel.set_face_margins(12, 12, 12, 12)
    for name, mode, depth, radius in (("dark", "noir", 0, 8), ("light", "cute", 6, 8),
                                      ("dark", "noir", 0, 8)):
        window.settings.set("theme", name)
        panel.show()
        assert THEME.surface_style == mode
        assert panel.depth == depth
        assert panel._surface.radius == radius
        assert panel.face_rect().height() == 100 - depth
        assert panel.layout().contentsMargins().bottom() == 12 + depth
    assert DARK_THEME.geometry.card_depth == DARK_THEME.geometry.button_depth == DARK_THEME.geometry.dialog_depth == 0
    assert (LIGHT_THEME.geometry.card_depth, LIGHT_THEME.geometry.button_depth,
            LIGHT_THEME.geometry.dialog_depth) == (4, 4, 8)
    cute = LIGHT_THEME.geometry
    assert (cute.card_radius, cute.input_radius, cute.button_radius) == (6, 5, 8)
    assert (cute.choice_radius, cute.pill_radius) == (10, 999)


def test_home_frame_and_open_dialog_restyle(window):
    window.resize(window.minimumSize())
    window.home.set_continue(True)
    dialog = ConfirmDialog(parent=window, settings=window.preferences)
    dialog.open()
    try:
        for name, depth in (("light", 8), ("dark", 0), ("light", 8)):
            window.settings.set("theme", name)
            QApplication.processEvents()
            assert window.home.menu_frame.isVisibleTo(window.home) == (name == "light")
            assert dialog.isVisible()
            assert dialog.panel.depth == depth
            expected_margin = depth if dialog.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground) else 0
            assert dialog.layout().contentsMargins().bottom() == expected_margin
            assert dialog.panel.layout().contentsMargins().bottom() == 22 + depth
            assert window.home.title._text.size().width() <= window.home.title.width()
            title = window.home.title
            assert title.height() >= QFontMetrics(title._font).height()
            assert window.home.rect().contains(window.home._face_labels[-1].mapTo(window.home, QPoint()))
    finally:
        dialog.reject()


def test_noir_button_has_no_edge_and_uses_state_colors(window):
    button = window.home.buttons["theme"]
    window.settings.set("theme", "dark")
    button._hovered = False
    button.setDown(False)
    assert button._colors()[0] == DARK_THEME.button
    button._hovered = True
    assert button._colors()[0] == DARK_THEME.secondary_hover
    button.setDown(True)
    assert button._colors()[0] == DARK_THEME.secondary_pressed
    button.setEnabled(False)
    assert button._colors()[0] == DARK_THEME.disabled
    assert button.grab().toImage().pixelColor(button.width() // 2, button.height() - 4) != QColor(DARK_THEME.button_edge)


@pytest.mark.parametrize("theme", [DARK_THEME, LIGHT_THEME], ids=lambda theme: theme.name)
def test_pressed_text_and_card_outline_contrast(theme):
    from src.gui.theme.contrast import contrast_ratio, indicator_pairs, luminance, text_pairs

    assert min(contrast_ratio(*pair) for pair in text_pairs(theme)) >= 4.5
    assert min(contrast_ratio(*pair) for pair in indicator_pairs(theme)) >= 3
    if theme.surface_style == "noir":
        assert luminance(theme.hidden_border) > max(luminance(theme.criminal_border), luminance(theme.innocent_border))


def test_noir_card_uses_the_flat_face_through_the_reveal(window):
    from dataclasses import replace

    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QEnterEvent
    from PySide6.QtTest import QTest

    from src.gui.core.models import CellView
    from src.gui.widgets.card_widget import CardWidget

    window.settings.set("theme", "dark")
    window.settings.set("reduced_motion", False)
    hidden = CellView("A1", "Alice", "Doctor", "face_01")
    card = CardWidget(hidden, window.faces, window.preferences, parent=window.home)
    card.setGeometry(30, 100, 190, 170)
    card.show()
    center = card.rect().center()
    background_sample = QPoint(center.x(), 10)

    def pixel(point):
        return card.grab().toImage().pixelColor(point)

    QApplication.sendEvent(card, QEvent(QEvent.Type.Leave))
    assert pixel(background_sample) == QColor(DARK_THEME.hidden)
    inside = QPointF(center)
    QApplication.sendEvent(card, QEnterEvent(inside, inside, inside))
    assert pixel(QPoint(center.x(), 6)) == QColor(DARK_THEME.focus)
    window.settings.set("reduced_motion", True)
    QTest.mousePress(card, Qt.MouseButton.LeftButton, pos=center)
    assert pixel(background_sample) == QColor(DARK_THEME.hidden_pressed)
    QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=center)
    window.settings.set("reduced_motion", False)
    card.update_cell(replace(hidden, status="criminal"))
    card._animations["_flip"].pause()
    for progress in (0.0, 0.25, 0.5, 0.75, 1.0):
        card._animation_frame("_flip", progress)
        expected = "hidden" if progress < 0.5 else "criminal"
        assert card._visible_cell.status == expected
        if progress == 0.5:
            assert pixel(background_sample) != QColor(DARK_THEME.criminal)
        else:
            assert pixel(background_sample) == QColor(DARK_THEME.card(expected)[0])
        assert pixel(QPoint(center.x(), card.height() - 4)) != QColor(DARK_THEME.card_hidden_edge)
    card.hide()


def test_noir_auto_button_stays_flat_when_latched(window):
    window.settings.set("theme", "dark")
    button = window.game.toolbar.auto_button
    window.game.toolbar.set_auto(True)
    assert button.isChecked()
    assert button._offset == 0
    assert button._colors()[0] == DARK_THEME.accent
    window.settings.set("theme", "light")
    assert button.isChecked()
    assert button._offset == LIGHT_THEME.geometry.button_depth - 1
