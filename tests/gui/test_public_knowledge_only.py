"""Verify that entailment and hints use public knowledge only."""
from copy import deepcopy
from src.gui.mock.mock_backend import MockBackend
from src.gui.mock.puzzle_factory import generate


def test_entailment_and_hint_never_read_hidden_solution():
    puzzle = generate(3, 42, "easy")
    backend_original = MockBackend(puzzle=deepcopy(puzzle))

    # Create a second backend where hidden solution is completely scrambled/inverted
    scrambled_puzzle = deepcopy(puzzle)
    scrambled_solution = {
        coord: "innocent" if v == "criminal" else "criminal"
        for coord, v in scrambled_puzzle.solution.items()
    }
    # Keep only initially revealed entries matching
    for coord in scrambled_puzzle.initially_revealed:
        scrambled_solution[coord] = scrambled_puzzle.initially_revealed[coord]

    # Replace solution in scrambled puzzle
    object.__setattr__(scrambled_puzzle, "solution", scrambled_solution)
    backend_scrambled = MockBackend(puzzle=scrambled_puzzle)

    # 1. Compare hints on both
    hint_orig = backend_original.hint()
    hint_scrambled = backend_scrambled.hint()
    assert hint_orig.coord == hint_scrambled.coord
    assert hint_orig.clue_id == hint_scrambled.clue_id
    assert hint_orig.support == hint_scrambled.support

    # 2. Compare verdicts on all cells
    state = backend_original.get_public_state()
    for cell in state.cells:
        for v in ("criminal", "innocent"):
            res_orig = backend_original.apply_verdict(cell.coord, v)
            res_scrambled = backend_scrambled.apply_verdict(cell.coord, v)
            assert res_orig.outcome == res_scrambled.outcome
            assert res_orig.support == res_scrambled.support

