"""Seeded, progressively solvable, no-guess puzzle generator for CSC14003 GUI."""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil
from random import Random
from typing import Any

from src.agent.logic_agent import LogicAgent
from src.engine.board import Board
from src.engine.game_engine import GameEngine
from src.logic.semantic_evaluator import DirectSemanticEvaluator

_EVALUATOR = DirectSemanticEvaluator()

from ..core.coords import all_cells, row_major_cells, validate_size
from ..core.models import CellView, ClueView, Verdict
from ..services.puzzle_loader import parse_clue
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
    seed: int = 42
    difficulty: str = "easy"

    def to_dict(self) -> dict[str, Any]:
        """Serialize one clue per cell using the standard TV5 puzzle structure."""
        clues = {clue.owner: clue for clue in self.clues}
        cells = []
        characters = {cell.coord: cell for cell in self.characters}
        for coord in row_major_cells(self.size):
            cell = characters[coord]
            clue = clues[coord]
            if clue.type == "FACT":
                params = {"target": clue.params["coord"], "status": clue.params["verdict"].upper()}
            elif clue.type in ("SAME", "DIFFERENT"):
                params = {"targets": list(clue.region)}
            elif clue.type == "COMPOUND":
                params = clue.params
            else:
                params = {"count": clue.params["k"], "region_type": "EXPLICIT",
                          "region_value": list(clue.region)}
            cells.append({
                "coord": cell.coord, "name": cell.name, "role": cell.profession,
                "face": cell.face_id, "secret_role": self.solution[cell.coord].upper(),
                "is_revealed_initially": cell.coord in self.initially_revealed,
                "clue": {"id": clue.id, "type": clue.type, "params": params,
                         "description": clue.text},
            })
        return {"puzzle_id": self.name, "size": self.size, "cells": cells,
                "seed": self.seed, "difficulty": self.difficulty}


class _GeneratedBoard(Board):
    # The standalone mock factory also accepts sizes outside the desktop presets.
    supported_sizes = range(2, 8)


def _fact(coord: str, criminal: bool) -> dict:
    status = "CRIMINAL" if criminal else "INNOCENT"
    return {"type": "FACT", "params": {"target": coord, "status": status},
            "description": f"{coord} is {status.lower()}"}


def _pair(a: str, b: str, same: bool) -> dict:
    kind = "SAME" if same else "DIFFERENT"
    return {"type": kind, "params": {"targets": [a, b]},
            "description": f"{a} and {b} have {kind.lower()} statuses"}


def _count(a: str, b: str, kind: str, k: int) -> dict:
    label = kind.lower().replace("_", " ")
    return {"type": kind, "params": {"count": k, "region_type": "EXPLICIT",
                                     "region_value": [a, b]},
            "description": f"{label} {k} of {a} and {b} are criminals"}


def _compound(op: str, left: dict, right: dict) -> dict:
    if op == "IMPLIES":
        return {"type": "COMPOUND", "params": {"op": op, "clues": [left, right]},
                "description": f"If {left['description']}, then {right['description']}"}
    wording = {"AND": "Both statements are true", "OR": "At least one statement is true",
               "XOR": "Exactly one statement is true", "IFF": "Both statements have the same truth value"}
    return {"type": "COMPOUND", "params": {"op": op, "clues": [left, right]},
            "description": f"{wording[op]}: ({left['description']}) and ({right['description']})"}


@dataclass(frozen=True)
class _Difficulty:
    initial_fraction: float
    compound_percent: int
    direct_pair_probability: float
    minimum_multi_clue_fraction: float


_LEVELS = {
    "easy": _Difficulty(.30, 30, .55, .08),
    "medium": _Difficulty(.20, 60, .22, .20),
    "hard": _Difficulty(.10, 100, 0, .32),
}


def _candidate(size: int, seed: int, difficulty: str) -> MockPuzzle | None:
    level = _LEVELS[difficulty]
    rng = Random(seed)
    coords = all_cells(size)
    n = len(coords)
    roster = sorted(rng.sample(ROSTER, n), key=lambda item: item.name)
    characters = tuple(CellView(c, r.name, r.profession, r.face_id) for c, r in zip(coords, roster))
    order = rng.sample(coords, n)
    initial_count = max(1, round(n * level.initial_fraction))
    if size == 2:
        initial_count = 2
    initial = order[:initial_count]
    hidden = order[initial_count:]
    known = initial.copy()
    owners = initial.copy()
    quota = (n * level.compound_percent + 50) // 100
    compound = set(rng.sample(coords, quota))
    values = {c: bool(rng.getrandbits(1)) for c in coords}
    clues = []
    valid = set(coords)

    def add(owner, raw):
        raw["id"] = f"clue-{owner}"
        clues.append(parse_clue(raw, owner, size, valid))

    # Two public owners can carry complementary constraints on a pair of hidden cells.
    # With one opening card, first reveal a pair to supply both owners.
    while len(hidden) >= 2:
        a, b = hidden[:2]
        del hidden[:2]
        owner = owners.pop(0)
        anchor = rng.choice(known)
        direct_pair = rng.random() < level.direct_pair_probability
        if not owners or direct_pair:
            if owner in compound:
                add(owner, _compound("AND", _pair(anchor, a, values[a] == values[anchor]),
                                     _pair(anchor, b, values[b] == values[anchor])))
            else:
                values[b] = values[a]
                add(owner, _count(a, b, "EXACTLY", 2 * int(values[a])))
        else:
            other = owners.pop(0)
            if other not in compound:
                values[b] = values[a]
            if owner in compound:
                statement = bool(rng.getrandbits(1))
                same = bool(rng.getrandbits(1))
                equivalent = (values[a] == statement) == ((values[b] == values[anchor]) == same)
                add(owner, _compound("IFF" if equivalent else "XOR",
                                     _fact(a, statement), _pair(b, anchor, same)))
            else:
                add(owner, _pair(a, b, values[a] == values[b]))
            if other in compound:
                ref = rng.choice(known)
                op = rng.choice(("OR", "IMPLIES"))
                match = values[a] == values[anchor]
                left = _pair(a, anchor, match if op == "OR" else not match)
                add(other, _compound(op, left, _pair(b, ref, values[b] == values[ref])))
            else:
                add(other, _count(a, b, "AT_LEAST" if values[a] else "AT_MOST", 1))
        known.extend((a, b))
        owners.extend((a, b))

    if hidden:
        target = hidden[0]
        owner = owners.pop(0)
        a, b = rng.sample(known, 2)
        clue = _pair(a, target, values[a] == values[target])
        if owner in compound:
            clue = _compound("IFF" if values[target] == (values[a] == values[b]) else "XOR",
                             _fact(target, True), _pair(a, b, True))
        add(owner, clue)
        owners.append(target)

    # Anchor each opening verdict in the complete puzzle for standalone uniqueness.
    for i, owner in enumerate(owners):
        target = initial[i % len(initial)]
        clue = _fact(target, values[target])
        if owner in compound:
            a, b = rng.sample([c for c in coords if c != target], 2)
            clue = _compound("AND", clue, _pair(a, b, values[a] == values[b]))
        add(owner, clue)

    solution = {c: "criminal" if v else "innocent" for c, v in values.items()}
    puzzle = MockPuzzle(f"Custom {size}x{size} · {difficulty.title()} · Seed {seed}", size,
                        characters, tuple(clues), solution, {c: solution[c] for c in initial},
                        seed, difficulty)
    data = puzzle.to_dict()
    raw = [cell["clue"] for cell in data["cells"]]
    if len(set(values.values())) < 2 or not all(_EVALUATOR.evaluate(c, [], values, board_size=size) for c in raw):
        return None
    agent = LogicAgent(GameEngine(_GeneratedBoard(data)), move_seed=seed)
    report = agent.evaluate_puzzle(raw)
    minimum = ceil((n - initial_count) * level.minimum_multi_clue_fraction)
    if (report["status"] == "SOLVED" and report["uniqueness"] == "UNIQUE"
            and report["multi_clue_steps"] >= minimum):
        return puzzle
    return None


def generate(size: int, seed: int = 42, difficulty: str = "easy") -> MockPuzzle:
    validate_size(size)
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("Seed must be an integer.")
    if not isinstance(difficulty, str) or difficulty.lower() not in _LEVELS:
        raise ValueError("Difficulty must be easy, medium, or hard.")
    for _ in range(50):
        puzzle = _candidate(size, seed, difficulty.lower())
        if puzzle is not None:
            return puzzle
        seed = (seed * 1103515245 + 12345) & 0x7fffffff
    raise RuntimeError("Could not generate a puzzle within the attempt budget.")
