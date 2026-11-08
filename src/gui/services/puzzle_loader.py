"""Validate puzzle JSON before changing a running session.

Required fields are name, size, characters, clues, and initially_revealed.
Characters contain coord/name/profession and an optional face. Clues contain
id/owner/type/text/region/params. Regions may be coordinate lists or objects:
{kind: row, index: 2}, {kind: column, index: B},
{kind: neighbors, center: A1}, {kind: list, cells: [A1, B2]}.
Initial cards may be a coordinate list or a coordinate-to-verdict mapping.
Optional solution, provable_order, seed, difficulty are mock fixture metadata.
Unknown clue types and extra fields are retained/tolerated for future engines.
"""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

from ..core.models import CellView, ClueView, Verdict
from ..mock.puzzle_factory import MockPuzzle, coordinates, generate, neighbors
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
    status = _text(value, "Verdict").lower()
    if status not in ("criminal", "innocent"):
        raise ValueError("A revealed verdict must be criminal or innocent.")
    return status


def _index(value: Any, size: int, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= size:
        raise ValueError(f"{label} must be an integer from 1 to {size}.")
    return value


def _expand_region(raw: Any, size: int, valid: set[str]) -> tuple[list[str], str]:
    if isinstance(raw, list):
        region = [_coord(item, valid) for item in raw]
        kind = "list"
    else:
        spec = _object(raw, "Clue region")
        kind = _text(spec.get("kind", spec.get("type")), "Region kind").lower()
        if kind == "row":
            index = _index(spec.get("index", spec.get("row")), size, "Row")
            region = [f"{chr(65 + column)}{index}" for column in range(size)]
        elif kind in ("column", "col"):
            value = spec.get("index", spec.get("column", spec.get("col")))
            if isinstance(value, str) and len(value.strip()) == 1:
                value = ord(value.strip().upper()) - 64
            index = _index(value, size, "Column")
            region = [f"{chr(64 + index)}{row}" for row in range(1, size + 1)]
            kind = "column"
        elif kind in ("neighbors", "neighbours"):
            center = _coord(spec.get("center", spec.get("coord", spec.get("cell"))), valid)
            region = neighbors(center, size)
            kind = "neighbors"
        elif kind in ("list", "explicit"):
            region = [_coord(item, valid) for item in _array(spec.get("cells"), "Region cells")]
            kind = "list"
        else:
            raise ValueError(f"Unknown region kind {kind!r}.")
    if len(region) != len(set(region)):
        raise ValueError("A clue region cannot repeat a coordinate.")
    return region, kind


def _characters(raw: Any, coords: list[str]) -> tuple[CellView, ...]:
    entries = _array(raw, "Characters")
    if len(entries) != len(coords):
        raise ValueError(f"Expected exactly {len(coords)} characters.")
    valid, cells = set(coords), {}
    for index, entry in enumerate(entries):
        data = _object(entry, "Character")
        coord = _coord(data.get("coord"), valid)
        if coord in cells:
            raise ValueError(f"Duplicate character coordinate {coord}.")
        face = data.get("face", data.get("face_id", ROSTER[index].face_id))
        cells[coord] = CellView(coord, _text(data.get("name"), "Character name"),
                                _text(data.get("profession"), "Profession"),
                                _text(face, "Face id"))
    return tuple(cells[coord] for coord in coords)


def _clues(raw: Any, size: int, valid: set[str]) -> tuple[ClueView, ...]:
    result, used_ids = [], set()
    for entry in _array(raw, "Clues"):
        data = _object(entry, "Clue")
        clue_id = _text(data.get("id"), "Clue id")
        if clue_id in used_ids:
            raise ValueError(f"Duplicate clue id {clue_id!r}.")
        used_ids.add(clue_id)
        owner = _coord(data.get("owner"), valid)
        kind = _text(data.get("type"), "Clue type").upper()
        region, region_kind = _expand_region(data.get("region"), size, valid)
        params = deepcopy(_object(data.get("params", {}), "Clue parameters"))
        params.setdefault("region_kind", region_kind)
        if "k" in data and "k" not in params:
            params["k"] = data["k"]
        if "k" in params:
            k = params["k"]
            if isinstance(k, bool) or not isinstance(k, int) or not 0 <= k <= len(region):
                raise ValueError(f"Clue {clue_id!r}: k must be between 0 and {len(region)}.")
        elif kind in ("EXACTLY", "AT_LEAST", "AT_MOST"):
            raise ValueError(f"Clue {clue_id!r} needs an integer k parameter.")
        if "coord" in params:
            params["coord"] = _coord(params["coord"], valid)
        if "verdict" in params:
            params["verdict"] = _verdict(params["verdict"])
        result.append(ClueView(clue_id, owner, kind, _text(data.get("text"), "Clue text"), region, params))
    return tuple(result)


def _statuses(raw: Any, valid: set[str], label: str) -> dict[str, Verdict]:
    result = {}
    for key, value in _object(raw, label).items():
        coord = _coord(key, valid)
        if coord in result:
            raise ValueError(f"Duplicate coordinate {coord} in {label}.")
        result[coord] = _verdict(value)
    return result


def _initial(raw: Any, solution: dict[str, Verdict], valid: set[str]) -> dict[str, Verdict]:
    if isinstance(raw, dict):
        return _statuses(raw, valid, "Initially revealed")
    initial = {}
    for entry in _array(raw, "Initially revealed"):
        if isinstance(entry, dict):
            coord = _coord(entry.get("coord"), valid)
            status = _verdict(entry.get("status", entry.get("verdict", solution[coord])))
        else:
            coord = _coord(entry, valid)
            status = solution[coord]
        if coord in initial:
            raise ValueError(f"Duplicate initially revealed coordinate {coord}.")
        initial[coord] = status
    return initial


def _order(raw: Any, coords: list[str], initial: dict[str, Verdict]) -> tuple[str, ...]:
    order = [_coord(item, set(coords)) for item in _array(raw, "Provable order")]
    if len(order) != len(set(order)):
        raise ValueError("Provable order cannot repeat coordinates.")
    hidden = [coord for coord in order if coord not in initial]
    hidden.extend(coord for coord in coords if coord not in initial and coord not in hidden)
    return tuple(hidden)


def _parse_document(document: Any) -> MockPuzzle:
    data = _object(document, "Puzzle JSON")
    size = data.get("size")
    coords = coordinates(size)
    valid = set(coords)
    name = _text(data.get("name"), "Puzzle name")
    seed = data.get("seed", 42)
    difficulty = data.get("difficulty", "easy")
    fallback = generate(size, seed, difficulty)
    characters = _characters(data.get("characters"), coords)
    clues = _clues(data.get("clues"), size, valid)
    solution = _statuses(data["solution"], valid, "Solution") if "solution" in data else dict(fallback.solution)
    if set(solution) != valid:
        raise ValueError("Solution must contain every grid coordinate exactly once.")
    initial = _initial(data.get("initially_revealed"), solution, valid)
    if "solution" in data and any(solution[coord] != status for coord, status in initial.items()):
        raise ValueError("Initially revealed verdicts conflict with the supplied solution.")
    solution.update(initial)
    order = _order(data.get("provable_order", list(fallback.provable_order)), coords, initial)
    return MockPuzzle(name, size, characters, clues, solution, initial, order, seed, difficulty.lower())


def load_puzzle_json(path: str | Path) -> MockPuzzle:
    """Load and normalize an entire file, raising ValueError without side effects."""
    try:
        document = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read puzzle JSON: {exc}") from exc
    return _parse_document(document)
