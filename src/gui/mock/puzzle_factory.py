"""Seeded, progressively solvable, no-guess puzzle generator for CSC14003 GUI."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from random import Random
from typing import Any, Mapping

from ..core.coords import (
    all_cells,
    col_cells,
    neighbors,
    row_cells,
    row_major_cells,
    validate_size,
)
from ..core.models import CellView, ClueView, Verdict
from .mock_entailment import (
    compute_entailment,
    count_models,
    evaluate_clue,
)
from .roster import ROSTER


@dataclass(frozen=True)
class MockPuzzle:
    """Private fixture data, kept behind the backend's public snapshot boundary."""

    name: str
    size: int
    characters: tuple[CellView, ...]
    clues: tuple[ClueView, ...]
    solution: dict[str, Verdict]
    initially_revealed: dict[str, Verdict]
    provable_order: tuple[str, ...]
    seed: int = 42
    difficulty: str = "easy"

    def to_dict(self) -> dict[str, Any]:
        """Return detached, JSON-compatible fixture data, including mock extras."""
        return puzzle_to_dict(self)


def coordinates(size: int) -> list[str]:
    """Return canonical coordinates in column-major order."""
    return all_cells(size)


def evaluate(clue: ClueView, solution: Mapping[str, Verdict]) -> bool:
    """Evaluate clue truth under solution assignment."""
    return evaluate_clue(clue, solution)


def _generate_candidate(size: int, seed: int, difficulty: str) -> MockPuzzle | None:
    validate_size(size)
    rng = Random(seed)
    coords = all_cells(size)
    total_cells = size * size

    # Pick roster characters sorted by name
    picked = sorted(rng.sample(ROSTER, total_cells), key=lambda item: item.name)
    characters = tuple(
        CellView(coord, item.name, item.profession, item.face_id)
        for coord, item in zip(coords, picked)
    )

    # Random solution with at least one criminal and one innocent
    solution: dict[str, Verdict] = {coord: rng.choice(("criminal", "innocent")) for coord in coords}
    if len(set(solution.values())) < 2:
        solution[coords[0]] = "criminal"
        solution[coords[-1]] = "innocent"

    rm_cells = row_major_cells(size)
    fraction = {"easy": 0.3, "medium": 0.2, "hard": 0.1}[difficulty]
    initial_count = max(1, round(total_cells * fraction))

    init_coords = rm_cells[:initial_count]
    initially_revealed = {c: solution[c] for c in init_coords}
    hidden_coords = rm_cells[initial_count:]

    clues: list[ClueView] = []

    # Progressive step generation:
    # At step 0, only init_coords are revealed.
    # hidden_coords[0] must be forced by an owner in init_coords.
    # For subsequent hidden_coords[i], its forcing clue is owned by hidden_coords[i-1].
    known = dict(initially_revealed)

    types_pool = ["EXACTLY", "AT_LEAST", "AT_MOST", "SAME", "DIFFERENT", "FACT"]
    regions_pool = ["row", "column", "neighbors", "list"]
    used_types: set[str] = set()
    used_regions: set[str] = set()

    for idx, target in enumerate(hidden_coords):
        target_val = solution[target]
        owner = init_coords[idx % len(init_coords)] if idx == 0 else hidden_coords[idx - 1]

        # Select clue type ensuring variety
        needed_types = [t for t in types_pool if t not in used_types]
        t = needed_types[0] if needed_types else types_pool[idx % len(types_pool)]

        same_k = [c for c in known if solution[c] == target_val]
        diff_k = [c for c in known if solution[c] != target_val]
        k_any = list(known)[0]

        clue: ClueView | None = None
        if t == "SAME" and same_k:
            clue = ClueView(
                f"ch-{target}",
                owner,
                "SAME",
                f"{same_k[0]} and {target} have the same status.",
                [same_k[0], target],
                {"region_kind": "list"},
            )
        elif t == "DIFFERENT" and diff_k:
            clue = ClueView(
                f"ch-{target}",
                owner,
                "DIFFERENT",
                f"{diff_k[0]} and {target} have different statuses.",
                [diff_k[0], target],
                {"region_kind": "list"},
            )
        elif t == "EXACTLY":
            needed_regions = [r for r in regions_pool if r not in used_regions]
            rk = needed_regions[0] if needed_regions else "list"
            if rk == "row":
                reg = row_cells(int(target[1:]), size)
                unknowns = [c for c in reg if c not in known]
                if unknowns == [target]:
                    k = sum(solution[c] == "criminal" for c in reg)
                    clue = ClueView(
                        f"ch-{target}",
                        owner,
                        "EXACTLY",
                        f"Exactly {k} criminal{'s' if k != 1 else ''} in row {target[1:]}.",
                        reg,
                        {"k": k, "region_kind": "row"},
                    )
            elif rk == "column":
                reg = col_cells(target[0], size)
                unknowns = [c for c in reg if c not in known]
                if unknowns == [target]:
                    k = sum(solution[c] == "criminal" for c in reg)
                    clue = ClueView(
                        f"ch-{target}",
                        owner,
                        "EXACTLY",
                        f"Exactly {k} criminal{'s' if k != 1 else ''} in column {target[0]}.",
                        reg,
                        {"k": k, "region_kind": "column"},
                    )
            elif rk == "neighbors":
                reg = neighbors(owner, size)
                unknowns = [c for c in reg if c not in known]
                if unknowns == [target]:
                    k = sum(solution[c] == "criminal" for c in reg)
                    clue = ClueView(
                        f"ch-{target}",
                        owner,
                        "EXACTLY",
                        f"Exactly {k} criminal{'s' if k != 1 else ''} in neighbors of {owner}.",
                        reg,
                        {"k": k, "region_kind": "neighbors"},
                    )
            if clue is None:
                reg = [k_any, target]
                k = sum(solution[c] == "criminal" for c in reg)
                clue = ClueView(
                    f"ch-{target}",
                    owner,
                    "EXACTLY",
                    f"Exactly {k} criminal{'s' if k != 1 else ''} in {', '.join(reg)}.",
                    reg,
                    {"k": k, "region_kind": "list"},
                )
        elif t == "AT_LEAST":
            if target_val == "criminal":
                inno_k = [c for c in known if solution[c] == "innocent"]
                comp = inno_k[0] if inno_k else k_any
                reg = [comp, target]
                k = sum(solution[c] == "criminal" for c in reg)
                clue = ClueView(
                    f"ch-{target}",
                    owner,
                    "AT_LEAST",
                    f"At least {k} criminal{'s' if k != 1 else ''} in {', '.join(reg)}.",
                    reg,
                    {"k": k, "region_kind": "list"},
                )
            else:
                clue = ClueView(
                    f"ch-{target}",
                    owner,
                    "FACT",
                    f"{target} is {target_val}.",
                    [target],
                    {"coord": target, "verdict": target_val, "region_kind": "list"},
                )
        elif t == "AT_MOST":
            if target_val == "innocent":
                crim_k = [c for c in known if solution[c] == "criminal"]
                comp = crim_k[0] if crim_k else k_any
                reg = [comp, target]
                k = sum(solution[c] == "criminal" for c in reg)
                clue = ClueView(
                    f"ch-{target}",
                    owner,
                    "AT_MOST",
                    f"At most {k} criminal{'s' if k != 1 else ''} in {', '.join(reg)}.",
                    reg,
                    {"k": k, "region_kind": "list"},
                )
            else:
                clue = ClueView(
                    f"ch-{target}",
                    owner,
                    "FACT",
                    f"{target} is {target_val}.",
                    [target],
                    {"coord": target, "verdict": target_val, "region_kind": "list"},
                )
        else:
            clue = ClueView(
                f"ch-{target}",
                owner,
                "FACT",
                f"{target} is {target_val}.",
                [target],
                {"coord": target, "verdict": target_val, "region_kind": "list"},
            )

        clues.append(clue)
        used_types.add(clue.type)
        used_regions.add(clue.params.get("region_kind", "list"))
        known[target] = target_val

    # Ensure all cells have at least one owned clue
    assigned_owners = {c.owner for c in clues}
    for c in coords:
        if c not in assigned_owners:
            v = solution[c]
            clue = ClueView(
                f"own-{c}",
                c,
                "FACT",
                f"{c} is {v}.",
                [c],
                {"coord": c, "verdict": v, "region_kind": "list"},
            )
            clues.append(clue)
            used_types.add("FACT")
            used_regions.add("list")

    # Add extra true clues on the LAST cell of hidden_coords (revealed only at the very end!)
    # to guarantee all 6 clue types and 4 region kinds exist without spoiling early steps
    last_owner = hidden_coords[-1]
    groups = [
        [coord for coord, verdict in solution.items() if verdict == status]
        for status in ("criminal", "innocent")
    ]
    same_pair = next(group[:2] for group in groups if len(group) >= 2)
    diff_pair = [groups[0][0], groups[1][0]]
    row_num = rng.randint(1, size)
    row = row_cells(row_num, size)
    col_idx = rng.randrange(size)
    col = col_cells(col_idx, size)
    nbrs = neighbors(last_owner, size)

    row_k = sum(solution[c] == "criminal" for c in row)
    col_k = sum(solution[c] == "criminal" for c in col)
    nbr_k = sum(solution[c] == "criminal" for c in nbrs)

    extra_clues = [
        ClueView(f"ex-same-{last_owner}", last_owner, "SAME", f"{same_pair[0]} and {same_pair[1]} have the same status.", same_pair, {"region_kind": "list"}),
        ClueView(f"ex-diff-{last_owner}", last_owner, "DIFFERENT", f"{diff_pair[0]} and {diff_pair[1]} have different statuses.", diff_pair, {"region_kind": "list"}),
        ClueView(f"ex-row-{last_owner}", last_owner, "EXACTLY", f"Exactly {row_k} criminal{'s' if row_k != 1 else ''} in row {row_num}.", row, {"k": row_k, "region_kind": "row"}),
        ClueView(f"ex-col-{last_owner}", last_owner, "AT_LEAST", f"At least {col_k} criminal{'s' if col_k != 1 else ''} in column {chr(65 + col_idx)}.", col, {"k": col_k, "region_kind": "column"}),
        ClueView(f"ex-nbr-{last_owner}", last_owner, "AT_MOST", f"At most {nbr_k} criminal{'s' if nbr_k != 1 else ''} in neighbors of {last_owner}.", nbrs, {"k": nbr_k, "region_kind": "neighbors"}),
    ]

    for ec in extra_clues:
        if ec.type not in used_types or ec.params.get("region_kind") not in used_regions:
            clues.append(ec)
            used_types.add(ec.type)
            used_regions.add(ec.params.get("region_kind", "list"))

    # Also make sure all 6 types and 4 regions are strictly present
    for ec in extra_clues:
        if ec not in clues:
            clues.append(ec)

    # 1. Verify all clues are true under solution
    if not all(evaluate_clue(c, solution) for c in clues):
        return None

    # 2. Verify complete clue set has unique solution
    if count_models(clues, size, limit=2) != 1:
        return None

    # 3. Simulate progressive solvability
    sim_revealed = dict(initially_revealed)
    sim_order: list[str] = []

    while len(sim_revealed) < total_cells:
        pub_clues = [c for c in clues if c.owner in sim_revealed]
        forced_map, is_inconsistent, _ = compute_entailment(pub_clues, sim_revealed, size)
        if is_inconsistent:
            return None

        forced_hidden = [c for c in rm_cells if c not in sim_revealed and c in forced_map]
        if not forced_hidden:
            return None

        next_cell = forced_hidden[0]
        sim_revealed[next_cell] = forced_map[next_cell]
        sim_order.append(next_cell)

    # Check no-guess on later cell at initial step
    init_pub_clues = [c for c in clues if c.owner in initially_revealed]
    init_forced, _, _ = compute_entailment(init_pub_clues, initially_revealed, size)
    if sim_order[-1] in init_forced:
        return None

    return MockPuzzle(
        name=f"Mock {size}x{size} · {difficulty.title()} · Seed {seed}",
        size=size,
        characters=characters,
        clues=tuple(clues),
        solution=solution,
        initially_revealed=initially_revealed,
        provable_order=tuple(sim_order),
        seed=seed,
        difficulty=difficulty,
    )


def generate(size: int, seed: int = 42, difficulty: str = "easy") -> MockPuzzle:
    """Generate a guaranteed solvable, unique, progressive puzzle.

    If candidate fails uniqueness or progressive solvability, derives next seed
    deterministically and records the seed actually used.
    """
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("Seed must be an integer.")
    if not isinstance(difficulty, str) or difficulty.lower() not in ("easy", "medium", "hard"):
        raise ValueError("Difficulty must be easy, medium, or hard.")
    difficulty = difficulty.lower()

    current_seed = seed
    for attempt in range(50):
        candidate = _generate_candidate(size, current_seed, difficulty)
        if candidate is not None:
            return candidate
        current_seed = (current_seed * 1103515245 + 12345) & 0x7FFFFFFF

    raise RuntimeError(f"Could not generate puzzle of size {size} within attempt budget.")


def puzzle_to_dict(puzzle: MockPuzzle) -> dict[str, Any]:
    """Serialize private fixture extras only for authoring and reproducible demos."""
    characters = [
        {"coord": cell.coord, "name": cell.name, "profession": cell.profession, "face": cell.face_id}
        for cell in puzzle.characters
    ]
    return {
        "name": puzzle.name,
        "size": puzzle.size,
        "characters": characters,
        "clues": [asdict(clue) for clue in puzzle.clues],
        "initially_revealed": dict(puzzle.initially_revealed),
        "solution": dict(puzzle.solution),
        "provable_order": list(puzzle.provable_order),
        "seed": puzzle.seed,
        "difficulty": puzzle.difficulty,
    }
