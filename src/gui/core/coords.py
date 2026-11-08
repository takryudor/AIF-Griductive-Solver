"""Geometry and coordinate math as a single source of truth across CSC14003 GUI."""
from __future__ import annotations

from typing import Iterable


def validate_size(size: int) -> None:
    """Ensure grid size is an integer from 2 to 7."""
    if isinstance(size, bool) or not isinstance(size, int) or not (2 <= size <= 7):
        raise ValueError(f"Grid size must be an integer from 2 to 7, got {size!r}.")


def parse_coord(coord: str, size: int) -> tuple[int, int]:
    """Parse coordinate into 0-indexed (col_idx, row_idx) with validation."""
    validate_size(size)
    if not isinstance(coord, str):
        raise ValueError(f"Coordinate must be a string, got {coord!r}.")
    coord = coord.strip().upper()
    if len(coord) < 2 or not ('A' <= coord[0] <= chr(64 + size)):
        raise ValueError(f"Invalid coordinate {coord!r} for grid size {size}.")
    try:
        row = int(coord[1:])
    except ValueError:
        raise ValueError(f"Invalid row in coordinate {coord!r}.")
    if not (1 <= row <= size):
        raise ValueError(f"Row {row} out of bounds for grid size {size}.")
    return ord(coord[0]) - 65, row - 1


def format_coord(col_idx: int, row_idx: int) -> str:
    """Format 0-indexed column and row into standard string coordinate."""
    return f"{chr(65 + col_idx)}{row_idx + 1}"


def coord_to_index(coord: str, size: int) -> int:
    """Map coordinate to column-major index: A1=0, A2=1, ..., B1=size, etc."""
    col_idx, row_idx = parse_coord(coord, size)
    return col_idx * size + row_idx


def index_to_coord(index: int, size: int) -> str:
    """Map column-major index back to coordinate string."""
    validate_size(size)
    if isinstance(index, bool) or not isinstance(index, int) or not (0 <= index < size * size):
        raise ValueError(f"Index {index!r} out of bounds for grid size {size} (0..{size * size - 1}).")
    col_idx = index // size
    row_idx = index % size
    return format_coord(col_idx, row_idx)


def all_cells(size: int) -> list[str]:
    """Return all coordinates in canonical column-major order."""
    validate_size(size)
    return [format_coord(col, row) for col in range(size) for row in range(size)]


def row_cells(row: int, size: int) -> list[str]:
    """Return all cells in 1-indexed row, ordered from left to right."""
    validate_size(size)
    if isinstance(row, bool) or not isinstance(row, int) or not (1 <= row <= size):
        raise ValueError(f"Row {row!r} out of bounds for grid size {size}.")
    return [format_coord(col, row - 1) for col in range(size)]


def col_cells(col: str | int, size: int) -> list[str]:
    """Return all cells in column, ordered from top to bottom."""
    validate_size(size)
    if isinstance(col, int) and not isinstance(col, bool):
        col_idx = col
    elif isinstance(col, str):
        token = col.strip().upper()
        if token.startswith("COLUMN "):
            token = token[7:].strip()
        if len(token) == 1 and 'A' <= token <= chr(64 + size):
            col_idx = ord(token) - 65
        else:
            raise ValueError(f"Invalid column identifier {col!r} for grid size {size}.")
    else:
        raise ValueError(f"Invalid column type {col!r}.")
    if not (0 <= col_idx < size):
        raise ValueError(f"Column index {col_idx} out of bounds for grid size {size}.")
    return [format_coord(col_idx, r) for r in range(size)]


def neighbors(coord: str, size: int) -> list[str]:
    """Return 8-neighborhood excluding the cell itself, in canonical column-major order."""
    col_idx, row_idx = parse_coord(coord, size)
    result: list[str] = []
    for c in range(max(0, col_idx - 1), min(size, col_idx + 2)):
        for r in range(max(0, row_idx - 1), min(size, row_idx + 2)):
            if c == col_idx and r == row_idx:
                continue
            result.append(format_coord(c, r))
    return result


def row_major_cells(size: int) -> list[str]:
    """Return all coordinates in deterministic row-major order (row 1 left-to-right, then row 2...)."""
    validate_size(size)
    return [format_coord(col, row) for row in range(size) for col in range(size)]


def row_major_order(coords: Iterable[str]) -> list[str]:
    """Sort an iterable of coordinates deterministically in row-major order."""
    return sorted(coords, key=lambda c: (int(c[1:]), ord(c[0])))
