"""Contract tests for Hint, Auto Solve, and supporting sets."""
import pytest
from src.gui.mock.mock_backend import MockBackend
from src.gui.mock.puzzle_factory import generate


@pytest.mark.parametrize("size", [2, 3, 4, 5])
def test_hint_contract_and_following_hint_is_always_accepted(size: int):
    puzzle = generate(size, 42, "easy")
    backend = MockBackend(puzzle=puzzle)

    while True:
        state = backend.get_public_state()
        if state.solved_count == state.total:
            break

        hint = backend.hint()
        assert hint.coord is not None, "Hint must find a forced cell in a progressive puzzle"
        assert "criminal" not in hint.reason.lower() and "innocent" not in hint.reason.lower()
        assert isinstance(hint.support, list)
        assert len(hint.support) > 0, "Hint must provide supporting clue IDs"

        # Contract test: applying the correct entailed verdict following a hint is ALWAYS ACCEPTED
        correct_verdict = puzzle.solution[hint.coord]
        result = backend.apply_verdict(hint.coord, correct_verdict)
        assert result.outcome == "ACCEPTED"
        assert isinstance(result.support, list)
        assert len(result.support) > 0

    assert backend.get_public_state().terminal == "SOLVED"


@pytest.mark.parametrize("size", [2, 3, 4, 5, 7])
def test_autosolve_never_rejects_and_reaches_solved(size: int):
    puzzle = generate(size, 101, "medium")
    backend = MockBackend(puzzle=puzzle)

    steps = 0
    while True:
        step = backend.auto_solve_step()
        if step is None:
            break
        steps += 1
        assert step.verdict in ("criminal", "innocent")
        assert step.newly_revealed is not None
        assert isinstance(step.support, list)

    final_state = backend.get_public_state()
    assert final_state.terminal == "SOLVED"
    assert final_state.solved_count == size * size
    assert steps > 0

