"""Verification of puzzle generator guarantees across grid sizes and seeds."""
import pytest
from src.gui.core.coords import row_major_cells
from src.gui.mock.mock_backend import MockBackend
from src.gui.mock.mock_entailment import count_models, evaluate_clue
from src.gui.mock.puzzle_factory import generate


@pytest.mark.parametrize("size", [2, 3, 4, 5])
@pytest.mark.parametrize("seed", range(5))
def test_generator_guarantees_small_sizes(size: int, seed: int):
    puzzle = generate(size, seed, "easy")

    # 1. Determinism
    p2 = generate(size, seed, "easy")
    assert puzzle.to_dict() == p2.to_dict()

    # 2. Seed recorded
    assert puzzle.seed is not None

    # 3. Every clue is true under the hidden solution
    assert all(evaluate_clue(c, puzzle.solution) for c in puzzle.clues)

    # 4. Unique solution
    assert count_models(list(puzzle.clues), size, limit=2) == 1

    # 5. Progressive solvability simulation
    backend = MockBackend(puzzle=puzzle)
    init_state = backend.get_public_state()
    # At least one cell forced at start
    assert backend.hint().coord is not None

    step_count = 0
    while True:
        step = backend.auto_solve_step()
        if step is None:
            break
        step_count += 1

    final_state = backend.get_public_state()
    assert final_state.terminal == "SOLVED"
    assert final_state.solved_count == size * size


@pytest.mark.parametrize("size,seed", [(6, 1), (6, 2), (7, 1), (7, 2)])
def test_generator_guarantees_large_sizes(size: int, seed: int):
    puzzle = generate(size, seed, "medium")
    assert all(evaluate_clue(c, puzzle.solution) for c in puzzle.clues)
    assert count_models(list(puzzle.clues), size, limit=2) == 1

    backend = MockBackend(puzzle=puzzle)
    assert backend.hint().coord is not None
    while True:
        step = backend.auto_solve_step()
        if step is None:
            break
    assert backend.get_public_state().terminal == "SOLVED"

