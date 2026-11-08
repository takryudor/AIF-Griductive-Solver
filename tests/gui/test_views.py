"""Offscreen contract tests for the signal-only game view layer."""
from __future__ import annotations
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton
from src.gui.core.models import CellView, ClueView, PublicState


@pytest.fixture(scope="session")
def view_app():
    return QApplication.instance() or QApplication([])


class Faces(QObject):
    reloaded = Signal()

    def pixmap(self, face_id, name, size, status):
        result = QPixmap(size, size)
        result.fill(Qt.GlobalColor.transparent)
        return result

    def clear_scaled(self):
        pass


def state(size=3, revealed=False, name="View test"):
    cells = []
    clues = []
    for column in range(size):
        for row in range(size):
            coord = f"{chr(65 + column)}{row + 1}"
            clue = ClueView(coord, coord, "FUTURE_TYPE", "A very long public clue. " * 8,
                            [f"A{i + 1}" for i in range(size)]) if revealed else None
            cells.append(CellView(coord, f"Resident {coord}", "Cartographer", "face_01",
                                  "innocent" if revealed else "hidden", clue))
            if clue:
                clues.append(clue)
    return PublicState(name, size, cells, clues, len(clues), size * size)


def test_board_rebuild_releases_cards_and_fits_all_sizes(view_app):
    from src.gui.widgets.board_widget import BoardWidget
    board = BoardWidget(Faces(), {"reduced_motion": True})
    board.resize(620, 505)
    board.show()
    for size in (2, 7, 3, 6, 4, 5, 2):
        board.render_board(state(size))
        view_app.processEvents()
        assert len(board.cards) == size * size
        assert len(board.findChildren(type(board.cards["A1"]))) == size * size
        for card in board.cards.values():
            assert board.rect().contains(card.geometry())
            assert card.width() <= 270 and card.height() <= 270
            assert not card.findChildren(QPushButton)
    board.close()


def test_board_highlights_arbitrary_public_regions_and_owner(view_app):
    from src.gui.widgets.board_widget import BoardWidget
    board = BoardWidget(Faces(), {})
    board.render_board(state(3))
    for region in (["A1", "B1", "C1"], ["A1", "A2", "A3"],
                   ["A1", "A2", "B2"], ["A1", "C3"], []):
        board.highlight_cells(region)
        assert {coord for coord, card in board.cards.items() if card.highlighted} == set(region)
        assert board.has_highlight == bool(region)
    board.mark_owner("B2")
    assert board.cards["B2"].owner_marked
    board.clear_highlight()
    assert not any(card.owner_marked for card in board.cards.values())
    board.deleteLater()


def test_board_keyboard_navigation_opens_correct_card(view_app):
    from src.gui.widgets.board_widget import BoardWidget
    board = BoardWidget(Faces(), {})
    board.resize(600, 500)
    board.render_board(state())
    board.show()
    board.activateWindow()
    view_app.processEvents()
    board.cards["A1"].setFocus()
    opened = []
    board.card_activated.connect(opened.append)
    QTest.keyClick(board.cards["A1"], Qt.Key.Key_Right)
    assert board.cards["B1"].hasFocus()
    QTest.keyClick(board.cards["B1"], Qt.Key.Key_Return)
    assert opened == ["B1"]
    board.close()


def test_popover_hidden_verdict_confirms_and_never_displays_clue(view_app):
    from src.gui.widgets.character_popover import CharacterPopover
    cell = state().cells[0]
    popup = CharacterPopover(cell, Faces(), {"confirm_before_verdict": True})
    chosen = []
    popup.verdict_requested.connect(lambda *args: chosen.append(args))
    popup.show()
    popup.criminal_button.click()
    assert not chosen
    popup.criminal_button.click()
    assert chosen == [("A1", "criminal")]
    assert not popup.isVisible()
    assert not popup.clue_label.isVisible()


def test_popover_revealed_clue_emits_public_region(view_app):
    from src.gui.widgets.character_popover import CharacterPopover
    cell = state(revealed=True).cells[0]
    popup = CharacterPopover(cell, Faces(), {})
    selected = []
    popup.clue_selected.connect(selected.append)
    popup.show()
    assert popup.clue_label.text() == cell.clue.text
    assert not popup.criminal_button.isVisible()
    popup.highlight_button.click()
    assert selected == [cell.clue]
    popup.close()


def test_game_page_routes_popovers_pause_and_busy(view_app):
    from src.gui.pages.game_page import GamePage
    page = GamePage(Faces(), {"reduced_motion": True})
    page.resize(1000, 610)
    page.render_state(state(7))
    page.show()
    view_app.processEvents()
    page.show_popover("A1")
    assert page.is_popover_open
    assert page.close_popover()
    assert not page.is_popover_open
    page.show_pause()
    assert page.paused_overlay.isVisible()
    assert page.paused_overlay.geometry() == page.rect()
    page.hide_pause()
    page.set_busy(True)
    assert not page.toolbar.buttons["hint"].isEnabled()
    page.set_busy(False)
    assert page.toolbar.buttons["hint"].isEnabled()
    assert all(page.board.rect().contains(c.geometry()) for c in page.board.cards.values())
    page.close()


def test_clue_panel_toggles_and_tolerates_new_types(view_app):
    from src.gui.widgets.clue_panel import CluePanel
    panel = CluePanel()
    clue = state(revealed=True).revealed_clues[0]
    panel.render_clues([clue])
    selected, cleared = [], []
    panel.clue_selected.connect(selected.append)
    panel.cleared.connect(lambda: cleared.append(True))
    panel.activate_clue(clue.id)
    panel.activate_clue(clue.id)
    assert selected == [clue] and cleared == [True]
    assert panel.list_widget.count() == 1
    panel.deleteLater()


def test_trace_keeps_500_timestamped_entries_and_copies(view_app):
    from src.gui.widgets.trace_log import TraceLog
    trace = TraceLog()
    for index in range(510):
        trace.record(f"Event {index}")
    assert len(trace.entries) == 500
    assert trace.entries[0]["step"] == 11
    assert trace.entries[-1]["message"] == "Event 509"
    assert trace.entries[-1]["timestamp"]
    trace.copy_trace()
    assert "Event 509" in view_app.clipboard().text()
    assert "Event 0\n" not in trace.text.toPlainText()
    trace.deleteLater()


def test_banner_pause_and_toolbar_public_apis(view_app):
    from src.gui.widgets.pause_menu import PauseMenu
    from src.gui.widgets.status_banner import StatusBanner
    from src.gui.widgets.toolbar import ToolbarWidget
    banner = StatusBanner()
    for outcome in ("ACCEPTED", "NOT_PROVABLE", "CONTRADICTED", "SOLVED", "INCONSISTENT", "info"):
        banner.show_status(outcome, "Explanation")
        assert banner.outcome == outcome and banner.message_label.text() == "Explanation"
    pause = PauseMenu()
    actions = []
    pause.action.connect(actions.append)
    pause.buttons["resume"].click()
    assert actions == ["resume"]
    assert pause.size_spin.minimum() == 2 and pause.size_spin.maximum() == 7
    toolbar = ToolbarWidget({})
    toolbar.update_state(state(7))
    toolbar.update_stats({"moves": 9, "rejected": 2, "hints": 1, "time": "01:14"})
    assert toolbar.progress.maximum() == 49
    assert toolbar.timer_label.text() == "01:14"
    assert toolbar.speed_slider.minimum() == 100 and toolbar.speed_slider.maximum() == 2000
    toolbar.set_auto(True)
    assert toolbar.buttons["auto"].isChecked()
    for widget in (banner, pause, toolbar):
        widget.deleteLater()


def test_clue_rows_follow_the_final_viewport_width(view_app):
    from src.gui.widgets.clue_panel import CluePanel
    panel = CluePanel()
    panel.render_clues(state(revealed=True).revealed_clues[:2])
    panel.resize(320, 400)
    panel.show()
    view_app.processEvents()
    row = panel.list_widget.itemWidget(panel.list_widget.item(0))
    assert row.width() >= panel.list_widget.viewport().width() - 20
    assert row.body.height() >= 40
    panel.close()


def test_hidden_cells_ignore_accidentally_supplied_private_clues(view_app):
    from src.gui.widgets.card_widget import CardWidget
    from src.gui.widgets.character_popover import CharacterPopover
    clue = ClueView("secret", "A1", "FACT", "SECRET MUST NEVER BE VISIBLE", ["A1"])
    cell = CellView("A1", "Alven", "Architect", "face_01", "hidden", clue)
    card = CardWidget(cell, Faces(), {})
    popup = CharacterPopover(cell, Faces(), {})
    assert "SECRET" not in card.toolTip()
    assert "SECRET" not in popup.clue_label.text()
    card.deleteLater()
    popup.close()


def test_dismissed_popup_is_destroyed_and_does_not_accumulate(view_app):
    from PySide6.QtCore import QCoreApplication, QEvent
    from src.gui.pages.game_page import GamePage
    page = GamePage(Faces(), {})
    page.render_state(state())
    page.show()
    view_app.processEvents()
    for _ in range(4):
        page.show_popover("A1")
        popup = page.popover
        destroyed = []
        popup.destroyed.connect(lambda: destroyed.append(True))
        popup.hide()
        assert page.popover is None
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        assert destroyed == [True]
    page.close()


def test_tooltip_setting_is_applied_on_first_render_and_changes(view_app):
    from src.gui.pages.game_page import GamePage
    settings = {"tooltips": False}
    page = GamePage(Faces(), settings)
    page.render_state(state(revealed=True))
    assert all(not card.toolTip() for card in page.board.cards.values())
    assert not page.toolbar.puzzle_label.toolTip()
    assert not page.clues.list_widget.item(0).toolTip()
    settings["tooltips"] = True
    page.apply_settings()
    assert page.clues.list_widget.item(0).toolTip()
    page.deleteLater()


@pytest.mark.parametrize('tier,width,height', [('large', 200, 180), ('medium', 118, 90), ('compact', 82, 60)])
def test_revealed_cards_show_clue_beneath_character_in_every_density(view_app, tier, width, height):
    from PySide6.QtWidgets import QLabel
    from src.gui.widgets.card_widget import CardWidget
    clue = ClueView('visible', 'A1', 'FACT', 'A1 is innocent.', ['A1'])
    cell = CellView('A1', 'Adera', 'Botanist', 'face_01', 'innocent', clue)
    card = CardWidget(cell, Faces(), {'reduced_motion': True}, tier)
    card.resize(width, height)
    card.show()
    view_app.processEvents()
    preview = card.findChild(QLabel, 'cardClue')
    assert preview is not None and preview.isVisible()
    assert preview.text().startswith('A1')
    assert preview.toolTip() == clue.text
    assert card.rect().contains(preview.geometry())
    assert preview.y() > card.height() / 2
    opened = []
    card.activated.connect(opened.append)
    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=preview.geometry().center())
    assert opened == ['A1']
    card.close()
    card.deleteLater()


def test_hidden_card_clue_caption_never_exposes_private_content(view_app):
    from PySide6.QtWidgets import QLabel
    from src.gui.widgets.card_widget import CardWidget
    from src.gui.core.strings import UI
    clue = ClueView('secret', 'A1', 'FACT', 'PRIVATE CONTENT', ['A1'])
    cell = CellView('A1', 'Adera', 'Botanist', 'face_01', 'hidden', clue)
    card = CardWidget(cell, Faces(), {'reduced_motion': True}, 'compact')
    card.resize(82, 60)
    card.show()
    view_app.processEvents()
    preview = card.findChild(QLabel, 'cardClue')
    assert preview is not None and preview.text() == UI.clue_hidden
    assert 'PRIVATE' not in preview.toolTip() + card.toolTip()
    card.close()
    card.deleteLater()
