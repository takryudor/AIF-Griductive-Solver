"""Deterministic Variable Manager (Phase 1 - TV1: Dương Phan Minh Trí).

Quản lý ánh xạ tất định giữa tọa độ ô trên lưới NxN và biến mệnh đề chính C_i (1..N^2),
đồng thời tách biệt với biến phụ trợ (auxiliary variables > N^2).
"""

from __future__ import annotations


class VarManager:
    """Ánh xạ tọa độ ô <-> ID biến mệnh đề và cấp phát biến phụ trợ."""

    def __init__(self, board_size: int) -> None:
        self.board_size = board_size
        raise NotImplementedError("TODO (TV1 - Phase 1): Initialize VarManager")

    def get_var(self, coord: str) -> int:
        """Trả về biến chính C_i (1..N^2) tương ứng với tọa độ ô (vd: 'A1')."""
        raise NotImplementedError("TODO (TV1 - Phase 1): Implement get_var")

    def get_coord(self, var_id: int) -> str:
        """Ánh xạ ngược từ biến chính var_id về tọa độ ô."""
        raise NotImplementedError("TODO (TV1 - Phase 1): Implement get_coord")

    def allocate_aux_var(self) -> int:
        """Cấp phát một biến phụ trợ mới (> N^2)."""
        raise NotImplementedError("TODO (TV1 - Phase 1): Implement allocate_aux_var")

    def stats(self) -> dict[str, int]:
        """Trả về thống kê {'primary_vars': ..., 'aux_vars': ...}."""
        raise NotImplementedError("TODO (TV1 - Phase 1): Implement stats")

