"""Behavior checks for generated fixtures, safe loading, and mock sessions."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import FrozenInstanceError
import json
from pathlib import Path

import pytest

from src.gui.core.backend import GameBackend
from src.gui.core.models import ClueView
from src.gui.mock.mock_backend import MockBackend
from src.gui.mock.puzzle_factory import evaluate, generate
from src.gui.mock.roster import ROSTER
from src.gui.services.puzzle_loader import load_puzzle_json


def test_roster_is_immutable_unique_and_maps_all_faces() -> None:
    assert isinstance(ROSTER, tuple)
    assert len(ROSTER) == len({item.name.casefold() for item in ROSTER}) == 56
    assert [item.face_id for item in ROSTER] == [f"face_{i:02d}" for i in range(1, 57)]
    assert all(item.profession and " " not in item.name for item in ROSTER)
    with pytest.raises(FrozenInstanceError):
        ROSTER[0].name = "Changed"


@pytest.mark.parametrize("size", range(2, 8))
@pytest.mark.parametrize("difficulty,fraction", [("easy", .3), ("medium", .2), ("hard", .1)])
def test_factory_layout_truth_and_initial_counts(size: int, difficulty: str, fraction: float) -> None:
    puzzle = generate(size, 421, difficulty)
    assert puzzle.to_dict() == generate(size, 421, difficulty).to_dict()
    assert puzzle.to_dict() != generate(size, 422, difficulty).to_dict()
    assert [cell.coord for cell in puzzle.characters] == [
        f"{chr(65 + column)}{row}" for column in range(size) for row in range(1, size + 1)
    ]
    assert [cell.name for cell in puzzle.characters] == sorted(cell.name for cell in puzzle.characters)
    assert len(puzzle.initially_revealed) == max(1, round(size * size * fraction))
    assert len(puzzle.solution) == size * size
    assert {clue.type for clue in puzzle.clues} == {
        "FACT", "SAME", "DIFFERENT", "EXACTLY", "AT_LEAST", "AT_MOST"
    }
    assert {clue.params["region_kind"] for clue in puzzle.clues} >= {
        "row", "column", "neighbors", "list"
    }
    assert all(evaluate(clue, puzzle.solution) for clue in puzzle.clues)
    assert all(0 <= clue.params["k"] <= len(clue.region) for clue in puzzle.clues if "k" in clue.params)


@pytest.mark.parametrize("size", range(2, 8))
def test_backend_rejections_hint_and_complete_script_are_safe(size: int) -> None:
    puzzle = generate(size, 77, "hard")
    backend = MockBackend(puzzle=puzzle)
    assert isinstance(backend, GameBackend)
    initial = backend.get_public_state()
    hint = backend.hint()
    assert backend.get_public_state() == initial
    assert hint.coord == puzzle.provable_order[0]
    assert hint.clue_id in {clue.id for clue in initial.revealed_clues}
    assert hint.coord in next(clue.region for clue in initial.revealed_clues if clue.id == hint.clue_id)
    assert "criminal" not in hint.reason.lower() and "innocent" not in hint.reason.lower()
    later = puzzle.provable_order[-1]
    assert backend.apply_verdict(later, puzzle.solution[later]).outcome == "NOT_PROVABLE"
    wrong = "innocent" if puzzle.solution[hint.coord] == "criminal" else "criminal"
    result = backend.apply_verdict(hint.coord, wrong)
    assert result.outcome == "CONTRADICTED" and result.newly_revealed is None
    assert backend.get_public_state() == initial
    for expected in puzzle.provable_order:
        public = backend.get_public_state()
        assert all(cell.clue is None for cell in public.cells if cell.status == "hidden")
        hint = backend.hint()
        assert hint.coord == expected
        assert hint.coord in next(clue.region for clue in public.revealed_clues if clue.id == hint.clue_id)
        step = backend.auto_solve_step()
        assert step is not None and step.coord == expected
        assert step.verdict == puzzle.solution[expected]
        assert step.newly_revealed is not None and step.trace_line
    solved = backend.get_public_state()
    assert solved.terminal == "SOLVED" and solved.solved_count == size * size
    assert backend.auto_solve_step() is None and backend.hint().coord is None
    assert backend.restart() == initial


def test_backend_returns_isolated_lists_and_reveals_all_owner_clues() -> None:
    backend = MockBackend(size=2, seed=9, difficulty="hard")
    clean = backend.get_public_state()
    damaged = backend.get_public_state()
    damaged.cells.clear()
    damaged.revealed_clues[0].region.clear()
    damaged.revealed_clues[0].params.clear()
    assert backend.get_public_state() == clean
    coord = backend.hint().coord
    puzzle = generate(2, 9, "hard")
    result = backend.apply_verdict(coord, puzzle.solution[coord])
    assert result.outcome == "ACCEPTED" and result.newly_revealed is not None
    result.newly_revealed.region.clear()
    updated = backend.get_public_state()
    assert updated.solved_count == clean.solved_count + 1
    assert next(cell for cell in updated.cells if cell.coord == coord).clue.region
    assert all(clue.owner in {cell.coord for cell in clean.cells if cell.status != "hidden"}
               for clue in clean.revealed_clues)


@pytest.mark.parametrize("kind,region,params,want", [
    ("FACT", ["A1"], {"coord": "A1", "verdict": "criminal"}, True),
    ("FACT", ["A1"], {"coord": "A1", "verdict": "innocent"}, False),
    ("SAME", ["A1", "B1"], {}, True),
    ("SAME", ["A1", "A2"], {}, False),
    ("DIFFERENT", ["A1", "A2"], {}, True),
    ("DIFFERENT", ["A1", "B1"], {}, False),
    ("EXACTLY", ["A1", "A2"], {"k": 1}, True),
    ("EXACTLY", ["A1", "A2"], {"k": 0}, False),
    ("AT_LEAST", ["A1", "A2"], {"k": 1}, True),
    ("AT_LEAST", ["A1", "A2"], {"k": 2}, False),
    ("AT_MOST", ["A1", "A2"], {"k": 1}, True),
    ("AT_MOST", ["A1", "A2"], {"k": 0}, False),
])
def test_direct_fixture_evaluator_has_independent_true_and_false_examples(kind, region, params, want) -> None:
    clue = ClueView("example", "A1", kind, "A fixture example.", region, params)
    solution = {"A1": "criminal", "A2": "innocent", "B1": "criminal", "B2": "innocent"}
    assert evaluate(clue, solution) is want


def test_backend_owns_a_copy_of_private_fixture_input() -> None:
    puzzle = generate(3, 15, "easy")
    backend = MockBackend(puzzle=puzzle)
    initial = backend.get_public_state()
    puzzle.initially_revealed.clear()
    puzzle.solution.clear()
    puzzle.clues[0].region.clear()
    assert backend.restart() == initial


def _write_json(tmp_path: Path, document: dict) -> Path:
    path = tmp_path / "puzzle.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_loader_round_trip_and_unknown_extension_clue(tmp_path: Path) -> None:
    original = generate(3, 91, "medium")
    document = original.to_dict()
    document["future_metadata"] = {"anything": True}
    document["clues"].append({"id": "extension", "owner": " a1 ", "type": "PARITY",
                               "text": "An even number.", "region": [" a1 ", "B2"], "params": {}})
    loaded = load_puzzle_json(_write_json(tmp_path, document))
    assert loaded.name == original.name and loaded.solution == original.solution
    assert loaded.clues[-1].type == "PARITY"
    assert loaded.clues[-1].region == ["A1", "B2"]
    assert loaded.to_dict()["characters"] == original.to_dict()["characters"]


@pytest.mark.parametrize("region,expected", [
    ({"kind": "row", "index": 2}, ["A2", "B2", "C2"]),
    ({"kind": "column", "index": "B"}, ["B1", "B2", "B3"]),
    ({"kind": "neighbors", "center": "A1"}, ["A2", "B1", "B2"]),
    ({"kind": "list", "cells": ["a1", "c3"]}, ["A1", "C3"]),
])
def test_loader_expands_each_region_kind(tmp_path: Path, region: dict, expected: list[str]) -> None:
    document = generate(3, 12, "easy").to_dict()
    document["clues"] = [{"id": "r", "owner": "A1", "type": "AT_LEAST", "text": "Region",
                          "region": region, "params": {"k": 0}}]
    loaded = load_puzzle_json(_write_json(tmp_path, document))
    assert loaded.clues[0].region == expected


@pytest.mark.parametrize("mutation", [
    lambda d: d.update(size=1),
    lambda d: d.update(size=True),
    lambda d: d["characters"].pop(),
    lambda d: d["characters"][1].update(coord="A1"),
    lambda d: d["characters"][0].update(coord="Z99"),
    lambda d: d["clues"][0].update(region=["G7"]),
    lambda d: d["clues"][0].update(params={"k": 500}),
    lambda d: d["clues"][0].update(params={"k": -1}),
    lambda d: d["clues"][0].update(owner="C9"),
    lambda d: d.update(initially_revealed={"Z9": "criminal"}),
    lambda d: d.update(solution={"A1": "maybe"}),
    lambda d: d.update(provable_order=["A1", "A1"]),
])
def test_malformed_load_is_transactional(tmp_path: Path, mutation) -> None:
    backend = MockBackend()
    before = backend.get_public_state()
    document = deepcopy(generate(3, 11, "medium").to_dict())
    mutation(document)
    with pytest.raises(ValueError):
        backend.load(_write_json(tmp_path, document))
    assert backend.get_public_state() == before


def test_loader_without_private_mock_extras_and_with_initial_list(tmp_path: Path) -> None:
    document = generate(2, 10, "hard").to_dict()
    for key in ("solution", "provable_order", "seed", "difficulty"):
        document.pop(key)
    document["initially_revealed"] = [" a1 "]
    loaded = load_puzzle_json(_write_json(tmp_path, document))
    assert set(loaded.initially_revealed) == {"A1"}
    assert len(loaded.solution) == 4 and len(loaded.provable_order) == 3


def test_loader_reports_bad_json_as_value_error(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{oops", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON"):
        load_puzzle_json(path)


@pytest.mark.parametrize("size,difficulty", [(3, "easy"), (4, "medium"), (5, "hard")])
def test_shipped_puzzles_load_and_finish(size: int, difficulty: str) -> None:
    from src.gui.services.resources import resource_path
    path = resource_path(f"mock/puzzles/mock_{size}x{size}.json")
    loaded = load_puzzle_json(path)
    assert loaded.size == size and loaded.difficulty == difficulty
    backend = MockBackend(puzzle=loaded)
    for _ in range(size * size):
        backend.auto_solve_step()
    assert backend.get_public_state().terminal == "SOLVED"
