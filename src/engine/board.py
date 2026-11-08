"""Board and Region representation (Phase 1 - TV3: Phạm Anh Tuấn).

Quản lý lưới bàn cờ NxN, tọa độ ô ('A1'..), trích xuất vùng (ROW, COL,
NEIGHBORS, EXPLICIT) và nạp câu đố từ file JSON.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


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
        raise NotImplementedError("TODO (TV3 - Phase 1): Initialize Board from JSON data")

    @classmethod
    def from_json(cls, file_path: str) -> Board:
        """Nạp bàn cờ từ file JSON chuẩn."""
        raise NotImplementedError("TODO (TV3 - Phase 1): Implement Board.from_json")

    def get_region_cells(self, clue_params: dict[str, Any], anchor_coord: str | None = None) -> list[str]:
        """Trả về danh sách tọa độ các ô thuộc vùng tham chiếu (ROW, COL, NEIGHBORS, EXPLICIT)."""
        raise NotImplementedError("TODO (TV3 - Phase 1): Implement get_region_cells")

    def get_all_coords(self) -> list[str]:
        """Trả về danh sách tất cả tọa độ theo thứ tự row-major (tất định)."""
        raise NotImplementedError("TODO (TV3 - Phase 1): Implement get_all_coords")

