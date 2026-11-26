"""Tests for the Phase 4/5 difficulty scorer and pure-Python 5-phase puzzle generator."""

from __future__ import annotations

import json
from pathlib import Path

from src.agent import LogicAgent
from src.engine import Board, GameEngine
from src.experiments.difficulty import clue_complexity, score_puzzle
from src.experiments.puzzle_generator import (
    format_clue_description,
    generate_hard_puzzle,
    prune_and_weaken_puzzle,
)
from tests.test_puzzle_schema import validate_single_puzzle

PUZZLES_DIR = Path(__file__).resolve().parent.parent / "data" / "puzzles"


def test_difficulty_scorer_distinguishes_easy_baseline_from_hard_puzzles() -> None:
    easy_doc = json.loads((PUZZLES_DIR / "3x3" / "puzzle_3x3_01.json").read_text(encoding="utf-8"))
    hard_4x4_doc = json.loads((PUZZLES_DIR / "4x4" / "puzzle_4x4_06.json").read_text(encoding="utf-8"))
    ext_4x4_doc = json.loads(
        (PUZZLES_DIR / "extensions" / "puzzle_ext_hard_4x4_01.json").read_text(encoding="utf-8")
    )

    easy_report = score_puzzle(easy_doc, path="3x3/puzzle_3x3_01.json")
    hard_report = score_puzzle(hard_4x4_doc, path="4x4/puzzle_4x4_06.json")
    ext_report = score_puzzle(ext_4x4_doc, path="extensions/puzzle_ext_hard_4x4_01.json")

    assert 0.0 <= easy_report.score <= 100.0
    assert easy_report.status == "SOLVED" and easy_report.uniqueness == "UNIQUE"
    assert easy_report.multi_clue_steps == 0
    assert easy_report.non_up_steps == 0
    assert easy_report.backtracks_default == 0

    for report in (hard_report, ext_report):
        assert 0.0 <= report.score <= 100.0
        assert report.status == "SOLVED" and report.uniqueness == "UNIQUE"
        assert report.score > easy_report.score
        assert report.tier in ("Hard", "Expert")
        assert report.multi_clue_steps > 0
        assert report.non_up_steps > 0
        assert report.backtracks_default > 0
        assert len(report.hint_sequence) == report.hidden_cells


def test_clue_complexity_monotonicity() -> None:
    fact = {"type": "FACT", "params": {"target": "A1", "status": "CRIMINAL"}}
    trivial_count = {"type": "EXACTLY", "params": {"count": 0, "region_type": "ROW", "region_value": 1}}
    neighbors_count = {"type": "EXACTLY", "params": {"count": 2, "region_type": "NEIGHBORS", "region_value": "B2"}}
    parity = {"type": "PARITY", "params": {"region_type": "ROW", "region_value": 1, "parity": "ODD"}}
    compare = {
        "type": "COMPARE_COUNT",
        "params": {
            "region_1": {"region_type": "ROW", "region_value": 1},
            "op": ">",
            "region_2": {"region_type": "COL", "region_value": "B"},
        },
    }
    compound = {
        "type": "COMPOUND",
        "params": {
            "op": "IMPLIES",
            "clues": [fact, neighbors_count],
        },
    }

    assert clue_complexity(fact, 4) < clue_complexity(trivial_count, 4)
    assert clue_complexity(trivial_count, 4) < clue_complexity(neighbors_count, 4)
    assert clue_complexity(trivial_count, 4) < clue_complexity(parity, 4)
    assert clue_complexity(trivial_count, 4) < clue_complexity(compare, 4)
    assert clue_complexity(neighbors_count, 4) < clue_complexity(compound, 4)


def test_difficulty_scorer_supports_compound_puzzles() -> None:
    doc3 = json.loads((PUZZLES_DIR / "extensions" / "puzzle_ext_compound_3x3_01.json").read_text(encoding="utf-8"))
    rep3 = score_puzzle(doc3, path="extensions/puzzle_ext_compound_3x3_01.json")
    assert rep3.status == "SOLVED" and rep3.uniqueness == "UNIQUE"
    assert rep3.clue_counts.get("COMPOUND", 0) >= 1
    assert rep3.score >= 70.0 and rep3.tier in ("Hard", "Expert")
    assert rep3.multi_clue_steps > 0 and rep3.non_up_steps > 0 and rep3.backtracks_default > 0
    assert 0.0 < rep3.essential_clue_ratio <= 1.0 and rep3.max_dep_depth >= 1

    doc4 = json.loads((PUZZLES_DIR / "extensions" / "puzzle_ext_compound_4x4_01.json").read_text(encoding="utf-8"))
    rep4 = score_puzzle(doc4, path="extensions/puzzle_ext_compound_4x4_01.json")
    assert rep4.status == "SOLVED" and rep4.uniqueness == "UNIQUE"
    assert rep4.clue_counts.get("COMPOUND", 0) >= 1
    assert rep4.score >= 75.0 and rep4.tier == "Expert"
    assert rep4.multi_clue_steps > 0 and rep4.deep_clue_steps > 0
    assert rep4.non_up_steps > 0 and rep4.backtracks_default > 0
    assert 0.0 < rep4.essential_clue_ratio <= 1.0 and rep4.max_dep_depth >= 2


def test_prune_and_weaken_preserves_validity_and_detective_style() -> None:
    doc = json.loads((PUZZLES_DIR / "3x3" / "puzzle_3x3_04.json").read_text(encoding="utf-8"))
    pruned, rep = prune_and_weaken_puzzle(doc, allow_extensions=False, max_runtime_ms=500.0)
    validate_single_puzzle(pruned, Path("pruned_3x3.json"))
    assert rep.status == "SOLVED" and rep.uniqueness == "UNIQUE"
    assert rep.score >= 65.0

    text = format_clue_description("FACT", {"target": "A1", "status": "CRIMINAL"}, style="detective")
    assert "A1" in text and len(text) > 10


def test_pure_python_generator_produces_valid_unique_hard_3x3_puzzle() -> None:
    doc, report, used_seed = generate_hard_puzzle(
        puzzle_id="test_gen_3x3",
        size=3,
        allow_extensions=False,
        require_full_coverage=False,
        min_score=55.0,
        min_multi_clue_ratio=0.40,
        min_backtracks_default=5,
        max_runtime_ms=500.0,
        seed_start=1000,
        max_attempts=30,
    )
    assert used_seed >= 1000
    validate_single_puzzle(doc, Path("test_gen_3x3.json"))

    board = Board(doc)
    agent = LogicAgent(GameEngine(board))
    assert agent.check_uniqueness([c["clue"] for c in doc["cells"]]) == "UNIQUE"
    result = agent.solve_all()
    assert result["status"] == "SOLVED"
    assert report.score >= 55.0
    assert report.multi_clue_steps >= 3
    assert report.backtracks_default >= 5
