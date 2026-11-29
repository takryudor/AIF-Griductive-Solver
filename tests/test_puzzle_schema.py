"""Bộ kiểm thử tính hợp lệ cú pháp và ngữ nghĩa của các file câu đố JSON (TV5: Lê Tấn Dũng).

Mục tiêu kiểm thử:
1. Xác thực cú pháp JSON, cấu trúc các trường bắt buộc theo schema chung.
2. Kiểm tra tính hợp lệ của tọa độ bàn cờ, số lượng ô (N x N), thân phận bí mật (secret_role).
3. Kiểm tra 6 core clues, 2 extensions PARITY/COMPARE_COUNT và 4 loại vùng.
4. Kiểm tra tính nhất quán ngữ nghĩa (Ground Truth Consistency): đáp án bí mật của mọi ô
   phải thỏa mãn 100% các manh mối trong câu đố.
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from src.agent import LogicAgent
from src.engine import Board, GameEngine
from src.logic import CNFEncoder, DirectSemanticEvaluator, VarManager
from src.solver import DPLLSolver

# Đường dẫn thư mục gốc chứa các file câu đố
PUZZLES_DIR = Path(__file__).resolve().parent.parent / "data" / "puzzles"

# Danh sách các loại manh mối và thân phận hợp lệ theo đặc tả
CORE_CLUE_TYPES = {"FACT", "SAME", "DIFFERENT", "EXACTLY", "AT_LEAST", "AT_MOST"}
EXTENSION_CLUE_TYPES = {"PARITY", "COMPARE_COUNT", "COMPOUND"}
VALID_CLUE_TYPES = CORE_CLUE_TYPES | EXTENSION_CLUE_TYPES
VALID_ROLES = {"CRIMINAL", "INNOCENT"}
VALID_REGION_TYPES = {"ROW", "COL", "NEIGHBORS", "EXPLICIT"}
COMPOUND_OPS = {"AND", "OR", "XOR", "IMPLIES", "IFF", "NOT"}
COMPOUND_FORBIDDEN_KEYS = {
    "operator", "connective", "sub_clues", "subclues", "left", "right", "operands", "clauses",
}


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


def _extension_region(size: int, params: Any, label: str) -> list[str]:
    """Strict extension-region validation, separate from production Board."""
    if not isinstance(params, dict):
        raise ValueError(f"{label}: vùng phải là một object")
    kind, value = params.get("region_type"), params.get("region_value")
    valid = {f"{chr(65 + c)}{r}" for r in range(1, size + 1) for c in range(size)}
    if not isinstance(kind, str) or kind not in VALID_REGION_TYPES:
        raise ValueError(f"{label}: region_type không hợp lệ")
    if kind == "ROW" and (type(value) is not int or not 1 <= value <= size):
        raise ValueError(f"{label}: hàng phải là số nguyên trong bàn cờ")
    if kind == "COL" and (
        not isinstance(value, str) or len(value) != 1 or not "A" <= value <= chr(64 + size)
    ):
        raise ValueError(f"{label}: cột không hợp lệ")
    if kind == "NEIGHBORS" and (not isinstance(value, str) or value not in valid):
        raise ValueError(f"{label}: tọa độ tâm không hợp lệ")
    if kind == "EXPLICIT":
        if not isinstance(value, list) or any(not isinstance(c, str) or c not in valid for c in value):
            raise ValueError(f"{label}: danh sách tọa độ không hợp lệ")
        if len(set(value)) != len(value):
            raise ValueError(f"{label}: tọa độ trùng")
    cells = _compute_region_cells(size, kind, value)
    if len(cells) > 8:
        raise ValueError(f"{label}: vùng có {len(cells)} ô, vượt giới hạn 8 ô")
    return cells


def _extension_regions(size: int, clue: dict[str, Any], *, depth: int = 0) -> list[list[str]]:
    params = clue.get("params")
    if not isinstance(params, dict):
        raise ValueError("Extension params phải là một object")
    if clue["type"] == "PARITY":
        if params.get("parity") not in ("EVEN", "ODD"):
            raise ValueError("PARITY.parity phải là EVEN hoặc ODD")
        if "count" in params or "k" in params:
            raise ValueError("PARITY không dùng count hoặc k")
        return [_extension_region(size, params, "PARITY.region")]
    if clue["type"] == "COMPARE_COUNT":
        if params.get("op") not in ("<", ">", "="):
            raise ValueError("COMPARE_COUNT.op phải là <, > hoặc =")
        if any(key in params for key in ("region1", "left", "right", "operator")):
            raise ValueError("COMPARE_COUNT phải dùng region_1, op, region_2")
        return [_extension_region(size, params.get(key), f"COMPARE_COUNT.{key}")
                for key in ("region_1", "region_2")]
    if clue["type"] == "COMPOUND":
        if depth >= 2:
            raise ValueError("COMPOUND vượt quá độ sâu lồng tối đa 2 cấp")
        if any(key in params for key in COMPOUND_FORBIDDEN_KEYS):
            raise ValueError("COMPOUND phải dùng op và clues")
        op = params.get("op")
        if type(op) is not str or op not in COMPOUND_OPS:
            raise ValueError(f"COMPOUND.op không hợp lệ: {op!r}")
        sub_clues = params.get("clues")
        if not isinstance(sub_clues, list) or any(not isinstance(s, dict) for s in sub_clues):
            raise ValueError("COMPOUND.clues phải là mảng object")
        if op == "NOT" and len(sub_clues) != 1:
            raise ValueError("COMPOUND NOT cần đúng 1 manh mối con")
        if op in ("IMPLIES", "XOR", "IFF") and len(sub_clues) != 2:
            raise ValueError(f"COMPOUND {op} cần đúng 2 manh mối con")
        if op in ("AND", "OR") and not (2 <= len(sub_clues) <= 4):
            raise ValueError(f"COMPOUND {op} cần 2..4 manh mối con")
        valid = {f"{chr(65 + c)}{r}" for r in range(1, size + 1) for c in range(size)}
        groups: list[list[str]] = []
        for sub in sub_clues:
            stype = sub.get("type")
            sparams = sub.get("params")
            if not isinstance(sparams, dict):
                raise ValueError("Manh mối con thiếu params")
            if stype == "FACT":
                t, st = sparams.get("target"), sparams.get("status")
                if not isinstance(t, str) or t not in valid or st not in VALID_ROLES:
                    raise ValueError("FACT con không hợp lệ")
                groups.append([t])
            elif stype in ("SAME", "DIFFERENT"):
                ts = sparams.get("targets")
                if not isinstance(ts, list) or len(ts) != 2 or ts[0] == ts[1] or any(not isinstance(x, str) or x not in valid for x in ts):
                    raise ValueError(f"{stype} con không hợp lệ")
                groups.append(list(ts))
            elif stype in ("EXACTLY", "AT_LEAST", "AT_MOST"):
                cells = _extension_region(size, sparams, f"COMPOUND.{stype}")
                if not cells:
                    raise ValueError(f"{stype} con không được dùng vùng rỗng")
                cnt = sparams.get("count")
                if type(cnt) is not int or not (0 <= cnt <= len(cells)):
                    raise ValueError(f"{stype} con có count không hợp lệ")
                groups.append(cells)
            elif stype in ("PARITY", "COMPARE_COUNT"):
                groups.extend(_extension_regions(size, sub, depth=depth + 1))
            elif stype == "COMPOUND":
                groups.extend(_extension_regions(size, sub, depth=depth + 1))
            else:
                raise ValueError(f"Manh mối con không hợp lệ: {stype!r}")
        return groups
    raise ValueError(f"Không phải extension được hỗ trợ: {clue['type']}")


def _reference_predicate(size: int, clue: dict[str, Any]) -> Callable[[int], bool]:
    """Direct semantic oracle for small fixtures; no CNF or production solver.

    A bit represents one row-major cell. Shared cells use the same bit on
    both sides of COMPARE_COUNT. Build predicates only for public clues during
    the no-guess check, and for all clues only during the uniqueness audit.
    """
    coords = [f"{chr(65 + c)}{r}" for r in range(1, size + 1) for c in range(size)]
    bits = {coord: 1 << i for i, coord in enumerate(coords)}
    kind, params = clue["type"], clue["params"]
    if kind == "FACT":
        bit, expected = bits[params["target"]], params["status"] == "CRIMINAL"
        return lambda model: bool(model & bit) == expected
    if kind in {"SAME", "DIFFERENT"}:
        left, right = (bits[c] for c in params["targets"])
        return lambda model: (bool(model & left) == bool(model & right)) == (kind == "SAME")
    if kind == "COMPOUND":
        _extension_regions(size, clue)
        op = params["op"]
        preds = [_reference_predicate(size, sub) for sub in params["clues"]]
        if op == "AND":
            return lambda model: all(p(model) for p in preds)
        if op == "OR":
            return lambda model: any(p(model) for p in preds)
        if op == "NOT":
            return lambda model: not preds[0](model)
        if op == "IMPLIES":
            return lambda model: (not preds[0](model)) or preds[1](model)
        if op == "XOR":
            return lambda model: preds[0](model) != preds[1](model)
        return lambda model: preds[0](model) == preds[1](model)
    if kind in EXTENSION_CLUE_TYPES:
        masks = [sum(bits[c] for c in cells) for cells in _extension_regions(size, clue)]
        if kind == "PARITY":
            expected = int(params["parity"] == "ODD")
            return lambda model: (model & masks[0]).bit_count() % 2 == expected
        op = params["op"]
        def compare(model: int) -> bool:
            left, right = ((model & mask).bit_count() for mask in masks)
            return {"<": left < right, ">": left > right, "=": left == right}[op]
        return compare
    if kind in {"EXACTLY", "AT_LEAST", "AT_MOST"}:
        mask = sum(bits[c] for c in _compute_region_cells(size, params["region_type"], params["region_value"]))
        count = params["count"]
        def counted(model: int) -> bool:
            actual = (model & mask).bit_count()
            return {"EXACTLY": actual == count, "AT_LEAST": actual >= count, "AT_MOST": actual <= count}[kind]
        return counted
    raise ValueError(f"Loại manh mối chưa hỗ trợ: {kind}")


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
            f"[{coord}] Loại manh mối '{clue.get('type')}' không hợp lệ: {VALID_CLUE_TYPES}"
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

        elif clue_type in EXTENSION_CLUE_TYPES:
            _extension_regions(size, clue)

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

        if clue_type in EXTENSION_CLUE_TYPES:
            model = sum(1 << i for i, coord in enumerate(valid_coords) if assignment[coord])
            assert _reference_predicate(size, clue)(model), (
                f"[{file_path.name}] Mâu thuẫn logic: {clue['id']} không thỏa đáp án bí mật"
            )

        elif clue_type == "FACT":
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


@pytest.mark.parametrize("size, minimum", [(3, 5), (4, 5), (5, 3)])
def test_puzzle_files_exist(size: int, minimum: int) -> None:
    """Mỗi kích thước phải có đủ số puzzle chuẩn theo phân công TV5."""
    puzzle_files = list((PUZZLES_DIR / f"{size}x{size}").glob("*.json"))
    assert len(puzzle_files) >= minimum, (
        f"Cần ít nhất {minimum} puzzle {size}x{size}, hiện có: {len(puzzle_files)}"
    )


def test_all_puzzles_schema() -> None:
    """Kiểm tra cấu trúc và đáp án của mọi puzzle chuẩn, gồm cả extensions."""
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


FIVE_BY_FIVE_PUZZLES = sorted((PUZZLES_DIR / "5x5").glob("*.json"))
CORE_PUZZLES = sorted(
    path for size in (3, 4, 5)
    for path in (PUZZLES_DIR / f"{size}x{size}").glob("*.json")
)


def _clues_with_regions(
    board: Board, cells: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], list[str]]]:
    """Resolve geometry for supplied clues; callers choose full or public cells."""
    result = []
    for cell in cells:
        clue = cell["clue"]
        region = (
            board.get_region_cells(clue["params"])
            if clue["type"] in {"EXACTLY", "AT_LEAST", "AT_MOST"}
            else []
        )
        result.append((clue, region))
    return result


@pytest.mark.parametrize("puzzle_file", FIVE_BY_FIVE_PUZZLES, ids=lambda p: p.stem)
def test_5x5_presentation_and_clue_coverage(puzzle_file: Path) -> None:
    data = json.loads(puzzle_file.read_text(encoding="utf-8"))
    assert data["size"] == 5
    assert data["puzzle_id"] == puzzle_file.stem
    cells = data["cells"]
    names = [cell["name"] for cell in cells]
    assert names == sorted(names) and len(set(names)) == 25
    assert len({cell["clue"]["id"] for cell in cells}) == 25
    assert {cell["secret_role"] for cell in cells} == VALID_ROLES
    assert {cell["clue"]["type"] for cell in cells} == CORE_CLUE_TYPES
    assert {
        cell["clue"]["params"]["region_type"]
        for cell in cells if "region_type" in cell["clue"]["params"]
    } == VALID_REGION_TYPES


@pytest.mark.parametrize("puzzle_file", CORE_PUZZLES, ids=lambda p: p.stem)
def test_core_all_clues_have_unique_ground_truth(puzzle_file: Path) -> None:
    """Full clues alone must identify one solution, without secret-role units."""
    data = json.loads(puzzle_file.read_text(encoding="utf-8"))
    board = Board(data)
    vm = VarManager(board.size)
    encoder = CNFEncoder(vm)
    solver = DPLLSolver()
    formula = encoder.build_kb(_clues_with_regions(board, data["cells"]), {})
    num_vars = sum(vm.stats().values())
    first = solver.solve(formula, num_vars)
    assert first.status == "SAT", "Toàn bộ manh mối phải nhất quán"
    expected = {
        vm.get_var(cell["coord"]): cell["secret_role"] == "CRIMINAL"
        for cell in data["cells"]
    }
    assert {v: first.model[v] for v in expected} == expected
    # Block only the primary assignment, so auxiliary models do not count as
    # a different puzzle solution if the encoder later adds auxiliary vars.
    blocking_clause = [-v if first.model[v] else v for v in expected]
    assert solver.solve(formula + [blocking_clause], num_vars).status == "UNSAT", (
        "Puzzle phải có nghiệm duy nhất khi dùng toàn bộ manh mối"
    )


@pytest.mark.parametrize("puzzle_file", CORE_PUZZLES, ids=lambda p: p.stem)
def test_core_public_no_guess_loop(puzzle_file: Path) -> None:
    """Prove each reveal from public snapshots; hidden clues never enter KB_t."""
    board = Board.from_json(puzzle_file)
    engine = GameEngine(board)
    vm = VarManager(board.size)
    encoder = CNFEncoder(vm)
    solver = DPLLSolver()
    initially_hidden = len(engine.get_unrevealed_coords())
    assert 0 < initially_hidden < board.size ** 2

    for _ in range(initially_hidden):
        public = engine.get_public_state()
        opened = [cell for cell in public["cells"] if cell["is_revealed"]]
        formula = encoder.build_kb(
            _clues_with_regions(board, opened),
            {cell["coord"]: cell["verdict"] == "CRIMINAL" for cell in opened},
        )
        num_vars = sum(vm.stats().values())
        assert solver.solve(formula, num_vars).status == "SAT", (
            "Không được suy luận phán đoán từ KB mâu thuẫn"
        )
        for coord in engine.get_unrevealed_coords():
            variable = vm.get_var(coord)
            if solver.solve(formula + [[-variable]], num_vars).status == "UNSAT":
                verdict = "CRIMINAL"
            elif solver.solve(formula + [[variable]], num_vars).status == "UNSAT":
                verdict = "INNOCENT"
            else:
                continue
            # The engine checks ground truth only after entailment proved the
            # verdict. No secret answer is used to choose a move.
            engine.apply_proved_verdict(coord, verdict)
            break
        else:
            pytest.fail(f"{puzzle_file.name}: bị kẹt tại {engine.get_unrevealed_coords()}")

    assert engine.is_solved()


EXTENSION_PUZZLES = sorted((PUZZLES_DIR / "extensions").glob("*.json"))


def _reference_models(data: dict[str, Any], *, core_only: bool = False) -> list[int]:
    """Enumerate small puzzle models from clues alone, without secret answers."""
    num_cells = data["size"] ** 2
    assert num_cells <= 16, "Oracle vét cạn chỉ dùng cho fixture 3x3/4x4"
    predicates = [_reference_predicate(data["size"], cell["clue"])
                  for cell in data["cells"]
                  if not core_only or cell["clue"]["type"] in CORE_CLUE_TYPES]
    return [model for model in range(1 << num_cells) if all(p(model) for p in predicates)]


def _reference_reveal_trace(data: dict[str, Any], *, core_only: bool = False) -> list[str]:
    """Audit no-guess play using only currently public clues and verdicts.

    Keep every possible initial model. Never prefilter using hidden clues or
    the full-clue unique solution. Secret roles are consulted only for initial
    face-up cards and to check a verdict after it has been proved.
    """
    cells, size = data["cells"], data["size"]
    assert size ** 2 <= 16
    bits = {cell["coord"]: 1 << i for i, cell in enumerate(cells)}
    revealed = {cell["coord"]: cell["secret_role"] == "CRIMINAL"
                for cell in cells if cell["is_revealed_initially"]}
    models = [model for model in range(1 << len(cells))
              if all(bool(model & bits[c]) == status for c, status in revealed.items())]
    trace = []
    while True:
        public_clues = [cell["clue"] for cell in cells if cell["coord"] in revealed
                        and (not core_only or cell["clue"]["type"] in CORE_CLUE_TYPES)]
        predicates = [_reference_predicate(size, clue) for clue in public_clues]
        models = [model for model in models if all(p(model) for p in predicates)]
        assert models, "Tri thức công khai mâu thuẫn"
        if len(revealed) == len(cells):
            return trace
        always_true, possibly_true = models[0], 0
        for model in models:
            always_true &= model
            possibly_true |= model
        for cell in cells:
            coord = cell["coord"]
            if coord in revealed:
                continue
            bit = bits[coord]
            if always_true & bit:
                verdict = True
            elif not possibly_true & bit:
                verdict = False
            else:
                continue
            assert verdict == (cell["secret_role"] == "CRIMINAL")
            revealed[coord] = verdict
            trace.append(coord)
            break
        else:
            return trace


def test_extensions_dataset_exists_and_covers_contract() -> None:
    assert len(EXTENSION_PUZZLES) >= 3
    documents = [json.loads(p.read_text(encoding="utf-8")) for p in EXTENSION_PUZZLES]
    assert len({d["puzzle_id"] for d in documents}) == len(documents)
    clues = [c["clue"] for d in documents for c in d["cells"]]
    parity = [c for c in clues if c["type"] == "PARITY"]
    compare = [c for c in clues if c["type"] == "COMPARE_COUNT"]
    compound = [c for c in clues if c["type"] == "COMPOUND"]
    assert {c["params"]["parity"] for c in parity} == {"EVEN", "ODD"}
    assert {c["params"]["region_type"] for c in parity} == VALID_REGION_TYPES
    assert {c["params"]["op"] for c in compare} == {"<", ">", "="}
    assert {c["params"]["op"] for c in compound} == COMPOUND_OPS
    regions = [(c["type"], _extension_regions(d["size"], c))
               for d in documents for cell in d["cells"]
               if (c := cell["clue"])["type"] in EXTENSION_CLUE_TYPES]
    assert any(len(r) == 8 for _, groups in regions for r in groups)
    assert any(set(r1) & set(r2) for kind, groups in regions if kind == "COMPARE_COUNT"
               for r1, r2 in [groups])


@pytest.mark.parametrize("puzzle_file", EXTENSION_PUZZLES, ids=lambda p: p.stem)
def test_extensions_unique_no_guess_and_required(puzzle_file: Path) -> None:
    data = json.loads(puzzle_file.read_text(encoding="utf-8"))
    validate_single_puzzle(data, puzzle_file)
    assert data["puzzle_id"] == puzzle_file.stem
    names = [c["name"] for c in data["cells"]]
    assert names == sorted(names) and len(set(names)) == len(names)
    assert len({c["clue"]["id"] for c in data["cells"]}) == len(data["cells"])
    hidden = sum(not c["is_revealed_initially"] for c in data["cells"])
    assert hidden > 0
    if data["size"] <= 4:
        truth = sum(1 << i for i, cell in enumerate(data["cells"]) if cell["secret_role"] == "CRIMINAL")
        assert _reference_models(data) == [truth], "Toàn bộ manh mối phải có đúng một nghiệm"
        assert len(_reference_reveal_trace(data)) == hidden, "Puzzle phải giải hết không đoán"
        # An extension must affect the puzzle, rather than being decorative.
        assert len(_reference_models(data, core_only=True)) > 1
        assert _reference_reveal_trace(data, core_only=True) == [], (
            "Bộ fixture này phải cần extension ngay từ bước đầu"
        )
    else:
        board = Board(data)
        clue_types = {cell["clue"]["type"] for cell in data["cells"]}
        assert CORE_CLUE_TYPES.issubset(clue_types)
        assert clue_types & EXTENSION_CLUE_TYPES
        if data["puzzle_id"] in ("puzzle_ext_all_5x5_01", "puzzle_ext_compound_hard_5x5_01"):
            assert clue_types == VALID_CLUE_TYPES

        def _collect_region_types(clue: dict[str, Any]) -> set[str]:
            p = clue["params"]
            if "region_type" in p:
                return {p["region_type"]}
            if clue["type"] == "COMPARE_COUNT":
                return {p["region_1"]["region_type"], p["region_2"]["region_type"]}
            if clue["type"] == "COMPOUND":
                found: set[str] = set()
                for sub in p["clues"]:
                    found |= _collect_region_types(sub)
                return found
            return set()

        region_types: set[str] = set()
        for cell in data["cells"]:
            region_types |= _collect_region_types(cell["clue"])
        assert region_types == VALID_REGION_TYPES

        vm = VarManager(board.size)
        encoder = CNFEncoder(vm)
        solver = DPLLSolver()
        full_formula = encoder.build_kb(_clues_with_regions(board, data["cells"]), {})
        num_vars = vm.primary_vars + vm.stats()["aux_vars"]
        first = solver.solve(full_formula, num_vars)
        assert first.status == "SAT"
        expected = {
            vm.get_var(cell["coord"]): cell["secret_role"] == "CRIMINAL"
            for cell in data["cells"]
        }
        assert {v: first.model[v] for v in expected} == expected
        blocking_clause = [-v if first.model[v] else v for v in expected]
        assert solver.solve(full_formula + [blocking_clause], num_vars).status == "UNSAT", (
            "Puzzle 5x5 phải có nghiệm duy nhất khi dùng toàn bộ manh mối"
        )

        # Core-only clues must leave >1 solution and stall at the initial reveal state.
        vm_core = VarManager(board.size)
        core_formula = CNFEncoder(vm_core).build_kb(
            _clues_with_regions(
                board,
                [cell for cell in data["cells"] if cell["clue"]["type"] in CORE_CLUE_TYPES],
            ),
            {},
        )
        nv_core = vm_core.primary_vars + vm_core.stats()["aux_vars"]
        core_block = [
            -vm_core.get_var(cell["coord"])
            if cell["secret_role"] == "CRIMINAL"
            else vm_core.get_var(cell["coord"])
            for cell in data["cells"]
        ]
        assert solver.solve(core_formula + [core_block], nv_core).status == "SAT"

        vm_init = VarManager(board.size)
        init_revealed = [
            cell
            for cell in data["cells"]
            if cell["is_revealed_initially"] and cell["clue"]["type"] in CORE_CLUE_TYPES
        ]
        init_verdicts = {
            cell["coord"]: cell["secret_role"] == "CRIMINAL"
            for cell in data["cells"]
            if cell["is_revealed_initially"]
        }
        init_formula = CNFEncoder(vm_init).build_kb(
            _clues_with_regions(board, init_revealed), init_verdicts
        )
        nv_init = vm_init.primary_vars + vm_init.stats()["aux_vars"]
        for cell in data["cells"]:
            if cell["is_revealed_initially"]:
                continue
            v = vm_init.get_var(cell["coord"])
            assert solver.solve(init_formula + [[-v]], nv_init).status == "SAT"
            assert solver.solve(init_formula + [[v]], nv_init).status == "SAT"

        agent = LogicAgent(GameEngine(Board(data)))
        result = agent.solve_all()
        assert result["status"] == "SOLVED"
        assert len(result["steps"]) == hidden


def _explicit(cells: list[str]) -> dict[str, Any]:
    return {"region_type": "EXPLICIT", "region_value": cells}


@pytest.mark.parametrize("count", [0, 1, 8, 9])
@pytest.mark.parametrize("kind", ["PARITY", "COMPARE_COUNT"])
def test_extension_region_size_boundary(kind: str, count: int) -> None:
    coords = [f"{chr(65+c)}{r}" for r in range(1, 5) for c in range(4)]
    region = _explicit(coords[:count])
    clue = {"type": kind, "params": {**region, "parity": "EVEN"} if kind == "PARITY"
            else {"region_1": region, "op": "=", "region_2": _explicit([])}}
    if count > 8:
        with pytest.raises(ValueError, match="9 ô.*8 ô"):
            _extension_regions(4, clue)
    else:
        assert len(_extension_regions(4, clue)[0]) == count


def test_compare_regions_are_limited_individually() -> None:
    coords = [f"{chr(65+c)}{r}" for r in range(1, 5) for c in range(4)]
    clue = {"type": "COMPARE_COUNT", "params": {
        "region_1": _explicit(coords[:8]), "op": "=", "region_2": _explicit(coords[8:]),
    }}
    left, right = _extension_regions(4, clue)
    assert len(set(left) | set(right)) == 16
    # Two halves each contain four Criminals in this assignment.
    assert _reference_predicate(4, clue)(int("0101010101010101", 2))
    clue["params"]["region_2"] = _explicit(coords[:9])
    with pytest.raises(ValueError, match="region_2.*9 ô"):
        _extension_regions(4, clue)


@pytest.mark.parametrize("region", [
    None, [], {"region_type": "ROW", "region_value": True},
    {"region_type": "ROW", "region_value": "1"},
    {"region_type": "ROW", "region_value": 0},
    {"region_type": "COL", "region_value": "a"},
    {"region_type": "COL", "region_value": "Z"},
    {"region_type": "NEIGHBORS", "region_value": "Z9"},
    {"region_type": "NEIGHBORS"},
    {"region_type": "EXPLICIT", "region_value": "A1"},
    _explicit(["A1", "A1"]), _explicit(["a1"]), _explicit(["Z9"]),
])
def test_invalid_extension_regions_are_rejected(region: Any) -> None:
    with pytest.raises(ValueError):
        _extension_region(4, region, "region")


@pytest.mark.parametrize("kind, params", [
    ("PARITY", {**_explicit(["A1"]), "parity": "even"}),
    ("PARITY", {**_explicit(["A1"]), "parity": True}),
    ("PARITY", _explicit(["A1"])),
    ("PARITY", {**_explicit(["A1"]), "parity": "EVEN", "count": 0}),
    ("COMPARE_COUNT", {"region_1": _explicit([]), "region_2": _explicit([]), "op": "=="}),
    ("COMPARE_COUNT", {"region_1": _explicit([]), "region_2": _explicit([]), "op": "<="}),
    ("COMPARE_COUNT", {"region_1": _explicit([]), "op": "="}),
    ("COMPARE_COUNT", {"left": _explicit([]), "right": _explicit([]), "op": "="}),
])
def test_invalid_extension_parameters_are_rejected(kind: str, params: dict) -> None:
    with pytest.raises(ValueError):
        _extension_regions(4, {"type": kind, "params": params})


@pytest.mark.parametrize("parity, expected", [("EVEN", True), ("ODD", False)])
def test_empty_parity_semantics(parity: str, expected: bool) -> None:
    clue = {"type": "PARITY", "params": {**_explicit([]), "parity": parity}}
    assert _reference_predicate(3, clue)(0) is expected


@pytest.mark.parametrize("parity, criminal, expected", [
    ("EVEN", False, True), ("EVEN", True, False),
    ("ODD", False, False), ("ODD", True, True),
])
def test_single_cell_parity_semantics(parity: str, criminal: bool, expected: bool) -> None:
    clue = {"type": "PARITY", "params": {**_explicit(["A1"]), "parity": parity}}
    assert _reference_predicate(3, clue)(int(criminal)) is expected


@pytest.mark.parametrize("op, expected", [("<", False), (">", False), ("=", True)])
def test_empty_comparison_semantics(op: str, expected: bool) -> None:
    clue = {"type": "COMPARE_COUNT", "params": {
        "region_1": _explicit([]), "op": op, "region_2": _explicit([]),
    }}
    assert _reference_predicate(3, clue)(0) is expected


@pytest.mark.parametrize("op", ["<", ">", "="])
def test_identical_nonempty_regions_semantics(op: str) -> None:
    clue = {"type": "COMPARE_COUNT", "params": {
        "region_1": _explicit(["A1", "B1"]), "op": op,
        "region_2": _explicit(["B1", "A1"]),
    }}
    predicate = _reference_predicate(3, clue)
    assert all(predicate(model) == (op == "=") for model in range(4))


@pytest.mark.parametrize("op", ["<", ">", "="])
def test_comparison_overlap_uses_shared_assignment(op: str) -> None:
    clue = {"type": "COMPARE_COUNT", "params": {
        "region_1": {"region_type": "ROW", "region_value": 1},
        "op": op, "region_2": {"region_type": "COL", "region_value": "B"},
    }}
    predicate = _reference_predicate(3, clue)
    assert predicate(0b010) == (op == "=")  # Only shared B1 is Criminal: 1 vs 1.
    assert predicate(0b011) == (op == ">")  # A1 and B1: 2 vs 1.
    assert predicate((1 << 1) | (1 << 4)) == (op == "<")  # B1 and B2: 1 vs 2.


def _full_grid_assignment(size: int, criminals: set[str] | list[str]) -> dict[str, bool]:
    criminal_set = set(criminals)
    return {
        f"{chr(65 + col)}{row}": f"{chr(65 + col)}{row}" in criminal_set
        for row in range(1, size + 1)
        for col in range(size)
    }


def _bit_model(size: int, assignment: dict[str, bool]) -> int:
    coords = [f"{chr(65 + col)}{row}" for row in range(1, size + 1) for col in range(size)]
    return sum(1 << i for i, coord in enumerate(coords) if assignment[coord])


def _assert_three_way_clue_match(
    size: int,
    clue: dict[str, Any],
    region_cells: list[str],
    assignments: list[dict[str, bool]],
) -> None:
    """Cross-validate CNFEncoder + DPLLSolver, DirectSemanticEvaluator, and _reference_predicate."""
    vm = VarManager(size)
    encoder = CNFEncoder(vm)
    evaluator = DirectSemanticEvaluator()
    solver = DPLLSolver()
    clauses = encoder.encode_clue(clue, region_cells)
    total_vars = vm.primary_vars + vm.stats()["aux_vars"]
    oracle = _reference_predicate(size, clue)
    all_coords = [f"{chr(65 + col)}{row}" for row in range(1, size + 1) for col in range(size)]

    for assign in assignments:
        expected = oracle(_bit_model(size, assign))
        evaluated = evaluator.evaluate(clue, region_cells, assign)
        assumptions = [[vm.get_var(coord) if assign[coord] else -vm.get_var(coord)] for coord in all_coords]
        sat = solver.solve(clauses + assumptions, total_vars).status == "SAT"
        assert evaluated is expected, f"Evaluator mismatch on {clue} for {assign}"
        assert sat is expected, f"CNF/DPLL mismatch on {clue} for {assign}"


@pytest.mark.parametrize("parity", ["EVEN", "ODD"])
@pytest.mark.parametrize("m", [0, 1, 2, 3, 4, 8])
def test_b2_parity_three_way_exhaustive_truth_table(parity: str, m: int) -> None:
    all_coords = [f"{chr(65 + col)}{row}" for row in range(1, 4) for col in range(3)]
    region = all_coords[:m]
    clue = {"type": "PARITY", "params": {**_explicit(region), "parity": parity}}
    assignments = [
        _full_grid_assignment(3, [coord for coord, flag in zip(region, bits) if flag])
        for bits in itertools.product([False, True], repeat=m)
    ]
    _assert_three_way_clue_match(3, clue, [], assignments)


@pytest.mark.parametrize("parity", ["EVEN", "ODD"])
@pytest.mark.parametrize("region", [
    {"region_type": "ROW", "region_value": 1},
    {"region_type": "COL", "region_value": "B"},
    {"region_type": "NEIGHBORS", "region_value": "A1"},
    {"region_type": "NEIGHBORS", "region_value": "B2"},
    {"region_type": "EXPLICIT", "region_value": ["A1", "B2", "C3"]},
])
def test_b2_parity_three_way_all_region_types(parity: str, region: dict[str, Any]) -> None:
    clue = {"type": "PARITY", "params": {**region, "parity": parity}}
    samples = [
        _full_grid_assignment(3, []),
        _full_grid_assignment(3, ["A1"]),
        _full_grid_assignment(3, ["A1", "B1"]),
        _full_grid_assignment(3, ["A1", "B1", "C1"]),
        _full_grid_assignment(3, ["A1", "B2", "C3"]),
        _full_grid_assignment(3, ["B1", "A2", "B2", "C2", "B3"]),
    ]
    _assert_three_way_clue_match(3, clue, [], samples)


@pytest.mark.parametrize("op", ["<", ">", "="])
@pytest.mark.parametrize("reg1, reg2, varied_cells", [
    (_explicit([]), _explicit([]), []),
    (_explicit([]), _explicit(["A1"]), ["A1"]),
    (_explicit(["A1"]), _explicit([]), ["A1"]),
    (_explicit(["A1", "B1"]), _explicit(["B1", "A1"]), ["A1", "B1"]),
    ({"region_type": "ROW", "region_value": 1}, {"region_type": "COL", "region_value": "B"},
     ["A1", "B1", "C1", "B2", "B3"]),
    (_explicit(["A1", "A2"]), _explicit(["B1", "B2"]), ["A1", "A2", "B1", "B2"]),
    (_explicit(["A1", "B1", "C1"]), _explicit(["A2", "B2"]), ["A1", "B1", "C1", "A2", "B2"]),
    ({"region_type": "NEIGHBORS", "region_value": "A1"}, {"region_type": "ROW", "region_value": 1},
     ["A1", "B1", "C1", "A2", "B2"]),
])
def test_b2_compare_count_three_way_exhaustive_boundaries(
    op: str, reg1: dict[str, Any], reg2: dict[str, Any], varied_cells: list[str],
) -> None:
    clue = {"type": "COMPARE_COUNT", "params": {"region_1": reg1, "op": op, "region_2": reg2}}
    assignments = [
        _full_grid_assignment(3, [coord for coord, flag in zip(varied_cells, bits) if flag])
        for bits in itertools.product([False, True], repeat=len(varied_cells))
    ]
    _assert_three_way_clue_match(3, clue, [], assignments)


@pytest.mark.parametrize("op", ["<", ">", "="])
def test_b2_compare_count_8_vs_8_disjoint_16_cells_three_way(op: str) -> None:
    coords = [f"{chr(65 + col)}{row}" for row in range(1, 5) for col in range(4)]
    left, right = coords[:8], coords[8:]
    clue = {"type": "COMPARE_COUNT", "params": {
        "region_1": _explicit(left), "op": op, "region_2": _explicit(right),
    }}
    assignments = [
        _full_grid_assignment(4, left[:lc] + right[:rc])
        for lc, rc in [(0, 0), (0, 8), (8, 0), (4, 4), (3, 5), (5, 3), (8, 8)]
    ]
    _assert_three_way_clue_match(4, clue, [], assignments)


def test_b2_invalid_extension_sizes_and_params_rejected_by_encoder_and_evaluator() -> None:
    coords_4x4 = [f"{chr(65 + col)}{row}" for row in range(1, 5) for col in range(4)]
    assign_4x4 = _full_grid_assignment(4, [])
    invalid_clues: list[dict[str, Any]] = [
        {"type": "PARITY", "params": {**_explicit(coords_4x4[:9]), "parity": "EVEN"}},
        {"type": "PARITY", "params": {**_explicit(["A1"]), "parity": "even"}},
        {"type": "PARITY", "params": {**_explicit(["A1"]), "parity": True}},
        {"type": "PARITY", "params": {**_explicit(["A1"]), "parity": "EVEN", "count": 1}},
        {"type": "PARITY", "params": {**_explicit(["A1"]), "parity": "ODD", "k": 1}},
        {"type": "PARITY", "params": {**_explicit(["A1", "A1"]), "parity": "EVEN"}},
        {"type": "COMPARE_COUNT", "params": {
            "region_1": _explicit(coords_4x4[:9]), "op": "=", "region_2": _explicit([]),
        }},
        {"type": "COMPARE_COUNT", "params": {
            "region_1": _explicit(coords_4x4[:9]), "op": "<", "region_2": _explicit(coords_4x4[8:]),
        }},
        {"type": "COMPARE_COUNT", "params": {
            "region_1": _explicit([]), "op": "=", "region_2": _explicit(coords_4x4[:9]),
        }},
        {"type": "COMPARE_COUNT", "params": {
            "region_1": _explicit(coords_4x4[:8]), "op": ">", "region_2": _explicit(coords_4x4[7:]),
        }},
        {"type": "COMPARE_COUNT", "params": {
            "region_1": _explicit(["A1", "A1"]), "op": "=", "region_2": _explicit(["B1"]),
        }},
        {"type": "COMPARE_COUNT", "params": {
            "region_1": _explicit([]), "op": "==", "region_2": _explicit([]),
        }},
        {"type": "COMPARE_COUNT", "params": {
            "region_1": _explicit([]), "op": "<=", "region_2": _explicit([]),
        }},
        {"type": "COMPARE_COUNT", "params": {
            "region_1": _explicit([]), "op": ">=", "region_2": _explicit([]),
        }},
        {"type": "COMPARE_COUNT", "params": {
            "region_1": _explicit([]), "op": "!=", "region_2": _explicit([]),
        }},
        {"type": "COMPARE_COUNT", "params": {
            "left": _explicit([]), "op": "=", "right": _explicit([]),
        }},
        {"type": "COMPARE_COUNT", "params": {
            "region1": _explicit([]), "operator": "=", "region_2": _explicit([]),
        }},
    ]
    evaluator = DirectSemanticEvaluator()
    for clue in invalid_clues:
        vm = VarManager(4)
        encoder = CNFEncoder(vm)
        with pytest.raises(ValueError):
            encoder.encode_clue(clue, [])
        with pytest.raises(ValueError):
            evaluator.evaluate(clue, [], assign_4x4)


def test_b2_core_clues_semantics_and_empty_region_limits_unchanged() -> None:
    binary_assignments = [
        _full_grid_assignment(3, [c for c, flag in zip(["A1", "B1"], bits) if flag])
        for bits in itertools.product([False, True], repeat=2)
    ]
    for status in ("CRIMINAL", "INNOCENT"):
        _assert_three_way_clue_match(
            3, {"type": "FACT", "params": {"target": "A1", "status": status}}, [], binary_assignments,
        )
    for kind in ("SAME", "DIFFERENT"):
        _assert_three_way_clue_match(
            3, {"type": "SAME" if kind == "SAME" else "DIFFERENT", "params": {"targets": ["A1", "B1"]}},
            [], binary_assignments,
        )

    row1 = ["A1", "B1", "C1"]
    row_assignments = [
        _full_grid_assignment(3, [c for c, flag in zip(row1, bits) if flag])
        for bits in itertools.product([False, True], repeat=3)
    ]
    for kind in ("EXACTLY", "AT_LEAST", "AT_MOST"):
        for k in range(4):
            clue = {"type": kind, "params": {"count": k, "region_type": "ROW", "region_value": 1}}
            _assert_three_way_clue_match(3, clue, row1, row_assignments)

    # Core counting clues must still reject empty regions across encoder, evaluator, and Board.
    vm = VarManager(3)
    encoder = CNFEncoder(vm)
    evaluator = DirectSemanticEvaluator()
    assign_3x3 = _full_grid_assignment(3, [])
    base_puzzle = json.loads((PUZZLES_DIR / "3x3" / "puzzle_3x3_01.json").read_text(encoding="utf-8"))
    for kind in ("EXACTLY", "AT_LEAST", "AT_MOST"):
        empty_clue = {"id": "clue_A1", "type": kind, "params": {"count": 0, **_explicit([])},
                      "description": "Empty core region."}
        with pytest.raises(ValueError):
            encoder.encode_clue(empty_clue, [])
        with pytest.raises(ValueError):
            evaluator.evaluate(empty_clue, [], assign_3x3)
        puzzle_copy = json.loads(json.dumps(base_puzzle))
        puzzle_copy["cells"][0]["clue"] = empty_clue
        with pytest.raises(ValueError):
            Board(puzzle_copy)


@pytest.mark.parametrize("puzzle_file", EXTENSION_PUZZLES, ids=lambda p: p.stem)
def test_b3_extensions_full_pipeline_uniqueness_and_no_guess(puzzle_file: Path) -> None:
    data = json.loads(puzzle_file.read_text(encoding="utf-8"))
    board = Board(data)
    engine = GameEngine(board)
    agent = LogicAgent(engine)

    # 1. Uniqueness audit via LogicAgent and via raw CNFEncoder + DPLLSolver (no verdict units).
    full_clues = [cell["clue"] for cell in data["cells"]]
    assert agent.check_uniqueness(full_clues) == "UNIQUE"

    vm = VarManager(board.size)
    encoder = CNFEncoder(vm)
    solver = DPLLSolver()
    raw_pairs = [
        (clue, board.get_region_cells(clue["params"])
         if clue["type"] in {"EXACTLY", "AT_LEAST", "AT_MOST"} else [])
        for clue in full_clues
    ]
    full_formula = encoder.build_kb(raw_pairs, {})
    num_vars = vm.primary_vars + vm.stats()["aux_vars"]
    first = solver.solve(full_formula, num_vars)
    assert first.status == "SAT"
    expected = {vm.get_var(cell["coord"]): cell["secret_role"] == "CRIMINAL" for cell in data["cells"]}
    assert {var: first.model[var] for var in expected} == expected
    blocking_clause = [-var if first.model[var] else var for var in expected]
    assert solver.solve(full_formula + [blocking_clause], num_vars).status == "UNSAT"

    # 2. Full no-guess reveal loop through LogicAgent matches independent oracle trace.
    result = agent.solve_all()
    assert result["status"] == "SOLVED"
    assert engine.is_solved()
    if data["size"] <= 4:
        expected_trace = _reference_reveal_trace(data)
        assert [step["coord"] for step in agent.trace.steps] == expected_trace
    else:
        hidden = sum(not c["is_revealed_initially"] for c in data["cells"])
        assert len(agent.trace.steps) == hidden


def test_b3_board_and_agent_extension_region_limits() -> None:
    mixed_path = PUZZLES_DIR / "extensions" / "puzzle_ext_mixed_4x4_01.json"
    template = json.loads(mixed_path.read_text(encoding="utf-8"))
    coords_4x4 = [f"{chr(65 + col)}{row}" for row in range(1, 5) for col in range(4)]

    # PARITY: 8 cells valid on Board + LogicAgent, 9 cells rejected by Board.
    parity_8 = json.loads(json.dumps(template))
    parity_8["cells"][0]["clue"]["params"] = {**_explicit(coords_4x4[:8]), "parity": "EVEN"}
    assert LogicAgent(GameEngine(Board(parity_8))).hint()["status"] in {"PROVABLE", "AMBIGUOUS"}

    parity_9 = json.loads(json.dumps(template))
    parity_9["cells"][0]["clue"]["params"] = {**_explicit(coords_4x4[:9]), "parity": "EVEN"}
    with pytest.raises(ValueError, match="maximum is 8"):
        Board(parity_9)

    # COMPARE_COUNT: 8 + 8 disjoint (16 cells) valid on Board + LogicAgent; 9 cells on either side rejected.
    compare_16 = json.loads(json.dumps(template))
    compare_16["cells"][1]["clue"]["params"] = {
        "region_1": _explicit(coords_4x4[:8]), "op": "=", "region_2": _explicit(coords_4x4[8:]),
    }
    assert LogicAgent(GameEngine(Board(compare_16))).hint()["status"] in {"PROVABLE", "AMBIGUOUS"}

    for side in ("region_1", "region_2"):
        compare_9 = json.loads(json.dumps(compare_16))
        compare_9["cells"][1]["clue"]["params"][side] = _explicit(coords_4x4[:9])
        with pytest.raises(ValueError, match="maximum is 8"):
            Board(compare_9)


def test_b3_board_and_agent_empty_explicit_extension_regions() -> None:
    parity_data = json.loads((PUZZLES_DIR / "extensions" / "puzzle_ext_parity_3x3_01.json").read_text(encoding="utf-8"))
    parity_even = json.loads(json.dumps(parity_data))
    parity_even["cells"][0]["clue"]["params"] = {**_explicit([]), "parity": "EVEN"}
    agent_even = LogicAgent(GameEngine(Board(parity_even)))
    assert agent_even.check_entailment("B1") != "INCONSISTENT"

    parity_odd = json.loads(json.dumps(parity_data))
    parity_odd["cells"][0]["clue"]["params"] = {**_explicit([]), "parity": "ODD"}
    agent_odd = LogicAgent(GameEngine(Board(parity_odd)))
    assert agent_odd.check_entailment("B1") == "INCONSISTENT"
    with pytest.raises(ValueError, match="INCONSISTENT"):
        agent_odd.step()

    compare_data = json.loads((PUZZLES_DIR / "extensions" / "puzzle_ext_compare_3x3_01.json").read_text(encoding="utf-8"))
    compare_eq = json.loads(json.dumps(compare_data))
    compare_eq["cells"][0]["clue"]["params"] = {
        "region_1": _explicit([]), "op": "=", "region_2": _explicit([]),
    }
    agent_cmp_eq = LogicAgent(GameEngine(Board(compare_eq)))
    assert agent_cmp_eq.check_entailment("B1") != "INCONSISTENT"

    for bad_op in ("<", ">"):
        compare_bad = json.loads(json.dumps(compare_data))
        compare_bad["cells"][0]["clue"]["params"] = {
            "region_1": _explicit([]), "op": bad_op, "region_2": _explicit([]),
        }
        agent_cmp_bad = LogicAgent(GameEngine(Board(compare_bad)))
        assert agent_cmp_bad.check_entailment("B1") == "INCONSISTENT"
        with pytest.raises(ValueError, match="INCONSISTENT"):
            agent_cmp_bad.step()


@pytest.mark.parametrize("op", ["AND", "OR", "XOR", "IMPLIES", "IFF"])
def test_b2_compound_three_way_exhaustive_truth_table(op: str) -> None:
    sub_a = {"type": "EXACTLY", "params": {"count": 1, **_explicit(["A1", "B1"])}}
    sub_b = {"type": "PARITY", "params": {**_explicit(["B1", "C1"]), "parity": "EVEN"}}
    clue = {"type": "COMPOUND", "params": {"op": op, "clues": [sub_a, sub_b]}}
    varied = ["A1", "B1", "C1"]
    assignments = [
        _full_grid_assignment(3, [coord for coord, flag in zip(varied, bits) if flag])
        for bits in itertools.product([False, True], repeat=len(varied))
    ]
    _assert_three_way_clue_match(3, clue, [], assignments)


def test_b2_compound_not_and_nested_three_way_exhaustive() -> None:
    clue_not = {
        "type": "COMPOUND",
        "params": {
            "op": "NOT",
            "clues": [
                {
                    "type": "COMPARE_COUNT",
                    "params": {"region_1": _explicit(["A1", "B1"]), "op": ">", "region_2": _explicit(["C1"])},
                }
            ],
        },
    }
    clue_nested = {
        "type": "COMPOUND",
        "params": {
            "op": "IMPLIES",
            "clues": [
                {
                    "type": "COMPOUND",
                    "params": {
                        "op": "NOT",
                        "clues": [{"type": "DIFFERENT", "params": {"targets": ["A1", "B1"]}}],
                    },
                },
                {"type": "AT_LEAST", "params": {"count": 1, **_explicit(["C1", "A2"])}},
            ],
        },
    }
    varied = ["A1", "B1", "C1", "A2"]
    assignments = [
        _full_grid_assignment(3, [coord for coord, flag in zip(varied, bits) if flag])
        for bits in itertools.product([False, True], repeat=len(varied))
    ]
    _assert_three_way_clue_match(3, clue_not, [], assignments)
    _assert_three_way_clue_match(3, clue_nested, [], assignments)


def test_b2_invalid_compound_rejected_by_encoder_and_evaluator() -> None:
    coords_4x4 = [f"{chr(65 + col)}{row}" for row in range(1, 5) for col in range(4)]
    assign_4x4 = _full_grid_assignment(4, [])
    fact_a1 = {"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}}
    fact_b1 = {"type": "FACT", "params": {"target": "B1", "status": "INNOCENT"}}
    invalid_clues = [
        {"type": "COMPOUND", "params": {"op": "and", "clues": [fact_a1, fact_b1]}},
        {"type": "COMPOUND", "params": {"operator": "OR", "clues": [fact_a1, fact_b1]}},
        {"type": "COMPOUND", "params": {"op": "NOT", "clues": [fact_a1, fact_b1]}},
        {"type": "COMPOUND", "params": {"op": "IMPLIES", "clues": [fact_a1]}},
        {"type": "COMPOUND", "params": {"op": "OR", "clues": [fact_a1] * 5}},
        {"type": "COMPOUND", "params": {"op": "NOT", "clues": [
            {"type": "EXACTLY", "params": {"count": 1, **_explicit(coords_4x4[:9])}}
        ]}},
        {"type": "COMPOUND", "params": {"op": "AND", "clues": [
            fact_a1,
            {"type": "COMPOUND", "params": {"op": "OR", "clues": [
                fact_b1,
                {"type": "COMPOUND", "params": {"op": "NOT", "clues": [fact_a1]}},
            ]}},
        ]}},
    ]
    evaluator = DirectSemanticEvaluator()
    for clue in invalid_clues:
        vm = VarManager(4)
        encoder = CNFEncoder(vm)
        with pytest.raises(ValueError):
            encoder.encode_clue(clue, [])
        with pytest.raises(ValueError):
            evaluator.evaluate(clue, [], assign_4x4)

