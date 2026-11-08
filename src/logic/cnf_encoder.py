"""CNF Encoder for Griductive Clues (Phase 1 - TV1: Dương Phan Minh Trí).

Phase 1: Hỗ trợ mã hóa tự động 6 mẫu manh mối cốt lõi (FACT, SAME, DIFFERENT,
EXACTLY, AT_LEAST, AT_MOST) sang dạng chuẩn hội CNF (DIMACS).
"""

from __future__ import annotations

from typing import Any

from .var_manager import VarManager


class CNFEncoder:
    """Chuyển đổi manh mối có cấu trúc và phán đoán đã biết sang CNF."""

    def __init__(self, var_manager: VarManager) -> None:
        self.var_manager = var_manager

    def encode_clue(self, clue: dict[str, Any], region_cells: list[str]) -> list[list[int]]:
        """Mã hóa một manh mối thành danh sách các mệnh đề CNF."""
        raise NotImplementedError("TODO (TV1 - Phase 1): Implement encode_clue")

    def encode_verdict(self, coord: str, is_criminal: bool) -> list[int]:
        """Mã hóa một phán đoán đã chứng minh thành unit clause."""
        raise NotImplementedError("TODO (TV1 - Phase 1): Implement encode_verdict")

    def build_kb(
        self,
        revealed_clues: list[tuple[dict[str, Any], list[str]]],
        proved_verdicts: dict[str, bool],
    ) -> list[list[int]]:
        """Xây dựng cơ sở tri thức KB_t chỉ từ manh mối mở và phán đoán đã biết."""
        raise NotImplementedError("TODO (TV1 - Phase 1): Implement build_kb")

