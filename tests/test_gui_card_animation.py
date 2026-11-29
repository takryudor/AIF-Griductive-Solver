"""Check card animation frames without a wall-clock wait or visible screen."""
from dataclasses import replace
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from src.gui.core.models import CellView, ClueView, PublicState
from src.gui.services.face_repository import FaceRepository
from src.gui.theme.theme import THEME, set_active_theme
from src.gui.widgets.board_widget import BoardWidget
from src.gui.widgets.card_widget import CardWidget


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def portraits(app):
    return FaceRepository()


@pytest.fixture(params=["Light", "Dark"])
def palette(request):
    previous = THEME.current
    set_active_theme(request.param)
    yield
    set_active_theme(previous)


@pytest.fixture
def hidden():
    return CellView("A1", "Alexandra", "Archivist", "face_01")


def make_card(cell, portraits, size=(212, 196), **settings):
    card = CardWidget(cell, portraits, {"animation_ms": 250, **settings})
    card.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    card.resize(*size)
    card.show()
    return card


def snapshot(card):
    return card.grab().toImage()


def changed_pixels(left, right):
    return [(x, y) for y in range(left.height()) for x in range(left.width())
            if left.pixel(x, y) != right.pixel(x, y)]


def freeze_animation(card, attribute):
    animation = card._animations[attribute]
    animation.pause()
    return animation


@pytest.mark.parametrize("status", ["innocent", "criminal"])
def test_flip_reveals_clue_only_in_the_compressed_second_half(portraits, hidden, palette, status):
    clue = ClueView("clue-1", "A1", "PARITY", "Only the eastern row has an odd number of criminals.")
    revealed = replace(hidden, status=status, clue=clue)
    with_clue = make_card(hidden, portraits)
    without_clue = make_card(hidden, portraits)

    for card, final_cell in ((with_clue, revealed), (without_clue, replace(revealed, clue=None))):
        card.update_cell(final_cell)
        freeze_animation(card, "_flip")

    for fraction in (0.0, 0.25, 0.5):
        for card in (with_clue, without_clue):
            card._animation_frame("_flip", fraction)
        assert snapshot(with_clue) == snapshot(without_clue)
        if fraction < 0.5:
            assert clue.text not in with_clue.toolTip()

    midpoint = snapshot(with_clue)
    assert len({midpoint.pixel(x, y) for y in range(midpoint.height())
                for x in range(midpoint.width())}) == 1

    for card in (with_clue, without_clue):
        card._animation_frame("_flip", 0.75)
    assert clue.text in with_clue.toolTip()
    reveal_ink = changed_pixels(snapshot(with_clue), snapshot(without_clue))
    assert reveal_ink
    width = midpoint.width()
    assert all(width // 4 <= x < 3 * width // 4 for x, _ in reveal_ink)


def test_shake_translates_the_clue(portraits, hidden):
    revealed = replace(hidden, status="innocent", clue=ClueView("c", "A1", "PARITY", "Clue text"))
    with_clue = make_card(revealed, portraits)
    without_clue = make_card(replace(revealed, clue=None), portraits)
    still_ink = changed_pixels(snapshot(with_clue), snapshot(without_clue))
    for card in (with_clue, without_clue):
        card.shake()
        freeze_animation(card, "_shake")
        card._animation_frame("_shake", 1 / 12)

    moving_ink = changed_pixels(snapshot(with_clue), snapshot(without_clue))
    assert min(x for x, _ in moving_ink) > min(x for x, _ in still_ink) + 2


def test_hint_pulse_changes_whole_card_and_clears_to_original_frame(portraits, hidden):
    card = make_card(hidden, portraits)
    original = snapshot(card)
    card.pulse()
    freeze_animation(card, "_pulse")
    card._animation_frame("_pulse", 0.5)

    pulse = snapshot(card)
    assert pulse.pixelColor(card.width() // 2, 6) != original.pixelColor(card.width() // 2, 6)
    assert any(32 < x < card.width() - 32 and 32 < y < card.height() - 32
               for x, y in changed_pixels(original, pulse))

    card.clear_pulse()
    assert snapshot(card) == original


@pytest.mark.parametrize("settings", [{"animation_ms": 0}, {"reduced_motion": True}])
def test_motion_off_shows_revealed_face_immediately(portraits, hidden, settings):
    revealed = replace(hidden, status="criminal", clue=ClueView("c", "A1", "PARITY", "Clue text"))
    card = make_card(hidden, portraits, **settings)
    expected = make_card(revealed, portraits, **settings)

    card.update_cell(revealed)
    card.shake()
    card.pulse()
    assert not card._animations
    assert snapshot(card) == snapshot(expected)


def test_board_resize_settles_a_flip_at_its_final_face(app, portraits, hidden):
    board = BoardWidget(portraits, {"animation_ms": 250})
    board.resize(640, 540)
    board.show()
    initial = PublicState("test", 3, [hidden], [], 0, 1)
    revealed = replace(hidden, status="innocent", clue=ClueView("c", "A1", "PARITY", "Clue text"))
    updated = replace(initial, cells=[revealed], solved_count=1)
    board.render_board(initial)
    board.render_board(updated)
    card = board.cards["A1"]
    freeze_animation(card, "_flip")
    card._animation_frame("_flip", 0.25)

    board.resize(680, 560)
    assert not card._animations
    settled = snapshot(card)
    board.render_board(updated, force=True)
    assert settled == snapshot(board.cards["A1"])


def test_next_board_reveal_settles_the_previous_flip(app, portraits, hidden):
    board = BoardWidget(portraits, {"animation_ms": 250})
    other = replace(hidden, coord="B1", name="Binh", face_id="face_02")
    initial = PublicState("test", 3, [hidden, other], [], 0, 2)
    first = replace(initial, cells=[replace(hidden, status="innocent"), other], solved_count=1)
    second = replace(first, cells=[first.cells[0], replace(other, status="criminal")], solved_count=2)
    board.render_board(initial)
    board.render_board(first)
    freeze_animation(board.cards["A1"], "_flip")

    board.render_board(second)
    assert not board.cards["A1"]._animations
    assert "INNOCENT" in board.cards["A1"].accessibleName()
    assert "_flip" in board.cards["B1"]._animations


def test_board_theme_change_settles_a_flip(portraits, hidden, palette):
    board = BoardWidget(portraits, {"animation_ms": 250})
    initial = PublicState("test", 3, [hidden], [], 0, 1)
    updated = replace(initial, cells=[replace(hidden, status="criminal")], solved_count=1)
    board.render_board(initial)
    board.render_board(updated)
    card = board.cards["A1"]
    freeze_animation(card, "_flip")
    card._animation_frame("_flip", 0.25)

    set_active_theme("Light" if THEME.is_dark else "Dark")
    board.apply_settings()
    assert not card._animations
    assert "CRIMINAL" in card.accessibleName()


def test_minimum_five_by_five_card_portrait_and_clue_are_visible(portraits, hidden):
    options = {"size": (124, 79), "font_scale": "large"}
    first = make_card(hidden, portraits, **options)
    second = make_card(replace(hidden, face_id="face_02"), portraits, **options)
    assert len(changed_pixels(snapshot(first), snapshot(second))) > 120

    long_clue = "Only the eastern row has an odd number of criminals, including Bảo and Nguyễn."
    revealed = replace(hidden, status="innocent", clue=ClueView("c", "A1", "PARITY", long_clue))
    first = make_card(revealed, portraits, **options)
    second = make_card(replace(revealed, clue=None), portraits, **options)
    assert changed_pixels(snapshot(first), snapshot(second))
    assert long_clue in first.toolTip()


@pytest.mark.parametrize("locale", ["en", "vi"])
def test_minimum_five_by_five_card_clue_stays_visible_with_tall_linux_fonts(portraits, hidden, palette, monkeypatch, locale):
    from src.gui.core.strings import UI
    from src.gui.theme import theme as theme_mod

    previous_locale = UI.locale
    UI.locale = locale
    monkeypatch.setattr(
        theme_mod,
        "font_family",
        lambda role: "Noto Sans Mono" if role == "mono" else "Noto Sans",
    )
    theme_mod._cached_font.cache_clear()
    try:
        options = {"size": (124, 79), "font_scale": "large"}
        clue_msg = "Trong hàng 1 có đúng 2 tội phạm." if locale == "vi" else "Exactly 2 criminals in row 1."
        revealed = replace(hidden, status="innocent", clue=ClueView("c", "A1", "EXACTLY", clue_msg))
        first = make_card(revealed, portraits, **options)
        second = make_card(replace(revealed, clue=None), portraits, **options)
        assert changed_pixels(snapshot(first), snapshot(second))
    finally:
        UI.locale = previous_locale
        theme_mod._cached_font.cache_clear()
