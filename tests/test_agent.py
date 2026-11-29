"""End-to-end deductions through public engine state and real CNF/DPLL."""

import json
from pathlib import Path

import pytest

from src.agent.gui_backend import AgentBackend
from src.agent.logic_agent import LogicAgent
from src.engine.board import Board
from src.engine.game_engine import GameEngine
from src.solver.dpll import DPLLSolver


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


def test_agent_solver_injection_and_edge_case_fixtures() -> None:
    custom_solver = DPLLSolver()
    agent = LogicAgent(GameEngine(Board.from_json(PUZZLE)), solver=custom_solver)
    assert agent.solver is custom_solver

    edge_dir = PUZZLE.parents[1] / "edge_cases"
    ambiguous_board = Board.from_json(edge_dir / "puzzle_edge_ambiguous.json")
    ambiguous_data = json.loads((edge_dir / "puzzle_edge_ambiguous.json").read_text(encoding="utf-8"))
    ambiguous_agent = LogicAgent(GameEngine(ambiguous_board))
    assert ambiguous_agent.hint()["status"] == "AMBIGUOUS"
    assert ambiguous_agent.check_uniqueness([c["clue"] for c in ambiguous_data["cells"]]) == "AMBIGUOUS"

    inconsistent_board = Board.from_json(edge_dir / "puzzle_edge_inconsistent.json")
    inconsistent_data = json.loads((edge_dir / "puzzle_edge_inconsistent.json").read_text(encoding="utf-8"))
    inconsistent_agent = LogicAgent(GameEngine(inconsistent_board))
    assert inconsistent_agent.check_uniqueness([c["clue"] for c in inconsistent_data["cells"]]) == "INCONSISTENT"


def test_uniqueness_audits_only_explicit_full_clues() -> None:
    agent = make_agent()
    data = json.loads(PUZZLE.read_text(encoding="utf-8"))
    clues = [cell["clue"] for cell in data["cells"]]
    assert agent.check_uniqueness(clues) == "UNIQUE"
    assert agent.check_uniqueness([]) == "AMBIGUOUS"
    with pytest.raises(ValueError, match="Full clue list"):
        agent.check_uniqueness()


def test_puzzle_evaluation_reports_multi_clue_steps_without_changing_game() -> None:
    path = PUZZLE.with_name("puzzle_3x3_04.json")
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
    assert len(paths) >= 3
    for path in paths:
        puzzle = json.loads(path.read_text(encoding="utf-8"))
        clues = [cell["clue"] for cell in puzzle["cells"]]
        backend = AgentBackend(path)
        state = backend.get_public_state()
        assert state.revealed_clues
        for clue in state.revealed_clues:
            if clue.type == "COMPARE_COUNT":
                assert len(clue.regions) == 2
                assert set(clue.region) == set(clue.regions[0]) | set(clue.regions[1])
            elif clue.type == "COMPOUND":
                assert len(clue.regions) == len(clue.params["clues"])
                assert set(clue.region) == set().union(*clue.regions)
            else:
                assert len(clue.regions) == 1
        agent = backend.agent
        assert agent is not None
        assert agent.solve_all()["status"] == "SOLVED"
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


def test_inconsistent_compound_clue_detected_by_agent() -> None:
    path = PUZZLE.parents[1] / "extensions" / "puzzle_ext_compound_3x3_01.json"
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    puzzle["cells"][0]["clue"]["params"] = {
        "op": "NOT",
        "clues": [{"type": "PARITY", "params": {"region_type": "EXPLICIT", "region_value": [], "parity": "EVEN"}}],
    }
    agent = LogicAgent(GameEngine(Board(puzzle)))
    assert agent.check_entailment("B1") == "INCONSISTENT"
    with pytest.raises(ValueError, match="INCONSISTENT"):
        agent.hint()


@pytest.mark.parametrize("coord", ["A2", "B1"], ids=["first-reveal", "last-reveal"])
@pytest.mark.parametrize("manual", [False, True], ids=["auto", "manual"])
def test_gui_adapter_preserves_reveal_on_inconsistency(tmp_path: Path, coord: str, manual: bool) -> None:
    data = json.loads(PUZZLE.read_text(encoding="utf-8"))
    cell = next(cell for cell in data["cells"] if cell["coord"] == coord)
    opposite = "INNOCENT" if cell["secret_role"] == "CRIMINAL" else "CRIMINAL"
    cell["clue"].update(type="FACT", params={"target": coord, "status": opposite},
                        description=f"{coord} is {opposite}.")
    path = tmp_path / "contradiction.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    backend = AgentBackend(path)
    initial = backend.get_public_state()
    while True:
        hint = backend.hint()
        assert hint.coord is not None
        if hint.coord == coord:
            break
        assert backend.auto_solve_step() is not None
        assert backend.get_public_state().terminal is None

    if manual:
        result = backend.apply_verdict(coord, cell["secret_role"].lower())
        assert result.outcome == "INCONSISTENT"
    else:
        result = backend.auto_solve_step()
        assert result is not None
    assert result.coord == coord
    assert result.newly_revealed is not None
    assert result.newly_revealed.id == cell["clue"]["id"]

    state = backend.get_public_state()
    assert state.terminal == "INCONSISTENT"
    assert (state.solved_count == state.total) == (coord == "B1")
    revealed = next(cell for cell in state.cells if cell.coord == coord)
    assert revealed.clue == result.newly_revealed
    assert revealed.status == cell["secret_role"].lower()
    assert backend.auto_solve_step() is None
    assert backend.hint().reason == "INCONSISTENT"
    assert backend.get_public_state() == state

    if not manual:
        assert backend.restart() == initial
    backend.load(PUZZLE)
    assert backend.get_public_state() == initial
    for _ in range(initial.total - initial.solved_count):
        assert backend.auto_solve_step() is not None
    assert backend.get_public_state().terminal == "SOLVED"


def test_gui_adapter_preserves_generated_faces_without_revealing_private_data(tmp_path: Path) -> None:
    from src.gui.mock.puzzle_factory import generate

    data = generate(3, 42, "easy").to_dict()
    path = tmp_path / "generated.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    backend = AgentBackend(path)
    state = backend.get_public_state()
    expected_faces = {cell["coord"]: cell["face"] for cell in data["cells"]}
    assert expected_faces["A1"] == "face_02"
    assert {cell.coord: cell.face_id for cell in state.cells} == expected_faces

    assert backend.agent is not None
    engine_snapshot = backend.agent.engine.get_public_state()
    assert all("secret_role" not in cell for cell in engine_snapshot["cells"])
    hidden = [cell for cell in engine_snapshot["cells"] if not cell["is_revealed"]]
    assert hidden
    assert all(cell["clue"] is None and cell["verdict"] is None for cell in hidden)
    assert all(cell["face"] == expected_faces[cell["coord"]] for cell in hidden)
    assert all(cell.clue is None and not cell.support for cell in state.cells if cell.status == "hidden")

    assert backend.auto_solve_step() is not None
    assert backend.restart() == state
    assert backend.load(PUZZLE).cells[0].face_id == "face_01"


@pytest.mark.parametrize("size", [3, 4, 5])
@pytest.mark.parametrize(("level", "percent", "minimum_multi"), [
    ("easy", 30, .08), ("medium", 60, .20), ("hard", 100, .32),
])
def test_generated_difficulty_and_seeded_reveals(size, level, percent, minimum_multi, tmp_path):
    from src.gui.mock.puzzle_factory import generate

    openings = set()
    for seed in (7, 42):
        puzzle = generate(size, seed, level)
        data = puzzle.to_dict()
        assert generate(size, seed, level).to_dict() == data
        openings.add(tuple(sorted(puzzle.initially_revealed)))
        clues = [c["clue"] for c in data["cells"]]
        assert sum(c["type"] == "COMPOUND" for c in clues) == (size * size * percent + 50) // 100
        path = tmp_path / "generated.json"
        path.write_text(json.dumps(data))
        backend = AgentBackend(path)
        report = backend.agent.evaluate_puzzle(clues)
        assert (report["status"], report["uniqueness"]) == ("SOLVED", "UNIQUE")
        assert report["multi_clue_ratio"] >= minimum_multi
        hidden = [cell["coord"] for cell in data["cells"] if not cell["is_revealed_initially"]]
        assert [step["coord"] for step in report["steps"]] != hidden
        assert backend.auto_solve_step().coord == report["steps"][0]["coord"]
    assert len(openings) == 2
