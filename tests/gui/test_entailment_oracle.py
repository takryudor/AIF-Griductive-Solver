"""Compare mock_entailment against brute-force enumeration oracle for N=2, 3, 4."""
import itertools
import random
import pytest
from src.gui.core.coords import all_cells, col_cells, neighbors, row_cells
from src.gui.core.models import ClueView
from src.gui.mock.mock_entailment import (
    compute_entailment,
    count_models,
    evaluate_clue,
)


def brute_force_oracle(clues: list[ClueView], proved: dict[str, str], size: int):
    cells = all_cells(size)
    valid_models = []
    # 2^(size*size) assignments
    for combo in itertools.product(("criminal", "innocent"), repeat=len(cells)):
        assignment = dict(zip(cells, combo))
        if any(assignment[c] != v for c, v in proved.items()):
            continue
        if all(evaluate_clue(clue, assignment) for clue in clues):
            valid_models.append(assignment)

    if not valid_models:
        return {}, True, 0

    forced = {}
    for c in cells:
        values = {m[c] for m in valid_models}
        if len(values) == 1:
            forced[c] = values.pop()
    return forced, False, len(valid_models)


def generate_random_clues(size: int, count: int, rng: random.Random) -> list[ClueView]:
    cells = all_cells(size)
    clue_types = ["FACT", "SAME", "DIFFERENT", "EXACTLY", "AT_LEAST", "AT_MOST"]
    clues = []
    for i in range(count):
        ctype = rng.choice(clue_types)
        cid = f"clue_{i}"
        owner = rng.choice(cells)
        if ctype == "FACT":
            target = rng.choice(cells)
            v = rng.choice(["criminal", "innocent"])
            clues.append(ClueView(cid, owner, ctype, f"{target} is {v}", [target], {"coord": target, "verdict": v}))
        elif ctype == "SAME":
            reg = rng.sample(cells, k=min(len(cells), rng.randint(2, 3)))
            clues.append(ClueView(cid, owner, ctype, "Same", reg))
        elif ctype == "DIFFERENT":
            reg = rng.sample(cells, k=2)
            clues.append(ClueView(cid, owner, ctype, "Different", reg))
        elif ctype in ("EXACTLY", "AT_LEAST", "AT_MOST"):
            # Choose a row, col, or neighbors
            kind = rng.choice(["row", "col", "nbr", "random"])
            if kind == "row":
                reg = row_cells(rng.randint(1, size), size)
            elif kind == "col":
                reg = col_cells(rng.randint(0, size - 1), size)
            elif kind == "nbr":
                reg = neighbors(rng.choice(cells), size)
            else:
                reg = rng.sample(cells, k=rng.randint(2, min(len(cells), 4)))
            k = rng.randint(0, len(reg))
            clues.append(ClueView(cid, owner, ctype, f"{ctype} {k}", reg, {"k": k}))
    return clues


@pytest.mark.parametrize("seed", range(15))
def test_oracle_vs_entailment_2x2(seed):
    rng = random.Random(100 + seed)
    clues = generate_random_clues(2, rng.randint(1, 4), rng)
    cells = all_cells(2)
    proved = {}
    if rng.random() < 0.5:
        c = rng.choice(cells)
        proved[c] = rng.choice(["criminal", "innocent"])

    bf_forced, bf_inconsistent, bf_count = brute_force_oracle(clues, proved, 2)
    me_forced, me_inconsistent, _ = compute_entailment(clues, proved, 2)

    assert me_inconsistent == bf_inconsistent
    if not bf_inconsistent:
        assert me_forced == bf_forced

    if not proved:
        assert count_models(clues, 2, limit=2) == min(2, bf_count)


@pytest.mark.parametrize("seed", range(10))
def test_oracle_vs_entailment_3x3(seed):
    rng = random.Random(200 + seed)
    clues = generate_random_clues(3, rng.randint(2, 5), rng)
    cells = all_cells(3)
    proved = {}
    if rng.random() < 0.7:
        sample_cells = rng.sample(cells, k=rng.randint(1, 3))
        for c in sample_cells:
            proved[c] = rng.choice(["criminal", "innocent"])

    bf_forced, bf_inconsistent, bf_count = brute_force_oracle(clues, proved, 3)
    me_forced, me_inconsistent, _ = compute_entailment(clues, proved, 3)

    assert me_inconsistent == bf_inconsistent
    if not bf_inconsistent:
        assert me_forced == bf_forced

    if not proved:
        assert count_models(clues, 3, limit=2) == min(2, bf_count)


@pytest.mark.parametrize("seed", range(3))
def test_oracle_vs_entailment_4x4(seed):
    # 4x4 is 65536 combinations per run
    rng = random.Random(300 + seed)
    clues = generate_random_clues(4, 4, rng)
    cells = all_cells(4)
    # Fix 2 cells to keep brute force fast
    sample_cells = rng.sample(cells, k=2)
    proved = {c: rng.choice(["criminal", "innocent"]) for c in sample_cells}

    bf_forced, bf_inconsistent, bf_count = brute_force_oracle(clues, proved, 4)
    me_forced, me_inconsistent, _ = compute_entailment(clues, proved, 4)

    assert me_inconsistent == bf_inconsistent
    if not bf_inconsistent:
        assert me_forced == bf_forced

