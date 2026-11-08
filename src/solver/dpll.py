"""Custom DPLL SAT Solver (Phase 1 - TV2: Võ Lân Tuấn).

Cài đặt thuật toán DPLL từ đầu (không dùng pysat, z3, scipy,...).
Định dạng CNF đầu vào theo chuẩn DIMACS:
- Literal: int != 0 (dương là True, âm là False).
- Clause: list[int] (tuyển của các literals).
- Formula: list[list[int]] (hội của các clauses).
"""

from __future__ import annotations

from dataclasses import dataclass, field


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

    def solve(self, formula: list[list[int]], num_vars: int) -> SolveResult:
        """Giải công thức CNF bằng thuật toán DPLL.

        Args:
            formula: Danh sách các mệnh đề (list[list[int]]).
            num_vars: Tổng số biến mệnh đề (từ 1 đến num_vars).

        Returns:
            SolveResult gồm status ("SAT"/"UNSAT"), model (nếu SAT), và metrics.
        """
        raise NotImplementedError("TODO (TV2 - Phase 1): Implement DPLLSolver.solve")

