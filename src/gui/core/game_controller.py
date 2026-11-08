"""Serialized, cancellable backend boundary. Workers never touch Qt widgets."""
from __future__ import annotations
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
import logging
import json
import tempfile
from pathlib import Path
from threading import Event
from typing import Any
from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal
from .backend import GameBackend
from .models import HintResult, PublicState, StepResult, Verdict, VerdictResult
from .session_stats import SessionStats
from .settings_store import SettingsStore
from .strings import UI

@dataclass(frozen=True)
class _Reply:
    value: Any
    state: PublicState
    clue_used: HintResult | None = None
    backend: GameBackend | None = None

class _Signals(QObject):
    done = Signal(int, str, object, str)

class _Call(QRunnable):
    def __init__(self, token: int, operation: str, action: Callable[[], _Reply]) -> None:
        super().__init__()
        self.token, self.operation, self.action = token, operation, action
        self.signals = _Signals()

    def run(self) -> None:
        try:
            self.signals.done.emit(self.token, self.operation, self.action(), "")
        except Exception as exc:
            logging.getLogger(__name__).exception("Backend operation %s failed", self.operation)
            self.signals.done.emit(self.token, self.operation, None, f"{type(exc).__name__}: {exc}")

class GameController(QObject):
    state_changed = Signal(object)
    verdict_finished = Signal(object)
    hint_received = Signal(object)
    clue_used = Signal(str, str)
    trace_line = Signal(str)
    error_occurred = Signal(str)
    busy_changed = Signal(bool)
    auto_changed = Signal(bool)
    terminal_reached = Signal(str)
    no_progress = Signal()
    session_started = Signal()

    def __init__(self, settings: SettingsStore, backend: GameBackend | None = None,
                 factory: Callable[..., GameBackend] | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.settings, self._backend, self._factory = settings, backend, factory
        self._injected = backend is not None
        self._custom_dir: tempfile.TemporaryDirectory | None = None
        self.state: PublicState | None = None
        self.stats = SessionStats(self)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self.auto_timer = QTimer(self)
        self.auto_timer.setInterval(int(settings.get("auto_delay", 600)))
        self.auto_timer.timeout.connect(self.step)
        self.watchdog = QTimer(self)
        self.watchdog.setSingleShot(True)
        self.watchdog.timeout.connect(self._timeout)
        self.timeout_ms = 30000
        self.busy = self.paused = False
        self._token = 0
        self._cancel = Event()
        self._timed_out = False
        self._task: _Call | None = None
        self.size, self.seed, self.difficulty = 3, 42, "easy"

    def initialize(self) -> bool:
        return self._submit("state", ())

    def new_game(self, size: int, seed: int, difficulty: str) -> bool:
        if self.busy:
            return False
        self.stop_auto()
        self.size, self.seed, self.difficulty = size, seed, difficulty
        return self._submit("new", (size, seed, difficulty))

    def load(self, path: str | Path) -> bool:
        if self.busy:
            return False
        self.stop_auto()
        return self._submit("load", (path,))

    def restart(self) -> bool:
        if self.busy or self.state is None:
            return False
        self.stop_auto()
        return self._submit("restart", ())

    def apply_verdict(self, coord: str, verdict: Verdict) -> bool:
        if self.paused:
            return False
        submitted = self._submit("verdict", (coord, verdict))
        if submitted:
            self.trace_line.emit(f"Verdict attempt | {coord} → {verdict.upper()}")
        return submitted

    def hint(self) -> bool:
        if self.paused:
            return False
        return self._submit("hint", ())

    def step(self) -> bool:
        if self.paused:
            return False
        return self._submit("step", ())

    def manual_step(self) -> bool:
        self.stop_auto()
        return self.step()

    def set_delay(self, delay: int) -> None:
        self.auto_timer.setInterval(max(100, min(2000, delay)))

    def toggle_auto(self) -> None:
        if self.auto_timer.isActive():
            self.stop_auto()
        elif self.state is not None and self.state.terminal is None and not self.paused and not self.busy:
            self.auto_timer.start()
            self.auto_changed.emit(True)
            self.trace_line.emit("Auto Solve started.")

    def stop_auto(self) -> None:
        was_active = self.auto_timer.isActive()
        self.auto_timer.stop()
        self.auto_changed.emit(False)
        if was_active:
            self.trace_line.emit("Auto Solve paused.")

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        if paused:
            self.stop_auto()
            self.stats.pause()
        elif self.state is not None and self.state.terminal is None:
            self.stats.resume()

    def shutdown(self) -> None:
        self.stop_auto()
        self.stats.pause()
        self.watchdog.stop()
        self._cancel.set()
        self._token += 1

    def _submit(self, operation: str, args: tuple) -> bool:
        if self.busy or (operation not in ("state", "new", "load", "restart") and (self.state is None or self.state.terminal)):
            return False
        self.busy = True
        self.busy_changed.emit(True)
        self._token += 1
        self._cancel, self._timed_out = Event(), False
        cancel = self._cancel
        latency = int(self.settings.get("latency_ms", 0))
        self._task = _Call(self._token, operation, lambda: self._execute(operation, args, cancel, latency))
        self._task.signals.done.connect(self._finished)
        self.watchdog.start(self.timeout_ms)
        self.pool.start(self._task)
        return True

    def _candidate(self, operation: str, args: tuple) -> GameBackend:
        if operation == "new" and not self._injected:
            if self._factory is None:
                raise ValueError("No puzzle factory is configured for custom games.")
            return self._factory(*args)
        if self._backend is None:
            if operation == "load" and self._factory is not None:
                return self._factory(self.size, self.seed, self.difficulty)
            raise ValueError("No puzzle has been loaded.")
        if operation in ("state", "hint"):
            return self._backend
        try:
            return deepcopy(self._backend)
        except Exception as exc:
            raise TypeError("This backend cannot isolate a state-changing operation. "
                            "The adapter must support Python deepcopy before it can be used safely.") from exc

    def _execute(self, operation: str, args: tuple, cancel: Event, latency: int) -> _Reply:
        if cancel.wait(latency / 1000):
            raise TimeoutError("Operation cancelled before execution.")
        candidate = self._candidate(operation, args)
        if operation == "new" and self._injected:
            self._load_generated(candidate, args)
        clue = candidate.hint() if operation == "step" else None
        methods = {"state": "get_public_state", "load": "load", "restart": "restart",
                   "verdict": "apply_verdict", "hint": "hint", "step": "auto_solve_step"}
        value = None if operation == "new" else getattr(candidate, methods[operation])(*args)
        state = candidate.get_public_state()
        if cancel.is_set():
            raise TimeoutError("Discarded a late backend result.")
        return _Reply(value, state, clue, candidate)

    def _load_generated(self, candidate: GameBackend, args: tuple) -> None:
        # Phase 1 fixture generation stays behind the controller, even when a real
        # adapter is injected. The adapter remains in use and receives normal JSON.
        from ..mock.puzzle_factory import generate
        puzzle = generate(*args)
        if self._custom_dir is None:
            self._custom_dir = tempfile.TemporaryDirectory(prefix="griductive-custom-")
        path = Path(self._custom_dir.name) / f"custom-{puzzle.size}-{puzzle.seed}-{puzzle.difficulty}.json"
        path.write_text(json.dumps(puzzle.to_dict(), ensure_ascii=False), encoding="utf-8")
        candidate.load(path)

    def _finished(self, token: int, operation: str, reply: _Reply | None, error: str) -> None:
        if token != self._token:
            self.busy = False
            self.busy_changed.emit(False)
            self._task = None
            return
        try:
            self.watchdog.stop()
            if reply is not None and not error and not self._timed_out:
                self._backend = reply.backend
            if self._timed_out:
                return
            if error or reply is None:
                self.stop_auto()
                self.trace_line.emit(f"ERROR | {operation}: {error}")
                self.error_occurred.emit(f"{error}\n\n{UI.keep_state}")
                return
            self.state = reply.state
            if operation in ("new", "load", "restart", "state"):
                self.stats.start()
                if self.paused:
                    self.stats.pause()
                self.session_started.emit()
            self.state_changed.emit(reply.state)
            self._report(operation, reply)
            if reply.state.terminal:
                self.stop_auto()
                self.stats.pause()
                self.terminal_reached.emit(reply.state.terminal)
        finally:
            self.busy = False
            self.busy_changed.emit(False)
            self._task = None

    def _report(self, operation: str, reply: _Reply) -> None:
        if operation == "verdict":
            self._verdict(reply.value)
        elif operation == "hint":
            self.stats.hint()
            self.hint_received.emit(reply.value)
            self.trace_line.emit(f"Hint | {reply.value.reason}")
        elif operation == "step":
            if reply.value is None:
                self.stop_auto()
                self.no_progress.emit()
                return
            value: StepResult = reply.value
            if reply.clue_used and reply.clue_used.clue_id:
                self.clue_used.emit(reply.clue_used.clue_id, reply.clue_used.coord or "")
            self._verdict(VerdictResult("ACCEPTED", value.coord, value.trace_line, value.newly_revealed))
        elif operation in ("new", "load"):
            self.trace_line.emit(f"Loaded {reply.state.puzzle_name} ({reply.state.size}×{reply.state.size}).")

    def _verdict(self, result: VerdictResult) -> None:
        self.stats.verdict(result.outcome == "ACCEPTED")
        self.verdict_finished.emit(result)
        self.trace_line.emit(f"{result.outcome} | {result.coord}: {result.message}")

    def _timeout(self) -> None:
        self._timed_out = True
        self._cancel.set()
        self.stop_auto()
        message = "The backend timed out. The previous public state has been kept."
        self.trace_line.emit(f"ERROR | {message}")
        self.error_occurred.emit(message)
