"""Direct Semantic Evaluator (Phase 1 - TV1: Dương Phan Minh Trí).

Đánh giá trực tiếp tính đúng/sai của một manh mối trên phép gán hoàn chỉnh
mà không thông qua bộ mã hóa CNF (dùng để kiểm chứng chéo CNF Encoder).
"""

from __future__ import annotations

from typing import Any


class DirectSemanticEvaluator:
    """Đánh giá ngữ nghĩa trực tiếp cho các mẫu manh mối cốt lõi."""

    def evaluate(
        self,
        clue: dict[str, Any],
        region_cells: list[str],
        assignment: dict[str, bool],
    ) -> bool:
        """Kiểm tra phép gán hoàn chỉnh (coord -> is_criminal) có thỏa mãn manh mối không."""
        raise NotImplementedError("TODO (TV1 - Phase 1): Implement evaluate")

