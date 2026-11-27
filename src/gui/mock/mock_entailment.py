"""Throwaway mock entailment engine for CSC14003 GUI demonstrations.

IMPORTANT: This module is a temporary standalone substitute for the TV2/TV3
CNF encoder + DPLL solver pipeline. It must ONLY be imported within `src/gui/mock/`
and `tests/`. Do NOT import it in production core, widgets, or services.
"""
from __future__ import annotations

from itertools import product
from math import isqrt
from typing import Any, Mapping

from src.logic.semantic_evaluator import DirectSemanticEvaluator

_EVALUATOR = DirectSemanticEvaluator()

from ..core.coords import all_cells
from ..core.models import ClueView

CORE_CLUE_TYPES = {"COMPOUND", "FACT", "SAME", "DIFFERENT", "EXACTLY", "AT_LEAST", "AT_MOST"}


class BudgetExceededError(RuntimeError):
    """Raised when search node limit is exceeded during entailment."""
    pass


def evaluate_clue(clue: ClueView, assignment: Mapping[str, str]) -> bool:
    """Evaluate whether a complete or partial assignment satisfies a clue.

    For unknown clue types, returns True so the engine gracefully ignores them.
    """
    if clue.type not in CORE_CLUE_TYPES:
        return True

    if clue.type == "COMPOUND":
        if any(c not in assignment for c in clue.region):
            return False
        size = max(max(ord(c[0]) - 64, int(c[1:])) for c in assignment)
        return _EVALUATOR.evaluate(
            {"type": clue.type, "params": clue.params},
            [],
            {c: assignment[c] == "criminal" for c in clue.region},
            board_size=size,
        )

    if clue.type == "FACT":
        target = clue.params.get("coord") or (clue.region[0] if clue.region else clue.owner)
        verdict = clue.params.get("verdict")
        return assignment.get(target) == verdict

    if clue.type == "SAME":
        values = [assignment[c] for c in clue.region if c in assignment]
        if len(values) < len(clue.region):
            return False
        return len(set(values)) <= 1

    if clue.type == "DIFFERENT":
        if len(clue.region) != 2:
            return False
        c1, c2 = clue.region[0], clue.region[1]
        if c1 not in assignment or c2 not in assignment:
            return False
        return assignment[c1] != assignment[c2]

    crim_count = sum(1 for c in clue.region if assignment.get(c) == "criminal")
    k = clue.params.get("k", 0)

    if clue.type == "EXACTLY":
        return crim_count == k
    if clue.type == "AT_LEAST":
        return crim_count >= k
    if clue.type == "AT_MOST":
        return crim_count <= k

    return True


def _propagate(
    assignment: dict[str, str],
    clues: list[ClueView],
    cells: list[str],
) -> bool:
    """In-place unit and bounds constraint propagation.

    Returns False if a contradiction is detected, True otherwise.
    """
    changed = True
    while changed:
        changed = False
        for clue in clues:
            if clue.type not in CORE_CLUE_TYPES:
                continue

            if clue.type == "COMPOUND":
                unknown = [c for c in clue.region if c not in assignment]
                if len(unknown) > 4:
                    continue  # Let the budgeted search narrow larger regions first.
                values = {c: assignment[c] == "criminal" for c in clue.region if c in assignment}
                possible = {c: set() for c in unknown}
                matched = False
                for bits in product((True, False), repeat=len(unknown)):
                    values.update(zip(unknown, bits))
                    if _EVALUATOR.evaluate(
                        {"type": clue.type, "params": clue.params},
                        [],
                        values,
                        board_size=isqrt(len(cells)),
                    ):
                        matched = True
                        for c in unknown:
                            possible[c].add(values[c])
                if not matched:
                    return False
                for c, options in possible.items():
                    if len(options) == 1:
                        assignment[c] = "criminal" if True in options else "innocent"
                        changed = True

            elif clue.type == "FACT":
                target = clue.params.get("coord") or (clue.region[0] if clue.region else clue.owner)
                verdict = clue.params.get("verdict")
                if target in assignment:
                    if assignment[target] != verdict:
                        return False
                else:
                    assignment[target] = verdict
                    changed = True

            elif clue.type == "SAME":
                known_val = None
                for c in clue.region:
                    if c in assignment:
                        val = assignment[c]
                        if known_val is None:
                            known_val = val
                        elif known_val != val:
                            return False
                if known_val is not None:
                    for c in clue.region:
                        if c not in assignment:
                            assignment[c] = known_val
                            changed = True

            elif clue.type == "DIFFERENT":
                if len(clue.region) == 2:
                    c1, c2 = clue.region[0], clue.region[1]
                    v1, v2 = assignment.get(c1), assignment.get(c2)
                    if v1 is not None and v2 is not None:
                        if v1 == v2:
                            return False
                    elif v1 is not None and v2 is None:
                        assignment[c2] = "innocent" if v1 == "criminal" else "criminal"
                        changed = True
                    elif v2 is not None and v1 is None:
                        assignment[c1] = "innocent" if v2 == "criminal" else "criminal"
                        changed = True

            elif clue.type in ("EXACTLY", "AT_LEAST", "AT_MOST"):
                k = clue.params.get("k", 0)
                region = clue.region
                crims = sum(1 for c in region if assignment.get(c) == "criminal")
                innos = sum(1 for c in region if assignment.get(c) == "innocent")
                unknowns = [c for c in region if c not in assignment]
                total = len(region)

                if clue.type == "EXACTLY":
                    if crims > k:
                        return False
                    if crims + len(unknowns) < k:
                        return False
                    if crims == k and unknowns:
                        for c in unknowns:
                            assignment[c] = "innocent"
                        changed = True
                    elif crims + len(unknowns) == k and unknowns:
                        for c in unknowns:
                            assignment[c] = "criminal"
                        changed = True

                elif clue.type == "AT_LEAST":
                    if crims + len(unknowns) < k:
                        return False
                    if crims + len(unknowns) == k and unknowns:
                        for c in unknowns:
                            assignment[c] = "criminal"
                        changed = True

                elif clue.type == "AT_MOST":
                    if crims > k:
                        return False
                    if crims == k and unknowns:
                        for c in unknowns:
                            assignment[c] = "innocent"
                        changed = True

    return True


class _SolverContext:
    def __init__(self, clues: list[ClueView], cells: list[str], budget: int):
        self.clues = clues
        self.cells = cells
        self.budget = budget
        self.nodes = 0


def _search_model(
    current: dict[str, str],
    ctx: _SolverContext,
) -> dict[str, str] | None:
    """Backtracking search with constraint propagation to find a satisfying assignment."""
    ctx.nodes += 1
    if ctx.nodes > ctx.budget:
        raise BudgetExceededError(f"Entailment search exceeded budget of {ctx.budget} nodes.")

    state = dict(current)
    if not _propagate(state, ctx.clues, ctx.cells):
        return None

    # Check if completely assigned
    unassigned = [c for c in ctx.cells if c not in state]
    if not unassigned:
        # Validate all clues with evaluate_clue
        if all(evaluate_clue(clue, state) for clue in ctx.clues):
            return state
        return None

    # Heuristic: pick unassigned cell that appears most in active clues
    def unassigned_score(cell: str) -> int:
        return sum(1 for clue in ctx.clues if cell in clue.region)

    target_cell = max(unassigned, key=unassigned_score)

    # Branch: criminal then innocent
    for val in ("criminal", "innocent"):
        branch = dict(state)
        branch[target_cell] = val
        sol = _search_model(branch, ctx)
        if sol is not None:
            return sol

    return None


def count_models(
    clues: list[ClueView],
    grid_size: int,
    limit: int = 2,
    budget: int = 15000,
) -> int:
    """Count satisfying models up to `limit`."""
    cells = all_cells(grid_size)
    ctx = _SolverContext(clues, cells, budget)

    def _count(current: dict[str, str]) -> int:
        ctx.nodes += 1
        if ctx.nodes > ctx.budget:
            raise BudgetExceededError(f"Model counting exceeded budget of {ctx.budget} nodes.")

        state = dict(current)
        if not _propagate(state, ctx.clues, ctx.cells):
            return 0

        unassigned = [c for c in ctx.cells if c not in state]
        if not unassigned:
            return 1 if all(evaluate_clue(clue, state) for clue in ctx.clues) else 0

        target_cell = unassigned[0]
        cnt = 0
        for val in ("criminal", "innocent"):
            branch = dict(state)
            branch[target_cell] = val
            cnt += _count(branch)
            if cnt >= limit:
                return cnt
        return cnt

    return _count({})


def compute_entailment(
    revealed_clues: list[ClueView],
    proved_verdicts: Mapping[str, str],
    grid_size: int,
    budget: int = 10000,
) -> tuple[dict[str, str], bool, list[str]]:
    """Compute all forced cells from public knowledge alone.

    Returns:
        (forced_dict, is_inconsistent, unknown_clue_types)
        forced_dict: map of coord -> "criminal" | "innocent"
        is_inconsistent: True if KB is unsatisfiable
        unknown_clue_types: list of clue types that were ignored
    """
    cells = all_cells(grid_size)
    unknown_types = sorted({clue.type for clue in revealed_clues if clue.type not in CORE_CLUE_TYPES})

    # Start with public proved verdicts
    base_assignment: dict[str, str] = dict(proved_verdicts)

    # 1. Pure constraint propagation first
    if not _propagate(base_assignment, revealed_clues, cells):
        return {}, True, unknown_types

    ctx = _SolverContext(revealed_clues, cells, budget)

    # 2. Check if a base model exists
    first_model = _search_model(base_assignment, ctx)
    if first_model is None:
        return {}, True, unknown_types

    # Any cell already assigned by pure propagation is strictly forced
    forced: dict[str, str] = {}
    remaining_to_test: list[str] = []
    for c in cells:
        if c in base_assignment:
            forced[c] = base_assignment[c]
        else:
            remaining_to_test.append(c)

    if not remaining_to_test:
        return forced, False, unknown_types

    # 3. For remaining cells, test if opposite value of first_model is SAT
    known_models = [first_model]

    for c in remaining_to_test:
        candidate_val = first_model[c]
        opposite_val = "innocent" if candidate_val == "criminal" else "criminal"

        # Check if any known model already witnesses the opposite value
        witness_found = any(m.get(c) == opposite_val for m in known_models)
        if witness_found:
            continue

        # Test if opposite is SAT
        test_assignment = dict(base_assignment)
        test_assignment[c] = opposite_val

        alt_model = _search_model(test_assignment, ctx)
        if alt_model is None:
            # Opposite is UNSAT -> cell is forced to candidate_val!
            forced[c] = candidate_val
        else:
            known_models.append(alt_model)

    return forced, False, unknown_types


def forced_status(
    cell: str,
    revealed_clues: list[ClueView],
    proved_verdicts: Mapping[str, str],
    grid_size: int,
    budget: int = 10000,
) -> tuple[str | None, bool]:
    """Check forced status of a specific cell: "criminal" | "innocent" | None."""
    forced_map, is_inconsistent, _ = compute_entailment(revealed_clues, proved_verdicts, grid_size, budget)
    if is_inconsistent:
        return None, True
    return forced_map.get(cell), False

