"""End-to-end deductions through public engine state and real CNF/DPLL."""

import json
from pathlib import Path

import pytest

from src.agent.gui_backend import AgentBackend
from src.agent.logic_agent import LogicAgent
from src.engine.board import Board
from src.engine.game_engine import GameEngine


PUZZLE = Path(__file__).resolve().parents[1] / "data/puzzles/3x3/puzzle_3x3_01.json"


def make_agent() -> LogicAgent:
    return LogicAgent(GameEngine(Board.from_json(PUZZLE)))


def test_no_guess_solution_and_trace() -> None:
    agent = make_agent()
    assert agent.check_entailment("A2") == "CRIMINAL"
    assert agent.hint() == {"status": "PROVABLE", "coord": "A2", "verdict": "CRIMINAL",
                            "support": ["clue_A1"]}
    first = agent.step()
    assert first["status"] == "PROVED"
    assert len(first["trace"]["queries"]) > 2
    assert first["trace"]["queries"][-1]["status"] == "UNSAT"
    assert first["trace"]["queries"][-1]["assumption"] == "A2=INNOCENT"
    assert first["trace"]["revealed_clue"]["id"] == "clue_A2"
    assert agent.solve_all()["status"] == "SOLVED"
    assert agent.engine.is_solved()
    assert len(agent.trace.steps) == 8
    assert json.loads(agent.trace.to_json())["steps"][0]["coord"] == "A2"
    assert "A2 → CRIMINAL" in agent.trace.to_text()
    agent.restart()
    assert agent.trace.steps == []
    assert not agent.engine.is_solved()


def test_ambiguous_and_inconsistent_public_knowledge() -> None:
    agent = make_agent()
    public = agent.engine.get_public_state()
    # Remove the initial clue from the public snapshot only; the agent has no secret access.
    public["cells"][0]["clue"] = {"id": "neutral", "type": "AT_LEAST",
                                     "params": {"region_type": "ROW", "region_value": 1, "count": 0},
                                     "description": "No constraint"}
    agent.engine.get_public_state = lambda: public
    assert agent.check_entailment("A2") == "UNKNOWN"
    assert agent.hint()["status"] == "AMBIGUOUS"
    public["cells"][0]["clue"] = {"id": "conflict", "type": "FACT",
                                     "params": {"target": "A1", "status": "CRIMINAL"},
                                     "description": "Contradiction"}
    assert agent.check_entailment("A2") == "INCONSISTENT"
    with pytest.raises(ValueError, match="INCONSISTENT"):
        agent.step()


def test_uniqueness_audits_only_explicit_full_clues() -> None:
    agent = make_agent()
    data = json.loads(PUZZLE.read_text(encoding="utf-8"))
    clues = [cell["clue"] for cell in data["cells"]]
    assert agent.check_uniqueness(clues) == "UNIQUE"
    assert agent.check_uniqueness([]) == "AMBIGUOUS"
    with pytest.raises(ValueError, match="Full clue list"):
        agent.check_uniqueness()


def test_puzzle_evaluation_reports_multi_clue_steps_without_changing_game() -> None:
    path = PUZZLE.with_name("puzzle_3x3_02.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    agent = LogicAgent(GameEngine(Board(data)))
    before = agent.engine.get_public_state()
    report = agent.evaluate_puzzle([cell["clue"] for cell in data["cells"]])
    assert report["status"] == "SOLVED"
    assert report["uniqueness"] == "UNIQUE"
    assert report["multi_clue_steps"] > 0
    assert all(not step["single_clue_proofs"] for step in report["steps"]
               if step["requires_multiple_clues"])
    assert agent.engine.get_public_state() == before


def test_gui_adapter_proves_before_reveal() -> None:
    backend = AgentBackend(PUZZLE)
    before = backend.get_public_state()
    assert before.cells[1].clue is None
    assert backend.apply_verdict("A2", "innocent").outcome == "CONTRADICTED"
    assert backend.get_public_state() == before
    hint = backend.hint()
    assert hint.coord == "A2" and hint.support == ["clue_A1"]
    step = backend.auto_solve_step()
    assert step is not None and step.verdict == "criminal"
    assert backend.get_public_state().solved_count == before.solved_count + 1
    assert backend.restart() == before


def test_all_standard_puzzles_solve_without_guessing() -> None:
    root = PUZZLE.parents[1]
    for size in (3, 4, 5):
        for path in sorted((root / f"{size}x{size}").glob("*.json")):
            agent = LogicAgent(GameEngine(Board.from_json(path)))
            result = agent.solve_all()
            assert result["status"] == "SOLVED", path
            assert agent.engine.is_solved()
            assert len(agent.trace.steps) == len(result["steps"])


def test_extension_puzzles_load_through_real_gui_backend() -> None:
    root = PUZZLE.parents[1] / "extensions"
    paths = sorted(root.glob("*.json"))
    assert len(paths) == 10
    for path in paths:
        backend = AgentBackend(path)
        state = backend.get_public_state()
        assert state.revealed_clues
        for clue in state.revealed_clues:
            if clue.type == "COMPARE_COUNT":
                assert len(clue.regions) == 2
                assert set(clue.region) == set(clue.regions[0]) | set(clue.regions[1])
            else:
                assert len(clue.regions) == 1
        agent = backend.agent
        assert agent is not None
        assert agent.solve_all()["status"] == "SOLVED"
        puzzle = json.loads(path.read_text(encoding="utf-8"))
        clues = [cell["clue"] for cell in puzzle["cells"]]
        assert agent.check_uniqueness(clues) == "UNIQUE"


def test_compound_clues_support_nested_logic_and_gui_regions() -> None:
    path = PUZZLE.parents[1] / "extensions/puzzle_ext_compound_4x4_01.json"
    backend = AgentBackend(path)
    agent = backend.agent
    assert agent is not None
    assert agent.solve_all()["status"] == "SOLVED"
    compound = [clue for clue in backend.get_public_state().revealed_clues
                if clue.type == "COMPOUND"]
    assert compound and all(clue.region for clue in compound)


@pytest.mark.parametrize("extension_file, region_key", [
    ("puzzle_ext_parity_3x3_01.json", "region_value"),
    ("puzzle_ext_compare_3x3_01.json", "region_1"),
])
def test_board_rejects_extension_regions_over_eight_cells(
    extension_file: str, region_key: str,
) -> None:
    path = PUZZLE.parents[1] / "extensions" / extension_file
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    params = puzzle["cells"][0]["clue"]["params"]
    if region_key == "region_value":
        params[region_key] = [f"{chr(65 + col)}{row}" for row in range(1, 4) for col in range(3)]
    else:
        params[region_key] = {
            "region_type": "EXPLICIT",
            "region_value": [f"{chr(65 + col)}{row}" for row in range(1, 4) for col in range(3)],
        }
    with pytest.raises(ValueError, match="maximum is 8"):
        Board(puzzle)


def test_empty_extension_region_is_valid_but_odd_parity_is_inconsistent() -> None:
    path = PUZZLE.parents[1] / "extensions" / "puzzle_ext_parity_3x3_01.json"
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    clue = puzzle["cells"][0]["clue"]
    clue["params"]["region_value"] = []
    assert clue["params"]["parity"] == "ODD"
    agent = LogicAgent(GameEngine(Board(puzzle)))
    with pytest.raises(ValueError, match="INCONSISTENT"):
        agent.hint()
