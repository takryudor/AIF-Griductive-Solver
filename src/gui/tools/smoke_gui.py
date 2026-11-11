"""Light navigation/load smoke; automatically uses Qt offscreen without a display."""
from __future__ import annotations

import os
from pathlib import Path
import tempfile
import time
from typing import Callable

if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from ..core.settings_store import SettingsStore
from ..main_window import MainWindow
from ..services.resources import resource_path


def wait_for(predicate: Callable[[], bool], timeout: float = 5) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise TimeoutError('The GUI smoke check timed out.')
        QTest.qWait(10)


def main() -> int:
    app = QApplication.instance() or QApplication([])
    app.setStyle('Fusion')
    with tempfile.TemporaryDirectory(prefix='griductive-smoke-') as folder:
        settings = SettingsStore(Path(folder) / 'settings.ini')
        settings.set('reduced_motion', True)
        window = MainWindow(settings=settings)
        window._confirm_discard = lambda: True
        errors: list[str] = []
        window.controller.error_occurred.connect(errors.append)
        window.show()
        try:
            for page in ('home', 'select', 'settings', 'howto', 'about'):
                window.show_page(page)
                QTest.qWait(10)
                assert window.stack.currentWidget() is window.pages[page]
            for size in (3, 4, 5):
                assert window.controller.load(resource_path(f'mock/puzzles/mock_{size}x{size}.json'))
                wait_for(lambda: not window.controller.busy)
                assert not errors, errors
                initial = window.controller.state
                assert initial is not None and initial.size == size
                assert len(window.game.board.cards) == size * size
                window.show_page('game')
                clue = initial.revealed_clues[0]
                window.game.clues.activate_clue(clue.id)
                assert {c for c, card in window.game.board.cards.items() if card.highlighted} == set(clue.region)
                for theme in ('dark', 'light'):
                    settings.set('theme', theme)
                    assert window.controller.state == initial
                assert window.controller.hint()
                wait_for(lambda: not window.controller.busy)
                assert window.controller.state == initial
                assert window.controller.step()
                wait_for(lambda: not window.controller.busy)
                assert window.controller.state.solved_count == initial.solved_count + 1
                assert window.controller.restart()
                wait_for(lambda: not window.controller.busy)
                assert window.controller.state == initial
                assert not errors, errors
        finally:
            window.close()
            window.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    print('GUI smoke passed: navigation, 3x3/4x4/5x5 loads, highlights, themes, Hint, Step, Restart.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
