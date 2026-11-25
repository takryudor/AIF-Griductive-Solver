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

    def test_aux_var_reset(self) -> None:
        vm = VarManager(3)
        aux1 = vm.allocate_aux_var()
        aux2 = vm.allocate_aux_var()
        assert aux1 == 10
        assert aux2 == 11
        assert vm.stats()["aux_vars"] == 2
        vm.reset_auxiliary_variables()
        assert vm.stats()["aux_vars"] == 0
        assert vm.allocate_aux_var() == 10


class TestCompareCountEncoding:
    """Kiểm thử mã hóa CNF cho manh mối mở rộng COMPARE_COUNT."""

    def test_compare_count_empty_regions(self) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        solver = DPLLSolver()

        # [] = [] -> SAT
        clauses_eq = encoder.encode_compare_count([], "=", [])
        assert solver.solve(clauses_eq, vm.primary_vars + vm.stats()["aux_vars"]).status == "SAT"

        # [] < [] -> UNSAT
        vm.reset_auxiliary_variables()
        clauses_lt = encoder.encode_compare_count([], "<", [])
        assert solver.solve(clauses_lt, vm.primary_vars + vm.stats()["aux_vars"]).status == "UNSAT"

        # [] > [] -> UNSAT
        vm.reset_auxiliary_variables()
        clauses_gt = encoder.encode_compare_count([], ">", [])
        assert solver.solve(clauses_gt, vm.primary_vars + vm.stats()["aux_vars"]).status == "UNSAT"

    def test_compare_count_disjoint_regions(self) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        solver = DPLLSolver()

        # R1 = [A1], R2 = [B1], op = '<'
        clauses = encoder.encode_compare_count(["A1"], "<", ["B1"])
        total_vars = vm.primary_vars + vm.stats()["aux_vars"]

        # A1=False, B1=True -> 0 < 1 -> SAT
        assert solver.solve(clauses + [[-1], [2]], total_vars).status == "SAT"
        # A1=True, B1=False -> 1 < 0 -> UNSAT
        assert solver.solve(clauses + [[1], [-2]], total_vars).status == "UNSAT"
        # A1=True, B1=True -> 1 < 1 -> UNSAT
        assert solver.solve(clauses + [[1], [2]], total_vars).status == "UNSAT"

    def test_compare_count_overlapping_regions(self) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        solver = DPLLSolver()

        # Left = [A1, B1], Right = [B1, C1], op = '='
        clauses_eq = encoder.encode_compare_count(["A1", "B1"], "=", ["B1", "C1"])
        total_vars = vm.primary_vars + vm.stats()["aux_vars"]

        # A1=True, B1=True, C1=True -> Left=2, Right=2 -> SAT
        assert solver.solve(clauses_eq + [[1], [2], [3]], total_vars).status == "SAT"
        # A1=True, B1=True, C1=False -> Left=2, Right=1 -> UNSAT for '='
        assert solver.solve(clauses_eq + [[1], [2], [-3]], total_vars).status == "UNSAT"

    def test_compare_count_validation_and_size_limits(self) -> None:
        vm = VarManager(5)
        encoder = CNFEncoder(vm)

        coords_8_a = [f"A{i}" for i in range(1, 6)] + [f"B{i}" for i in range(1, 4)]
        coords_8_b = [f"C{i}" for i in range(1, 6)] + [f"D{i}" for i in range(1, 4)]
        # Two 8-cell disjoint regions (16 cells total) must be accepted
        clauses = encoder.encode_compare_count(coords_8_a, "<", coords_8_b)
        assert len(clauses) > 0

        # Reject region with 9 cells
        coords_9 = coords_8_a + ["B4"]
        with pytest.raises(ValueError, match="maximum is 8"):
            encoder.encode_compare_count(coords_9, "<", coords_8_b)
        with pytest.raises(ValueError, match="maximum is 8"):
            encoder.encode_compare_count(coords_8_a, "<", coords_9)

        # Invalid operators
        with pytest.raises(ValueError, match="op must be '<', '>', or '='"):
            encoder.encode_compare_count(["A1"], "<=", ["B1"])
        with pytest.raises(ValueError, match="op must be '<', '>', or '='"):
            encoder.encode_compare_count(["A1"], "==", ["B1"])

        # Duplicate cells rejection
        with pytest.raises(ValueError, match="duplicate"):
            encoder.encode_compare_count(["A1", "A1"], "<", ["B1"])
        with pytest.raises(ValueError, match="duplicate"):
            encoder.encode_compare_count(["A1", "a1"], "<", ["B1"])
        with pytest.raises(ValueError, match="duplicate"):
            encoder.encode_compare_count(["A1"], "<", ["B1", "B1"])
        with pytest.raises(ValueError, match="duplicate"):
            encoder.encode_compare_count(["A1"], "<", ["B1", "b1"])

    def test_compare_count_clue_dispatch_and_alias_rejection(self) -> None:
        vm = VarManager(3)
        encoder = CNFEncoder(vm)

        # Valid clue dispatch
        clue = {
            "type": "COMPARE_COUNT",
            "params": {
                "region_1": {"region_type": "ROW", "region_value": 1},
                "op": "<",
                "region_2": {"region_type": "COL", "region_value": "B"}
            }
        }
        clauses = encoder.encode_clue(clue, [])
        assert len(clauses) > 0

        # Rejection of aliases
        bad_clue = {
            "type": "COMPARE_COUNT",
            "params": {
                "left": {"region_type": "ROW", "region_value": 1},
                "op": "<",
                "right": {"region_type": "COL", "region_value": "B"}
            }
        }
        with pytest.raises(ValueError, match="region_1, op, and region_2"):
            encoder.encode_clue(bad_clue, [])


class TestParityEncoding:
    """Kiểm thử mã hóa CNF cho manh mối mở rộng PARITY."""

    def test_parity_empty_region(self) -> None:
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        assert encoder.encode_parity([], "EVEN") == []
        assert encoder.encode_parity([], "ODD") == [[]]

    def test_parity_single_cell(self) -> None:
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        assert encoder.encode_parity(["A1"], "EVEN") == [[-1]]
        assert encoder.encode_parity(["A1"], "ODD") == [[1]]

    def test_parity_two_cells(self) -> None:
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        # 2 cells: A1=1, B1=2
        # EVEN: 1 ^ 2 = 0 -> aux output is False
        clauses_even = encoder.encode_parity(["A1", "B1"], "EVEN")
        assert len(clauses_even) == 5  # 4 for XOR gate + 1 for [-output]
        # Check against DPLLSolver
        from src.solver.dpll import DPLLSolver
        solver = DPLLSolver()
        total_vars = vm.primary_vars + vm.stats()["aux_vars"]
        # (True, True) -> EVEN (SAT)
        assert solver.solve(clauses_even + [[1], [2]], total_vars).status == "SAT"
        # (True, False) -> ODD (UNSAT for EVEN)
        assert solver.solve(clauses_even + [[1], [-2]], total_vars).status == "UNSAT"

    def test_parity_clue_dispatch_and_validation(self) -> None:
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        # Dispatch via encode_clue
        clue = {"type": "PARITY", "params": {"region_type": "ROW", "region_value": 1, "parity": "EVEN"}}
        clauses = encoder.encode_clue(clue, ["A1", "B1", "C1"])
        assert len(clauses) > 0

        # Reject invalid parity
        with pytest.raises(ValueError, match="PARITY requires parity='EVEN' or 'ODD'"):
            encoder.encode_clue({"type": "PARITY", "params": {"region_type": "ROW", "region_value": 1, "parity": "even"}}, ["A1"])
        with pytest.raises(ValueError, match="does not use count/k"):
            encoder.encode_clue({"type": "PARITY", "params": {"region_type": "ROW", "region_value": 1, "parity": "EVEN", "count": 1}}, ["A1"])

    def test_parity_region_size_limits(self) -> None:
        vm = VarManager(5)
        encoder = CNFEncoder(vm)
        coords_8 = [f"A{i}" for i in range(1, 6)] + [f"B{i}" for i in range(1, 4)]
        clauses = encoder.encode_parity(coords_8, "ODD")
        assert len(clauses) > 0
        coords_9 = coords_8 + ["B4"]
        with pytest.raises(ValueError, match="maximum is 8"):
            encoder.encode_parity(coords_9, "EVEN")
        with pytest.raises(ValueError, match="duplicate"):
            encoder.encode_parity(["A1", "A1"], "EVEN")
        with pytest.raises(ValueError, match="duplicate"):
            encoder.encode_parity(["A1", "a1"], "EVEN")


class TestCompoundEncoding:
    """Kiểm thử mã hóa CNF cho manh mối mở rộng COMPOUND."""

    def test_compound_and_fast_path_uses_zero_aux_vars_on_core_clues(self) -> None:
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        clue = {
            "type": "COMPOUND",
            "params": {
                "op": "AND",
                "clues": [
                    {"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}},
                    {"type": "SAME", "params": {"targets": ["B1", "C1"]}},
                ],
            },
        }
        clauses = encoder.encode_clue(clue, [])
        assert vm.stats()["aux_vars"] == 0
        assert clauses == [[1], [-2, 3], [2, -3]]

    def test_compound_constant_folding_with_empty_parity_and_compare(self) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        solver = DPLLSolver()

        # OR(PARITY([], ODD) [False], FACT(A1=CRIM)) -> forces A1=CRIM
        clue_or = {
            "type": "COMPOUND",
            "params": {
                "op": "OR",
                "clues": [
                    {"type": "PARITY", "params": {"region_type": "EXPLICIT", "region_value": [], "parity": "ODD"}},
                    {"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}},
                ],
            },
        }
        clauses_or = encoder.encode_clue(clue_or, [])
        nv = vm.primary_vars + vm.stats()["aux_vars"]
        assert solver.solve(clauses_or + [[-1]], nv).status == "UNSAT"
        assert solver.solve(clauses_or + [[1]], nv).status == "SAT"

        # NOT(PARITY([], EVEN)) -> UNSAT
        vm.reset_auxiliary_variables()
        clue_unsat = {
            "type": "COMPOUND",
            "params": {
                "op": "NOT",
                "clues": [
                    {"type": "PARITY", "params": {"region_type": "EXPLICIT", "region_value": [], "parity": "EVEN"}},
                ],
            },
        }
        clauses_unsat = encoder.encode_clue(clue_unsat, [])
        nv2 = vm.primary_vars + vm.stats()["aux_vars"]
        assert solver.solve(clauses_unsat, nv2).status == "UNSAT"

        # IMPLIES(COMPARE([], "=", []) [True], FACT(B1=INNO)) -> forces B1=INNO
        vm.reset_auxiliary_variables()
        clue_imp = {
            "type": "COMPOUND",
            "params": {
                "op": "IMPLIES",
                "clues": [
                    {"type": "COMPARE_COUNT", "params": {
                        "region_1": {"region_type": "EXPLICIT", "region_value": []},
                        "op": "=",
                        "region_2": {"region_type": "EXPLICIT", "region_value": []},
                    }},
                    {"type": "FACT", "params": {"target": "B1", "status": "INNOCENT"}},
                ],
            },
        }
        clauses_imp = encoder.encode_clue(clue_imp, [])
        nv3 = vm.primary_vars + vm.stats()["aux_vars"]
        assert solver.solve(clauses_imp + [[2]], nv3).status == "UNSAT"
        assert solver.solve(clauses_imp + [[-2]], nv3).status == "SAT"

        # XOR(AT_LEAST(0, [A1]) [True], FACT(C1=CRIM)) -> forces C1=INNO
        vm.reset_auxiliary_variables()
        clue_xor = {
            "type": "COMPOUND",
            "params": {
                "op": "XOR",
                "clues": [
                    {"type": "AT_LEAST", "params": {"count": 0, "region_type": "EXPLICIT", "region_value": ["A1"]}},
                    {"type": "FACT", "params": {"target": "C1", "status": "CRIMINAL"}},
                ],
            },
        }
        clauses_xor = encoder.encode_clue(clue_xor, [])
        nv4 = vm.primary_vars + vm.stats()["aux_vars"]
        assert solver.solve(clauses_xor + [[3]], nv4).status == "UNSAT"
        assert solver.solve(clauses_xor + [[-3]], nv4).status == "SAT"

    def test_compound_validation_rejects_invalid_ops_arity_depth_and_regions(self) -> None:
        vm = VarManager(5)
        encoder = CNFEncoder(vm)
        fact_a1 = {"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}}
        fact_b1 = {"type": "FACT", "params": {"target": "B1", "status": "INNOCENT"}}

        invalid_clues = [
            {"type": "COMPOUND", "params": {"op": "and", "clues": [fact_a1, fact_b1]}},
            {"type": "COMPOUND", "params": {"op": "NAND", "clues": [fact_a1, fact_b1]}},
            {"type": "COMPOUND", "params": {"operator": "AND", "clues": [fact_a1, fact_b1]}},
            {"type": "COMPOUND", "params": {"op": "OR", "sub_clues": [fact_a1, fact_b1]}},
            {"type": "COMPOUND", "params": {"op": "NOT", "clues": [fact_a1, fact_b1]}},
            {"type": "COMPOUND", "params": {"op": "IMPLIES", "clues": [fact_a1]}},
            {"type": "COMPOUND", "params": {"op": "XOR", "clues": [fact_a1, fact_b1, fact_a1]}},
            {"type": "COMPOUND", "params": {"op": "IFF", "clues": [fact_a1]}},
            {"type": "COMPOUND", "params": {"op": "AND", "clues": [fact_a1]}},
            {"type": "COMPOUND", "params": {"op": "OR", "clues": [fact_a1] * 5}},
            # Depth 3 must be rejected
            {
                "type": "COMPOUND",
                "params": {
                    "op": "AND",
                    "clues": [
                        fact_a1,
                        {
                            "type": "COMPOUND",
                            "params": {
                                "op": "OR",
                                "clues": [
                                    fact_b1,
                                    {"type": "COMPOUND", "params": {"op": "NOT", "clues": [fact_a1]}},
                                ],
                            },
                        },
                    ],
                },
            },
            # Sub-clue region > 8 cells must be rejected
            {
                "type": "COMPOUND",
                "params": {
                    "op": "NOT",
                    "clues": [
                        {
                            "type": "EXACTLY",
                            "params": {
                                "count": 2,
                                "region_type": "EXPLICIT",
                                "region_value": [f"A{i}" for i in range(1, 6)] + [f"B{i}" for i in range(1, 5)],
                            },
                        }
                    ],
                },
            },
            # Empty core counting sub-clue must be rejected
            {
                "type": "COMPOUND",
                "params": {
                    "op": "NOT",
                    "clues": [
                        {"type": "EXACTLY", "params": {"count": 0, "region_type": "EXPLICIT", "region_value": []}}
                    ],
                },
            },
        ]
        for bad in invalid_clues:
            with pytest.raises(ValueError):
                encoder.encode_clue(bad, [])


class TestCNFEncoder:
    """Kiểm thử mã hóa CNF cho 6 manh mối cốt lõi, từ khóa NO, phán đoán và helper stats."""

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

    def test_encoder_stats_helper(self, encoder: CNFEncoder) -> None:
        revealed_clues = [
            ({"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}}, []),
        ]
        proved_verdicts = {"B1": False}
        kb = encoder.build_kb(revealed_clues, proved_verdicts)
        stats = encoder.stats()
        assert stats["primary_vars"] == 9
        assert stats["aux_vars"] == 0
        assert stats["total_vars"] == 9
        assert stats["clauses"] == 2

        # Explicit kb override
        custom_stats = encoder.stats([[1, 2], [-1], [3]])
        assert custom_stats["clauses"] == 3

        # PARITY with auxiliary variables
        parity_kb = encoder.build_kb(
            [({"type": "PARITY", "params": {"region_type": "ROW", "region_value": 1, "parity": "EVEN"}}, [])],
            {},
        )
        parity_stats = encoder.stats()
        assert parity_stats["primary_vars"] == 9
        assert parity_stats["aux_vars"] == 2
        assert parity_stats["total_vars"] == 11
        assert parity_stats["clauses"] == len(parity_kb)

        # Failed build_kb resets previous clause count instead of leaking stale stats
        with pytest.raises(ValueError):
            encoder.build_kb([({"type": "INVALID_CLUE", "params": {}}, [])], {})
        assert encoder.stats()["clauses"] == 0

    def test_encode_same_different_duplicate_targets(self, encoder: CNFEncoder) -> None:
        with pytest.raises(ValueError, match="targets must be distinct"):
            encoder.encode_clue({"type": "SAME", "params": {"targets": ["A1", "a1"]}}, [])
        with pytest.raises(ValueError, match="targets must be distinct"):
            encoder.encode_clue({"type": "DIFFERENT", "params": {"targets": ["B2", "B2"]}}, [])

    def test_counting_clues_fallback_and_validation(self, encoder: CNFEncoder) -> None:
        # Fallback to region resolution
        clue = {"type": "EXACTLY", "params": {"region_type": "ROW", "region_value": 1, "count": 1}}
        clauses = encoder.encode_clue(clue, [])
        assert len(clauses) > 0  # 3 cells in row 1

        # Core counting clue fallback must NOT enforce the 8-cell extension cap
        enc4 = CNFEncoder(VarManager(4))
        coords_9 = [f"{col}{row}" for row in range(1, 4) for col in "ABC"]
        clue_9 = {"type": "EXACTLY", "params": {"region_type": "EXPLICIT", "region_value": coords_9, "count": 0}}
        clauses_9 = enc4.encode_clue(clue_9, [])
        assert len(clauses_9) == 9
        assert all(len(c) == 1 and c[0] < 0 for c in clauses_9)

        # Empty region without targets/region_type/region_value
        with pytest.raises(ValueError, match="requires non-empty region_cells"):
            encoder.encode_clue({"type": "EXACTLY", "params": {"count": 1}}, [])

        # Reject boolean as count
        with pytest.raises(ValueError, match="requires integer 'count'"):
            encoder.encode_clue({"type": "AT_LEAST", "params": {"targets": ["A1", "B1"], "count": True}}, [])

        # Reject duplicate cells in region
        with pytest.raises(ValueError, match="duplicate"):
            encoder.encode_clue({"type": "AT_LEAST", "params": {"targets": ["A1", "A1"], "count": 1}}, [])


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

    def test_parity_evaluation(self, evaluator: DirectSemanticEvaluator) -> None:
        # Empty region
        clue_empty_even = {"type": "PARITY", "params": {"region_type": "EXPLICIT", "region_value": [], "parity": "EVEN"}}
        clue_empty_odd = {"type": "PARITY", "params": {"region_type": "EXPLICIT", "region_value": [], "parity": "ODD"}}
        assert evaluator.evaluate(clue_empty_even, [], {}) is True
        assert evaluator.evaluate(clue_empty_odd, [], {}) is False

        # Single cell
        clue_single_even = {"type": "PARITY", "params": {"region_type": "EXPLICIT", "region_value": ["A1"], "parity": "EVEN"}}
        assert evaluator.evaluate(clue_single_even, ["A1"], {"A1": False}) is True
        assert evaluator.evaluate(clue_single_even, ["A1"], {"A1": True}) is False

        # Multiple cells
        clue_multi = {"type": "PARITY", "params": {"region_type": "EXPLICIT", "region_value": ["A1", "B1", "C1"], "parity": "EVEN"}}
        assign_2_crim = {"A1": True, "B1": False, "C1": True}
        assign_1_crim = {"A1": True, "B1": False, "C1": False}
        assert evaluator.evaluate(clue_multi, ["A1", "B1", "C1"], assign_2_crim) is True
        assert evaluator.evaluate(clue_multi, ["A1", "B1", "C1"], assign_1_crim) is False

        # Missing key
        with pytest.raises(KeyError):
            evaluator.evaluate(clue_multi, ["A1", "B1", "C1"], {"A1": True})

        # Over 8 cells rejected
        coords_9 = [f"A{i}" for i in range(1, 10)]
        clue_9 = {"type": "PARITY", "params": {"region_type": "EXPLICIT", "region_value": coords_9, "parity": "EVEN"}}
        with pytest.raises(ValueError, match="maximum is 8"):
            evaluator.evaluate(clue_9, coords_9, {c: True for c in coords_9})

    def test_compare_count_evaluation(self, evaluator: DirectSemanticEvaluator) -> None:
        # Empty vs Empty
        clue_eq = {"type": "COMPARE_COUNT", "params": {
            "region_1": {"region_type": "EXPLICIT", "region_value": []},
            "op": "=",
            "region_2": {"region_type": "EXPLICIT", "region_value": []}
        }}
        assert evaluator.evaluate(clue_eq, [], {}) is True
        clue_lt = {"type": "COMPARE_COUNT", "params": {
            "region_1": {"region_type": "EXPLICIT", "region_value": []},
            "op": "<",
            "region_2": {"region_type": "EXPLICIT", "region_value": []}
        }}
        assert evaluator.evaluate(clue_lt, [], {}) is False

        # Overlapping regions
        clue_overlap = {"type": "COMPARE_COUNT", "params": {
            "region_1": {"region_type": "EXPLICIT", "region_value": ["A1", "B1"]},
            "op": ">",
            "region_2": {"region_type": "EXPLICIT", "region_value": ["B1", "C1"]}
        }}
        # A1=T, B1=T, C1=F -> Left: A1,B1 (2), Right: B1,C1 (1) -> 2 > 1 is True
        assign_gt = {"A1": True, "B1": True, "C1": False}
        assert evaluator.evaluate(clue_overlap, [], assign_gt) is True
        # A1=F, B1=T, C1=T -> Left: 1, Right: 2 -> 1 > 2 is False
        assign_lt = {"A1": False, "B1": True, "C1": True}
        assert evaluator.evaluate(clue_overlap, [], assign_lt) is False

        # Missing key
        with pytest.raises(KeyError):
            evaluator.evaluate(clue_overlap, [], {"A1": True, "B1": True})

        # Over 8 cells rejected
        coords_9 = [f"A{i}" for i in range(1, 10)]
        clue_bad_size = {"type": "COMPARE_COUNT", "params": {
            "region_1": {"region_type": "EXPLICIT", "region_value": coords_9},
            "op": "<",
            "region_2": {"region_type": "EXPLICIT", "region_value": []}
        }}
        with pytest.raises(ValueError, match="maximum is 8"):
            evaluator.evaluate(clue_bad_size, [], {c: True for c in coords_9})

    def test_parity_and_compare_count_with_grid_regions(self, evaluator: DirectSemanticEvaluator) -> None:
        """Kiểm tra DirectSemanticEvaluator trên các loại vùng ROW, COL, NEIGHBORS trên bàn 3x3 hoàn chỉnh."""
        # Gán đầy đủ bàn 3x3
        assign_3x3 = {f"{c}{r}": False for c in "ABC" for r in range(1, 4)}
        assign_3x3["A1"] = True
        assign_3x3["B1"] = True  # Hàng 1 có 2 Criminal -> EVEN=True, ODD=False

        # 1. PARITY trên ROW 1
        clue_row_even = {"type": "PARITY", "params": {"region_type": "ROW", "region_value": 1, "parity": "EVEN"}}
        clue_row_odd = {"type": "PARITY", "params": {"region_type": "ROW", "region_value": 1, "parity": "ODD"}}
        assert evaluator.evaluate(clue_row_even, [], assign_3x3) is True
        assert evaluator.evaluate(clue_row_odd, [], assign_3x3) is False

        # 2. PARITY trên COL A (chỉ A1=True -> ODD=True)
        clue_col_odd = {"type": "PARITY", "params": {"region_type": "COL", "region_value": "A", "parity": "ODD"}}
        assert evaluator.evaluate(clue_col_odd, [], assign_3x3) is True

        # 3. PARITY trên NEIGHBORS B2 (gồm A1..C3 trừ B2: A1, B1 đều True -> 2 criminals -> EVEN=True)
        clue_neighbors_even = {"type": "PARITY", "params": {"region_type": "NEIGHBORS", "region_value": "B2", "parity": "EVEN"}}
        assert evaluator.evaluate(clue_neighbors_even, [], assign_3x3) is True

        # 4. COMPARE_COUNT giữa ROW 1 và ROW 2 (ROW 1 có 2, ROW 2 có 0 -> ROW 1 > ROW 2)
        clue_cmp_row = {
            "type": "COMPARE_COUNT",
            "params": {
                "region_1": {"region_type": "ROW", "region_value": 1},
                "op": ">",
                "region_2": {"region_type": "ROW", "region_value": 2},
            }
        }
        assert evaluator.evaluate(clue_cmp_row, [], assign_3x3) is True

    def test_semantic_evaluator_validation_edge_cases(self, evaluator: DirectSemanticEvaluator) -> None:
        assign = {"A1": True, "B1": False, "C1": True}

        # 1. SAME/DIFFERENT normalized duplicate targets
        with pytest.raises(ValueError, match="targets must be distinct"):
            evaluator.evaluate({"type": "SAME", "params": {"targets": ["A1", "a1"]}}, [], assign)
        with pytest.raises(ValueError, match="targets must be distinct"):
            evaluator.evaluate({"type": "DIFFERENT", "params": {"targets": ["B1", "B1"]}}, [], assign)

        # 2. EXACTLY/AT_LEAST/AT_MOST: boolean count rejection
        with pytest.raises(ValueError, match="requires integer 'count'"):
            evaluator.evaluate({"type": "EXACTLY", "params": {"targets": ["A1", "B1"], "count": True}}, [], assign)

        # 3. EXACTLY/AT_LEAST/AT_MOST: count out of bounds
        with pytest.raises(ValueError, match="out of valid range"):
            evaluator.evaluate({"type": "EXACTLY", "params": {"targets": ["A1", "B1"], "count": -1}}, [], assign)
        with pytest.raises(ValueError, match="out of valid range"):
            evaluator.evaluate({"type": "AT_LEAST", "params": {"targets": ["A1", "B1"], "count": 3}}, [], assign)

        # 4. EXACTLY/AT_LEAST/AT_MOST: duplicate cells in region
        with pytest.raises(ValueError, match="duplicate"):
            evaluator.evaluate({"type": "AT_MOST", "params": {"targets": ["A1", "A1"], "count": 1}}, [], assign)

        # 5. EXACTLY/AT_LEAST/AT_MOST: fallback to resolve_region
        clue_row = {"type": "EXACTLY", "params": {"region_type": "ROW", "region_value": 1, "count": 2}}
        assert evaluator.evaluate(clue_row, [], assign) is True

        # 6. PARITY: duplicate cells when passing region_cells
        with pytest.raises(ValueError, match="duplicate"):
            evaluator.evaluate({"type": "PARITY", "params": {"parity": "EVEN"}}, ["A1", "A1"], assign)

    def test_compound_evaluation(self, evaluator: DirectSemanticEvaluator) -> None:
        assign = {"A1": True, "B1": False, "C1": True, "A2": False}
        fact_a1_c = {"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}}
        fact_b1_c = {"type": "FACT", "params": {"target": "B1", "status": "CRIMINAL"}}

        assert evaluator.evaluate({"type": "COMPOUND", "params": {"op": "AND", "clues": [fact_a1_c, fact_b1_c]}}, [], assign) is False
        assert evaluator.evaluate({"type": "COMPOUND", "params": {"op": "OR", "clues": [fact_a1_c, fact_b1_c]}}, [], assign) is True
        assert evaluator.evaluate({"type": "COMPOUND", "params": {"op": "NOT", "clues": [fact_b1_c]}}, [], assign) is True
        assert evaluator.evaluate({"type": "COMPOUND", "params": {"op": "IMPLIES", "clues": [fact_a1_c, fact_b1_c]}}, [], assign) is False
        assert evaluator.evaluate({"type": "COMPOUND", "params": {"op": "IMPLIES", "clues": [fact_b1_c, fact_a1_c]}}, [], assign) is True
        assert evaluator.evaluate({"type": "COMPOUND", "params": {"op": "XOR", "clues": [fact_a1_c, fact_b1_c]}}, [], assign) is True
        assert evaluator.evaluate({"type": "COMPOUND", "params": {"op": "IFF", "clues": [fact_a1_c, fact_b1_c]}}, [], assign) is False

        with pytest.raises(ValueError, match="maximum is 8"):
            coords_9 = [f"A{i}" for i in range(1, 6)] + [f"B{i}" for i in range(1, 5)]
            evaluator.evaluate(
                {"type": "COMPOUND", "params": {"op": "NOT", "clues": [
                    {"type": "EXACTLY", "params": {"count": 1, "region_type": "EXPLICIT", "region_value": coords_9}}
                ]}},
                [],
                {c: False for c in coords_9},
            )

        # 7. EXACTLY fallback must NOT enforce 8-cell extension cap on core clues
        assign_4x4 = {f"{col}{row}": False for row in range(1, 5) for col in "ABCD"}
        coords_9 = [f"{col}{row}" for row in range(1, 4) for col in "ABC"]
        clue_9 = {"type": "EXACTLY", "params": {"region_type": "EXPLICIT", "region_value": coords_9, "count": 0}}
        assert evaluator.evaluate(clue_9, [], assign_4x4) is True

        # 8. Empty region without targets/region_type/region_value
        with pytest.raises(ValueError, match="requires non-empty region_cells"):
            evaluator.evaluate({"type": "EXACTLY", "params": {"count": 1}}, [], assign)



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


class TestResolveRegion:
    """Kiểm thử bộ phân giải tọa độ vùng tự lập (src/logic/coords.py)."""

    def test_resolve_row(self) -> None:
        from src.logic.coords import resolve_region
        assert resolve_region(3, {"region_type": "ROW", "region_value": 1}) == ["A1", "B1", "C1"]
        assert resolve_region(3, {"region_type": "ROW", "region_value": 3}) == ["A3", "B3", "C3"]
        with pytest.raises(ValueError, match="Invalid row"):
            resolve_region(3, {"region_type": "ROW", "region_value": 0})
        with pytest.raises(ValueError, match="Invalid row"):
            resolve_region(3, {"region_type": "ROW", "region_value": 4})

    def test_resolve_col(self) -> None:
        from src.logic.coords import resolve_region
        assert resolve_region(3, {"region_type": "COL", "region_value": "B"}) == ["B1", "B2", "B3"]
        with pytest.raises(ValueError, match="Invalid column"):
            resolve_region(3, {"region_type": "COL", "region_value": "D"})
        with pytest.raises(ValueError, match="Invalid column"):
            resolve_region(3, {"region_type": "COL", "region_value": 1})

    def test_resolve_neighbors(self) -> None:
        from src.logic.coords import resolve_region
        # Center cell has 8 neighbors on 3x3
        center = resolve_region(3, {"region_type": "NEIGHBORS", "region_value": "B2"})
        assert len(center) == 8
        assert "B2" not in center
        # Corner cell has 3 neighbors
        corner = resolve_region(3, {"region_type": "NEIGHBORS", "region_value": "A1"})
        assert set(corner) == {"B1", "A2", "B2"}
        # Edge cell has 5 neighbors
        edge = resolve_region(3, {"region_type": "NEIGHBORS", "region_value": "B1"})
        assert set(edge) == {"A1", "C1", "A2", "B2", "C2"}

    def test_resolve_explicit(self) -> None:
        from src.logic.coords import resolve_region
        assert resolve_region(3, {"region_type": "EXPLICIT", "region_value": ["A1", "C3"]}) == ["A1", "C3"]
        assert resolve_region(3, {"region_type": "EXPLICIT", "region_value": []}, allow_empty=True) == []
        with pytest.raises(ValueError, match="must not be empty"):
            resolve_region(3, {"region_type": "EXPLICIT", "region_value": []}, allow_empty=False)
        with pytest.raises(ValueError, match="duplicate"):
            resolve_region(3, {"region_type": "EXPLICIT", "region_value": ["A1", "A1"]})
        with pytest.raises(ValueError, match="Invalid coordinate"):
            resolve_region(3, {"region_type": "EXPLICIT", "region_value": ["Z9"]})

    def test_enforce_max_cells(self) -> None:
        from src.logic.coords import resolve_region
        coords_8 = [f"A{i}" for i in range(1, 6)] + [f"B{i}" for i in range(1, 4)]
        assert len(coords_8) == 8
        assert len(resolve_region(5, {"region_type": "EXPLICIT", "region_value": coords_8}, max_cells=8)) == 8
        coords_9 = coords_8 + ["B4"]
        with pytest.raises(ValueError, match="maximum is 8"):
            resolve_region(5, {"region_type": "EXPLICIT", "region_value": coords_9}, max_cells=8)
        with pytest.raises(ValueError, match="Board size must be >= 1"):
            resolve_region(0, {"region_type": "EXPLICIT", "region_value": []})


class TestCrossValidationExtensions:
    """Kiểm chứng chéo vét cạn bảng chân trị giữa CNF Encoder (qua DPLL) và DirectSemanticEvaluator."""

    @pytest.mark.parametrize("parity", ["EVEN", "ODD"])
    @pytest.mark.parametrize("m", list(range(1, 9)))
    def test_parity_exhaustive_truth_table(self, parity: str, m: int) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        evaluator = DirectSemanticEvaluator()
        solver = DPLLSolver()

        all_coords = [vm.get_coord(i) for i in range(1, 10)]
        region = all_coords[:m]
        clue = {"type": "PARITY", "params": {"region_type": "EXPLICIT", "region_value": region, "parity": parity}}
        clauses = encoder.encode_clue(clue, region)
        total_vars = vm.primary_vars + vm.stats()["aux_vars"]

        for bits in itertools.product([False, True], repeat=m):
            assign = dict(zip(region, bits))
            expected = evaluator.evaluate(clue, region, assign)
            assumptions = [[vm.get_var(c) if assign[c] else -vm.get_var(c)] for c in region]
            result = solver.solve(clauses + assumptions, total_vars)
            assert (result.status == "SAT") == expected, f"Mismatch on {assign} for {parity}"

    @pytest.mark.parametrize("op", ["<", ">", "="])
    def test_compare_count_exhaustive_overlapping(self, op: str) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        evaluator = DirectSemanticEvaluator()
        solver = DPLLSolver()

        # Overlapping: B1 is in both regions
        left = ["A1", "B1"]
        right = ["B1", "C1"]
        clue = {
            "type": "COMPARE_COUNT",
            "params": {
                "region_1": {"region_type": "EXPLICIT", "region_value": left},
                "op": op,
                "region_2": {"region_type": "EXPLICIT", "region_value": right},
            }
        }
        clauses = encoder.encode_clue(clue, [])
        total_vars = vm.primary_vars + vm.stats()["aux_vars"]
        all_cells = ["A1", "B1", "C1"]

        for bits in itertools.product([False, True], repeat=len(all_cells)):
            assign = dict(zip(all_cells, bits))
            expected = evaluator.evaluate(clue, [], assign)
            assumptions = [[vm.get_var(c) if assign[c] else -vm.get_var(c)] for c in all_cells]
            result = solver.solve(clauses + assumptions, total_vars)
            assert (result.status == "SAT") == expected, f"Mismatch on {assign} for op '{op}'"

    @pytest.mark.parametrize("op", ["AND", "OR", "XOR", "IMPLIES", "IFF"])
    def test_compound_binary_exhaustive_truth_table(self, op: str) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        evaluator = DirectSemanticEvaluator()
        solver = DPLLSolver()

        sub_left = {
            "type": "EXACTLY",
            "params": {"count": 1, "region_type": "EXPLICIT", "region_value": ["A1", "B1"]},
        }
        sub_right = {
            "type": "PARITY",
            "params": {"region_type": "EXPLICIT", "region_value": ["B1", "C1"], "parity": "ODD"},
        }
        clue = {"type": "COMPOUND", "params": {"op": op, "clues": [sub_left, sub_right]}}
        clauses = encoder.encode_clue(clue, [])
        total_vars = vm.primary_vars + vm.stats()["aux_vars"]
        cells = ["A1", "B1", "C1"]

        for bits in itertools.product([False, True], repeat=len(cells)):
            assign = dict(zip(cells, bits))
            expected = evaluator.evaluate(clue, [], assign)
            assumptions = [[vm.get_var(c) if assign[c] else -vm.get_var(c)] for c in cells]
            result = solver.solve(clauses + assumptions, total_vars)
            assert (result.status == "SAT") == expected, f"Mismatch on {assign} for op '{op}'"

    def test_compound_nested_and_nary_exhaustive_truth_table(self) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        evaluator = DirectSemanticEvaluator()
        solver = DPLLSolver()

        clue = {
            "type": "COMPOUND",
            "params": {
                "op": "OR",
                "clues": [
                    {
                        "type": "COMPOUND",
                        "params": {
                            "op": "NOT",
                            "clues": [{"type": "SAME", "params": {"targets": ["A1", "B1"]}}],
                        },
                    },
                    {
                        "type": "COMPARE_COUNT",
                        "params": {
                            "region_1": {"region_type": "EXPLICIT", "region_value": ["B1", "C1"]},
                            "op": "=",
                            "region_2": {"region_type": "EXPLICIT", "region_value": ["A2"]},
                        },
                    },
                    {"type": "AT_LEAST", "params": {"count": 1, "region_type": "EXPLICIT", "region_value": ["A1", "A2"]}},
                ],
            },
        }
        clauses = encoder.encode_clue(clue, [])
        total_vars = vm.primary_vars + vm.stats()["aux_vars"]
        cells = ["A1", "B1", "C1", "A2"]

        for bits in itertools.product([False, True], repeat=len(cells)):
            assign = dict(zip(cells, bits))
            expected = evaluator.evaluate(clue, [], assign)
            assumptions = [[vm.get_var(c) if assign[c] else -vm.get_var(c)] for c in cells]
            result = solver.solve(clauses + assumptions, total_vars)
            assert (result.status == "SAT") == expected, f"Mismatch on nested COMPOUND for {assign}"

    @pytest.mark.parametrize("op", ["<", ">", "="])
    def test_compare_count_exhaustive_disjoint(self, op: str) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        evaluator = DirectSemanticEvaluator()
        solver = DPLLSolver()

        left = ["A1", "A2"]
        right = ["B1", "B2"]
        clue = {
            "type": "COMPARE_COUNT",
            "params": {
                "region_1": {"region_type": "EXPLICIT", "region_value": left},
                "op": op,
                "region_2": {"region_type": "EXPLICIT", "region_value": right},
            }
        }
        clauses = encoder.encode_clue(clue, [])
        total_vars = vm.primary_vars + vm.stats()["aux_vars"]
        all_cells = ["A1", "A2", "B1", "B2"]

        for bits in itertools.product([False, True], repeat=len(all_cells)):
            assign = dict(zip(all_cells, bits))
            expected = evaluator.evaluate(clue, [], assign)
            assumptions = [[vm.get_var(c) if assign[c] else -vm.get_var(c)] for c in all_cells]
            result = solver.solve(clauses + assumptions, total_vars)
            assert (result.status == "SAT") == expected, f"Mismatch on {assign} for op '{op}'"

    @pytest.mark.parametrize("op", ["AND", "OR", "XOR", "IMPLIES", "IFF"])
    def test_compound_binary_exhaustive_truth_table(self, op: str) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        evaluator = DirectSemanticEvaluator()
        solver = DPLLSolver()

        sub_left = {
            "type": "EXACTLY",
            "params": {"count": 1, "region_type": "EXPLICIT", "region_value": ["A1", "B1"]},
        }
        sub_right = {
            "type": "PARITY",
            "params": {"region_type": "EXPLICIT", "region_value": ["B1", "C1"], "parity": "ODD"},
        }
        clue = {"type": "COMPOUND", "params": {"op": op, "clues": [sub_left, sub_right]}}
        clauses = encoder.encode_clue(clue, [])
        total_vars = vm.primary_vars + vm.stats()["aux_vars"]
        cells = ["A1", "B1", "C1"]

        for bits in itertools.product([False, True], repeat=len(cells)):
            assign = dict(zip(cells, bits))
            expected = evaluator.evaluate(clue, [], assign)
            assumptions = [[vm.get_var(c) if assign[c] else -vm.get_var(c)] for c in cells]
            result = solver.solve(clauses + assumptions, total_vars)
            assert (result.status == "SAT") == expected, f"Mismatch on {assign} for op '{op}'"

    def test_compound_nested_and_nary_exhaustive_truth_table(self) -> None:
        from src.solver.dpll import DPLLSolver
        vm = VarManager(3)
        encoder = CNFEncoder(vm)
        evaluator = DirectSemanticEvaluator()
        solver = DPLLSolver()

        clue = {
            "type": "COMPOUND",
            "params": {
                "op": "OR",
                "clues": [
                    {
                        "type": "COMPOUND",
                        "params": {
                            "op": "NOT",
                            "clues": [{"type": "SAME", "params": {"targets": ["A1", "B1"]}}],
                        },
                    },
                    {
                        "type": "COMPARE_COUNT",
                        "params": {
                            "region_1": {"region_type": "EXPLICIT", "region_value": ["B1", "C1"]},
                            "op": "=",
                            "region_2": {"region_type": "EXPLICIT", "region_value": ["A2"]},
                        },
                    },
                    {"type": "AT_LEAST", "params": {"count": 1, "region_type": "EXPLICIT", "region_value": ["A1", "A2"]}},
                ],
            },
        }
        clauses = encoder.encode_clue(clue, [])
        total_vars = vm.primary_vars + vm.stats()["aux_vars"]
        cells = ["A1", "B1", "C1", "A2"]

        for bits in itertools.product([False, True], repeat=len(cells)):
            assign = dict(zip(cells, bits))
            expected = evaluator.evaluate(clue, [], assign)
            assumptions = [[vm.get_var(c) if assign[c] else -vm.get_var(c)] for c in cells]
            result = solver.solve(clauses + assumptions, total_vars)
            assert (result.status == "SAT") == expected, f"Mismatch on nested COMPOUND for {assign}"


