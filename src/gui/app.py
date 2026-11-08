"""Griductive GUI Application (Phase 1 - TV4: Võ Nguyễn Việt Hoàng).

Phase 1: Xây dựng khung giao diện cơ bản (lưới NxN, tọa độ A/B/C - 1/2/3,
hiển thị thẻ Úp/Mở, bảng danh sách manh mối và nút điều khiển cơ bản).
"""

from __future__ import annotations


class GriductiveApp:
    """Cửa sổ ứng dụng đồ họa cho trò chơi Griductive."""

    def __init__(self) -> None:
        raise NotImplementedError("TODO (TV4 - Phase 1): Initialize GUI layout")

    def run(self) -> None:
        """Khởi chạy vòng lặp giao diện."""
        raise NotImplementedError("TODO (TV4 - Phase 1): Start GUI mainloop")


if __name__ == "__main__":
    app = GriductiveApp()
    app.run()

