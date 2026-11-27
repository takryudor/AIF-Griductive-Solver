"""Direct Semantic Evaluator (Phase 1 - TV1: Dương Phan Minh Trí).

Đánh giá trực tiếp tính đúng/sai của một manh mối trên phép gán hoàn chỉnh
mà không thông qua bộ mã hóa CNF (dùng để kiểm chứng chéo CNF Encoder).
"""

from __future__ import annotations

from typing import Any

from .coords import resolve_region, validate_compound_params


def _infer_board_size(norm_assign: dict[str, bool], *param_dicts: Any) -> int:
    """Suy diễn kích thước bàn cờ N từ các tọa độ trong phép gán và các tham số vùng."""
    coords: list[str] = list(norm_assign.keys())
    stack: list[Any] = list(param_dicts)
    while stack:
        p = stack.pop()
        if not isinstance(p, dict):
            continue
        target = p.get("target")
        if isinstance(target, str) and len(target) >= 2 and target[0].isalpha() and target[1:].isdigit():
            coords.append(target)
        targets = p.get("targets")
        if isinstance(targets, (list, tuple)):
            for item in targets:
                if isinstance(item, str) and len(item) >= 2 and item[0].isalpha() and item[1:].isdigit():
                    coords.append(item)
        val = p.get("region_value")
        if isinstance(val, str) and len(val) >= 2 and val[0].isalpha() and val[1:].isdigit():
            coords.append(val)
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, str) and len(item) >= 2 and item[0].isalpha() and item[1:].isdigit():
                    coords.append(item)
        elif isinstance(val, int) and p.get("region_type") == "ROW":
            coords.append(f"A{val}")
        elif isinstance(val, str) and len(val) == 1 and p.get("region_type") == "COL" and val.isalpha():
            coords.append(f"{val}1")
        for key in ("region_1", "region_2"):
            if isinstance(p.get(key), dict):
                stack.append(p[key])
        sub_clues = p.get("clues")
        if isinstance(sub_clues, list):
            for sub in sub_clues:
                if isinstance(sub, dict) and isinstance(sub.get("params"), dict):
                    stack.append(sub["params"])

    max_r = max([int(k[1:]) for k in coords if k[1:].isdigit()] or [1])
    max_c = max([ord(k[0].upper()) - 64 for k in coords if k and "A" <= k[0].upper() <= "Z"] or [1])
    return max(max_r, max_c, 1)


class DirectSemanticEvaluator:
    """Đánh giá ngữ nghĩa trực tiếp cho các mẫu manh mối cốt lõi."""

    def evaluate(
        self,
        clue: dict[str, Any],
        region_cells: list[str],
        assignment: dict[str, bool],
        *,
        board_size: int | None = None,
    ) -> bool:
        """Kiểm tra phép gán hoàn chỉnh (coord -> is_criminal) có thỏa mãn manh mối không.

        Args:
            clue: Dict chứa thông tin manh mối (type, params,...).
            region_cells: Danh sách tọa độ các ô thuộc vùng ảnh hưởng.
            assignment: Dict ánh xạ tọa độ ô -> True (Criminal) / False (Innocent).
            board_size: Kích thước lưới N tùy chọn (tránh suy diễn từ phép gán bộ phận).

        Returns:
            True nếu phép gán thỏa mãn ngữ nghĩa manh mối, ngược lại False.

        Raises:
            ValueError: Nếu kiểu manh mối hoặc tham số không hợp lệ.
            KeyError: Nếu thiếu giá trị gán của một ô cần kiểm tra.
        """
        norm_assign = {k.strip().upper(): bool(v) for k, v in assignment.items()}
        return self._evaluate_internal(
            clue,
            region_cells,
            norm_assign,
            depth=0,
            in_compound=False,
            board_size=board_size,
        )

    def _evaluate_internal(
        self,
        clue: dict[str, Any],
        region_cells: list[str],
        norm_assign: dict[str, bool],
        *,
        depth: int,
        in_compound: bool,
        board_size: int | None = None,
    ) -> bool:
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

            t1, t2 = str(targets[0]).strip().upper(), str(targets[1]).strip().upper()
            if t1 == t2:
                raise ValueError(f"{clue_type} clue targets must be distinct, got {targets}")
            if t1 not in norm_assign:
                raise KeyError(f"Target '{targets[0]}' not found in assignment")
            if t2 not in norm_assign:
                raise KeyError(f"Target '{targets[1]}' not found in assignment")

            if clue_type == "SAME":
                return norm_assign[t1] == norm_assign[t2]
            return norm_assign[t1] != norm_assign[t2]

        if clue_type in ("EXACTLY", "AT_LEAST", "AT_MOST", "NO"):
            if region_cells:
                cells = region_cells
            elif params.get("targets"):
                cells = params["targets"]
            elif "region_type" in params or "region_value" in params:
                resolved_size = board_size if board_size is not None else _infer_board_size(norm_assign, params)
                cells = resolve_region(
                    resolved_size,
                    params,
                    max_cells=8 if in_compound else None,
                    allow_empty=True,
                )
            else:
                cells = []

            norm_cells = [c.strip().upper() for c in cells]
            if len(set(norm_cells)) != len(norm_cells):
                raise ValueError(f"{clue_type} clue region must not contain duplicate coordinates")

            if not norm_cells:
                raise ValueError(f"{clue_type} clue requires non-empty region_cells")

            if in_compound and len(norm_cells) > 8:
                raise ValueError(
                    f"{clue_type} region inside COMPOUND has {len(norm_cells)} cells; maximum is 8"
                )

            for c in norm_cells:
                if c not in norm_assign:
                    raise KeyError(f"Region cell '{c}' not found in assignment")

            criminal_count = sum(1 for c in norm_cells if norm_assign[c])

            if clue_type == "NO":
                return criminal_count == 0

            count = params.get("count")
            if count is None or not isinstance(count, int) or isinstance(count, bool):
                raise ValueError(f"{clue_type} clue requires integer 'count' in params")

            if not (0 <= count <= len(norm_cells)):
                raise ValueError(
                    f"{clue_type} count={count} out of valid range [0, {len(norm_cells)}]"
                )

            if clue_type == "EXACTLY":
                return criminal_count == count
            if clue_type == "AT_LEAST":
                return criminal_count >= count
            if clue_type == "AT_MOST":
                return criminal_count <= count

        if clue_type == "PARITY":
            parity = params.get("parity")
            if parity not in ("EVEN", "ODD") or "count" in params or "k" in params:
                raise ValueError("PARITY requires parity='EVEN' or 'ODD' and does not use count/k")

            if region_cells:
                cells = [c.strip().upper() for c in region_cells]
                if len(cells) > 8:
                    raise ValueError(f"PARITY region has {len(cells)} cells; maximum is 8")
                if len(set(cells)) != len(cells):
                    raise ValueError("PARITY region must not contain duplicate coordinates")
            else:
                resolved_size = board_size if board_size is not None else _infer_board_size(norm_assign, params)
                cells = resolve_region(resolved_size, params, max_cells=8, allow_empty=True)

            for c in cells:
                if c not in norm_assign:
                    raise KeyError(f"Region cell '{c}' not found in assignment")

            criminal_count = sum(1 for c in cells if norm_assign[c])
            return criminal_count % 2 == 0 if parity == "EVEN" else criminal_count % 2 == 1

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

            resolved_size = board_size if board_size is not None else _infer_board_size(norm_assign, reg1, reg2)
            left_cells = resolve_region(resolved_size, reg1, max_cells=8, allow_empty=True)
            right_cells = resolve_region(resolved_size, reg2, max_cells=8, allow_empty=True)

            for c in set(left_cells) | set(right_cells):
                if c not in norm_assign:
                    raise KeyError(f"Region cell '{c}' not found in assignment")

            left_count = sum(1 for c in left_cells if norm_assign[c])
            right_count = sum(1 for c in right_cells if norm_assign[c])

            if op == "<":
                return left_count < right_count
            if op == ">":
                return left_count > right_count
            return left_count == right_count

        if clue_type == "COMPOUND":
            op, sub_clues = validate_compound_params(params, depth=depth)
            vals = [
                self._evaluate_internal(
                    sub,
                    [],
                    norm_assign,
                    depth=depth + 1,
                    in_compound=True,
                    board_size=board_size,
                )
                for sub in sub_clues
            ]
            if op == "AND":
                return all(vals)
            if op == "OR":
                return any(vals)
            if op == "NOT":
                return not vals[0]
            if op == "IMPLIES":
                return (not vals[0]) or vals[1]
            if op == "XOR":
                return vals[0] != vals[1]
            return vals[0] == vals[1]

        raise ValueError(f"Unsupported clue type: '{raw_type}'")
