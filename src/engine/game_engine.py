"""Game Engine managing secret state & public knowledge (Phase 1 - TV3: Phạm Anh Tuấn).

Quy tắc bảo mật:
- GameEngine nắm toàn bộ dữ liệu bí mật (secret_role, hidden clues).
- Chỉ cung cấp thông tin công khai (revealed cards, proved verdicts) qua các getter công khai.
"""

from __future__ import annotations

from typing import Any

from .board import Board


class GameEngine:
    """Điều phối trạng thái trò chơi và giao thức mở thẻ."""

    def __init__(self, board: Board) -> None:
        self._board = board
        raise NotImplementedError("TODO (TV3 - Phase 1): Initialize GameEngine")

    def get_public_state(self) -> dict[str, Any]:
        """Trả về tri thức công khai hiện tại (chỉ gồm các thẻ đã mở & manh mối đã hé lộ)."""
        raise NotImplementedError("TODO (TV3 - Phase 1): Implement get_public_state")

    def get_unrevealed_coords(self) -> list[str]:
        """Trả về danh sách tọa độ các ô chưa được giải theo thứ tự tất định."""
        raise NotImplementedError("TODO (TV3 - Phase 1): Implement get_unrevealed_coords")

    def apply_proved_verdict(self, coord: str, verdict: str) -> dict[str, Any]:
        """Lật mở thẻ bài sau khi phán đoán đã được chứng minh và trả về manh mối mới."""
        raise NotImplementedError("TODO (TV3 - Phase 1): Implement apply_proved_verdict")

    def restart(self) -> None:
        """Đặt lại trạng thái trò chơi về KB_0 ban đầu."""
        raise NotImplementedError("TODO (TV3 - Phase 1): Implement restart")

