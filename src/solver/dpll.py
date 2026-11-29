"""Custom DPLL SAT Solver (Phase 1 - TV2: Võ Lân Tuấn).

Cài đặt thuật toán DPLL từ đầu (không dùng pysat, z3, scipy,...).
Định dạng CNF đầu vào theo chuẩn DIMACS:
- Literal: int != 0 (dương là True, âm là False).
- Clause: list[int] (tuyển của các literals).
- Formula: list[list[int]] (hội của các clauses).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter


@dataclass
class DPLLMetrics:
    """Theo dõi các chỉ số hiệu năng trong một lần giải SAT."""

    decisions: int = 0
    propagations: int = 0
    backtracks: int = 0
    runtime_ms: float = 0.0


@dataclass
class SolveResult:
    """Kết quả trả về của bộ giải DPLL."""

    status: str  # "SAT" hoặc "UNSAT"
    model: dict[int, bool] = field(default_factory=dict)
    metrics: DPLLMetrics = field(default_factory=DPLLMetrics)


class DPLLSolver:
    """Bộ giải DPLL SAT Solver tự cài đặt."""

    def __init__(self, heuristic: str = "default") -> None:
        if heuristic not in ("default", "dlis"):
            raise ValueError("heuristic must be 'default' or 'dlis'")
        self.heuristic = heuristic

    @staticmethod
    def select_dlis(formula: list[list[int]], assignment: dict[int, bool]) -> int | None:
        """Most frequent literal; ties choose the smallest variable, then positive."""
        counts: dict[int, int] = {}
        for clause in formula:
            for literal in clause:
                if abs(literal) not in assignment:
                    counts[literal] = counts.get(literal, 0) + 1
        return min(counts, key=lambda lit: (-counts[lit], abs(lit), lit < 0)) if counts else None

    @staticmethod
    def _normalise_formula(formula: list[list[int]], num_vars: int) -> list[list[int]]:
        """Validate and copy a DIMACS formula without mutating the caller's data.

        Duplicate literals are removed.  A clause containing both ``x`` and
        ``-x`` is a tautology and can be discarded safely.
        """
        if not isinstance(num_vars, int) or isinstance(num_vars, bool) or num_vars < 0:
            raise ValueError("num_vars must be a non-negative integer")
        if not isinstance(formula, list):
            raise ValueError("formula must be a list of clauses")

        normalised: list[list[int]] = []
        for clause in formula:
            if not isinstance(clause, list):
                raise ValueError("each clause must be a list of integers")
            literals: set[int] = set()
            for literal in clause:
                if not isinstance(literal, int) or isinstance(literal, bool) or literal == 0:
                    raise ValueError("literals must be non-zero integers")
                if abs(literal) > num_vars:
                    raise ValueError("literal refers to a variable outside 1..num_vars")
                literals.add(literal)
            if any(-literal in literals for literal in literals):
                continue
            normalised.append(sorted(literals, key=lambda literal: (abs(literal), literal)))
        return normalised

    @staticmethod
    def simplify_formula(
        formula: list[list[int]], variable: int, value: bool
    ) -> list[list[int]] | None:
        """Apply one assignment and return a new formula, or ``None`` on conflict."""
        literal = variable if value else -variable
        opposite = -literal
        simplified: list[list[int]] = []
        for clause in formula:
            if literal in clause:
                continue
            reduced = [item for item in clause if item != opposite]
            if not reduced:
                return None
            simplified.append(reduced)
        return simplified

    def unit_propagate(
        self,
        formula: list[list[int]],
        assignment: dict[int, bool],
        metrics: DPLLMetrics | None = None,
    ) -> tuple[list[list[int]] | None, dict[int, bool]]:
        """Repeatedly assign unit clauses without mutating ``formula`` or ``assignment``."""
        current = [clause[:] for clause in formula]
        current_assignment = dict(assignment)
        while True:
            if [] in current:
                return None, current_assignment
            units = [clause[0] for clause in current if len(clause) == 1]
            if not units:
                return current, current_assignment
            literal = units[0]
            variable, value = abs(literal), literal > 0
            if variable in current_assignment:
                if current_assignment[variable] != value:
                    return None, current_assignment
                current = [clause[:] for clause in current if literal not in clause]
                continue
            current_assignment[variable] = value
            if metrics is not None:
                metrics.propagations += 1
            simplified = self.simplify_formula(current, variable, value)
            if simplified is None:
                return None, current_assignment
            current = simplified

    @staticmethod
    def select_variable(formula: list[list[int]], assignment: dict[int, bool]) -> int | None:
        """Select the smallest unassigned variable still present in the formula."""
        candidates = {
            abs(literal)
            for clause in formula
            for literal in clause
            if abs(literal) not in assignment
        }
        return min(candidates) if candidates else None

    def _dpll(
        self,
        formula: list[list[int]],
        assignment: dict[int, bool],
        metrics: DPLLMetrics,
    ) -> dict[int, bool] | None:
        propagated, current_assignment = self.unit_propagate(formula, assignment, metrics)
        if propagated is None:
            return None
        if not propagated:
            return current_assignment

        literal = (self.select_dlis(propagated, current_assignment)
                   if self.heuristic == "dlis" else None)
        variable = abs(literal) if literal is not None else self.select_variable(propagated, current_assignment)
        if variable is None:
            return (current_assignment if all(
                any(current_assignment.get(abs(lit)) == (lit > 0) for lit in clause)
                for clause in propagated
            ) else None)
        metrics.decisions += 1
        preferred = literal > 0 if literal is not None else True
        for value in (preferred, not preferred):
            branch_formula = self.simplify_formula(propagated, variable, value)
            if branch_formula is not None:
                branch_assignment = dict(current_assignment)
                branch_assignment[variable] = value
                result = self._dpll(branch_formula, branch_assignment, metrics)
                if result is not None:
                    return result
            metrics.backtracks += 1
        return None

    def solve(self, formula: list[list[int]], num_vars: int) -> SolveResult:
        """Giải công thức CNF bằng thuật toán DPLL.

        Args:
            formula: Danh sách các mệnh đề (list[list[int]]).
            num_vars: Tổng số biến mệnh đề (từ 1 đến num_vars).

        Returns:
            SolveResult gồm status ("SAT"/"UNSAT"), model (nếu SAT), và metrics.
        """
        metrics = DPLLMetrics()
        started = perf_counter()
        try:
            normalised = self._normalise_formula(formula, num_vars)
            assignment = self._dpll(normalised, {}, metrics)
            if assignment is None:
                return SolveResult("UNSAT", {}, metrics)
            # Variables absent from the simplified formula are free; assigning
            # them False makes the returned model complete and deterministic.
            model = {variable: assignment.get(variable, False) for variable in range(1, num_vars + 1)}
            return SolveResult("SAT", model, metrics)
        finally:
            metrics.runtime_ms = (perf_counter() - started) * 1000.0

