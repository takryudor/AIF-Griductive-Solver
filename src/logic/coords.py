"""Self-contained coordinate and region resolution for N x N Griductive grids (TV1).

Độc lập hoàn toàn với Game Engine và GUI, xử lý thuần túy hình học lưới N x N.
"""

from __future__ import annotations

from typing import Any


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
