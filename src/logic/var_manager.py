"""Deterministic Variable Manager (Phase 1 - TV1: Dương Phan Minh Trí).

Quản lý ánh xạ tất định giữa tọa độ ô trên lưới NxN và biến mệnh đề chính C_i (1..N^2),
đồng thời tách biệt với biến phụ trợ (auxiliary variables > N^2).
"""

from __future__ import annotations


class VarManager:
    """Ánh xạ tọa độ ô <-> ID biến mệnh đề và cấp phát biến phụ trợ."""

    def __init__(self, board_size: int) -> None:
        """Khởi tạo VarManager cho bàn cờ kích thước board_size x board_size.

        Args:
            board_size: Số hàng/cột của bàn cờ (thường là 3, 4, 5; tối đa 26 cho nhãn A-Z).

        Raises:
            ValueError: Nếu board_size < 1 hoặc > 26.
        """
        if board_size < 1:
            raise ValueError(f"board_size must be >= 1, got {board_size}")
        if board_size > 26:
            raise ValueError(f"board_size exceeds alphabet column limits (<= 26), got {board_size}")

        self.board_size: int = board_size
        self.primary_vars: int = board_size * board_size
        self._next_aux_var: int = self.primary_vars + 1

        self._coord_to_var: dict[str, int] = {}
        self._var_to_coord: dict[int, str] = {}

        # Xây dựng bảng tra 2 chiều theo thứ tự row-major:
        # Hàng 1..N (trên xuống dưới), Cột A, B, C.. (trái sang phải)
        # Index(r, c) = (r - 1) * N + ColIdx(c)
        for r in range(1, board_size + 1):
            for c_idx in range(board_size):
                col_letter = chr(ord("A") + c_idx)
                coord = f"{col_letter}{r}"
                var_id = (r - 1) * board_size + (c_idx + 1)
                self._coord_to_var[coord] = var_id
                self._var_to_coord[var_id] = coord

    def get_var(self, coord: str) -> int:
        """Trả về biến chính C_i (1..N^2) tương ứng với tọa độ ô (vd: 'A1').

        Args:
            coord: Tọa độ ô, không phân biệt hoa thường (vd: 'A1', 'b2').

        Returns:
            ID biến mệnh đề chính trong đoạn [1, N^2].

        Raises:
            ValueError: Nếu tọa độ không hợp lệ hoặc nằm ngoài lưới.
        """
        if not isinstance(coord, str):
            raise ValueError(f"Coordinate must be a string, got {type(coord).__name__}")

        normalized = coord.strip().upper()
        if normalized not in self._coord_to_var:
            raise ValueError(
                f"Invalid coordinate '{coord}' for a {self.board_size}x{self.board_size} board"
            )
        return self._coord_to_var[normalized]

    def get_coord(self, var_id: int) -> str:
        """Ánh xạ ngược từ biến chính var_id về tọa độ ô (vd: 1 -> 'A1').

        Args:
            var_id: ID của biến mệnh đề chính (1..N^2).

        Returns:
            Chuỗi tọa độ chuẩn (vd: 'A1').

        Raises:
            ValueError: Nếu var_id không thuộc phạm vi biến chính [1..N^2].
        """
        if var_id not in self._var_to_coord:
            raise ValueError(
                f"Variable ID {var_id} is not a valid primary variable "
                f"(valid range: 1..{self.primary_vars})"
            )
        return self._var_to_coord[var_id]

    def allocate_aux_var(self) -> int:
        """Cấp phát một biến phụ trợ mới (> N^2) theo thứ tự tăng dần tất định.

        Returns:
            ID biến phụ trợ mới được cấp phát.
        """
        aux_id = self._next_aux_var
        self._next_aux_var += 1
        return aux_id

    def reset_auxiliary_variables(self) -> None:
        """Đặt lại chỉ số cấp phát biến phụ trợ về N^2 + 1 để tái sử dụng dải ID tất định khi xây dựng KB mới."""
        self._next_aux_var = self.primary_vars + 1

    def is_primary(self, var_id: int) -> bool:
        """Kiểm tra var_id có phải là biến chính [1..N^2] hay không."""
        return 1 <= var_id <= self.primary_vars

    def is_aux(self, var_id: int) -> bool:
        """Kiểm tra var_id có phải là biến phụ trợ đã cấp phát (> N^2) hay không."""
        return self.primary_vars < var_id < self._next_aux_var

    def stats(self) -> dict[str, int]:
        """Trả về thống kê số lượng biến chính và biến phụ trợ đã cấp phát.

        Returns:
            dict với các khóa:
                - 'primary_vars': số biến chính (N^2).
                - 'aux_vars': số biến phụ trợ đã cấp phát.
        """
        return {
            "primary_vars": self.primary_vars,
            "aux_vars": self._next_aux_var - (self.primary_vars + 1),
        }
