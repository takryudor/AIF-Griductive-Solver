"""CNF Encoder for Griductive Clues (Phase 1 - TV1: Dương Phan Minh Trí).

Phase 1: Hỗ trợ mã hóa tự động 6 mẫu manh mối cốt lõi (FACT, SAME, DIFFERENT,
EXACTLY, AT_LEAST, AT_MOST) sang dạng chuẩn hội CNF (DIMACS).
"""

from __future__ import annotations

import itertools
from typing import Any

from .var_manager import VarManager


class CNFEncoder:
    """Chuyển đổi manh mối có cấu trúc và phán đoán đã biết sang CNF."""

    def __init__(self, var_manager: VarManager) -> None:
        self.var_manager = var_manager

    def encode_verdict(self, coord: str, is_criminal: bool) -> list[int]:
        """Mã hóa một phán đoán đã chứng minh thành unit clause.

        Args:
            coord: Tọa độ ô (vd: 'A1').
            is_criminal: True nếu là Criminal (C_i), False nếu là Innocent (~C_i).

        Returns:
            Unit clause [var] hoặc [-var].
        """
        var_id = self.var_manager.get_var(coord)
        return [var_id] if is_criminal else [-var_id]

    def encode_at_least(self, var_ids: list[int], k: int) -> list[list[int]]:
        """Mã hóa ràng buộc AT_LEAST(k, R): có ít nhất k biến là True.

        Dùng Direct Binomial Encoding:
        Với mọi tập con S của R có kích thước (|R| - k + 1), tạo clause gồm các literal dương.

        Args:
            var_ids: Danh sách ID biến mệnh đề trong vùng R.
            k: Số lượng tối thiểu (0 <= k <= len(var_ids)).

        Returns:
            Danh sách mệnh đề CNF (list[list[int]]).
        """
        m = len(var_ids)
        if not (0 <= k <= m):
            raise ValueError(f"k={k} out of valid range [0, {m}] for AT_LEAST")

        if k == 0:
            return []
        if k == m:
            return [[v] for v in var_ids]

        subset_size = m - k + 1
        return [list(comb) for comb in itertools.combinations(var_ids, subset_size)]

    def encode_at_most(self, var_ids: list[int], k: int) -> list[list[int]]:
        """Mã hóa ràng buộc AT_MOST(k, R): có nhiều nhất k biến là True.

        Dùng Direct Binomial Encoding:
        Với mọi tập con S của R có kích thước (k + 1), tạo clause gồm các literal âm.

        Args:
            var_ids: Danh sách ID biến mệnh đề trong vùng R.
            k: Số lượng tối đa (0 <= k <= len(var_ids)).

        Returns:
            Danh sách mệnh đề CNF (list[list[int]]).
        """
        m = len(var_ids)
        if not (0 <= k <= m):
            raise ValueError(f"k={k} out of valid range [0, {m}] for AT_MOST")

        if k == m:
            return []
        if k == 0:
            return [[-v] for v in var_ids]

        subset_size = k + 1
        return [[-v for v in comb] for comb in itertools.combinations(var_ids, subset_size)]

    def encode_exactly(self, var_ids: list[int], k: int) -> list[list[int]]:
        """Mã hóa ràng buộc EXACTLY(k, R): có chính xác k biến là True.

        Kết hợp các mệnh đề của AT_LEAST(k, R) và AT_MOST(k, R).
        """
        return self.encode_at_least(var_ids, k) + self.encode_at_most(var_ids, k)

    def encode_clue(self, clue: dict[str, Any], region_cells: list[str]) -> list[list[int]]:
        """Mã hóa một manh mối thành danh sách các mệnh đề CNF.

        Args:
            clue: Dict chứa thông tin manh mối (type, params,...).
            region_cells: Danh sách tọa độ các ô thuộc vùng ảnh hưởng của manh mối.

        Returns:
            Danh sách các mệnh đề CNF (mỗi mệnh đề là một list[int]).

        Raises:
            ValueError: Nếu kiểu manh mối không hợp lệ hoặc tham số sai chuẩn.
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

        if clue_type == "FACT":
            target = params.get("target")
            if not target:
                if len(region_cells) == 1:
                    target = region_cells[0]
                else:
                    raise ValueError("FACT clue requires 'target' in params or single region cell")

            status = params.get("status")
            if not isinstance(status, str):
                raise ValueError(f"FACT clue requires string 'status', got {status}")
            status_upper = status.strip().upper()
            if status_upper not in ("CRIMINAL", "INNOCENT"):
                raise ValueError(
                    f"FACT status must be 'CRIMINAL' or 'INNOCENT', got '{status}'"
                )

            var_id = self.var_manager.get_var(target)
            return [[var_id]] if status_upper == "CRIMINAL" else [[-var_id]]

        if clue_type in ("SAME", "DIFFERENT"):
            targets = params.get("targets") or region_cells
            if not isinstance(targets, (list, tuple)) or len(targets) != 2:
                raise ValueError(
                    f"{clue_type} clue requires exactly 2 targets, got {targets}"
                )
            if targets[0] == targets[1]:
                raise ValueError(f"{clue_type} clue targets must be distinct, got {targets}")

            var1 = self.var_manager.get_var(targets[0])
            var2 = self.var_manager.get_var(targets[1])

            if clue_type == "SAME":
                # C1 <-> C2 == (-C1 v C2) ^ (C1 v -C2)
                return [[-var1, var2], [var1, -var2]]
            # C1 xor C2 == (C1 v C2) ^ (-C1 v -C2)
            return [[var1, var2], [-var1, -var2]]

        if clue_type in ("EXACTLY", "AT_LEAST", "AT_MOST", "NO"):
            cells = region_cells if region_cells else params.get("targets", [])
            unique_cells = list(dict.fromkeys(cells))
            if not unique_cells:
                raise ValueError(f"{clue_type} clue requires non-empty region_cells")

            var_ids = [self.var_manager.get_var(c) for c in unique_cells]

            if clue_type == "NO":
                return self.encode_at_most(var_ids, 0)

            count = params.get("count")
            if count is None or not isinstance(count, int):
                raise ValueError(f"{clue_type} clue requires integer 'count' in params")

            if clue_type == "EXACTLY":
                return self.encode_exactly(var_ids, count)
            if clue_type == "AT_LEAST":
                return self.encode_at_least(var_ids, count)
            if clue_type == "AT_MOST":
                return self.encode_at_most(var_ids, count)

        raise ValueError(f"Unsupported clue type: '{raw_type}'")

    def build_kb(
        self,
        revealed_clues: list[tuple[dict[str, Any], list[str]]],
        proved_verdicts: dict[str, bool],
    ) -> list[list[int]]:
        """Xây dựng cơ sở tri thức KB_t chỉ từ manh mối mở và phán đoán đã biết.

        Args:
            revealed_clues: Danh sách các tuple (clue_dict, region_cells) của các thẻ đã mở.
            proved_verdicts: Dict mapping {coord: is_criminal} của các phán đoán đã chứng minh.

        Returns:
            Danh sách mệnh đề CNF chuẩn DIMACS đại diện cho KB_t.
        """
        kb: list[list[int]] = []

        # 1. Mã hóa toàn bộ manh mối đã hé lộ
        for clue, region_cells in revealed_clues:
            clauses = self.encode_clue(clue, region_cells)
            kb.extend(clauses)

        # 2. Mã hóa các phán đoán đã chứng minh thành unit clauses
        for coord, is_criminal in proved_verdicts.items():
            unit_clause = self.encode_verdict(coord, is_criminal)
            kb.append(unit_clause)

        return kb
