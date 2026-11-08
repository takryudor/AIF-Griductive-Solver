"""Tests for state machine, restart, load, and controller concurrency safety."""
from copy import deepcopy
import pytest
from src.gui.core.game_controller import GameController
from src.gui.core.models import CellView, ClueView
from src.gui.core.settings_store import SettingsStore
from src.gui.mock.mock_backend import MockBackend
from src.gui.mock.puzzle_factory import MockPuzzle, generate


def test_restart_is_idempotent_and_restores_initial_state():
    puzzle = generate(3, 42, "easy")
    backend = MockBackend(puzzle=deepcopy(puzzle))
    initial = backend.get_public_state()

    # Step forward
    step1 = backend.auto_solve_step()
    assert step1 is not None
    assert backend.get_public_state().solved_count > initial.solved_count

    # Restart once
    restarted1 = backend.restart()
    assert restarted1.solved_count == initial.solved_count
    assert restarted1.cells == initial.cells
    assert restarted1.terminal is None

    # Restart second time (idempotent)
    restarted2 = backend.restart()
    assert restarted2 == restarted1


def test_load_contradictory_puzzle_shows_inconsistent():
    chars = (
        CellView("A1", "Alice", "Judge", "face_01", "innocent"),
        CellView("A2", "Bob", "Baker", "face_02", "hidden"),
    )
    # Contradictory public clues
    c1 = ClueView("c1", "A1", "FACT", "A2 is innocent.", ["A2"], {"coord": "A2", "verdict": "innocent"})
    c2 = ClueView("c2", "A1", "FACT", "A2 is criminal.", ["A2"], {"coord": "A2", "verdict": "criminal"})
    bad_puzzle = MockPuzzle(
        name="Bad",
        size=2,
        characters=chars,
        clues=(c1, c2),
        solution={"A1": "innocent", "A2": "innocent"},
        initially_revealed={"A1": "innocent"},
        provable_order=(),
    )
    backend = MockBackend(puzzle=bad_puzzle)
    state = backend.get_public_state()
    assert state.terminal == "INCONSISTENT"


def test_controller_prevents_double_submit_and_releases_busy(qtbot):
    settings = SettingsStore()
    settings.set("latency_ms", 100)
    backend = MockBackend(size=3, seed=42, difficulty="easy")
    controller = GameController(settings, backend=backend)
    controller.initialize()
    qtbot.waitUntil(lambda: controller.state is not None)

    # First submit
    sub1 = controller.apply_verdict("A1", "innocent")
    # Immediate rapid second submit while busy
    sub2 = controller.apply_verdict("A1", "innocent")
    assert sub1 is True
    assert sub2 is False, "Rapid second submit must be rejected while busy"

    # Busy must be released once done
    qtbot.waitUntil(lambda: not controller.busy)
    assert not controller.busy


def test_controller_discards_stale_results_on_new_token(qtbot):
    settings = SettingsStore()
    settings.set("latency_ms", 150)
    backend = MockBackend(size=3, seed=42, difficulty="easy")
    controller = GameController(settings, backend=backend)
    controller.initialize()
    qtbot.waitUntil(lambda: controller.state is not None)

    # Submit operation
    controller.apply_verdict("A2", "innocent")
    assert controller.busy

    # Increment token simulating user cancellation or restart
    controller._token += 1
    qtbot.waitUntil(lambda: not controller.busy)
    # Busy released, state preserved
    assert controller.state is not None

