"""Exercise the default desktop backend with official puzzles in Qt offscreen."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import tempfile
import time
from typing import Callable

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from ..app import GriductiveApp
from ..core.settings_store import SettingsStore
from ..mock.puzzle_factory import generate

PUZZLES = Path(__file__).resolve().parents[3] / "data" / "puzzles"
REQUIRED_PUZZLES = {
    *(f"{size}x{size}/puzzle_{size}x{size}_{number:02}.json"
      for size, count in ((3, 5), (4, 5), (5, 3)) for number in range(1, count + 1)),
    "extensions/puzzle_ext_compare_3x3_01.json",
    "extensions/puzzle_ext_mixed_4x4_01.json",
    "extensions/puzzle_ext_parity_3x3_01.json",
}
COMPOUND_PUZZLES = {
    "puzzle_ext_all_5x5_01",
    "puzzle_ext_compound_3x3_01",
    "puzzle_ext_compound_4x4_01",
    "puzzle_ext_compound_hard_5x5_01",
}


def wait_for(predicate: Callable[[], bool], timeout: float = 10) -> None:
    deadline = time.monotonic() + timeout
    while not predicate():
        if time.monotonic() > deadline:
            raise TimeoutError("The GUI smoke check timed out.")
        QTest.qWait(10)


def check_rejected_load(window: GriductiveApp, path: Path, errors: list[str], *reasons: str) -> None:
    previous = window.controller.state
    logging.disable(logging.CRITICAL)
    try:
        window.load_puzzle(path)
        wait_for(lambda: not window.controller.busy)
    finally:
        logging.disable(logging.NOTSET)
    assert len(errors) == 1 and all(reason in errors[0] for reason in reasons), (path, errors)
    assert window.controller.state == previous, path
    assert window._error_dialog is not None and window._error_dialog.isVisible()
    window._error_dialog.close()
    errors.clear()


def check_official_puzzles(window: GriductiveApp, errors: list[str]) -> tuple[int, int]:
    controller = window.controller
    count = 0
    rejected = 0
    saw_overlap = saw_parity = False
    missing = {path for path in REQUIRED_PUZZLES if not (PUZZLES / path).is_file()}
    assert not missing, f"Missing official puzzles: {sorted(missing)}"
    for folder in ("3x3", "4x4", "5x5", "extensions"):
        for path in sorted((PUZZLES / folder).glob("*.json")):
            if folder == "extensions" and path.stem in COMPOUND_PUZZLES:
                check_rejected_load(window, path, errors, "Unsupported clue type", ": COMPOUND")
                rejected += 1
                continue
            window.load_puzzle(path)
            wait_for(lambda: not controller.busy)
            initial = controller.state
            assert initial is not None and initial.puzzle_name == path.stem, (path, initial)
            assert len(window.game.board.cards) == initial.size ** 2
            assert all(cell.clue is None for cell in initial.cells if cell.status == "hidden")
            assert controller.hint()
            wait_for(lambda: not controller.busy)
            assert controller.state == initial, path
            assert controller.step()
            wait_for(lambda: not controller.busy)
            assert controller.state.solved_count == initial.solved_count + 1, path

            if folder == "extensions":
                checked_clues = set()
                while controller.state.terminal is None:
                    for clue in controller.state.revealed_clues:
                        if clue.id in checked_clues:
                            continue
                        checked_clues.add(clue.id)
                        if clue.type == "PARITY":
                            window.game.select_clue(clue)
                            assert {coord for coord, card in window.game.board.cards.items()
                                    if card.highlighted} == set(clue.region)
                            saw_parity = True
                        if clue.type == "COMPARE_COUNT":
                            left, right = map(set, clue.regions)
                            window.game.clear_highlight()
                            window.game.clues.activate_clue(clue.id)
                            for theme in ("dark", "light"):
                                settings_state = controller.state
                                window.settings.set("theme", theme)
                                assert controller.state == settings_state
                                for coord, card in window.game.board.cards.items():
                                    expected = tuple(index for index, region in enumerate((left, right))
                                                     if coord in region)
                                    assert card.highlight_regions == expected, (clue.id, coord)
                            saw_overlap |= bool(left & right)
                    assert controller.step()
                    wait_for(lambda: not controller.busy)
            else:
                controller.toggle_auto()
                wait_for(lambda: not controller.auto_timer.isActive() and not controller.busy)
            assert controller.state.terminal == "SOLVED", path
            if window.result_dialog:
                window.result_dialog.close()
            assert controller.restart()
            wait_for(lambda: not controller.busy)
            assert controller.state == initial, path
            count += 1

    assert saw_overlap and saw_parity
    return count, rejected


def check_verdicts_and_invalid_load(window: GriductiveApp, folder: Path, errors: list[str]) -> None:
    controller = window.controller
    outcomes: list[str] = []
    controller.verdict_finished.connect(lambda result: outcomes.append(result.outcome))
    window.load_puzzle(PUZZLES / "3x3" / "puzzle_3x3_01.json")
    wait_for(lambda: not controller.busy)
    initial = controller.state
    assert initial is not None
    for coord, verdict, outcome in (("B1", "criminal", "NOT_PROVABLE"),
                                    ("A2", "innocent", "CONTRADICTED"),
                                    ("A2", "criminal", "ACCEPTED")):
        assert controller.apply_verdict(coord, verdict)
        wait_for(lambda: not controller.busy)
        assert outcomes and outcomes[-1] == outcome, outcomes
        if outcome != "ACCEPTED":
            assert controller.state == initial
    progressed = controller.state
    assert progressed.solved_count == initial.solved_count + 1
    bad_file = folder / "invalid.json"
    bad_file.write_text("{}", encoding="utf-8")
    check_rejected_load(window, bad_file, errors, "Board size must be 3, 4, or 5")
    assert controller.state == progressed
    assert controller.restart()
    wait_for(lambda: not controller.busy)
    assert controller.state == initial

    window.load_puzzle(PUZZLES / "edge_cases" / "puzzle_edge_ambiguous.json")
    wait_for(lambda: not controller.busy)
    stalled = controller.state
    assert stalled is not None and stalled.puzzle_name == "puzzle_edge_ambiguous"
    controller.toggle_auto()
    wait_for(lambda: not controller.auto_timer.isActive() and not controller.busy)
    assert controller.state == stalled and not errors
    check_rejected_load(window, PUZZLES / "edge_cases" / "puzzle_edge_inconsistent.json",
                        errors, "INCONSISTENT public knowledge")


def write_inconsistent_puzzle(folder: Path, coord: str) -> tuple[Path, str]:
    source = PUZZLES / "3x3" / "puzzle_3x3_01.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    target = next(cell for cell in data["cells"] if cell["coord"] == coord)
    verdict = target["secret_role"]
    opposite = "INNOCENT" if verdict == "CRIMINAL" else "CRIMINAL"
    target["clue"].update(type="FACT", params={"target": coord, "status": opposite},
                          description=f"{coord} is {opposite}.")
    path = folder / f"inconsistent-{coord}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path, verdict.lower()


def check_inconsistent_games(window: GriductiveApp, folder: Path) -> None:
    controller = window.controller
    source = PUZZLES / "3x3" / "puzzle_3x3_01.json"
    for coord in ("A2", "B1"):
        path, verdict = write_inconsistent_puzzle(folder, coord)
        window.load_puzzle(path)
        wait_for(lambda: not controller.busy)
        initial = controller.state
        assert initial is not None and initial.terminal is None

        if coord == "A2":
            assert controller.apply_verdict(coord, verdict)
        else:
            controller.toggle_auto()
            assert controller.auto_timer.isActive()
        wait_for(lambda: not controller.auto_timer.isActive() and not controller.busy)
        assert controller.state.terminal == "INCONSISTENT"
        assert window.game.board.cards[coord].cell.clue is not None
        assert window.game.banner.outcome == "INCONSISTENT"
        assert window.result_dialog is None
        assert window.settings.best_time(3) is None
        if coord == "A2":
            assert controller.restart()
        else:
            window.load_puzzle(source)
        wait_for(lambda: not controller.busy)
        assert controller.state == initial


def check_generated_avatars(window: GriductiveApp) -> None:
    data = generate(3, 42, "easy").to_dict()
    expected = {cell["coord"]: cell["face"] for cell in data["cells"]}

    def visible_faces() -> dict[str, str]:
        return {coord: card.cell.face_id for coord, card in window.game.board.cards.items()}

    assert expected["A1"] == "face_02"
    assert visible_faces() == expected
    assert window.controller.restart()
    wait_for(lambda: not window.controller.busy)
    assert visible_faces() == expected
    for theme in ("dark", "light"):
        window.settings.set("theme", theme)
        window.faces.reload()
        assert visible_faces() == expected
    fallback = window.faces.pixmap("missing-id", "Alven", 48, "criminal").toImage()
    assert fallback == window.faces.pixmap("another-missing-id", "Alven", 48, "criminal").toImage()
    assert fallback != window.faces.pixmap(expected["A1"], "Alven", 48, "criminal").toImage()


def main() -> int:
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    with tempfile.TemporaryDirectory(prefix="griductive-smoke-") as directory:
        folder = Path(directory)
        settings = SettingsStore(folder / "settings.ini")
        settings.set("reduced_motion", True)
        settings.set("default_size", 7)
        window = GriductiveApp(settings=settings)
        window._confirm_discard = lambda: True
        errors: list[str] = []
        window.controller.error_occurred.connect(errors.append)
        window.controller.auto_timer.setInterval(1)
        window.show()
        try:
            assert window.current_page == "home" and window.controller.state is None
            for page in ("home", "select", "settings", "howto", "about"):
                window.show_page(page)
                QTest.qWait(10)
                assert window.stack.currentWidget() is window.pages[page]
            check_verdicts_and_invalid_load(window, folder, errors)
            check_inconsistent_games(window, folder)
            checked, rejected = check_official_puzzles(window, errors)
            assert checked >= len(REQUIRED_PUZZLES) and not errors, (checked, errors)
            assert window.select.size_spin.maximum() == 5
            assert window.select.size_spin.value() == 5
            for size, difficulty in ((3, "easy"), (4, "medium"), (5, "hard")):
                window._start_new(size, "42", difficulty)
                wait_for(lambda: not window.controller.busy)
                assert not errors and window.controller.state.size == size, errors
                if size == 3:
                    check_generated_avatars(window)
            window.show_page("select")
            window.select.size_spin.setValue(4)
            window.select.seed.setText("custom-check")
            window.select._start()
            wait_for(lambda: not window.controller.busy)
            assert not errors and window.controller.state.size == 4, errors
        finally:
            window.close()
            window.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    print(f"GUI smoke passed: {checked} supported official puzzles solved, "
          f"{rejected} unsupported COMPOUND puzzles rejected, verdicts, Hint/Auto Solve, "
          "Restart, failed Load, presets/custom, extension highlights, "
          "inconsistency handling, and avatar persistence.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
