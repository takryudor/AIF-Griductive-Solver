"""Keep the board and its commands accessible at the minimum window size."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, QSize
from PySide6.QtWidgets import QApplication

from src.gui.core.coords import format_coord
from src.gui.core.models import CellView, PublicState
from src.gui.pages.game_page import GamePage
from src.gui.services.face_repository import FaceRepository
from src.gui.theme.stylesheet import build_stylesheet


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("size", [3, 4, 5])
def test_minimum_game_layout_keeps_board_and_commands_visible(app, size):
    game = GamePage(FaceRepository(), {"reduced_motion": True, "font_scale": "large"})
    game.setStyleSheet(build_stylesheet(font_scale="large"))
    game.resize(1000, 632)  # 680px window with the menu and status bars excluded
    cells = [
        CellView(format_coord(column, row), "Nguyễn Hồng", "Photographer", "example")
        for row in range(size)
        for column in range(size)
    ]
    game.render_state(PublicState("Vietnamese name · " * 20, size, cells, [], 0, len(cells)))
    game.show()
    app.processEvents()

    try:
        assert game.size() == QSize(1000, 632)
        for card in game.board.cards.values():
            assert game.board.rect().contains(card.geometry())
        controls = [game.toolbar.buttons[key] for key in ("hint", "step", "auto")]
        board_bottom = game.board.mapTo(game, game.board.rect().bottomLeft()).y()
        for control in controls:
            assert control.isVisible()
            assert control.mapTo(game, QPoint()).y() > board_bottom
            assert game.rect().contains(control.mapTo(game, control.rect().bottomRight()))
        assert game.rect().contains(game.side_panel.mapTo(game, game.side_panel.rect().bottomRight()))
        assert game.toolbar.puzzle_label.text().endswith("…")
    finally:
        game.close()
