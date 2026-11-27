"""Check the painted depth and motion of the board's interactive cards."""
from dataclasses import replace
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from tests.test_gui_card_animation import app, freeze_animation, hidden, make_card, palette, portraits, snapshot

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QEnterEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.gui.theme.theme import THEME, set_active_theme


@pytest.fixture(params=["Light"])
def palette(request):
    """Raised 3D edge tests apply to themes with card_depth > 0 (Cute/Light)."""
    previous = THEME.current
    set_active_theme(request.param)
    yield
    set_active_theme(previous)


def surface_ink(image, color):
    return [(x, y) for y in range(image.height()) for x in range(image.width())
            if image.pixelColor(x, y) == QColor(color)]


def test_hidden_card_has_an_edge_that_tapers_away_during_reveal(portraits, hidden, palette):
    card = make_card(hidden, portraits)
    edge = THEME.card_hidden_edge
    if THEME.geometry.card_depth > 0:
        still = surface_ink(snapshot(card), edge)
        assert still

        card.update_cell(replace(hidden, status="criminal"))
        freeze_animation(card, "_flip")
        card._animation_frame("_flip", 0.25)
        turning = surface_ink(snapshot(card), edge)
        assert turning
        assert min(x for x, y in turning) > min(x for x, y in still)
        assert len({y for x, y in turning if x == card.width() // 2}) < len(
            {y for x, y in still if x == card.width() // 2}
        )

        card._animation_frame("_flip", 0.75)
        assert not surface_ink(snapshot(card), edge)
    else:
        still_face = surface_ink(snapshot(card), THEME.hidden)
        assert still_face
        assert not surface_ink(snapshot(card), edge)

        card.update_cell(replace(hidden, status="criminal"))
        freeze_animation(card, "_flip")
        card._animation_frame("_flip", 0.25)
        turning_face = surface_ink(snapshot(card), THEME.hidden)
        assert turning_face
        assert min(x for x, y in turning_face) > min(x for x, y in still_face)
        assert not surface_ink(snapshot(card), edge)

        card._animation_frame("_flip", 0.75)
        assert surface_ink(snapshot(card), THEME.card("criminal")[0])
        assert not surface_ink(snapshot(card), edge)


def test_hidden_edge_shakes_and_pulses_with_the_card(portraits, hidden, palette):
    card = make_card(hidden, portraits)
    edge = THEME.card_hidden_edge
    tracked = edge if THEME.geometry.card_depth > 0 else THEME.hidden
    still = surface_ink(snapshot(card), tracked)
    assert still
    if THEME.geometry.card_depth == 0:
        assert not surface_ink(snapshot(card), edge)

    card.shake()
    freeze_animation(card, "_shake")
    card._animation_frame("_shake", 1 / 12)
    shaking = surface_ink(snapshot(card), tracked)
    assert min(x for x, y in shaking) > min(x for x, y in still)

    card.cancel_animations()
    card.pulse()
    freeze_animation(card, "_pulse")
    card._animation_frame("_pulse", 0.5)
    pulse_frame = snapshot(card)
    pulsing = surface_ink(pulse_frame, tracked)
    assert max(y for x, y in pulsing) < max(y for x, y in still)
    assert surface_ink(pulse_frame, THEME.hint)
    assert not surface_ink(pulse_frame, THEME.focus)


def test_hidden_card_lifts_and_compresses_without_moving_its_base(portraits, hidden, palette):
    card = make_card(hidden, portraits, reduced_motion=True)
    coord = QPoint(card.width() // 2, 1)
    QApplication.sendEvent(card, QEvent(QEvent.Type.Leave))
    rest_frame = snapshot(card)
    rest = surface_ink(rest_frame, THEME.hidden)
    point = QPointF(coord)
    QApplication.sendEvent(card, QEnterEvent(point, point, point))
    hover_frame = snapshot(card)
    hover = surface_ink(hover_frame, THEME.hidden)
    if THEME.geometry.card_depth > 0:
        assert min(y for x, y in hover) == min(y for x, y in rest) - 1

        edge = THEME.card_hidden_edge
        hover_edge = surface_ink(hover_frame, edge)
        QTest.mousePress(card, Qt.MouseButton.LeftButton, pos=coord)
        pressed = surface_ink(snapshot(card), THEME.hidden)
        pressed_edge = surface_ink(snapshot(card), edge)
        assert min(y for x, y in pressed) == min(y for x, y in rest) + 3
        assert max(y for x, y in hover_edge) == max(y for x, y in pressed_edge)
        assert len(pressed_edge) < len(hover_edge)

        QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=coord)
        assert surface_ink(snapshot(card), THEME.hidden) == hover
    else:
        assert min(y for x, y in hover) == min(y for x, y in rest)
        assert surface_ink(hover_frame, THEME.focus)
        assert not surface_ink(hover_frame, THEME.card_hidden_edge)

        QTest.mousePress(card, Qt.MouseButton.LeftButton, pos=coord)
        pressed_frame = snapshot(card)
        pressed = surface_ink(pressed_frame, THEME.hidden_pressed)
        assert pressed
        assert min(y for x, y in pressed) == min(y for x, y in rest)

        QTest.mouseRelease(card, Qt.MouseButton.LeftButton, pos=coord)
        assert surface_ink(snapshot(card), THEME.hidden) == hover
