"""Game Engine managing secret state & public knowledge (Phase 1 - TV3: Phạm Anh Tuấn).

Quy tắc bảo mật:
- GameEngine nắm toàn bộ dữ liệu bí mật (secret_role, hidden clues).
- Chỉ cung cấp thông tin công khai (revealed cards, proved verdicts) qua các getter công khai.
"""

from __future__ import annotations

from typing import Any
from copy import deepcopy

from .board import Board


class GameEngine:
    """Điều phối trạng thái trò chơi và giao thức mở thẻ."""

    def __init__(self, board: Board) -> None:
        if not isinstance(board, Board):
            raise TypeError("GameEngine requires a Board")
        self._board = board
        self._initial_revealed = {coord for coord in board.get_all_coords() if board._cells[coord].is_revealed}

    def get_public_state(self) -> dict[str, Any]:
        """Trả về metadata hiển thị của mọi ô và tri thức của các thẻ đã mở."""
        cells = []
        for coord in self._board.get_all_coords():
            cell = self._board._cells[coord]
            cells.append({
                "coord": coord,
                "name": cell.name,
                "role": cell.role,
                "face": cell.face,
                "is_revealed": cell.is_revealed,
                "verdict": cell.secret_role if cell.is_revealed else None,
                "clue": deepcopy(cell.clue) if cell.is_revealed else None,
            })
        return {"puzzle_id": self._board.puzzle_id, "size": self._board.size, "cells": cells}

    def get_unrevealed_coords(self) -> list[str]:
        """Trả về danh sách tọa độ các ô chưa được giải theo thứ tự tất định."""
        return [coord for coord in self._board.get_all_coords() if not self._board._cells[coord].is_revealed]

    def apply_proved_verdict(self, coord: str, verdict: str) -> dict[str, Any]:
        """Lật mở thẻ bài sau khi phán đoán đã được chứng minh và trả về manh mối mới."""
        if coord not in self._board._cells:
            raise ValueError(f"Unknown coordinate: {coord}")
        if verdict not in ("CRIMINAL", "INNOCENT"):
            raise ValueError(f"Invalid verdict: {verdict}")
        cell = self._board._cells[coord]
        if cell.is_revealed:
            raise ValueError(f"Card already revealed: {coord}")
        if verdict != cell.secret_role:
            raise ValueError(f"Proved verdict conflicts with puzzle answer at {coord}")
        cell.is_revealed = True
        return {
            "coord": coord, "name": cell.name, "role": cell.role,
            "is_revealed": True, "verdict": verdict, "clue": deepcopy(cell.clue),
        }

    def restart(self) -> None:
        """Đặt lại trạng thái trò chơi về KB_0 ban đầu."""
        for coord in self._board.get_all_coords():
            self._board._cells[coord].is_revealed = coord in self._initial_revealed

    def is_solved(self) -> bool:
        """True when every card has been revealed."""
        return not self.get_unrevealed_coords()

