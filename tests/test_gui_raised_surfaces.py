"""Check the rendered depth of raised controls and the native activation path."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QColor, QEnterEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from src.gui.theme.stylesheet import build_stylesheet
from src.gui.theme.theme import DARK_THEME, LIGHT_THEME, THEME


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    application.setStyle("Fusion")
    return application


def _edge_height(widget, color):
    image = widget.grab().toImage()
    # At the horizontal center, rounded corners can't affect the edge sample.
    return sum(image.pixelColor(image.width() // 2, y) == QColor(color) for y in range(image.height()))


def test_button_depth_changes_with_hover_press_and_disable(app):
    from src.gui.widgets.raised_surface import RaisedButton

    window = QWidget()
    window.resize(200, 100)
    window.setStyleSheet(build_stylesheet(THEME.current))
    button = RaisedButton("", window, settings={"reduced_motion": True})
    button.setGeometry(20, 20, 120, 44)
    clicks = []
    button.clicked.connect(lambda checked=False: clicks.append(checked))
    window.show()
    app.processEvents()

    try:
        app.sendEvent(button, QEvent(QEvent.Type.Leave))
        rest = _edge_height(button, THEME.accent_edge)
        center = button.rect().center()
        app.sendEvent(button, QEnterEvent(QPointF(center), QPointF(button.mapTo(window, center)),
                                          QPointF(button.mapToGlobal(center))))
        hover = _edge_height(button, THEME.accent_edge)
        QTest.keyPress(button, Qt.Key.Key_Space)
        pressed = _edge_height(button, THEME.accent_edge)
        QTest.keyRelease(button, Qt.Key.Key_Space)
        assert clicks == [False]
        button.setEnabled(False)
        assert _edge_height(button, THEME.accent_edge) == 0
        assert (rest, hover, pressed) == (4, 5, 1)
    finally:
        window.close()


@pytest.mark.parametrize("theme", [DARK_THEME, LIGHT_THEME], ids=lambda theme: theme.name)
def test_auto_button_keeps_rounded_corners_and_readable_state_labels(app, theme):
    from src.gui.widgets.raised_surface import RaisedButton

    previous = THEME.current
    THEME.set_theme(theme)
    window = QWidget()
    window.setObjectName("gamePage")
    window.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    window.setStyleSheet(build_stylesheet(theme))
    window.resize(200, 100)
    button = RaisedButton("AUTO", window)
    button.setCheckable(True)
    button.setProperty("role", "auto")
    button.setGeometry(20, 20, 120, 44)
    window.show()
    app.processEvents()

    try:
        app.sendEvent(button, QEvent(QEvent.Type.Leave))
        for checked, enabled, fill, ink in (
            (False, True, theme.button, theme.text),
            (True, True, theme.accent, theme.on_accent),
            (True, False, theme.disabled, theme.text_faint),
        ):
            button.setChecked(checked)
            button.setEnabled(enabled)
            image = window.grab().toImage()
            assert image.pixelColor(20, 20) == QColor(theme.bg)
            assert image.pixelColor(48, 40) == QColor(fill)
            expected_ink = QColor(ink)
            assert any(image.pixelColor(x, y) == expected_ink
                       for x in range(55, 105) for y in range(32, 51))
    finally:
        window.close()
        THEME.set_theme(previous)


def test_focus_ring_appears_only_for_keyboard_navigation(app):
    from src.gui.widgets.raised_surface import RaisedButton

    previous = THEME.current
    THEME.set_theme(DARK_THEME)
    window = QWidget()
    window.setObjectName("homePage")
    window.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    window.setStyleSheet(build_stylesheet(DARK_THEME))
    window.resize(200, 100)
    button = RaisedButton("Play", window, settings={"reduced_motion": True})
    button.setGeometry(20, 20, 140, 44)
    window.show()
    app.processEvents()

    try:
        button.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
        app.processEvents()
        initial = window.grab().toImage()
        assert not any(
            initial.pixelColor(20 + button.width() // 2, y) == QColor(DARK_THEME.focus)
            for y in range(20, 25)
        )

        button.clearFocus()
        button.setFocus(Qt.FocusReason.TabFocusReason)
        app.processEvents()
        tabbed = window.grab().toImage()
        assert any(
            tabbed.pixelColor(20 + button.width() // 2, y) == QColor(DARK_THEME.focus)
            for y in range(20, 25)
        )
    finally:
        window.close()
        THEME.set_theme(previous)
