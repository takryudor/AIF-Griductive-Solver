"""Self-contained coordinate and region resolution for N x N Griductive grids (TV1).

Độc lập hoàn toàn với Game Engine và GUI, xử lý thuần túy hình học lưới N x N.
"""

from __future__ import annotations

from typing import Any

COMPOUND_OPS = ("AND", "OR", "XOR", "IMPLIES", "IFF", "NOT")
COMPOUND_FORBIDDEN_KEYS = (
    "operator",
    "connective",
    "sub_clues",
    "subclues",
    "left",
    "right",
    "operands",
    "clauses",
)
MAX_COMPOUND_DEPTH = 2
MAX_COMPOUND_ARITY = 4


def is_valid_coord(coord: str, size: int) -> bool:
    """Kiểm tra một chuỗi tọa độ có hợp lệ trên lưới size x size hay không."""
    if not isinstance(coord, str) or len(coord) < 2:
        return False
    col_str, row_str = coord[0].upper(), coord[1:]
    if not ("A" <= col_str <= chr(64 + size)):
        return False
    if not row_str.isdigit():
        return False
    row = int(row_str)
    return 1 <= row <= size


def resolve_region(
    size: int,
    params: dict[str, Any],
    *,
    max_cells: int | None = None,
    allow_empty: bool = True,
    anchor_coord: str | None = None,
) -> list[str]:
    """Phân giải một đặc tả vùng (region_type, region_value) thành danh sách tọa độ ô.

    Args:
        size: Kích thước lưới bàn cờ (thường là 3, 4, 5).
        params: Dict chứa 'region_type' và 'region_value'.
        max_cells: Số lượng ô tối đa cho phép (mặc định None, vd: 8 cho extensions).
        allow_empty: Cho phép vùng rỗng hay không (mặc định True).
        anchor_coord: Tọa độ ô neo thay thế nếu NEIGHBORS không có region_value.

    Returns:
        Danh sách các chuỗi tọa độ chuẩn (vd: ['A1', 'B1']).

    Raises:
        TypeError: Nếu params không phải dict.
        ValueError: Nếu loại vùng, tham số hoặc số lượng ô không hợp lệ.
    """
    if size < 1:
        raise ValueError(f"Board size must be >= 1, got {size}")

    if not isinstance(params, dict):
        raise TypeError(f"Region parameters must be a dict, got {type(params).__name__}")

    kind = params.get("region_type")
    value = params.get("region_value")

    if not isinstance(kind, str):
        raise ValueError(f"Invalid region_type: {kind}")

    kind = kind.strip().upper()
    valid_coords = {
        f"{chr(65 + col)}{row}"
        for row in range(1, size + 1)
        for col in range(size)
    }

    if kind == "ROW":
        if type(value) is not int or not (1 <= value <= size):
            raise ValueError(f"Invalid row: {value} (must be 1..{size})")
        cells = [f"{chr(65 + col)}{value}" for col in range(size)]

    elif kind == "COL":
        if not isinstance(value, str) or len(value) != 1 or not ("A" <= value.upper() <= chr(64 + size)):
            raise ValueError(f"Invalid column: {value} (must be A..{chr(64 + size)})")
        col_letter = value.upper()
        cells = [f"{col_letter}{row}" for row in range(1, size + 1)]

    elif kind == "NEIGHBORS":
        center = value if value is not None else anchor_coord
        if not isinstance(center, str) or center.upper() not in valid_coords:
            raise ValueError(f"Invalid neighbor center: {center}")
        center = center.upper()
        col = ord(center[0]) - 65
        row = int(center[1:])
        cells = [
            f"{chr(65 + c)}{r}"
            for r in range(max(1, row - 1), min(size, row + 1) + 1)
            for c in range(max(0, col - 1), min(size - 1, col + 1) + 1)
            if (c, r) != (col, row)
        ]

    elif kind == "EXPLICIT":
        if not isinstance(value, list):
            raise ValueError(f"Invalid explicit region: must be a list, got {type(value).__name__}")
        norm_cells: list[str] = []
        for c in value:
            if not isinstance(c, str) or c.upper() not in valid_coords:
                raise ValueError(f"Invalid coordinate in explicit region: {c}")
            norm_cells.append(c.upper())
        if len(set(norm_cells)) != len(norm_cells):
            raise ValueError("Explicit region contains duplicate coordinates")
        if not norm_cells and not allow_empty:
            raise ValueError("Explicit region must not be empty")
        cells = norm_cells

    else:
        raise ValueError(f"Unsupported region type: '{kind}'")

    if max_cells is not None and len(cells) > max_cells:
        raise ValueError(
            f"Region has {len(cells)} cells; maximum is {max_cells}"
        )

    return cells


def validate_compound_params(
    params: Any,
    *,
    depth: int = 0,
) -> tuple[str, list[dict[str, Any]]]:
    """Validate COMPOUND clue parameters, operator arity, and nesting depth."""
    if depth >= MAX_COMPOUND_DEPTH:
        raise ValueError(f"COMPOUND nesting depth exceeds maximum of {MAX_COMPOUND_DEPTH}")
    if not isinstance(params, dict):
        raise ValueError(f"COMPOUND 'params' must be a dict, got {type(params).__name__}")
    if any(key in params for key in COMPOUND_FORBIDDEN_KEYS):
        raise ValueError("COMPOUND must use 'op' and 'clues'")

    op = params.get("op")
    if type(op) is not str or op not in COMPOUND_OPS:
        raise ValueError(f"COMPOUND op must be one of {COMPOUND_OPS}, got {op!r}")

    sub_clues = params.get("clues")
    if not isinstance(sub_clues, list):
        raise ValueError("COMPOUND requires 'clues' to be a list")
    if any(not isinstance(item, dict) for item in sub_clues):
        raise ValueError("Each COMPOUND sub-clue must be a dict")

    if op == "NOT" and len(sub_clues) != 1:
        raise ValueError(f"COMPOUND NOT requires exactly 1 sub-clue, got {len(sub_clues)}")
    if op in ("IMPLIES", "XOR", "IFF") and len(sub_clues) != 2:
        raise ValueError(f"COMPOUND {op} requires exactly 2 sub-clues, got {len(sub_clues)}")
    if op in ("AND", "OR") and not (2 <= len(sub_clues) <= MAX_COMPOUND_ARITY):
        raise ValueError(
            f"COMPOUND {op} requires 2..{MAX_COMPOUND_ARITY} sub-clues, got {len(sub_clues)}"
        )

    return op, sub_clues


def _row_major_sort(size: int, coords: set[str] | list[str]) -> list[str]:
    order = {
        f"{chr(65 + col)}{row}": (row, col)
        for row in range(1, size + 1)
        for col in range(size)
    }
    return sorted(set(coords), key=order.__getitem__)


def extract_clue_cells(
    size: int,
    clue: dict[str, Any],
    *,
    depth: int = 0,
    in_compound: bool = False,
) -> list[str]:
    """Trả về tập tọa độ ô liên quan tới một manh mối theo thứ tự row-major."""
    if not isinstance(clue, dict):
        raise ValueError(f"Clue must be a dict, got {type(clue).__name__}")
    raw_type = clue.get("type")
    if not isinstance(raw_type, str):
        raise ValueError(f"Clue 'type' must be a string, got {raw_type!r}")
    kind = raw_type.strip().upper()
    params = clue.get("params") or {}
    if not isinstance(params, dict):
        raise ValueError(f"Clue 'params' must be a dict, got {type(params).__name__}")

    if kind == "FACT":
        target = params.get("target")
        if not isinstance(target, str) or not is_valid_coord(target.strip(), size):
            raise ValueError(f"Invalid FACT target: {target!r}")
        return [target.strip().upper()]

    if kind in ("SAME", "DIFFERENT"):
        targets = params.get("targets")
        if not isinstance(targets, (list, tuple)) or len(targets) != 2:
            raise ValueError(f"{kind} requires 2 targets, got {targets!r}")
        if any(not isinstance(t, str) for t in targets):
            raise ValueError(f"Invalid {kind} target type: {targets!r}")
        norm = [t.strip().upper() for t in targets]
        for coord in norm:
            if not is_valid_coord(coord, size):
                raise ValueError(f"Invalid {kind} target: {coord!r}")
        if len(set(norm)) != 2:
            raise ValueError(f"{kind} requires 2 distinct targets, got {targets!r}")
        return _row_major_sort(size, norm)

    if kind in ("EXACTLY", "AT_LEAST", "AT_MOST", "NO"):
        if "targets" in params and params["targets"] is not None:
            raw_targets = params["targets"]
            if not isinstance(raw_targets, (list, tuple)) or not raw_targets:
                raise ValueError(f"{kind} 'targets' must be a non-empty list or tuple")
            if any(not isinstance(c, str) for c in raw_targets):
                raise ValueError(f"{kind} 'targets' must contain coordinate strings")
            cells = [c.strip().upper() for c in raw_targets]
            for coord in cells:
                if not is_valid_coord(coord, size):
                    raise ValueError(f"Invalid coordinate in targets: {coord!r}")
            if len(set(cells)) != len(cells):
                raise ValueError(f"{kind} 'targets' must not contain duplicate coordinates")
            if in_compound and len(cells) > 8:
                raise ValueError(f"Region has {len(cells)} cells; maximum is 8")
            return _row_major_sort(size, cells)
        cells = resolve_region(
            size,
            params,
            max_cells=8 if in_compound else None,
            allow_empty=False,
        )
        return _row_major_sort(size, cells)

    if kind == "PARITY":
        return _row_major_sort(size, resolve_region(size, params, max_cells=8, allow_empty=True))

    if kind == "COMPARE_COUNT":
        r1 = resolve_region(size, params.get("region_1"), max_cells=8, allow_empty=True)
        r2 = resolve_region(size, params.get("region_2"), max_cells=8, allow_empty=True)
        return _row_major_sort(size, set(r1) | set(r2))

    if kind == "COMPOUND":
        _, sub_clues = validate_compound_params(params, depth=depth)
        merged: set[str] = set()
        for sub in sub_clues:
            merged.update(extract_clue_cells(size, sub, depth=depth + 1, in_compound=True))
        return _row_major_sort(size, merged)

    raise ValueError(f"Unsupported clue type: '{raw_type}'")


def extract_clue_region_groups(size: int, clue: dict[str, Any]) -> list[list[str]]:
    """Trả về danh sách các nhóm vùng trực quan để highlight trên GUI."""
    if not isinstance(clue, dict):
        raise ValueError(f"Clue must be a dict, got {type(clue).__name__}")
    raw_type = clue.get("type")
    if not isinstance(raw_type, str):
        raise ValueError(f"Clue 'type' must be a string, got {raw_type!r}")
    kind = raw_type.strip().upper()
    params = clue.get("params") or {}
    if not isinstance(params, dict):
        raise ValueError(f"Clue 'params' must be a dict, got {type(params).__name__}")

    if kind == "COMPARE_COUNT":
        return [
            resolve_region(size, params.get("region_1"), max_cells=8, allow_empty=True),
            resolve_region(size, params.get("region_2"), max_cells=8, allow_empty=True),
        ]

    if kind == "COMPOUND":
        _, sub_clues = validate_compound_params(params, depth=0)
        return [
            extract_clue_cells(size, sub, depth=1, in_compound=True)
            for sub in sub_clues
        ]

    return [extract_clue_cells(size, clue)]
