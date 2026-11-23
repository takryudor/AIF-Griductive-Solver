"""CNF Encoder for Griductive Clues (TV1: Dương Phan Minh Trí).

Phase 1: Hỗ trợ mã hóa tự động 6 mẫu manh mối cốt lõi (FACT, SAME, DIFFERENT,
EXACTLY, AT_LEAST, AT_MOST) sang dạng chuẩn hội CNF (DIMACS).
Phase 2: Bổ sung 2 manh mối mở rộng (PARITY qua chuỗi Tseitin XOR,
COMPARE_COUNT qua mạng ngưỡng đơn phân) kèm kiểm tra giới hạn vùng và cơ chế
báo cáo số biến, số mệnh đề.
"""

from __future__ import annotations

import itertools
from typing import Any

from .coords import resolve_region
from .var_manager import VarManager


class CNFEncoder:
    """Chuyển đổi manh mối có cấu trúc và phán đoán đã biết sang CNF."""

    def __init__(self, var_manager: VarManager) -> None:
        self.var_manager = var_manager
        self._last_clauses: int = 0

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

    def _encode_xor(self, left: int, right: int, output: int) -> list[list[int]]:
        """Mã hóa ràng buộc output <=> (left ^ right) thành 4 mệnh đề CNF."""
        return [
            [left, right, -output],
            [-left, -right, -output],
            [left, -right, output],
            [-left, right, output],
        ]

    def _encode_and(self, left: int, right: int) -> tuple[int, list[list[int]]]:
        """Mã hóa ràng buộc output <=> (left & right)."""
        output = self.var_manager.allocate_aux_var()
        clauses = [[-output, left], [-output, right], [output, -left, -right]]
        return output, clauses

    def _encode_or(self, left: int, right: int) -> tuple[int, list[list[int]]]:
        """Mã hóa ràng buộc output <=> (left | right)."""
        output = self.var_manager.allocate_aux_var()
        clauses = [[output, -left], [output, -right], [-output, left, right]]
        return output, clauses

    def _encode_thresholds(self, variables: list[int]) -> tuple[list[int], list[list[int]]]:
        """Xây dựng mạng ngưỡng đơn phân T_k <=> (sum(variables) >= k)."""
        if not variables:
            return [], []

        clauses: list[list[int]] = []
        thresholds = [variables[0]]

        for i in range(1, len(variables)):
            v = variables[i]
            new_thresholds: list[int] = []
            for j in range(len(thresholds) + 1):
                if j == 0:
                    t1, cl = self._encode_or(thresholds[0], v)
                    clauses.extend(cl)
                    new_thresholds.append(t1)
                elif j == len(thresholds):
                    tk, cl = self._encode_and(thresholds[-1], v)
                    clauses.extend(cl)
                    new_thresholds.append(tk)
                else:
                    added, cl_and = self._encode_and(thresholds[j - 1], v)
                    clauses.extend(cl_and)
                    tj, cl_or = self._encode_or(thresholds[j], added)
                    clauses.extend(cl_or)
                    new_thresholds.append(tj)
            thresholds = new_thresholds

        return thresholds, clauses

    def encode_parity(self, region_cells: list[str], parity: str) -> list[list[int]]:
        """Mã hóa ràng buộc PARITY(region, parity) bằng chuỗi cổng Tseitin XOR.

        Args:
            region_cells: Danh sách tọa độ ô trong vùng (|R| <= 8).
            parity: 'EVEN' hoặc 'ODD'.

        Returns:
            Danh sách mệnh đề CNF.
        """
        if parity not in ("EVEN", "ODD"):
            raise ValueError(f"PARITY requires parity='EVEN' or 'ODD', got {parity}")

        norm_cells = [c.strip().upper() for c in region_cells]
        if len(norm_cells) > 8:
            raise ValueError(f"PARITY region has {len(norm_cells)} cells; maximum is 8")

        if len(set(norm_cells)) != len(norm_cells):
            raise ValueError("PARITY region must not contain duplicate coordinates")

        if len(norm_cells) == 0:
            return [] if parity == "EVEN" else [[]]

        if len(norm_cells) == 1:
            var = self.var_manager.get_var(norm_cells[0])
            return [[var]] if parity == "ODD" else [[-var]]

        clauses: list[list[int]] = []
        vars_in_region = [self.var_manager.get_var(c) for c in norm_cells]
        accumulator = vars_in_region[0]
        for v in vars_in_region[1:]:
            out_var = self.var_manager.allocate_aux_var()
            clauses.extend(self._encode_xor(accumulator, v, out_var))
            accumulator = out_var

        clauses.append([accumulator] if parity == "ODD" else [-accumulator])
        return clauses

    def encode_compare_count(
        self,
        left_cells: list[str],
        op: str,
        right_cells: list[str],
    ) -> list[list[int]]:
        """Mã hóa ràng buộc COMPARE_COUNT(region_1, op, region_2) qua mạng ngưỡng đơn phân.

        Args:
            left_cells: Danh sách tọa độ ô vế trái (|R_1| <= 8).
            op: Một trong các phép so sánh '<', '>', '='.
            right_cells: Danh sách tọa độ ô vế phải (|R_2| <= 8).

        Returns:
            Danh sách mệnh đề CNF.
        """
        if op not in ("<", ">", "="):
            raise ValueError(f"COMPARE_COUNT op must be '<', '>', or '=', got {op}")

        norm_left = [c.strip().upper() for c in left_cells]
        norm_right = [c.strip().upper() for c in right_cells]

        if len(norm_left) > 8:
            raise ValueError(f"COMPARE_COUNT region_1 has {len(norm_left)} cells; maximum is 8")
        if len(norm_right) > 8:
            raise ValueError(f"COMPARE_COUNT region_2 has {len(norm_right)} cells; maximum is 8")

        if len(set(norm_left)) != len(norm_left):
            raise ValueError("COMPARE_COUNT left region must not contain duplicate coordinates")
        if len(set(norm_right)) != len(norm_right):
            raise ValueError("COMPARE_COUNT right region must not contain duplicate coordinates")

        left_vars = [self.var_manager.get_var(c) for c in norm_left]
        right_vars = [self.var_manager.get_var(c) for c in norm_right]

        left_thresholds, clauses_l = self._encode_thresholds(left_vars)
        right_thresholds, clauses_r = self._encode_thresholds(right_vars)
        clauses = clauses_l + clauses_r

        if op == "=":
            max_len = max(len(left_thresholds), len(right_thresholds))
            for k in range(max_len):
                l_var = left_thresholds[k] if k < len(left_thresholds) else None
                r_var = right_thresholds[k] if k < len(right_thresholds) else None
                if l_var is None:
                    if r_var is not None:
                        clauses.append([-r_var])
                elif r_var is None:
                    clauses.append([-l_var])
                else:
                    clauses.extend([[-l_var, r_var], [l_var, -r_var]])
            return clauses

        if op == ">":
            left_thresholds, right_thresholds = right_thresholds, left_thresholds

        # For '<': sum(left) < sum(right) <=> exists k: (right >= k and not(left >= k))
        terms: list[int] = []
        max_len = max(len(left_thresholds), len(right_thresholds))
        for k in range(max_len):
            l_var = left_thresholds[k] if k < len(left_thresholds) else None
            r_var = right_thresholds[k] if k < len(right_thresholds) else None
            if r_var is None:
                continue
            if l_var is None:
                terms.append(r_var)
            else:
                w, cl_w = self._encode_and(-l_var, r_var)
                clauses.extend(cl_w)
                terms.append(w)

        clauses.append(terms)
        return clauses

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
            t1, t2 = str(targets[0]).strip().upper(), str(targets[1]).strip().upper()
            if t1 == t2:
                raise ValueError(f"{clue_type} clue targets must be distinct, got {targets}")

            var1 = self.var_manager.get_var(t1)
            var2 = self.var_manager.get_var(t2)

            if clue_type == "SAME":
                # C1 <-> C2 == (-C1 v C2) ^ (C1 v -C2)
                return [[-var1, var2], [var1, -var2]]
            # C1 xor C2 == (C1 v C2) ^ (-C1 v -C2)
            return [[var1, var2], [-var1, -var2]]

        if clue_type in ("EXACTLY", "AT_LEAST", "AT_MOST", "NO"):
            if region_cells:
                cells = region_cells
            elif params.get("targets"):
                cells = params["targets"]
            elif "region_type" in params or "region_value" in params:
                cells = resolve_region(
                    self.var_manager.board_size, params, allow_empty=True
                )
            else:
                cells = []

            norm_cells = [c.strip().upper() for c in cells]
            if len(set(norm_cells)) != len(norm_cells):
                raise ValueError(f"{clue_type} clue region must not contain duplicate coordinates")

            if not norm_cells:
                raise ValueError(f"{clue_type} clue requires non-empty region_cells")

            var_ids = [self.var_manager.get_var(c) for c in norm_cells]

            if clue_type == "NO":
                return self.encode_at_most(var_ids, 0)

            count = params.get("count")
            if count is None or not isinstance(count, int) or isinstance(count, bool):
                raise ValueError(f"{clue_type} clue requires integer 'count' in params")

            if clue_type == "EXACTLY":
                return self.encode_exactly(var_ids, count)
            if clue_type == "AT_LEAST":
                return self.encode_at_least(var_ids, count)
            if clue_type == "AT_MOST":
                return self.encode_at_most(var_ids, count)

        if clue_type == "PARITY":
            parity = params.get("parity")
            if parity not in ("EVEN", "ODD") or "count" in params or "k" in params:
                raise ValueError("PARITY requires parity='EVEN' or 'ODD' and does not use count/k")

            cells = region_cells if region_cells else resolve_region(
                self.var_manager.board_size, params, max_cells=8, allow_empty=True
            )
            return self.encode_parity(cells, parity)

        if clue_type == "COMPARE_COUNT":
            if any(key in params for key in ("region1", "left", "right", "operator")):
                raise ValueError("COMPARE_COUNT must use region_1, op, and region_2")

            op = params.get("op")
            if op not in ("<", ">", "="):
                raise ValueError("COMPARE_COUNT op must be '<', '>', or '='")

            reg1 = params.get("region_1")
            reg2 = params.get("region_2")
            if not isinstance(reg1, dict) or not isinstance(reg2, dict):
                raise ValueError("COMPARE_COUNT requires region_1 and region_2 to be dicts")

            left_cells = resolve_region(self.var_manager.board_size, reg1, max_cells=8, allow_empty=True)
            right_cells = resolve_region(self.var_manager.board_size, reg2, max_cells=8, allow_empty=True)

            return self.encode_compare_count(left_cells, op, right_cells)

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
        self.var_manager.reset_auxiliary_variables()
        self._last_clauses = 0

        # 1. Mã hóa toàn bộ manh mối đã hé lộ
        for clue, region_cells in revealed_clues:
            clauses = self.encode_clue(clue, region_cells)
            kb.extend(clauses)

        # 2. Mã hóa các phán đoán đã chứng minh thành unit clauses
        for coord, is_criminal in proved_verdicts.items():
            unit_clause = self.encode_verdict(coord, is_criminal)
            kb.append(unit_clause)

        self._last_clauses = len(kb)
        return kb

    def stats(self, kb: list[list[int]] | None = None) -> dict[str, int]:
        """Báo cáo số lượng biến chính, biến phụ trợ, tổng biến và số mệnh đề.

        Args:
            kb: Danh sách mệnh đề CNF tùy chọn. Nếu không truyền, sử dụng
                số lượng mệnh đề được sinh ra từ lần gọi build_kb() gần nhất.

        Returns:
            Dict chứa primary_vars, aux_vars, total_vars và clauses.
        """
        base = self.var_manager.stats()
        clauses_count = len(kb) if kb is not None else self._last_clauses
        primary = base["primary_vars"]
        aux = base["aux_vars"]
        return {
            "primary_vars": primary,
            "aux_vars": aux,
            "total_vars": primary + aux,
            "clauses": clauses_count,
        }
