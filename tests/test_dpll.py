"""Unit tests for Custom DPLL SAT Solver (Phase 1 - TV2)."""

from src.solver.dpll import DPLLSolver


def solve(formula: list[list[int]], num_vars: int):
    return DPLLSolver().solve(formula, num_vars)


def satisfies(formula: list[list[int]], model: dict[int, bool]) -> bool:
    return all(any(model[abs(literal)] == (literal > 0) for literal in clause) for clause in formula)


def test_empty_formula_is_sat_and_returns_complete_model() -> None:
    result = solve([], 3)
    assert result.status == "SAT"
    assert result.model == {1: False, 2: False, 3: False}


def test_empty_clause_is_unsat() -> None:
    result = solve([[]], 2)
    assert result.status == "UNSAT"
    assert result.model == {}


def test_unit_propagation_solves_without_decisions() -> None:
    formula = [[1], [-2], [3, 2]]
    result = solve(formula, 3)
    assert result.status == "SAT"
    assert satisfies(formula, result.model)
    assert result.model[1] is True
    assert result.model[2] is False
    assert result.model[3] is True
    assert result.metrics.decisions == 0
    assert result.metrics.propagations == 3


def test_branching_and_backtracking_find_sat_model() -> None:
    # x1 must be False, but neither value is initially a unit clause.
    # The True branch reduces to x2 and not-x2, then the False branch succeeds.
    formula = [[-1, 2], [-1, -2]]
    result = solve(formula, 3)
    assert result.status == "SAT"
    assert satisfies(formula, result.model)
    assert result.model[1] is False
    assert result.metrics.decisions >= 1
    assert result.metrics.backtracks >= 1


def test_unsat_formula_requires_search() -> None:
    # All four assignments to x1/x2 violate at least one clause.
    formula = [[1, 2], [1, -2], [-1, 2], [-1, -2]]
    result = solve(formula, 2)
    assert result.status == "UNSAT"
    assert result.model == {}
    assert result.metrics.decisions >= 1
    assert result.metrics.backtracks >= 2


def test_solver_does_not_mutate_input_formula() -> None:
    formula = [[1, 2], [-1, 3], [2]]
    original = [clause[:] for clause in formula]
    solve(formula, 3)
    assert formula == original


def test_tautology_and_duplicate_literals_are_handled() -> None:
    formula = [[1, 1, -1], [2, 2]]
    result = solve(formula, 2)
    assert result.status == "SAT"
    assert satisfies(formula, result.model)


def test_invalid_dimacs_input_is_rejected() -> None:
    import pytest

    with pytest.raises(ValueError):
        solve([[0]], 1)
    with pytest.raises(ValueError):
        solve([[2]], 1)

