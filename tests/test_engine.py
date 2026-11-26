"""Tests for the TV3 Board and GameEngine public boundary."""

from pathlib import Path
import hashlib
import json

import pytest

from src.engine.board import Board
from src.engine.game_engine import GameEngine


PUZZLE = Path(__file__).resolve().parents[1] / "data/puzzles/3x3/puzzle_3x3_01.json"


def board() -> Board:
    return Board.from_json(PUZZLE)


def test_load_and_regions() -> None:
    game_board = board()
    assert game_board.get_all_coords() == ["A1", "B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3"]
    assert game_board.get_region_cells({"region_type": "ROW", "region_value": 2}) == ["A2", "B2", "C2"]
    assert game_board.get_region_cells({"region_type": "COL", "region_value": "B"}) == ["B1", "B2", "B3"]
    assert game_board.get_region_cells({"region_type": "EXPLICIT", "region_value": ["C3", "A1"]}) == ["C3", "A1"]
    for center, count in (("A1", 3), ("B1", 5), ("B2", 8)):
        neighbors = game_board.get_region_cells({"region_type": "NEIGHBORS", "region_value": center})
        assert len(neighbors) == count
        assert center not in neighbors
    assert game_board.get_region_cells({"region_type": "NEIGHBORS"}, "A1") == ["B1", "A2", "B2"]


@pytest.mark.parametrize("params", [
    {"region_type": "ROW", "region_value": 0},
    {"region_type": "COL", "region_value": "Z"},
    {"region_type": "NEIGHBORS", "region_value": "Z9"},
    {"region_type": "EXPLICIT", "region_value": ["A1", "A1"]},
    {"region_type": "EXPLICIT", "region_value": ["Z9"]},
])
def test_reject_invalid_regions(params: dict) -> None:
    with pytest.raises(ValueError):
        board().get_region_cells(params)


def test_reject_invalid_board() -> None:
    data = json.loads(PUZZLE.read_text(encoding="utf-8"))
    data["cells"][1]["coord"] = "A1"
    with pytest.raises(ValueError):
        Board(data)
    data = json.loads(PUZZLE.read_text(encoding="utf-8"))
    for cell in data["cells"]:
        cell["is_revealed_initially"] = False
    with pytest.raises(ValueError):
        Board(data)
    data = json.loads(PUZZLE.read_text(encoding="utf-8"))
    data["cells"][1]["clue"]["params"]["region_value"] = "Z"
    with pytest.raises(ValueError):
        Board(data)


def test_public_state_is_isolated_and_restart() -> None:
    engine = GameEngine(board())
    initial = engine.get_public_state()
    hidden = next(cell for cell in initial["cells"] if not cell["is_revealed"])
    assert hidden["verdict"] is None and hidden["clue"] is None
    assert "secret_role" not in str(initial)
    revealed = next(cell for cell in initial["cells"] if cell["is_revealed"])
    original_id = revealed["clue"]["id"]
    revealed["clue"]["id"] = "tampered"
    assert next(cell for cell in engine.get_public_state()["cells"] if cell["coord"] == revealed["coord"])["clue"]["id"] == original_id

    coord = hidden["coord"]
    correct = engine._board._cells[coord].secret_role
    before = engine.get_unrevealed_coords()
    with pytest.raises(ValueError):
        engine.apply_proved_verdict(coord, "INNOCENT" if correct == "CRIMINAL" else "CRIMINAL")
    assert engine.get_unrevealed_coords() == before
    result = engine.apply_proved_verdict(coord, correct)
    assert result["verdict"] == correct and result["clue"] is not None
    result["clue"]["id"] = "tampered"
    assert next(cell for cell in engine.get_public_state()["cells"] if cell["coord"] == coord)["clue"]["id"] != "tampered"
    with pytest.raises(ValueError):
        engine.apply_proved_verdict(coord, correct)
    engine.restart()
    restored = engine.get_public_state()
    initial["cells"] = [
        {**cell, "clue": {**cell["clue"], "id": original_id} if cell["coord"] == revealed["coord"] else cell["clue"]}
        for cell in initial["cells"]
    ]
    assert restored == initial
    assert not engine.is_solved()


def test_all_standard_puzzles_load() -> None:
    # Match size directories explicitly: '*x*' also matches 'extensions',
    # whose clue types require Phase 2 extension support in Board.
    for size in (3, 4, 5):
        for path in sorted((PUZZLE.parents[1] / f"{size}x{size}").glob("*.json")):
            loaded = Board.from_json(path)
            assert len(loaded.get_all_coords()) == loaded.size ** 2


def test_solved_after_all_cards_revealed() -> None:
    engine = GameEngine(board())
    for coord in engine.get_unrevealed_coords():
        engine.apply_proved_verdict(coord, engine._board._cells[coord].secret_role)
    assert engine.is_solved()
    assert engine.get_unrevealed_coords() == []
    engine.restart()
    assert not engine.is_solved()


def test_board_validates_and_rejects_compound_clues() -> None:
    data = json.loads(PUZZLE.read_text(encoding="utf-8"))
    # Valid nested depth-2 COMPOUND
    data_ok = json.loads(json.dumps(data))
    data_ok["cells"][0]["clue"] = {
        "id": "clue_A1",
        "type": "COMPOUND",
        "params": {
            "op": "IMPLIES",
            "clues": [
                {"type": "FACT", "params": {"target": "A1", "status": "INNOCENT"}},
                {"type": "COMPOUND", "params": {"op": "NOT", "clues": [{"type": "SAME", "params": {"targets": ["A1", "B1"]}}]}},
            ],
        },
        "description": "Nested compound clue.",
    }
    loaded = Board(data_ok)
    assert loaded._cells["A1"].clue["type"] == "COMPOUND"

    # Reject invalid op, arity, depth > 2, and > 8-cell sub-clue region
    for bad_params in [
        {"op": "implies", "clues": [{"type": "FACT", "params": {"target": "A1", "status": "INNOCENT"}}, {"type": "FACT", "params": {"target": "B1", "status": "CRIMINAL"}}]},
        {"op": "NOT", "clues": [{"type": "FACT", "params": {"target": "A1", "status": "INNOCENT"}}, {"type": "FACT", "params": {"target": "B1", "status": "CRIMINAL"}}]},
        {"operator": "AND", "clues": [{"type": "FACT", "params": {"target": "A1", "status": "INNOCENT"}}, {"type": "FACT", "params": {"target": "B1", "status": "CRIMINAL"}}]},
        {"op": "AND", "clues": [
            {"type": "FACT", "params": {"target": "A1", "status": "INNOCENT"}},
            {"type": "COMPOUND", "params": {"op": "OR", "clues": [
                {"type": "FACT", "params": {"target": "B1", "status": "CRIMINAL"}},
                {"type": "COMPOUND", "params": {"op": "NOT", "clues": [{"type": "FACT", "params": {"target": "C1", "status": "CRIMINAL"}}]}},
            ]}},
        ]},
        {"op": "NOT", "clues": [{"type": "EXACTLY", "params": {"count": 1, "region_type": "EXPLICIT", "region_value": [f"{c}{r}" for r in range(1, 4) for c in "ABC"]}}]},
    ]:
        bad_data = json.loads(json.dumps(data))
        bad_data["cells"][0]["clue"]["type"] = "COMPOUND"
        bad_data["cells"][0]["clue"]["params"] = bad_params
        with pytest.raises(ValueError):
            Board(bad_data)


def test_load_utf8_with_and_without_bom(tmp_path: Path) -> None:
    source = PUZZLE.read_text(encoding="utf-8")
    plain = tmp_path / "plain.json"
    bom = tmp_path / "bom.json"
    plain.write_text(source, encoding="utf-8")
    bom.write_text(source, encoding="utf-8-sig")

    assert GameEngine(Board.from_json(bom)).get_public_state() == (
        GameEngine(Board.from_json(plain)).get_public_state()
    )


@pytest.mark.parametrize(("size", "original_digest"), [
    (3, "31bb34bd8825f448afee44a3db3d558b423641fd4d42a1c2532e343e6fc66a0c"),
    (4, "bf8d124206d158ec7e7899a208b57a8b073eb298bd3e29fc60b4a637e539c742"),
    (5, "def8b6f1deabf7001d56a745dba1ba105f54b610432cb4d39a1a36fdc9eaa727"),
])
def test_phase_one_fixtures_load_without_changing_cell_content(size: int, original_digest: str) -> None:
    fixture = PUZZLE.parents[3] / "src" / "gui" / "mock" / "puzzles" / f"mock_{size}x{size}.json"
    data = json.loads(fixture.read_text(encoding="utf-8"))
    # Hash the pre-migration cell data by coordinate, independent of array order.
    lookup = {cell["coord"]: cell for cell in data["cells"]}
    canonical = json.dumps(lookup, sort_keys=True, ensure_ascii=False).encode("utf-8")
    assert hashlib.sha256(canonical).hexdigest() == original_digest
    assert Board.from_json(fixture).get_all_coords() == [cell["coord"] for cell in data["cells"]]


@pytest.mark.parametrize("bad_field", ["id", "description"])
def test_board_rejects_none_subclue_metadata(bad_field: str) -> None:
    data = json.loads(PUZZLE.read_text(encoding="utf-8"))
    data["cells"][0]["clue"] = {
        "id": "clue_A1",
        "type": "COMPOUND",
        "params": {
            "op": "NOT",
            "clues": [
                {
                    bad_field: None,
                    "type": "FACT",
                    "params": {"target": "A1", "status": "CRIMINAL"},
                }
            ],
        },
        "description": "Invalid sub-clue metadata.",
    }
    with pytest.raises(ValueError, match=f"sub-clue {bad_field}"):
        Board(data)
