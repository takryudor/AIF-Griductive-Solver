"""Measured runner boundary and a core-only reference deduction loop.

The reference loop is an experiment harness, not TV3's LogicAgent. External
adapters receive the same context and must use its solver to measure SAT work.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter
from typing import Any, Callable

from src.agent import LogicAgent
from src.engine import Board, GameEngine
from src.logic import CNFEncoder, VarManager
from src.solver import DPLLSolver, SolveResult

STATUSES = {"SOLVED", "AMBIGUOUS", "INCONSISTENT", "UNSUPPORTED", "ERROR", "TIMEOUT"}


class _PublicEngineProxy:
    """Expose only GameEngine's public methods to enforce zero-knowledge inference."""

    __slots__ = ("_engine",)

    def __init__(self, engine: GameEngine) -> None:
        self._engine = engine

    def get_public_state(self) -> dict[str, Any]:
        return self._engine.get_public_state()

    def apply_proved_verdict(self, coord: str, verdict: str) -> dict[str, Any]:
        return self._engine.apply_proved_verdict(coord, verdict)

    def is_solved(self) -> bool:
        return self._engine.is_solved()

    def restart(self) -> None:
        self._engine.restart()


@dataclass
class TrialResult:
    path: str
    dataset: str
    repeat: int
    runner: str
    puzzle_id: str | None = None
    size: int | None = None
    puzzle_sha256: str = ""
    status: str = "ERROR"
    primary_vars: int | None = None
    aux_vars: int | None = None
    clauses_initial: int | None = None
    clauses_final: int | None = None
    clauses_peak: int | None = None
    sat_calls: int = 0
    sat_calls_completed: int = 0
    decisions: int | None = None
    propagations: int | None = None
    backtracks: int | None = None
    solver_runtime_ms: float | None = None
    initial_revealed: int | None = None
    final_revealed: int | None = None
    deduction_steps: int | None = None
    runtime_ms: float | None = None
    checkpoint_io_ms: float = 0.0
    wall_time_ms: float = 0.0
    metrics_complete: bool = False
    error: str = ""


class UnsupportedPuzzleError(ValueError):
    """The selected runner cannot process a puzzle's clue language."""


class MeasuredSolver:
    """Count every call, including consistency and rejected entailment queries."""

    def __init__(self, context: BenchmarkContext, solver: Any = None) -> None:
        self.context = context
        self.delegate = solver if solver is not None else DPLLSolver()

    def solve(self, formula: list[list[int]], num_vars: int) -> SolveResult:
        row = self.context.result
        row.sat_calls += 1
        self.context.publish(force=row.sat_calls_completed == 0)
        answer = self.delegate.solve(formula, num_vars)
        if answer.status not in ("SAT", "UNSAT"):
            raise ValueError(f"Invalid SAT solver status: {answer.status}")
        row.sat_calls_completed += 1
        for field in ("decisions", "propagations", "backtracks"):
            setattr(row, field, (getattr(row, field) or 0) + getattr(answer.metrics, field))
        row.solver_runtime_ms = (row.solver_runtime_ms or 0.0) + answer.metrics.runtime_ms
        self.context.publish()
        return answer


class BenchmarkContext:
    """One fresh experiment session; an adapter returns a terminal status.

    Call observe_kb for each public KB, observe_state initially and after each
    reveal, and route every SAT query through solver. An adapter can replace
    solver.delegate with a configured DPLLSolver (e.g. a future heuristic).
    """

    def __init__(
        self, path: Path, result: TrialResult,
        checkpoint: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.path, self.result = path, result
        self.document: dict[str, Any] = {}
        self.started = perf_counter()
        self._last_publish = 0.0
        self._checkpoint_io_ms = 0.0
        self._checkpoint = checkpoint
        self.solver = MeasuredSolver(self)

    def publish(self, *, force: bool = False) -> None:
        now = perf_counter()
        self.result.runtime_ms = (now - self.started) * 1000 - self._checkpoint_io_ms
        self.result.checkpoint_io_ms = self._checkpoint_io_ms
        if self._checkpoint is not None and (force or now - self._last_publish >= 0.05):
            io_started = perf_counter()
            self._checkpoint(asdict(self.result))
            self._checkpoint_io_ms += (perf_counter() - io_started) * 1000
            self._last_publish = now

    def observe_kb(self, formula: list[list[int]], *, primary_vars: int, aux_vars: int) -> None:
        if primary_vars != (self.result.size or 0) ** 2 or aux_vars < 0:
            raise ValueError("Variable counts do not match the loaded puzzle")
        row = self.result
        row.primary_vars = primary_vars
        row.aux_vars = max(row.aux_vars or 0, aux_vars)
        count = len(formula)
        if row.clauses_initial is None:
            row.clauses_initial = count
        row.clauses_final = count
        row.clauses_peak = max(row.clauses_peak or 0, count)
        self.publish()

    def observe_state(self, public: dict[str, Any]) -> None:
        if public["size"] != self.result.size:
            raise ValueError("Public state size does not match the puzzle")
        count = sum(cell["is_revealed"] for cell in public["cells"])
        row = self.result
        if row.initial_revealed is None:
            row.initial_revealed = count
        if not (row.final_revealed or 0) <= count <= public["size"] ** 2:
            raise ValueError("A benchmark session cannot lose revealed cards")
        row.final_revealed = count
        row.deduction_steps = count - row.initial_revealed
        self.publish(force=True)


def reference_core(context: BenchmarkContext) -> str:
    """Measure existing core modules using public knowledge, without GUI mocks."""
    if any(cell.get("clue", {}).get("type") in {"PARITY", "COMPARE_COUNT", "COMPOUND"}
           for cell in context.document.get("cells", [])):
        raise UnsupportedPuzzleError(
            "reference-core supports six core clues; extensions require LogicAgent"
        )
    board = Board(context.document)
    engine = GameEngine(board)
    while True:
        public = engine.get_public_state()
        context.observe_state(public)
        # A fresh encoder keeps auxiliary allocation local to this rebuilt KB.
        vm = VarManager(public["size"])
        encoder = CNFEncoder(vm)
        opened = [cell for cell in public["cells"] if cell["is_revealed"]]
        clues = [(cell["clue"], board.get_region_cells(cell["clue"]["params"])
                  if cell["clue"]["type"] in {"EXACTLY", "AT_LEAST", "AT_MOST"} else [])
                 for cell in opened]
        formula = encoder.build_kb(
            clues, {cell["coord"]: cell["verdict"] == "CRIMINAL" for cell in opened},
        )
        stats = vm.stats()
        context.observe_kb(formula, **stats)
        num_vars = sum(stats.values())
        if context.solver.solve(formula, num_vars).status == "UNSAT":
            return "INCONSISTENT"
        # Check the final revealed clues too, before reporting SOLVED.
        if engine.is_solved():
            return "SOLVED"
        for coord in engine.get_unrevealed_coords():
            variable = vm.get_var(coord)
            if context.solver.solve(formula + [[-variable]], num_vars).status == "UNSAT":
                verdict = "CRIMINAL"
            elif context.solver.solve(formula + [[variable]], num_vars).status == "UNSAT":
                verdict = "INNOCENT"
            else:
                continue
            # Ground truth is checked by the engine only after proof succeeds.
            engine.apply_proved_verdict(coord, verdict)
            break
        else:
            return "AMBIGUOUS"


def logic_agent(context: BenchmarkContext) -> str:
    """Measure TV3's real LogicAgent through public knowledge and context.solver."""
    board = Board(context.document)
    engine = GameEngine(board)
    public_engine = _PublicEngineProxy(engine)
    agent = LogicAgent(public_engine, solver=context.solver)
    context.observe_state(public_engine.get_public_state())

    original_knowledge = agent._knowledge

    def observed_knowledge(
        state: dict[str, Any] | None = None,
        clues: list[dict[str, Any]] | None = None,
        include_verdicts: bool = True,
    ) -> list[list[int]]:
        formula = original_knowledge(state, clues, include_verdicts)
        # Subset KBs from _support() and full audits must not overwrite public KB counts.
        if clues is None and include_verdicts:
            context.observe_kb(formula, **agent.vars.stats())
        return formula

    agent._knowledge = observed_knowledge  # type: ignore[method-assign]

    while True:
        try:
            result = agent.step()
        except ValueError as exc:
            if str(exc) == "INCONSISTENT public knowledge":
                return "INCONSISTENT"
            raise
        status = result["status"]
        if status == "PROVED":
            context.observe_state(public_engine.get_public_state())
            continue
        if status in ("SOLVED", "AMBIGUOUS"):
            return status
        raise ValueError(f"Unexpected LogicAgent step status: {status}")


def logic_agent_dlis(context: BenchmarkContext) -> str:
    """Measure LogicAgent using DPLLSolver with deterministic DLIS heuristic."""
    context.solver.delegate = DPLLSolver(heuristic="dlis")
    return logic_agent(context)
