"""Exercise real worker/event-loop behavior without a game window."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
import threading
import time

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.gui.core.game_controller import GameController
from src.gui.core.settings_store import SettingsStore
from src.gui.mock.mock_backend import MockBackend
from src.gui.mock.puzzle_factory import generate
from src.gui.services.resources import resource_path


@pytest.fixture(scope="session")
def controller_app() -> Iterator[QApplication]:
    app = QApplication.instance() or QApplication([])
    yield app


def _wait_until(predicate: Callable[[], bool], timeout_ms: int = 2500) -> None:
    deadline = time.monotonic() + timeout_ms / 1000
    while not predicate():
        if time.monotonic() >= deadline:
            pytest.fail(f"Condition was not reached within {timeout_ms} ms.")
        QTest.qWait(5)


@pytest.fixture
def controller(controller_app: QApplication, tmp_path: Path) -> Iterator[GameController]:
    settings = SettingsStore(path=tmp_path / "settings.ini")
    settings.set("auto_delay", 100)
    instance = GameController(settings, backend=MockBackend(size=2, seed=17, difficulty="hard"),
                              factory=MockBackend)
    assert instance.initialize()
    _wait_until(lambda: not instance.busy)
    assert instance.state is not None
    yield instance
    instance.shutdown()
    instance.pool.waitForDone(3000)
    QApplication.processEvents()


def _run(controller: GameController, command: Callable[[], bool]) -> None:
    assert command()
    _wait_until(lambda: not controller.busy)


def test_busy_state_ignores_new_commands_and_factory_runs_in_worker(controller: GameController) -> None:
    controller.settings.set("latency_ms", 100)
    busy_events, factory_threads, delivery_threads = [], [], []
    gui_thread = threading.get_ident()

    def factory(size: int, seed: int, difficulty: str) -> MockBackend:
        factory_threads.append(threading.get_ident())
        return MockBackend(size, seed, difficulty)

    candidate = GameController(controller.settings, factory=factory)
    candidate.busy_changed.connect(busy_events.append)
    candidate.state_changed.connect(lambda _: delivery_threads.append(threading.get_ident()))
    try:
        assert candidate.new_game(3, 29, "easy") and candidate.busy
        assert not candidate.new_game(7, 2, "hard")
        assert not candidate.hint() and not candidate.step() and not candidate.initialize()
        assert not candidate.apply_verdict("A1", "criminal")
        _wait_until(lambda: not candidate.busy)
        assert factory_threads and all(item != gui_thread for item in factory_threads)
        assert delivery_threads == [gui_thread]
        assert busy_events == [True, False]
        assert candidate.state.size == 3
    finally:
        candidate.shutdown()
        candidate.pool.waitForDone(3000)
        QApplication.processEvents()


def test_developer_latency_keeps_qt_event_loop_responsive(controller: GameController) -> None:
    controller.settings.set("latency_ms", 180)
    ticks = []
    timer = QTimer()
    timer.setInterval(10)
    timer.timeout.connect(lambda: ticks.append(time.monotonic()))
    timer.start()
    try:
        assert controller.hint()
        _wait_until(lambda: len(ticks) >= 5)
        assert controller.busy
        _wait_until(lambda: not controller.busy)
        assert len(ticks) >= 8
    finally:
        timer.stop()


def test_all_verdict_outcomes_and_hint_keep_hidden_information_private(controller: GameController) -> None:
    puzzle = generate(2, 17, "hard")
    before, verdicts, hints = controller.state, [], []
    controller.verdict_finished.connect(verdicts.append)
    controller.hint_received.connect(hints.append)
    _run(controller, controller.hint)
    assert controller.state == before and controller.stats.hints == 1
    assert hints[0].coord == puzzle.provable_order[0]
    assert not any(word in hints[0].reason.lower() for word in ("criminal", "innocent"))
    last, first = puzzle.provable_order[-1], puzzle.provable_order[0]
    _run(controller, lambda: controller.apply_verdict(last, puzzle.solution[last]))
    assert verdicts[-1].outcome == "NOT_PROVABLE" and controller.state == before
    opposite = "innocent" if puzzle.solution[first] == "criminal" else "criminal"
    _run(controller, lambda: controller.apply_verdict(first, opposite))
    assert verdicts[-1].outcome == "CONTRADICTED" and controller.state == before
    _run(controller, lambda: controller.apply_verdict(first, puzzle.solution[first]))
    assert verdicts[-1].outcome == "ACCEPTED"
    assert controller.state.solved_count == before.solved_count + 1
    assert all(cell.clue is None for cell in controller.state.cells if cell.status == "hidden")
    assert controller.stats.moves == 3 and controller.stats.rejected == 2


class _FailAfterMutation(MockBackend):
    """A faulty adapter demonstrates why worker candidates must be transactional."""

    def apply_verdict(self, coord: str, verdict: str):
        super().apply_verdict(coord, verdict)
        raise RuntimeError("Deliberate adapter failure after mutation")


def test_backend_exception_keeps_state_and_allows_recovery(controller: GameController, tmp_path: Path) -> None:
    settings = SettingsStore(path=tmp_path / "failure.ini")
    candidate = GameController(settings, backend=_FailAfterMutation(2, 17, "hard"), factory=MockBackend)
    errors, traces = [], []
    candidate.error_occurred.connect(errors.append)
    candidate.trace_line.connect(traces.append)
    try:
        _run(candidate, candidate.initialize)
        before = candidate.state
        puzzle = generate(2, 17, "hard")
        coord = puzzle.provable_order[0]
        _run(candidate, lambda: candidate.apply_verdict(coord, puzzle.solution[coord]))
        assert candidate.state == before and candidate.stats.moves == 0
        assert len(errors) == 1 and "Deliberate adapter failure" in errors[0]
        assert any("ERROR" in line for line in traces)
        _run(candidate, candidate.hint)
        assert candidate.state == before
    finally:
        candidate.shutdown()
        candidate.pool.waitForDone(3000)
        QApplication.processEvents()


def test_timeout_preserves_snapshot_discards_work_and_allows_next_command(controller: GameController) -> None:
    controller.timeout_ms = 35
    controller.settings.set("latency_ms", 180)
    errors, states = [], []
    before = controller.state
    controller.error_occurred.connect(errors.append)
    controller.state_changed.connect(states.append)
    assert controller.step()
    _wait_until(lambda: bool(errors))
    _wait_until(lambda: not controller.busy)
    assert len(errors) == 1 and "timed out" in errors[0].lower()
    assert controller.state == before and states == [] and controller.stats.moves == 0
    controller.settings.set("latency_ms", 0)
    controller.timeout_ms = 2500
    _run(controller, controller.step)
    assert controller.state.solved_count == before.solved_count + 1


def test_auto_solve_reaches_solved_stops_clock_and_can_restart(controller: GameController) -> None:
    initial = controller.state
    terminal, clue_references = [], []
    controller.terminal_reached.connect(terminal.append)
    controller.clue_used.connect(lambda clue_id, coord: clue_references.append((clue_id, coord)))
    controller.toggle_auto()
    assert controller.auto_timer.isActive()
    _wait_until(lambda: controller.state.terminal == "SOLVED")
    assert terminal == ["SOLVED"] and not controller.auto_timer.isActive()
    assert controller.stats.paused and controller.stats.moves == 3
    assert len(clue_references) == 3
    _run(controller, controller.restart)
    assert controller.state == initial
    assert controller.stats.moves == controller.stats.hints == controller.stats.rejected == 0


def test_pause_stops_timer_auto_and_commands_then_resumes(controller: GameController) -> None:
    controller.toggle_auto()
    controller.set_paused(True)
    before, elapsed = controller.state, controller.stats.elapsed
    assert controller.stats.paused and not controller.auto_timer.isActive()
    assert not controller.hint() and not controller.step()
    assert not controller.apply_verdict("A1", "criminal")
    QTest.qWait(140)
    assert controller.stats.elapsed == elapsed and controller.state == before
    controller.set_paused(False)
    assert not controller.stats.paused
    QTest.qWait(25)
    assert controller.stats.elapsed > elapsed
    _run(controller, controller.step)
    assert controller.state.solved_count == before.solved_count + 1


def test_auto_speed_selected_before_start_is_used(controller: GameController) -> None:
    controller.settings.set("auto_delay", 600)
    controller.set_delay(140)
    controller.toggle_auto()
    assert controller.auto_timer.interval() == 140


def test_first_load_creates_backend_in_worker(controller_app: QApplication, tmp_path: Path) -> None:
    settings = SettingsStore(path=tmp_path / "first-load.ini")
    factory_threads, errors = [], []
    gui_thread = threading.get_ident()

    def factory(*args) -> MockBackend:
        factory_threads.append(threading.get_ident())
        return MockBackend(*args)

    candidate = GameController(settings, factory=factory)
    candidate.error_occurred.connect(errors.append)
    try:
        path = resource_path("mock/puzzles/mock_3x3.json")
        _run(candidate, lambda: candidate.load(path))
        assert candidate.state is not None and candidate.state.size == 3
        assert errors == []
        assert factory_threads and all(thread != gui_thread for thread in factory_threads)
    finally:
        candidate.shutdown()
        candidate.pool.waitForDone(3000)
        QApplication.processEvents()


class _UncopyableMutatingBackend(MockBackend):
    """An adapter owning a resource cannot safely be used as a live candidate."""

    def __deepcopy__(self, memo):
        raise TypeError("Adapter owns a noncopyable resource")

    def apply_verdict(self, coord: str, verdict: str):
        return super().apply_verdict(coord, verdict)


def test_noncopyable_adapter_is_rejected_before_mutating(controller_app: QApplication, tmp_path: Path) -> None:
    settings = SettingsStore(path=tmp_path / "noncopyable.ini")
    adapters, errors = [], []

    def factory(size: int, seed: int, difficulty: str) -> MockBackend:
        adapter = _UncopyableMutatingBackend(size, seed, difficulty)
        adapters.append(adapter)
        return adapter

    candidate = GameController(settings, factory=factory)
    candidate.error_occurred.connect(errors.append)
    try:
        _run(candidate, lambda: candidate.new_game(2, 17, "hard"))
        before = candidate.state
        puzzle = generate(2, 17, "hard")
        coord = puzzle.provable_order[0]
        _run(candidate, lambda: candidate.apply_verdict(coord, puzzle.solution[coord]))
        assert candidate.state == before and adapters[0].get_public_state() == before
        assert candidate.stats.moves == 0
        assert len(errors) == 1
        assert any(word in errors[0].lower() for word in ("isolat", "cop", "clon"))
    finally:
        candidate.shutdown()
        candidate.pool.waitForDone(3000)
        QApplication.processEvents()


def test_busy_blocks_auto_start_but_allows_pausing_existing_auto(controller: GameController) -> None:
    controller.settings.set("latency_ms", 120)
    assert controller.hint() and controller.busy
    controller.toggle_auto()
    assert not controller.auto_timer.isActive()
    _wait_until(lambda: not controller.busy)
    controller.set_delay(1000)
    controller.toggle_auto()
    assert controller.auto_timer.isActive()
    assert controller.hint() and controller.busy
    controller.toggle_auto()
    assert not controller.auto_timer.isActive()
    _wait_until(lambda: not controller.busy)


def test_shutdown_suppresses_late_reply_errors_and_state_updates(controller: GameController) -> None:
    controller.settings.set("latency_ms", 150)
    before, errors, states = controller.state, [], []
    controller.error_occurred.connect(errors.append)
    controller.state_changed.connect(states.append)
    assert controller.step()
    controller.shutdown()
    assert controller.pool.waitForDone(1500)
    QApplication.processEvents()
    QTest.qWait(15)
    assert errors == [] and states == []
    assert controller.state == before and controller.stats.moves == 0
    assert controller.stats.paused and not controller.auto_timer.isActive()


class _SlowVerdictBackend(MockBackend):
    """A backend already inside a call cannot observe the controller's cancel flag."""

    def apply_verdict(self, coord: str, verdict: str):
        time.sleep(.12)
        return super().apply_verdict(coord, verdict)


def test_timeout_during_verdict_keeps_original_next_hint(controller_app: QApplication, tmp_path: Path) -> None:
    settings = SettingsStore(path=tmp_path / "slow-timeout.ini")
    candidate = GameController(settings, backend=_SlowVerdictBackend(2, 17, "hard"), factory=MockBackend)
    errors, hints = [], []
    candidate.error_occurred.connect(errors.append)
    candidate.hint_received.connect(hints.append)
    try:
        _run(candidate, candidate.initialize)
        before = candidate.state
        puzzle = generate(2, 17, "hard")
        first = puzzle.provable_order[0]
        candidate.timeout_ms = 25
        assert candidate.apply_verdict(first, puzzle.solution[first])
        _wait_until(lambda: bool(errors))
        _wait_until(lambda: not candidate.busy)
        assert candidate.state == before and candidate.stats.moves == 0
        candidate.timeout_ms = 2500
        _run(candidate, candidate.hint)
        assert hints[-1].coord == first and candidate.state == before
        assert len(errors) == 1 and "timed out" in errors[0].lower()
    finally:
        candidate.shutdown()
        candidate.pool.waitForDone(3000)
        QApplication.processEvents()


def test_timeout_discards_completed_worker_reply_before_gui_delivery(controller: GameController) -> None:
    before, errors, hints = controller.state, [], []
    controller.error_occurred.connect(errors.append)
    controller.hint_received.connect(hints.append)
    expected = generate(2, 17, "hard").provable_order[0]
    assert controller.step()
    # Hold GUI delivery until the worker has queued its successful reply, then
    # deliver the watchdog event first to reproduce the completion/timeout race.
    assert controller.pool.waitForDone(1500)
    assert controller.busy and controller.state == before
    controller.watchdog.timeout.emit()
    QApplication.processEvents()
    _wait_until(lambda: not controller.busy)
    assert controller.state == before and controller.stats.moves == 0
    assert len(errors) == 1 and "timed out" in errors[0].lower()
    _run(controller, controller.hint)
    assert hints[-1].coord == expected and controller.state == before

def test_new_custom_game_keeps_the_injected_adapter(qtbot, tmp_path):
    from src.gui.core.game_controller import GameController
    from src.gui.core.models import HintResult
    from src.gui.core.settings_store import SettingsStore
    from src.gui.mock.mock_backend import MockBackend

    class Adapter(MockBackend):
        def hint(self):
            value = super().hint()
            return HintResult(value.clue_id, value.coord, 'injected adapter is still in use')

    settings = SettingsStore(tmp_path / 'adapter.ini')
    controller = GameController(settings, backend=Adapter(), factory=MockBackend)
    controller.new_game(2, 51, 'hard')
    qtbot.waitUntil(lambda: not controller.busy)
    received = []
    controller.hint_received.connect(received.append)
    controller.hint()
    qtbot.waitUntil(lambda: not controller.busy)
    assert received[0].reason == 'injected adapter is still in use'
    controller.shutdown()

def test_trace_records_attempted_verdict_before_its_result(qtbot, tmp_path):
    from src.gui.core.game_controller import GameController
    from src.gui.core.settings_store import SettingsStore
    from src.gui.mock.mock_backend import MockBackend
    controller = GameController(SettingsStore(tmp_path / 'trace.ini'), factory=MockBackend)
    controller.new_game(3, 42, 'easy')
    qtbot.waitUntil(lambda: not controller.busy)
    traces = []
    controller.trace_line.connect(traces.append)
    coord = next(c.coord for c in controller.state.cells if c.status == 'hidden')
    controller.apply_verdict(coord, 'criminal')
    qtbot.waitUntil(lambda: not controller.busy)
    assert f'{coord} → CRIMINAL' in traces[0]
    assert any(outcome in traces[-1] for outcome in ('ACCEPTED', 'CONTRADICTED', 'NOT_PROVABLE'))
    controller.shutdown()
