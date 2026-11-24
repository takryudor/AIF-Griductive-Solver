"""Board and Region representation

Quản lý lưới bàn cờ NxN, tọa độ ô ('A1'..), trích xuất vùng (ROW, COL,
NEIGHBORS, EXPLICIT) và nạp câu đố từ file JSON.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def resolve_region_cells(
    size: int,
    params: dict[str, Any],
    *,
    allow_empty: bool = False,
    anchor_coord: str | None = None,
) -> list[str]:
    """Resolve and validate one region specification against a board size."""
    if not isinstance(params, dict):
        raise TypeError("Region parameters must be an object")
    kind, value = params.get("region_type"), params.get("region_value")
    valid_coords = {f"{chr(65 + col)}{row}" for row in range(1, size + 1)
                    for col in range(size)}
    if kind == "ROW":
        if type(value) is not int or not 1 <= value <= size:
            raise ValueError("Invalid row")
        cells = [f"{chr(65 + col)}{value}" for col in range(size)]
    elif kind == "COL":
        if not isinstance(value, str) or len(value) != 1 or not "A" <= value <= chr(64 + size):
            raise ValueError("Invalid column")
        cells = [f"{value}{row}" for row in range(1, size + 1)]
    elif kind == "NEIGHBORS":
        center = value if value is not None else anchor_coord
        if not isinstance(center, str) or center not in valid_coords:
            raise ValueError("Invalid neighbor center")
        col, row = ord(center[0]) - 65, int(center[1:])
        cells = [f"{chr(65 + col_index)}{row_index}"
                 for row_index in range(max(1, row - 1), min(size, row + 1) + 1)
                 for col_index in range(max(0, col - 1), min(size - 1, col + 1) + 1)
                 if (col_index, row_index) != (col, row)]
    elif kind == "EXPLICIT":
        if not isinstance(value, list) or any(not isinstance(coord, str) or coord not in valid_coords
                                              for coord in value):
            raise ValueError("Invalid explicit region")
        if len(set(value)) != len(value):
            raise ValueError("Explicit region contains duplicate coordinates")
        if not value and not allow_empty:
            raise ValueError("Explicit region must not be empty")
        cells = list(value)
    else:
        raise ValueError(f"Unsupported region type: {kind}")
    return cells


@dataclass
class Cell:
    """Thông tin một ô nhân vật trên bàn cờ."""

    coord: str
    name: str
    role: str
    secret_role: str  # "CRIMINAL" hoặc "INNOCENT"
    is_revealed: bool
    clue: dict[str, Any]


class Board:
    """Đại diện cho lưới bàn cờ Griductive NxN."""

    def __init__(self, puzzle_data: dict[str, Any]) -> None:
        if not isinstance(puzzle_data, dict):
            raise TypeError("Puzzle must be an object")
        size = puzzle_data.get("size")
        if type(size) is not int or size not in (3, 4, 5):
            raise ValueError("Board size must be 3, 4, or 5")
        if not isinstance(puzzle_data.get("puzzle_id"), str) or not puzzle_data["puzzle_id"]:
            raise ValueError("Puzzle must have a nonempty puzzle_id")
        raw_cells = puzzle_data.get("cells")
        if not isinstance(raw_cells, list) or len(raw_cells) != size * size:
            raise ValueError("Puzzle must contain exactly size squared cells")

        self.size = size
        self.puzzle_id = puzzle_data["puzzle_id"]
        expected = self.get_all_coords()
        self._cells: dict[str, Cell] = {}
        for index, raw in enumerate(raw_cells):
            if not isinstance(raw, dict) or raw.get("coord") != expected[index]:
                raise ValueError("Cells must use unique row-major coordinates")
            coord = expected[index]
            if not isinstance(raw.get("name"), str) or not raw["name"]:
                raise ValueError(f"Invalid name at {coord}")
            if not isinstance(raw.get("role"), str) or not raw["role"]:
                raise ValueError(f"Invalid occupation at {coord}")
            if raw.get("secret_role") not in ("CRIMINAL", "INNOCENT"):
                raise ValueError(f"Invalid secret_role at {coord}")
            if type(raw.get("is_revealed_initially")) is not bool:
                raise ValueError(f"Invalid initial reveal flag at {coord}")
            clue = raw.get("clue")
            if not isinstance(clue, dict) or not isinstance(clue.get("params"), dict):
                raise TypeError(f"Invalid clue at {coord}")
            self._cells[coord] = Cell(
                coord, raw["name"], raw["role"], raw["secret_role"],
                raw["is_revealed_initially"], deepcopy(clue),
            )

        if not any(cell.is_revealed for cell in self._cells.values()):
            raise ValueError("Puzzle must reveal at least one card initially")

        for cell in self._cells.values():
            clue = cell.clue
            kind, params = clue.get("type"), clue["params"]
            if not isinstance(clue.get("id"), str) or not clue["id"]:
                raise ValueError(f"Invalid clue id at {cell.coord}")
            if not isinstance(clue.get("description"), str) or not clue["description"]:
                raise ValueError(f"Invalid clue description at {cell.coord}")
            if kind == "FACT":
                if not isinstance(params.get("target"), str) or params["target"] not in self._cells or params.get("status") not in ("CRIMINAL", "INNOCENT"):
                    raise ValueError(f"Invalid FACT at {cell.coord}")
            elif kind in ("SAME", "DIFFERENT"):
                targets = params.get("targets")
                if not isinstance(targets, list) or len(targets) != 2 or targets[0] == targets[1] or any(not isinstance(t, str) or t not in self._cells for t in targets):
                    raise ValueError(f"Invalid {kind} at {cell.coord}")
            elif kind in ("EXACTLY", "AT_LEAST", "AT_MOST"):
                region = self.get_region_cells(params)
                count = params.get("count")
                if type(count) is not int or not 0 <= count <= len(region):
                    raise ValueError(f"Invalid count at {cell.coord}")
            elif kind == "PARITY":
                if params.get("parity") not in ("EVEN", "ODD") or "count" in params or "k" in params:
                    raise ValueError(f"Invalid PARITY clue at {cell.coord}")
                region = resolve_region_cells(self.size, params, allow_empty=True)
                if len(region) > 8:
                    raise ValueError(f"PARITY region at {cell.coord} has {len(region)} cells; maximum is 8")
            elif kind == "COMPARE_COUNT":
                if params.get("op") not in ("<", ">", "="):
                    raise ValueError(f"Invalid COMPARE_COUNT operator at {cell.coord}")
                if any(key in params for key in ("region1", "left", "right", "operator")):
                    raise ValueError(f"Invalid COMPARE_COUNT fields at {cell.coord}")
                for key in ("region_1", "region_2"):
                    region = resolve_region_cells(self.size, params.get(key), allow_empty=True)
                    if len(region) > 8:
                        raise ValueError(
                            f"COMPARE_COUNT {key} at {cell.coord} has {len(region)} cells; maximum is 8"
                        )
            elif kind == "COMPOUND":
                self._validate_compound(clue)
            else:
                raise ValueError(f"Unsupported clue type at {cell.coord}: {kind}")

    def _validate_compound(self, clue: dict[str, Any], depth: int = 0) -> None:
        if depth > 4:
            raise ValueError("COMPOUND nesting exceeds four levels")
        params = clue.get("params")
        if not isinstance(params, dict):
            raise ValueError("COMPOUND params must be an object")
        op, children = params.get("op"), params.get("clues")
        if op not in ("AND", "OR", "XOR", "IFF", "IMPLIES", "NOT") or not isinstance(children, list) or len(children) != (1 if op == "NOT" else 2):
            raise ValueError("Invalid COMPOUND operator or arity")
        for child in children:
            if not isinstance(child, dict) or not isinstance(child.get("params"), dict):
                raise ValueError("Invalid COMPOUND child")
            kind, sub = child.get("type"), child["params"]
            if kind == "COMPOUND":
                self._validate_compound(child, depth + 1)
            elif kind == "FACT":
                if sub.get("target") not in self._cells or sub.get("status") not in ("CRIMINAL", "INNOCENT"):
                    raise ValueError("Invalid COMPOUND FACT")
            elif kind in ("SAME", "DIFFERENT"):
                targets = sub.get("targets")
                if not isinstance(targets, list) or len(targets) != 2 or len(set(targets)) != 2 or any(t not in self._cells for t in targets):
                    raise ValueError("Invalid COMPOUND pair")
            elif kind in ("EXACTLY", "AT_LEAST", "AT_MOST", "PARITY"):
                region = resolve_region_cells(self.size, sub, allow_empty=kind == "PARITY")
                if kind == "PARITY":
                    if sub.get("parity") not in ("EVEN", "ODD") or len(region) > 8:
                        raise ValueError("Invalid COMPOUND PARITY")
                elif type(sub.get("count")) is not int or not 0 <= sub["count"] <= len(region):
                    raise ValueError("Invalid COMPOUND count")
            elif kind == "COMPARE_COUNT":
                if sub.get("op") not in ("<", ">", "="):
                    raise ValueError("Invalid COMPOUND comparison")
                for key in ("region_1", "region_2"):
                    if len(resolve_region_cells(self.size, sub.get(key), allow_empty=True)) > 8:
                        raise ValueError("COMPOUND region exceeds eight cells")
            else:
                raise ValueError(f"Unsupported COMPOUND child: {kind}")

    @classmethod
    def from_json(cls, file_path: str | Path) -> Board:
        """Nạp bàn cờ từ file JSON chuẩn."""
        with open(file_path, encoding="utf-8") as source:
            return cls(json.load(source))

    def get_region_cells(self, clue_params: dict[str, Any], anchor_coord: str | None = None) -> list[str]:
        """Trả về danh sách tọa độ các ô thuộc vùng tham chiếu (ROW, COL, NEIGHBORS, EXPLICIT)."""
        return resolve_region_cells(self.size, clue_params, anchor_coord=anchor_coord)

    def get_all_coords(self) -> list[str]:
        """Trả về danh sách tất cả tọa độ theo thứ tự row-major (tất định)."""
        return [f"{chr(65 + col)}{row}" for row in range(1, self.size + 1) for col in range(self.size)]

