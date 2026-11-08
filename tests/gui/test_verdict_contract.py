"""Tests for the verdict contract and logical entailment."""
import pytest
from src.gui.core.models import CellView, ClueView
from src.gui.mock.mock_backend import MockBackend
from src.gui.mock.puzzle_factory import MockPuzzle


def make_handcrafted_puzzle():
    # 2x2 board:
    # A1: Innocent (revealed), clue: EXACTLY(0, column B) -> B1 and B2 must be innocent!
    # A2: Criminal (hidden)
    # B1: Innocent (hidden)
    # B2: Innocent (hidden)
    chars = (
        CellView("A1", "Alice", "Judge", "face_01", "innocent"),
        CellView("A2", "Bob", "Baker", "face_02", "hidden"),
        CellView("B1", "Charlie", "Cook", "face_03", "hidden"),
        CellView("B2", "Diana", "Doctor", "face_04", "hidden"),
    )
    clue_a1 = ClueView(
        id="clue_A1",
        owner="A1",
        type="EXACTLY",
        text="Exactly 0 criminals in column B",
        region=["B1", "B2"],
        params={"k": 0, "target": "column B", "region_kind": "column"},
    )
    solution = {"A1": "innocent", "A2": "criminal", "B1": "innocent", "B2": "innocent"}
    initially_revealed = {"A1": "innocent"}
    provable_order = ("B1", "B2", "A2")
    puzzle = MockPuzzle(
        name="Handcrafted Reproducer",
        size=2,
        characters=chars,
        clues=(clue_a1,),
        solution=solution,
        initially_revealed=initially_revealed,
        provable_order=provable_order,
        seed=1,
        difficulty="easy",
    )
    return puzzle


def test_reproduce_forced_cell_not_provable_bug():
    """A face-up clue says exactly 0 criminals in column B, so B1 is forced innocent.
    Previous buggy backend rejected B1 as NOT_PROVABLE because coord != _next().
    With real entailment, this must return ACCEPTED.
    """
    puzzle = make_handcrafted_puzzle()
    backend = MockBackend(puzzle=puzzle)
    result = backend.apply_verdict("B1", "innocent")
    assert result.outcome == "ACCEPTED", f"Expected ACCEPTED but got {result.outcome}: {result.message}"


def test_no_guess_rule_unforced_cell_returns_not_provable_even_if_correct():
    """A2 is hidden and criminal, but NO public clue forces A2's status yet.
    Guessing 'criminal' (the hidden truth) must still return NOT_PROVABLE.
    """
    puzzle = make_handcrafted_puzzle()
    backend = MockBackend(puzzle=puzzle)
    # Player submits verdict matching hidden truth:
    result = backend.apply_verdict("A2", "criminal")
    assert result.outcome == "NOT_PROVABLE"
    # State must be unchanged (A2 still hidden):
    state = backend.get_public_state()
    assert state.solved_count == 1
    assert any(c.coord == "A2" and c.status == "hidden" for c in state.cells)


def test_verdict_contract_truth_table():
    """Verify ACCEPTED, CONTRADICTED, NOT_PROVABLE, and INCONSISTENT outcomes."""
    puzzle = make_handcrafted_puzzle()
    backend = MockBackend(puzzle=puzzle)

    # 1. ACCEPTED: B1 is entailed innocent -> submitting innocent is ACCEPTED
    res_acc = backend.apply_verdict("B1", "innocent")
    assert res_acc.outcome == "ACCEPTED"
    assert res_acc.coord == "B1"

    # 2. CONTRADICTED: B2 is entailed innocent -> submitting criminal is CONTRADICTED
    res_contra = backend.apply_verdict("B2", "criminal")
    assert res_contra.outcome == "CONTRADICTED"
    assert res_contra.coord == "B2"
    assert res_contra.newly_revealed is None

    # 3. NOT_PROVABLE: A2 is still not forced -> submitting either status is NOT_PROVABLE
    res_np1 = backend.apply_verdict("A2", "innocent")
    assert res_np1.outcome == "NOT_PROVABLE"
    res_np2 = backend.apply_verdict("A2", "criminal")
    assert res_np2.outcome == "NOT_PROVABLE"


def test_inconsistent_kb_returns_inconsistent():
    """Contradictory public clues make KB unsatisfiable -> INCONSISTENT."""
    chars = (
        CellView("A1", "Alice", "Judge", "face_01", "innocent"),
        CellView("A2", "Bob", "Baker", "face_02", "hidden"),
    )
    # Two contradictory public clues
    c1 = ClueView("c1", "A1", "FACT", "A2 is innocent.", ["A2"], {"coord": "A2", "verdict": "innocent"})
    c2 = ClueView("c2", "A1", "FACT", "A2 is criminal.", ["A2"], {"coord": "A2", "verdict": "criminal"})
    puzzle = MockPuzzle(
        name="Contradiction",
        size=2,
        characters=chars,
        clues=(c1, c2),
        solution={"A1": "innocent", "A2": "innocent"},
        initially_revealed={"A1": "innocent"},
        provable_order=(),
    )
    backend = MockBackend(puzzle=puzzle)
    state = backend.get_public_state()
    assert state.terminal == "INCONSISTENT"
    res = backend.apply_verdict("A2", "innocent")
    assert res.outcome == "INCONSISTENT"


def test_obvious_cases_counting_constraints():
    """Verify EXACTLY(0), EXACTLY(|reg|), AT_MOST(0), AT_LEAST(|reg|)."""
    all_coords = ["A1", "A2", "B1", "B2"]
    chars = tuple(CellView(c, f"Name_{c}", "Job", "face_01") for c in all_coords)

    # EXACTLY(|reg|, reg) -> all must be criminal
    clue_all_crim = ClueView("c_all_crim", "A1", "EXACTLY", "All criminal", all_coords, {"k": 4})
    puz1 = MockPuzzle("P1", 2, chars, (clue_all_crim,), {c: "criminal" for c in all_coords}, {"A1": "criminal"}, ())
    b1 = MockBackend(puzzle=puz1)
    assert b1.apply_verdict("A2", "criminal").outcome == "ACCEPTED"
    assert b1.apply_verdict("B1", "criminal").outcome == "ACCEPTED"

    # AT_MOST(0, reg) -> all must be innocent
    clue_none_crim = ClueView("c_none", "A1", "AT_MOST", "At most 0", all_coords, {"k": 0})
    puz2 = MockPuzzle("P2", 2, chars, (clue_none_crim,), {c: "innocent" for c in all_coords}, {"A1": "innocent"}, ())
    b2 = MockBackend(puzzle=puz2)
    assert b2.apply_verdict("A2", "innocent").outcome == "ACCEPTED"
    assert b2.apply_verdict("B1", "innocent").outcome == "ACCEPTED"

    # AT_LEAST(4, reg) -> all must be criminal
    clue_at_least = ClueView("c_al", "A1", "AT_LEAST", "At least 4", all_coords, {"k": 4})
    puz3 = MockPuzzle("P3", 2, chars, (clue_at_least,), {c: "criminal" for c in all_coords}, {"A1": "criminal"}, ())
    b3 = MockBackend(puzzle=puz3)
    assert b3.apply_verdict("A2", "criminal").outcome == "ACCEPTED"


def test_chained_same_and_different_clues():
    """SAME and DIFFERENT clues chained from one revealed card."""
    chars = (
        CellView("A1", "Alice", "Judge", "face_01", "innocent"),
        CellView("A2", "Bob", "Baker", "face_02", "hidden"),
        CellView("B1", "Charlie", "Cook", "face_03", "hidden"),
        CellView("B2", "Diana", "Doctor", "face_04", "hidden"),
    )
    # A1 is innocent. A1 SAME A2 -> A2 innocent. A2 DIFF B1 -> B1 criminal. B1 SAME B2 -> B2 criminal.
    clues = (
        ClueView("c1", "A1", "SAME", "A1 same A2", ["A1", "A2"]),
        ClueView("c2", "A1", "DIFFERENT", "A2 diff B1", ["A2", "B1"]),
        ClueView("c3", "A1", "SAME", "B1 same B2", ["B1", "B2"]),
    )
    sol = {"A1": "innocent", "A2": "innocent", "B1": "criminal", "B2": "criminal"}
    puzzle = MockPuzzle("Chain", 2, chars, clues, sol, {"A1": "innocent"}, ())
    backend = MockBackend(puzzle=puzzle)

    assert backend.apply_verdict("A2", "innocent").outcome == "ACCEPTED"
    assert backend.apply_verdict("B1", "criminal").outcome == "ACCEPTED"
    assert backend.apply_verdict("B2", "criminal").outcome == "ACCEPTED"
