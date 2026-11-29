"""Validate standard puzzle JSON before changing a running GUI session."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from src.logic.coords import extract_clue_cells

from ..core.coords import all_cells, col_cells, neighbors, row_cells
from ..core.models import CellView, ClueView, Verdict
if TYPE_CHECKING:
    from ..mock.puzzle_factory import MockPuzzle
from ..mock.roster import ROSTER


def _object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object.")
    return value


def _array(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise ValueError(f"{label} must be a list.")
    return value


def _text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string.")
    return value.strip()


def _coord(value: Any, valid: set[str]) -> str:
    coord = _text(value, "Coordinate").upper()
    if coord not in valid:
        raise ValueError(f"Coordinate {coord!r} is outside this grid.")
    return coord


def _verdict(value: Any) -> Verdict:
    status = _text(value, "Secret role or fact status").lower()
    if status not in ("criminal", "innocent"):
        raise ValueError("Secret role or fact status must be CRIMINAL or INNOCENT.")
    return status


def _region(params: dict[str, Any], size: int, valid: set[str]) -> tuple[list[str], str]:
    kind = _text(params.get("region_type"), "Region type").upper()
    value = params.get("region_value")
    if kind == "ROW":
        if isinstance(value, str) and value.strip().isdigit():
            value = int(value.strip())
        region = row_cells(value, size)
    elif kind == "COL":
        column = _text(value, "Region column").upper()
        if len(column) != 1:
            raise ValueError("Region column must be a single grid column letter.")
        region = col_cells(column, size)
    elif kind == "NEIGHBORS":
        region = neighbors(_coord(value, valid), size)
    elif kind == "EXPLICIT":
        region = [_coord(item, valid) for item in _array(value, "Region cells")]
    else:
        raise ValueError(f"Unknown region type {kind!r}.")
    if len(region) != len(set(region)):
        raise ValueError("A clue region cannot repeat a coordinate.")
    names = {"ROW": "row", "COL": "column", "NEIGHBORS": "neighbors", "EXPLICIT": "list"}
    return region, names[kind]


def parse_clue(raw: Any, owner: str, size: int, valid: set[str]) -> ClueView:
    data = _object(raw, f"Clue for {owner}")
    clue_id = _text(data.get("id"), "Clue id")
    kind = _text(data.get("type"), "Clue type").upper()
    text = _text(data.get("description") or data.get("text"), "Clue description")
    params = deepcopy(_object(data.get("params"), "Clue parameters"))
    region: list[str] = []
    if kind == "FACT":
        target = _coord(params.get("target") or params.get("coord"), valid)
        params.update(coord=target, verdict=_verdict(params.get("status") or params.get("verdict")), region_kind="list")
        region = [target]
    elif kind == "COMPOUND":
        region = extract_clue_cells(size, data)
    elif kind in ("SAME", "DIFFERENT"):
        region = [_coord(item, valid) for item in _array(params.get("targets"), "Clue targets")]
        if len(region) != 2 or len(set(region)) != 2:
            raise ValueError(f"Clue {clue_id!r} needs two distinct targets.")
        params["region_kind"] = "list"
    elif kind in ("EXACTLY", "AT_LEAST", "AT_MOST"):
        region, region_kind = _region(params, size, valid)
        count = params.get("count")
        if count is None:
            count = params.get("k")
        if isinstance(count, str) and count.strip().isdigit():
            count = int(count.strip())
        if isinstance(count, bool) or not isinstance(count, int) or not 0 <= count <= len(region):
            raise ValueError(f"Clue {clue_id!r}: count must be between 0 and {len(region)}.")
        params.update(count=count, k=count, region_kind=region_kind)
    return ClueView(clue_id, owner, kind, text, region, params)


def _parse_document(document: Any) -> MockPuzzle:
    from ..mock.puzzle_factory import MockPuzzle

    data = _object(document, "Puzzle JSON")
    name = _text(data.get("puzzle_id") or data.get("name"), "Puzzle id")
    size = data.get("size")
    coords = all_cells(size)
    entries = _array(data.get("cells"), "Cells")
    if len(entries) != len(coords):
        raise ValueError(f"Expected exactly {len(coords)} cells.")
    valid = set(coords)
    cells: dict[str, CellView] = {}
    clues: dict[str, ClueView] = {}
    solution: dict[str, Verdict] = {}
    initial: dict[str, Verdict] = {}
    for entry in entries:
        cell = _object(entry, "Cell")
        coord = _coord(cell.get("coord"), valid)
        if coord in cells:
            raise ValueError(f"Duplicate cell coordinate {coord}.")
        status = _verdict(cell.get("secret_role"))
        revealed = cell.get("is_revealed_initially")
        if not isinstance(revealed, bool):
            raise ValueError(f"Cell {coord}: is_revealed_initially must be a boolean.")
        clue = parse_clue(cell.get("clue"), coord, size, valid)
        if clue.id in clues:
            raise ValueError(f"Duplicate clue id {clue.id!r}.")
        face = cell.get("face") or cell.get("face_id") or ROSTER[coords.index(coord)].face_id
        role = _text(cell.get("role") or cell.get("profession"), "Cell role")
        name_val = _text(cell.get("name") or ROSTER[coords.index(coord)].name, "Cell name")
        cells[coord] = CellView(coord, name_val, role, _text(face, "Face id"))
        clues[clue.id] = clue
        solution[coord] = status
        if revealed:
            initial[coord] = status
    seed = data.get("seed", 42)
    difficulty = _text(data.get("difficulty", "easy"), "Difficulty").lower()
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("Seed must be an integer.")
    if difficulty not in ("easy", "medium", "hard"):
        raise ValueError("Difficulty must be easy, medium, or hard.")
    return MockPuzzle(name, size, tuple(cells[coord] for coord in coords),
                      tuple(clues.values()), solution, initial, seed, difficulty)


def load_puzzle_json(path: str | Path) -> MockPuzzle:
    """Load a whole UTF-8/BOM file, raising ValueError without side effects."""
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read puzzle JSON: {exc}") from exc
    return _parse_document(document)
