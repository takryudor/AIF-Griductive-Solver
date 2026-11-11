"""Unit tests for VarManager, CNFEncoder & DirectSemanticEvaluator (Phase 1 - TV1)."""

from __future__ import annotations

import itertools
import pytest

from src.logic.cnf_encoder import CNFEncoder
from src.logic.semantic_evaluator import DirectSemanticEvaluator
from src.logic.var_manager import VarManager


def eval_cnf(clauses: list[list[int]], assignment: dict[str, bool], vm: VarManager) -> bool:
    """Kiểm tra một phép gán hoàn chỉnh có thỏa mãn tất cả mệnh đề CNF hay không."""
    for clause in clauses:
        clause_satisfied = False
        for lit in clause:
            var_id = abs(lit)
            coord = vm.get_coord(var_id)
            val = assignment[coord]
            if (lit > 0 and val) or (lit < 0 and not val):
                clause_satisfied = True
                break
        if not clause_satisfied:
            return False
    return True


class TestVarManager:
    """Kiểm thử tính toàn vẹn và tất định của VarManager."""

    def test_3x3_board_mapping(self) -> None:
        vm = VarManager(3)
        expected = {
            "A1": 1, "B1": 2, "C1": 3,
            "A2": 4, "B2": 5, "C2": 6,
            "A3": 7, "B3": 8, "C3": 9,
        }
        for coord, expected_id in expected.items():
            assert vm.get_var(coord) == expected_id
            assert vm.get_coord(expected_id) == coord

    def test_4x4_board_mapping(self) -> None:
        vm = VarManager(4)
        assert vm.get_var("A1") == 1
        assert vm.get_var("D1") == 4
        assert vm.get_var("A2") == 5
        assert vm.get_var("D4") == 16
        assert vm.get_coord(16) == "D4"

    def test_coordinate_normalization(self) -> None:
        vm = VarManager(3)
        assert vm.get_var("a1") == 1
        assert vm.get_var("  B2  ") == 5
        assert vm.get_var("c3") == 9

    def test_invalid_coords_raise_error(self) -> None:
        vm = VarManager(3)
        invalid_coords = ["D1", "A4", "Z9", "", "1A", "None", 123]  # type: ignore[list-item]
        for coord in invalid_coords:
            with pytest.raises(ValueError):
                vm.get_var(coord)  # type: ignore[arg-type]

    def test_invalid_var_ids_raise_error(self) -> None:
        vm = VarManager(3)
        invalid_ids = [0, -1, 10, 100]
        for vid in invalid_ids:
            with pytest.raises(ValueError):
                vm.get_coord(vid)

    def test_aux_var_allocation(self) -> None:
        vm = VarManager(3)  # primary: 1..9
        assert vm.stats() == {"primary_vars": 9, "aux_vars": 0}

        aux1 = vm.allocate_aux_var()
        aux2 = vm.allocate_aux_var()
        aux3 = vm.allocate_aux_var()

        assert aux1 == 10
        assert aux2 == 11
        assert aux3 == 12

        assert vm.stats() == {"primary_vars": 9, "aux_vars": 3}

        # Kiểm tra helper is_primary và is_aux
        assert vm.is_primary(1)
        assert vm.is_primary(9)
        assert not vm.is_primary(10)

        assert not vm.is_aux(9)
        assert vm.is_aux(10)
        assert vm.is_aux(12)
        assert not vm.is_aux(13)  # chưa cấp phát

    def test_invalid_board_size(self) -> None:
        with pytest.raises(ValueError):
            VarManager(0)
        with pytest.raises(ValueError):
            VarManager(-3)
        with pytest.raises(ValueError):
            VarManager(27)


class TestCNFEncoder:
    """Kiểm thử mã hóa CNF cho 6 manh mối cốt lõi, từ khóa NO và phán đoán."""

    @pytest.fixture
    def encoder(self) -> CNFEncoder:
        vm = VarManager(3)  # A1=1, B1=2, C1=3, A2=4, B2=5, C2=6, A3=7, B3=8, C3=9
        return CNFEncoder(vm)

    def test_encode_verdict(self, encoder: CNFEncoder) -> None:
        # Criminal -> [var]
        assert encoder.encode_verdict("A1", True) == [1]
        assert encoder.encode_verdict("B2", True) == [5]
        # Innocent -> [-var]
        assert encoder.encode_verdict("A1", False) == [-1]
        assert encoder.encode_verdict("B2", False) == [-5]

    def test_encode_fact(self, encoder: CNFEncoder) -> None:
        clue_criminal = {"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}}
        assert encoder.encode_clue(clue_criminal, []) == [[1]]

        clue_innocent = {"type": "FACT", "params": {"target": "B2", "status": "INNOCENT"}}
        assert encoder.encode_clue(clue_innocent, []) == [[-5]]

        # Target từ region_cells nếu params không có
        clue_no_target = {"type": "FACT", "params": {"status": "CRIMINAL"}}
        assert encoder.encode_clue(clue_no_target, ["C3"]) == [[9]]

        # Sai status
        with pytest.raises(ValueError):
            encoder.encode_clue({"type": "FACT", "params": {"target": "A1", "status": "UNKNOWN"}}, [])

    def test_encode_same(self, encoder: CNFEncoder) -> None:
        clue = {"type": "SAME", "params": {"targets": ["A1", "B1"]}}
        clauses = encoder.encode_clue(clue, [])
        assert clauses == [[-1, 2], [1, -2]]

        clue_no_params = {"type": "SAME", "params": {}}
        assert encoder.encode_clue(clue_no_params, ["A1", "B1"]) == [[-1, 2], [1, -2]]

        with pytest.raises(ValueError):
            encoder.encode_clue({"type": "SAME", "params": {"targets": ["A1"]}}, [])
        with pytest.raises(ValueError):
            encoder.encode_clue({"type": "SAME", "params": {"targets": ["A1", "A1"]}}, [])

    def test_encode_different(self, encoder: CNFEncoder) -> None:
        clue = {"type": "DIFFERENT", "params": {"targets": ["A1", "B1"]}}
        clauses = encoder.encode_clue(clue, [])
        assert clauses == [[1, 2], [-1, -2]]

        with pytest.raises(ValueError):
            encoder.encode_clue({"type": "DIFFERENT", "params": {"targets": ["A1"]}}, [])
        with pytest.raises(ValueError):
            encoder.encode_clue({"type": "DIFFERENT", "params": {"targets": ["A1", "A1"]}}, [])

    def test_encode_at_least(self, encoder: CNFEncoder) -> None:
        region = ["A1", "B1", "C1"]  # vars: [1, 2, 3], m = 3

        # k = 0: Luôn đúng => []
        clue_k0 = {"type": "AT_LEAST", "params": {"count": 0}}
        assert encoder.encode_clue(clue_k0, region) == []

        # k = 3 (k = m): Tất cả phải là criminal => [[1], [2], [3]]
        clue_k3 = {"type": "AT_LEAST", "params": {"count": 3}}
        assert encoder.encode_clue(clue_k3, region) == [[1], [2], [3]]

        # k = 1: subset_size = 3 - 1 + 1 = 3 => [[1, 2, 3]]
        clue_k1 = {"type": "AT_LEAST", "params": {"count": 1}}
        assert encoder.encode_clue(clue_k1, region) == [[1, 2, 3]]

        # k = 2: subset_size = 3 - 2 + 1 = 2 => C(3, 2) = 3 clauses
        clue_k2 = {"type": "AT_LEAST", "params": {"count": 2}}
        assert encoder.encode_clue(clue_k2, region) == [[1, 2], [1, 3], [2, 3]]

        with pytest.raises(ValueError):
            encoder.encode_clue({"type": "AT_LEAST", "params": {"count": -1}}, region)
        with pytest.raises(ValueError):
            encoder.encode_clue({"type": "AT_LEAST", "params": {"count": 4}}, region)

    def test_encode_at_most(self, encoder: CNFEncoder) -> None:
        region = ["A1", "B1", "C1"]  # vars: [1, 2, 3], m = 3

        # k = 3 (k = m): Luôn đúng => []
        clue_k3 = {"type": "AT_MOST", "params": {"count": 3}}
        assert encoder.encode_clue(clue_k3, region) == []

        # k = 0: Không ai là criminal => [[-1], [-2], [-3]]
        clue_k0 = {"type": "AT_MOST", "params": {"count": 0}}
        assert encoder.encode_clue(clue_k0, region) == [[-1], [-2], [-3]]

        # k = 1: subset_size = 1 + 1 = 2 => C(3, 2) = 3 clauses: [[-1, -2], [-1, -3], [-2, -3]]
        clue_k1 = {"type": "AT_MOST", "params": {"count": 1}}
        assert encoder.encode_clue(clue_k1, region) == [[-1, -2], [-1, -3], [-2, -3]]

        with pytest.raises(ValueError):
            encoder.encode_clue({"type": "AT_MOST", "params": {"count": -1}}, region)
        with pytest.raises(ValueError):
            encoder.encode_clue({"type": "AT_MOST", "params": {"count": 4}}, region)

    def test_encode_exactly(self, encoder: CNFEncoder) -> None:
        region = ["A1", "B1", "C1"]  # vars: [1, 2, 3]

        # k = 0: tương đương NO => [[-1], [-2], [-3]]
        clue_k0 = {"type": "EXACTLY", "params": {"count": 0}}
        assert encoder.encode_clue(clue_k0, region) == [[-1], [-2], [-3]]

        # k = 3: tất cả là Criminal => [[1], [2], [3]]
        clue_k3 = {"type": "EXACTLY", "params": {"count": 3}}
        assert encoder.encode_clue(clue_k3, region) == [[1], [2], [3]]

        # k = 1: AT_LEAST(1) + AT_MOST(1)
        clue_k1 = {"type": "EXACTLY", "params": {"count": 1}}
        clauses = encoder.encode_clue(clue_k1, region)
        assert clauses == [
            [1, 2, 3],  # at least 1
            [-1, -2], [-1, -3], [-2, -3],  # at most 1
        ]

    def test_encode_no_keyword(self, encoder: CNFEncoder) -> None:
        region = ["A1", "B1"]
        clue_no = {"type": "NO", "params": {}}
        assert encoder.encode_clue(clue_no, region) == [[-1], [-2]]

    def test_build_kb(self, encoder: CNFEncoder) -> None:
        revealed_clues = [
            ({"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}}, []),
            ({"type": "SAME", "params": {"targets": ["B1", "C1"]}}, []),
        ]
        proved_verdicts = {
            "A2": False,  # Innocent => [-4]
        }

        kb = encoder.build_kb(revealed_clues, proved_verdicts)
        expected = [
            [1],          # FACT A1 CRIMINAL
            [-2, 3],      # SAME B1 C1
            [2, -3],
            [-4],         # Verdict A2 INNOCENT
        ]
        assert kb == expected


class TestDirectSemanticEvaluator:
    """Kiểm thử tính đúng đắn của DirectSemanticEvaluator trên các loại manh mối."""

    @pytest.fixture
    def evaluator(self) -> DirectSemanticEvaluator:
        return DirectSemanticEvaluator()

    def test_fact_evaluation(self, evaluator: DirectSemanticEvaluator) -> None:
        clue_crim = {"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}}
        assert evaluator.evaluate(clue_crim, [], {"A1": True}) is True
        assert evaluator.evaluate(clue_crim, [], {"A1": False}) is False

        clue_inno = {"type": "FACT", "params": {"target": "A1", "status": "INNOCENT"}}
        assert evaluator.evaluate(clue_inno, [], {"A1": False}) is True
        assert evaluator.evaluate(clue_inno, [], {"A1": True}) is False

    def test_same_and_different_evaluation(self, evaluator: DirectSemanticEvaluator) -> None:
        clue_same = {"type": "SAME", "params": {"targets": ["A1", "B1"]}}
        assert evaluator.evaluate(clue_same, [], {"A1": True, "B1": True}) is True
        assert evaluator.evaluate(clue_same, [], {"A1": False, "B1": False}) is True
        assert evaluator.evaluate(clue_same, [], {"A1": True, "B1": False}) is False

        clue_diff = {"type": "DIFFERENT", "params": {"targets": ["A1", "B1"]}}
        assert evaluator.evaluate(clue_diff, [], {"A1": True, "B1": False}) is True
        assert evaluator.evaluate(clue_diff, [], {"A1": False, "B1": True}) is True
        assert evaluator.evaluate(clue_diff, [], {"A1": True, "B1": True}) is False
        assert evaluator.evaluate(clue_diff, [], {"A1": False, "B1": False}) is False

    def test_counting_clues_evaluation(self, evaluator: DirectSemanticEvaluator) -> None:
        region = ["A1", "B1", "C1"]
        assign = {"A1": True, "B1": True, "C1": False}  # 2 criminals

        assert evaluator.evaluate({"type": "EXACTLY", "params": {"count": 2}}, region, assign) is True
        assert evaluator.evaluate({"type": "EXACTLY", "params": {"count": 1}}, region, assign) is False

        assert evaluator.evaluate({"type": "AT_LEAST", "params": {"count": 2}}, region, assign) is True
        assert evaluator.evaluate({"type": "AT_LEAST", "params": {"count": 3}}, region, assign) is False

        assert evaluator.evaluate({"type": "AT_MOST", "params": {"count": 2}}, region, assign) is True
        assert evaluator.evaluate({"type": "AT_MOST", "params": {"count": 1}}, region, assign) is False

        assert evaluator.evaluate({"type": "NO", "params": {}}, region, assign) is False
        assert evaluator.evaluate({"type": "NO", "params": {}}, region, {"A1": False, "B1": False, "C1": False}) is True

    def test_missing_assignment_key_raises_key_error(self, evaluator: DirectSemanticEvaluator) -> None:
        with pytest.raises(KeyError):
            evaluator.evaluate({"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}}, [], {})
        with pytest.raises(KeyError):
            evaluator.evaluate({"type": "SAME", "params": {"targets": ["A1", "B1"]}}, [], {"A1": True})


class TestCrossValidationExhaustive:
    """Kiểm chứng chéo vét cạn bảng chân trị giữa CNFEncoder và DirectSemanticEvaluator.

    Chứng minh toán học: Với mọi kích thước vùng m in [1..8] và mọi phép gán chân trị (2^m case),
    phép gán thỏa mãn bộ CNF <=> DirectSemanticEvaluator.evaluate(...) == True.
    """

    @pytest.fixture
    def setup(self) -> tuple[VarManager, CNFEncoder, DirectSemanticEvaluator]:
        vm = VarManager(3)  # Cung cấp đủ 9 biến: A1..C3
        encoder = CNFEncoder(vm)
        evaluator = DirectSemanticEvaluator()
        return vm, encoder, evaluator

    def test_binary_clues_truth_table(
        self, setup: tuple[VarManager, CNFEncoder, DirectSemanticEvaluator]
    ) -> None:
        vm, encoder, evaluator = setup
        targets = ["A1", "B1"]

        # Vét cạn 4 trường hợp chân trị của 2 biến: TT, TF, FT, FF
        for v1, v2 in itertools.product([True, False], repeat=2):
            assign = {"A1": v1, "B1": v2}

            # 1. Kiểm chứng FACT
            for status in ("CRIMINAL", "INNOCENT"):
                clue_fact = {"type": "FACT", "params": {"target": "A1", "status": status}}
                cnf_fact = encoder.encode_clue(clue_fact, [])
                assert eval_cnf(cnf_fact, assign, vm) == evaluator.evaluate(clue_fact, [], assign)

            # 2. Kiểm chứng SAME
            clue_same = {"type": "SAME", "params": {"targets": targets}}
            cnf_same = encoder.encode_clue(clue_same, [])
            assert eval_cnf(cnf_same, assign, vm) == evaluator.evaluate(clue_same, [], assign)

            # 3. Kiểm chứng DIFFERENT
            clue_diff = {"type": "DIFFERENT", "params": {"targets": targets}}
            cnf_diff = encoder.encode_clue(clue_diff, [])
            assert eval_cnf(cnf_diff, assign, vm) == evaluator.evaluate(clue_diff, [], assign)

    @pytest.mark.parametrize("m", list(range(1, 9)))
    def test_counting_clues_truth_table(
        self, m: int, setup: tuple[VarManager, CNFEncoder, DirectSemanticEvaluator]
    ) -> None:
        vm, encoder, evaluator = setup

        # Lấy m ô đầu tiên từ bảng cờ: A1, B1, C1, A2, B2, C2, A3, B3
        all_coords = [vm.get_coord(i) for i in range(1, 10)]
        region = all_coords[:m]

        # Vét cạn toàn bộ 2^m phép gán chân trị
        for bits in itertools.product([False, True], repeat=m):
            assign = dict(zip(region, bits))

            # Kiểm chứng từ khóa NO
            clue_no = {"type": "NO", "params": {}}
            cnf_no = encoder.encode_clue(clue_no, region)
            assert eval_cnf(cnf_no, assign, vm) == evaluator.evaluate(clue_no, region, assign)

            # Kiểm chứng AT_LEAST, AT_MOST, EXACTLY cho mọi k từ 0 đến m
            for k in range(m + 1):
                # AT_LEAST
                clue_ge = {"type": "AT_LEAST", "params": {"count": k}}
                cnf_ge = encoder.encode_clue(clue_ge, region)
                assert eval_cnf(cnf_ge, assign, vm) == evaluator.evaluate(clue_ge, region, assign)

                # AT_MOST
                clue_le = {"type": "AT_MOST", "params": {"count": k}}
                cnf_le = encoder.encode_clue(clue_le, region)
                assert eval_cnf(cnf_le, assign, vm) == evaluator.evaluate(clue_le, region, assign)

                # EXACTLY
                clue_eq = {"type": "EXACTLY", "params": {"count": k}}
                cnf_eq = encoder.encode_clue(clue_eq, region)
                assert eval_cnf(cnf_eq, assign, vm) == evaluator.evaluate(clue_eq, region, assign)
