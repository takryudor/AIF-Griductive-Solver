"""Tests for coordinate math and geometry."""
import pytest
from src.gui.core.coords import (
    all_cells,
    col_cells,
    coord_to_index,
    index_to_coord,
    neighbors,
    row_cells,
    row_major_cells,
    row_major_order,
    validate_size,
)


def test_validate_size():
    for n in range(2, 8):
        validate_size(n)
    for bad in (0, 1, 8, -1, True, False, "3"):
        with pytest.raises(ValueError):
            validate_size(bad)


def test_column_major_layout_and_roundtrip():
    for n in range(2, 8):
        cells = all_cells(n)
        assert len(cells) == n * n
        assert cells[0] == "A1"
        assert cells[1] == "A2"
        if n >= 3:
            assert cells[n] == "B1"
        for idx, coord in enumerate(cells):
            assert coord_to_index(coord, n) == idx
            assert index_to_coord(idx, n) == coord


def test_row_and_col_regions():
    for n in range(2, 8):
        for r in range(1, n + 1):
            r_cells = row_cells(r, n)
            assert len(r_cells) == n
            assert all(c.endswith(str(r)) for c in r_cells)
            assert r_cells[0] == f"A{r}"
            assert r_cells[-1] == f"{chr(64 + n)}{r}"

        for c_idx in range(n):
            col_letter = chr(65 + c_idx)
            c_cells = col_cells(col_letter, n)
            assert len(c_cells) == n
            assert all(cell.startswith(col_letter) for cell in c_cells)
            assert c_cells == col_cells(f"column {col_letter}", n)
            assert c_cells == col_cells(c_idx, n)


def test_neighbors_counts():
    for n in range(2, 8):
        # Corner: A1
        a1_nb = neighbors("A1", n)
        assert "A1" not in a1_nb
        if n == 2:
            assert len(a1_nb) == 3
        else:
            assert len(a1_nb) == 3

        # Corner: top-right, bottom-left, bottom-right
        br = f"{chr(64 + n)}{n}"
        assert len(neighbors(br, n)) == 3

        if n >= 3:
            # Edge: A2
            a2_nb = neighbors("A2", n)
            assert len(a2_nb) == 5
            # Edge: B1
            b1_nb = neighbors("B1", n)
            assert len(b1_nb) == 5
            # Interior: B2
            b2_nb = neighbors("B2", n)
            assert len(b2_nb) == 8


def test_row_major_order():
    cells = ["B2", "A1", "B1", "A2"]
    assert row_major_order(cells) == ["A1", "B1", "A2", "B2"]
    assert row_major_cells(2) == ["A1", "B1", "A2", "B2"]

