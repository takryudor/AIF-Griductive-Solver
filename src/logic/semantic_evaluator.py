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
        """Kiểm tra phép gán hoàn chỉnh (coord -> is_criminal) có thỏa mãn manh mối không.

        Args:
            clue: Dict chứa thông tin manh mối (type, params,...).
            region_cells: Danh sách tọa độ các ô thuộc vùng ảnh hưởng.
            assignment: Dict ánh xạ tọa độ ô -> True (Criminal) / False (Innocent).

        Returns:
            True nếu phép gán thỏa mãn ngữ nghĩa manh mối, ngược lại False.

        Raises:
            ValueError: Nếu kiểu manh mối hoặc tham số không hợp lệ.
            KeyError: Nếu thiếu giá trị gán của một ô cần kiểm tra.
        """
        if not isinstance(clue, dict):
            raise ValueError(f"Clue must be a dict, got {type(clue).__name__}")

        raw_type = clue.get("type")
        if not isinstance(raw_type, str):
            raise ValueError(f"Clue 'type' must be a string, got {raw_type}")

        clue_type = raw_type.strip().upper()
        params = clue.get("params") or {}
        if not isinstance(params, dict):
            raise ValueError(f"Clue 'params' must be a dict, got {type(params).__name__}")

        # Chuẩn hóa phép gán để hỗ trợ tra cứu case-insensitive
        norm_assign = {k.strip().upper(): bool(v) for k, v in assignment.items()}

        if clue_type == "FACT":
            target = params.get("target")
            if not target:
                if len(region_cells) == 1:
                    target = region_cells[0]
                else:
                    raise ValueError("FACT clue requires 'target' in params or single region cell")

            norm_target = target.strip().upper()
            if norm_target not in norm_assign:
                raise KeyError(f"Target '{target}' not found in assignment")

            status = params.get("status")
            if not isinstance(status, str):
                raise ValueError(f"FACT clue requires string 'status', got {status}")
            status_upper = status.strip().upper()
            if status_upper not in ("CRIMINAL", "INNOCENT"):
                raise ValueError(
                    f"FACT status must be 'CRIMINAL' or 'INNOCENT', got '{status}'"
                )

            expected = status_upper == "CRIMINAL"
            return norm_assign[norm_target] == expected

        if clue_type in ("SAME", "DIFFERENT"):
            targets = params.get("targets") or region_cells
            if not isinstance(targets, (list, tuple)) or len(targets) != 2:
                raise ValueError(
                    f"{clue_type} clue requires exactly 2 targets, got {targets}"
                )

            t1, t2 = targets[0].strip().upper(), targets[1].strip().upper()
            if t1 not in norm_assign:
                raise KeyError(f"Target '{targets[0]}' not found in assignment")
            if t2 not in norm_assign:
                raise KeyError(f"Target '{targets[1]}' not found in assignment")

            if clue_type == "SAME":
                return norm_assign[t1] == norm_assign[t2]
            return norm_assign[t1] != norm_assign[t2]

        if clue_type in ("EXACTLY", "AT_LEAST", "AT_MOST", "NO"):
            cells = region_cells if region_cells else params.get("targets", [])
            unique_cells = list(dict.fromkeys(c.strip().upper() for c in cells))
            if not unique_cells:
                raise ValueError(f"{clue_type} clue requires non-empty region_cells")

            for c in unique_cells:
                if c not in norm_assign:
                    raise KeyError(f"Region cell '{c}' not found in assignment")

            criminal_count = sum(1 for c in unique_cells if norm_assign[c])

            if clue_type == "NO":
                return criminal_count == 0

            count = params.get("count")
            if count is None or not isinstance(count, int):
                raise ValueError(f"{clue_type} clue requires integer 'count' in params")

            if clue_type == "EXACTLY":
                return criminal_count == count
            if clue_type == "AT_LEAST":
                return criminal_count >= count
            if clue_type == "AT_MOST":
                return criminal_count <= count

        raise ValueError(f"Unsupported clue type: '{raw_type}'")
