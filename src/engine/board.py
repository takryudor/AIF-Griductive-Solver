"""Board and Region representation

Quản lý lưới bàn cờ NxN, tọa độ ô ('A1'..), trích xuất vùng (ROW, COL,
NEIGHBORS, EXPLICIT) và nạp câu đố từ file JSON.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any
from copy import deepcopy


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
            raise ValueError("Puzzle must be an object")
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
                raise ValueError(f"Invalid clue at {coord}")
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
            else:
                raise ValueError(f"Unsupported clue type at {cell.coord}: {kind}")

    @classmethod
    def from_json(cls, file_path: str | Path) -> Board:
        """Nạp bàn cờ từ file JSON chuẩn."""
        with open(file_path, encoding="utf-8") as source:
            return cls(json.load(source))

    def get_region_cells(self, clue_params: dict[str, Any], anchor_coord: str | None = None) -> list[str]:
        """Trả về danh sách tọa độ các ô thuộc vùng tham chiếu (ROW, COL, NEIGHBORS, EXPLICIT)."""
        if not isinstance(clue_params, dict):
            raise ValueError("Region parameters must be an object")
        kind = clue_params.get("region_type")
        value = clue_params.get("region_value")
        if kind == "ROW":
            if type(value) is not int or not 1 <= value <= self.size:
                raise ValueError("Invalid row")
            return [f"{chr(65 + col)}{value}" for col in range(self.size)]
        if kind == "COL":
            if not isinstance(value, str) or len(value) != 1 or not "A" <= value <= chr(64 + self.size):
                raise ValueError("Invalid column")
            return [f"{value}{row}" for row in range(1, self.size + 1)]
        if kind == "NEIGHBORS":
            center = value if value is not None else anchor_coord
            if not isinstance(center, str) or center not in self._cells:
                raise ValueError("Invalid neighbor center")
            col, row = ord(center[0]) - 65, int(center[1:])
            return [f"{chr(65 + c)}{r}" for r in range(max(1, row - 1), min(self.size, row + 1) + 1)
                    for c in range(max(0, col - 1), min(self.size - 1, col + 1) + 1)
                    if r != row or c != col]
        if kind == "EXPLICIT":
            if not isinstance(value, list) or not value or any(not isinstance(coord, str) or coord not in self._cells for coord in value) or len(set(value)) != len(value):
                raise ValueError("Invalid explicit region")
            return list(value)
        raise ValueError(f"Unsupported region type: {kind}")

    def get_all_coords(self) -> list[str]:
        """Trả về danh sách tất cả tọa độ theo thứ tự row-major (tất định)."""
        return [f"{chr(65 + col)}{row}" for row in range(1, self.size + 1) for col in range(self.size)]

