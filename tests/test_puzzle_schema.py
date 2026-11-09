"""Bộ kiểm thử tính hợp lệ cú pháp và ngữ nghĩa của các file câu đố JSON (TV5: Lê Tấn Dũng).

Mục tiêu kiểm thử:
1. Xác thực cú pháp JSON, cấu trúc các trường bắt buộc theo schema chung.
2. Kiểm tra tính hợp lệ của tọa độ bàn cờ, số lượng ô (N x N), thân phận bí mật (secret_role).
3. Kiểm tra tính hợp lệ của 6 loại manh mối (FACT, SAME, DIFFERENT, EXACTLY, AT_LEAST, AT_MOST)
   và 4 loại vùng tham chiếu (ROW, COL, NEIGHBORS, EXPLICIT).
4. Kiểm tra tính nhất quán ngữ nghĩa (Ground Truth Consistency): đáp án bí mật của mọi ô
   phải thỏa mãn 100% các manh mối trong câu đố.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

# Đường dẫn thư mục gốc chứa các file câu đố
PUZZLES_DIR = Path(__file__).resolve().parent.parent / "data" / "puzzles"

# Danh sách các loại manh mối và thân phận hợp lệ theo đặc tả
VALID_CLUE_TYPES = {"FACT", "SAME", "DIFFERENT", "EXACTLY", "AT_LEAST", "AT_MOST"}
VALID_ROLES = {"CRIMINAL", "INNOCENT"}
VALID_REGION_TYPES = {"ROW", "COL", "NEIGHBORS", "EXPLICIT"}


def _get_all_puzzle_files(exclude_broken: bool = True) -> list[Path]:
    """Tìm tất cả các file .json trong thư mục data/puzzles/."""
    files = list(PUZZLES_DIR.glob("**/*.json"))
    if exclude_broken:
        # Bỏ qua các file test case cố tình làm sai/mâu thuẫn (edge cases)
        files = [f for f in files if "edge" not in f.name and "broken" not in f.name]
    return sorted(files)


def _compute_region_cells(size: int, region_type: str, region_value: Any) -> list[str]:
    """Tính danh sách tọa độ các ô thuộc một vùng tham chiếu (hỗ trợ kiểm chứng ngữ nghĩa)."""
    all_cols = [chr(ord("A") + c) for c in range(size)]

    if region_type == "ROW":
        row_num = int(region_value)
        return [f"{col}{row_num}" for col in all_cols]

    if region_type == "COL":
        col_str = str(region_value).upper()
        return [f"{col_str}{r}" for r in range(1, size + 1)]

    if region_type == "NEIGHBORS":
        center_col = ord(region_value[0].upper()) - ord("A")
        center_row = int(region_value[1:])
        neighbors: list[str] = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr = center_row + dr
                nc = center_col + dc
                if 1 <= nr <= size and 0 <= nc < size:
                    neighbors.append(f"{chr(ord('A') + nc)}{nr}")
        return sorted(neighbors)

    if region_type == "EXPLICIT":
        return list(region_value)

    raise ValueError(f"Loại vùng không hợp lệ: {region_type}")


def validate_single_puzzle(data: dict[str, Any], file_path: Path) -> None:
    """Xác thực toàn diện cấu trúc một đối tượng puzzle đã nạp từ JSON."""
    # 1. Kiểm tra các trường cấp cao nhất (Root object)
    assert "puzzle_id" in data, f"[{file_path.name}] Thiếu trường 'puzzle_id'"
    assert "size" in data, f"[{file_path.name}] Thiếu trường 'size'"
    assert "cells" in data, f"[{file_path.name}] Thiếu trường 'cells'"

    size = data["size"]
    assert isinstance(size, int) and size in {3, 4, 5}, (
        f"[{file_path.name}] Kích thước 'size' phải là số nguyên thuộc {{3, 4, 5}}, hiện tại: {size}"
    )

    cells = data["cells"]
    expected_cell_count = size * size
    assert len(cells) == expected_cell_count, (
        f"[{file_path.name}] Số lượng ô ({len(cells)}) không khớp với size={size} ({expected_cell_count} ô)"
    )

    # 2. Tạo danh sách tọa độ dự kiến theo chuẩn row-major (A1, B1, ..., A2, B2, ...)
    valid_coords = [
        f"{chr(ord('A') + c)}{r}" for r in range(1, size + 1) for c in range(size)
    ]
    actual_coords = [c.get("coord") for c in cells]
    assert actual_coords == valid_coords, (
        f"[{file_path.name}] Thứ tự tọa độ ô không đúng chuẩn row-major: {actual_coords} != {valid_coords}"
    )

    # 3. Kiểm tra từng ô nhân vật và manh mối
    revealed_initially_count = 0
    assignment: dict[str, bool] = {}  # Lưu đáp án bí mật để đối chiếu tính nhất quán

    for cell in cells:
        coord = cell["coord"]
        assert isinstance(cell.get("name"), str) and cell["name"], f"[{coord}] Tên nhân vật không hợp lệ"
        assert isinstance(cell.get("role"), str) and cell["role"], f"[{coord}] Nghề nghiệp không hợp lệ"

        secret_role = cell.get("secret_role")
        assert secret_role in VALID_ROLES, (
            f"[{coord}] Thân phận bí mật phải là 'CRIMINAL' hoặc 'INNOCENT', hiện tại: {secret_role}"
        )
        assignment[coord] = (secret_role == "CRIMINAL")

        is_init = cell.get("is_revealed_initially")
        assert isinstance(is_init, bool), f"[{coord}] 'is_revealed_initially' phải là kiểu boolean"
        if is_init:
            revealed_initially_count += 1

        # Kiểm tra chi tiết manh mối (Clue)
        clue = cell.get("clue")
        assert isinstance(clue, dict), f"[{coord}] Manh mối 'clue' phải là một dictionary"
        assert "id" in clue and isinstance(clue["id"], str), f"[{coord}] Thiếu hoặc sai định dạng 'id' của manh mối"
        assert clue.get("type") in VALID_CLUE_TYPES, (
            f"[{coord}] Loại manh mối '{clue.get('type')}' không thuộc 6 mẫu cốt lõi: {VALID_CLUE_TYPES}"
        )
        assert isinstance(clue.get("description"), str) and clue["description"], (
            f"[{coord}] Thiếu mô tả 'description' của manh mối"
        )

        params = clue.get("params")
        assert isinstance(params, dict), f"[{coord}] 'params' của manh mối phải là một dictionary"

        clue_type = clue["type"]
        if clue_type == "FACT":
            target = params.get("target")
            status = params.get("status")
            assert target in valid_coords, f"[{coord}] FACT target '{target}' không nằm trong bàn cờ"
            assert status in VALID_ROLES, f"[{coord}] FACT status '{status}' không hợp lệ"

        elif clue_type in {"SAME", "DIFFERENT"}:
            targets = params.get("targets")
            assert isinstance(targets, list) and len(targets) == 2, (
                f"[{coord}] {clue_type} cần danh sách 2 mục tiêu trong 'targets'"
            )
            for t in targets:
                assert t in valid_coords, f"[{coord}] {clue_type} target '{t}' không nằm trong bàn cờ"
            assert targets[0] != targets[1], f"[{coord}] {clue_type} hai mục tiêu không được trùng nhau"

        elif clue_type in {"EXACTLY", "AT_LEAST", "AT_MOST"}:
            assert "count" in params and isinstance(params["count"], int), (
                f"[{coord}] {clue_type} cần trường 'count' là số nguyên"
            )
            reg_type = params.get("region_type")
            reg_val = params.get("region_value")
            assert reg_type in VALID_REGION_TYPES, f"[{coord}] {clue_type} region_type '{reg_type}' không hợp lệ"

            region_cells = _compute_region_cells(size, reg_type, reg_val)
            assert len(region_cells) > 0, f"[{coord}] Vùng tham chiếu {reg_type}({reg_val}) không có ô nào"
            for rc in region_cells:
                assert rc in valid_coords, f"[{coord}] Ô {rc} trong vùng {reg_type} không thuộc bàn cờ"

            count = params["count"]
            assert 0 <= count <= len(region_cells), (
                f"[{coord}] Giá trị count={count} vượt ngoài kích thước vùng [0, {len(region_cells)}]"
            )

    # 4. Phải có ít nhất 1 ô mở ban đầu để tạo tri thức công khai KB_0
    assert revealed_initially_count >= 1, (
        f"[{file_path.name}] Cần ít nhất 1 ô có is_revealed_initially == True để làm trạng thái ban đầu"
    )

    # 5. Kiểm tra tính nhất quán ngữ nghĩa: Đáp án bí mật phải thỏa mãn 100% mọi manh mối
    for cell in cells:
        coord = cell["coord"]
        clue = cell["clue"]
        clue_type = clue["type"]
        params = clue["params"]

        if clue_type == "FACT":
            target_is_criminal = assignment[params["target"]]
            expected_criminal = (params["status"] == "CRIMINAL")
            assert target_is_criminal == expected_criminal, (
                f"[{file_path.name}] Mâu thuẫn logic: Manh mối {clue['id']} tại {coord} khẳng định "
                f"{params['target']} là {params['status']}, nhưng secret_role thực tế lại khác!"
            )

        elif clue_type == "SAME":
            t1, t2 = params["targets"]
            assert assignment[t1] == assignment[t2], (
                f"[{file_path.name}] Mâu thuẫn logic: Manh mối {clue['id']} khẳng định {t1} và {t2} cùng thân phận, "
                f"nhưng thực tế ({assignment[t1]} != {assignment[t2]})"
            )

        elif clue_type == "DIFFERENT":
            t1, t2 = params["targets"]
            assert assignment[t1] != assignment[t2], (
                f"[{file_path.name}] Mâu thuẫn logic: Manh mối {clue['id']} khẳng định {t1} và {t2} khác thân phận, "
                f"nhưng thực tế cả hai đều là {'CRIMINAL' if assignment[t1] else 'INNOCENT'}"
            )

        elif clue_type in {"EXACTLY", "AT_LEAST", "AT_MOST"}:
            reg_cells = _compute_region_cells(size, params["region_type"], params["region_value"])
            criminal_count = sum(1 for c in reg_cells if assignment[c])
            target_k = params["count"]

            if clue_type == "EXACTLY":
                assert criminal_count == target_k, (
                    f"[{file_path.name}] Mâu thuẫn logic: Manh mối {clue['id']} yêu cầu vùng "
                    f"{params['region_type']}({params['region_value']}) có đúng {target_k} Tội phạm, "
                    f"nhưng thực tế đếm được {criminal_count} Tội phạm!"
                )
            elif clue_type == "AT_LEAST":
                assert criminal_count >= target_k, (
                    f"[{file_path.name}] Mâu thuẫn logic: Manh mối {clue['id']} yêu cầu vùng "
                    f"{params['region_type']}({params['region_value']}) có ít nhất {target_k} Tội phạm, "
                    f"nhưng thực tế chỉ có {criminal_count} Tội phạm!"
                )
            elif clue_type == "AT_MOST":
                assert criminal_count <= target_k, (
                    f"[{file_path.name}] Mâu thuẫn logic: Manh mối {clue['id']} yêu cầu vùng "
                    f"{params['region_type']}({params['region_value']}) có nhiều nhất {target_k} Tội phạm, "
                    f"nhưng thực tế lại có đến {criminal_count} Tội phạm!"
                )


def test_puzzle_files_exist() -> None:
    """Kiểm tra có ít nhất 1 file câu đố chuẩn trong data/puzzles/."""
    puzzle_files = _get_all_puzzle_files()
    assert len(puzzle_files) >= 10, f"Cần ít nhất 10 puzzle chuẩn (5 bài 3x3 và 5 bài 4x4), hiện có: {len(puzzle_files)}"


def test_all_puzzles_schema() -> None:
    """Duyệt qua tất cả các file JSON câu đố chuẩn (3x3 và 4x4) và kiểm tra tính hợp lệ toàn diện."""
    puzzle_files = _get_all_puzzle_files()
    for puzzle_file in puzzle_files:
        with open(puzzle_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        validate_single_puzzle(data, puzzle_file)


def test_edge_cases_detection() -> None:
    """Kiểm tra các puzzle biên (edge cases):

    1. puzzle_edge_ambiguous.json: Hợp lệ cú pháp và nhất quán với secret_role đã gán.
    2. puzzle_edge_inconsistent.json: Cú pháp hợp lệ nhưng phải ném ra AssertionError
       khi kiểm tra tính nhất quán do chứa 2 manh mối mâu thuẫn trực tiếp (B1 vừa INNOCENT vừa CRIMINAL).
    """
    edge_dir = PUZZLES_DIR / "edge_cases"
    ambiguous_file = edge_dir / "puzzle_edge_ambiguous.json"
    inconsistent_file = edge_dir / "puzzle_edge_inconsistent.json"

    assert ambiguous_file.exists(), "Chưa tìm thấy puzzle_edge_ambiguous.json"
    assert inconsistent_file.exists(), "Chưa tìm thấy puzzle_edge_inconsistent.json"

    # Puzzle ambiguous phải hợp lệ về cú pháp và secret_role
    with open(ambiguous_file, "r", encoding="utf-8") as f:
        data_ambiguous = json.load(f)
    validate_single_puzzle(data_ambiguous, ambiguous_file)

    # Puzzle inconsistent phải bị bắt lỗi mâu thuẫn ngữ nghĩa (AssertionError)
    with open(inconsistent_file, "r", encoding="utf-8") as f:
        data_inconsistent = json.load(f)

    with pytest.raises(AssertionError, match="Mâu thuẫn logic"):
        validate_single_puzzle(data_inconsistent, inconsistent_file)

