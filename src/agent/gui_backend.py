"""Adapter from the real engine/agent to the GUI's six-operation protocol."""

from __future__ import annotations

from pathlib import Path

from src.engine.board import Board
from src.engine.game_engine import GameEngine
from src.gui.core.models import CellView, ClueView, HintResult, PublicState, StepResult, Verdict, VerdictResult
from src.logic.coords import extract_clue_cells, extract_clue_region_groups, resolve_region

from .logic_agent import LogicAgent


class AgentBackend:
    def __init__(self, path: str | Path | None = None) -> None:
        self.agent: LogicAgent | None = None
        self._support: dict[str, list[str]] = {}
        self._inconsistent = False
        if path is not None:
            self.load(path)

    def _agent(self) -> LogicAgent:
        if self.agent is None:
            raise ValueError("No puzzle has been loaded")
        return self.agent

    @staticmethod
    def _clue(raw: dict, owner: str, size: int) -> ClueView:
        params = raw["params"]
        kind = raw["type"]
        if kind == "FACT":
            region = [params["target"]]
        elif kind in ("SAME", "DIFFERENT"):
            region = list(params["targets"])
        elif kind == "COMPARE_COUNT":
            regions = [resolve_region(size, params[key], allow_empty=True)
                       for key in ("region_1", "region_2")]
            order = {f"{chr(65 + col)}{row}": (row, col)
                     for row in range(1, size + 1) for col in range(size)}
            region = sorted(set(regions[0]) | set(regions[1]), key=order.__getitem__)
            return ClueView(raw["id"], owner, kind, raw["description"], region,
                            dict(params), regions)
        elif kind == "COMPOUND":
            regions = extract_clue_region_groups(size, raw)
            region = extract_clue_cells(size, raw)
            return ClueView(raw["id"], owner, kind, raw["description"], region,
                            dict(params), regions)
        else:
            region = resolve_region(size, params, allow_empty=True)
        return ClueView(raw["id"], owner, kind, raw["description"], region,
                        dict(params), [region])

    def load(self, path: str | Path) -> PublicState:
        board = Board.from_json(path)
        candidate = LogicAgent(GameEngine(board), move_seed=board.move_seed)
        if not candidate.is_public_knowledge_consistent():
            raise ValueError("INCONSISTENT public knowledge")
        self.agent = candidate
        self._support.clear()
        self._inconsistent = False
        return self.get_public_state()

    def get_public_state(self) -> PublicState:
        """Keep the newly opened card and clue visible in an INCONSISTENT snapshot."""
        agent = self._agent()
        snapshot = agent.engine.get_public_state()
        cells = []
        clues = []
        for index, cell in enumerate(snapshot["cells"]):
            clue = self._clue(cell["clue"], cell["coord"], snapshot["size"]) if cell["clue"] else None
            if clue:
                clues.append(clue)
            status = cell["verdict"].lower() if cell["is_revealed"] else "hidden"
            cells.append(CellView(cell["coord"], cell["name"], cell["role"],
                                  cell.get("face") or f"face_{index + 1:02d}", status, clue,
                                  list(self._support.get(cell["coord"], []))))
        count = sum(cell.status != "hidden" for cell in cells)
        terminal = "SOLVED" if count == len(cells) else None
        if self._inconsistent:
            terminal = "INCONSISTENT"
        return PublicState(snapshot["puzzle_id"], snapshot["size"], cells, clues,
                           count, len(cells), terminal)

    def restart(self) -> PublicState:
        self._agent().restart()
        self._support.clear()
        self._inconsistent = False
        return self.get_public_state()

    def _record_reveal(self, coord: str, support: list[str]) -> None:
        """Check the newly expanded KB once and reuse its status in snapshots."""
        self._support[coord] = support
        self._inconsistent = not self._agent().is_public_knowledge_consistent()

    def apply_verdict(self, coord: str, verdict: Verdict) -> VerdictResult:
        agent = self._agent()
        if verdict not in ("criminal", "innocent"):
            raise ValueError("Verdict must be criminal or innocent")
        if self._inconsistent:
            return VerdictResult("INCONSISTENT", coord, "Public knowledge is inconsistent")
        state = agent.engine.get_public_state()
        target = next((cell for cell in state["cells"] if cell["coord"] == coord), None)
        if target is None:
            raise ValueError(f"Unknown coordinate: {coord}")
        if target["is_revealed"]:
            return VerdictResult("NOT_PROVABLE", coord, "Card already revealed")
        forced = agent.check_entailment(coord)
        if forced == "INCONSISTENT":
            self._inconsistent = True
            return VerdictResult("INCONSISTENT", coord, "Public knowledge is inconsistent")
        if forced == "UNKNOWN":
            return VerdictResult("NOT_PROVABLE", coord, "Neither verdict is proved")
        if forced != verdict.upper():
            return VerdictResult("CONTRADICTED", coord, "The opposite verdict is proved")
        result = agent.prove(coord, forced)
        support = result["support"]
        revealed = result["revealed"]
        self._record_reveal(coord, support)
        clue = self._clue(revealed["clue"], coord, state["size"])
        if self._inconsistent:
            return VerdictResult("INCONSISTENT", coord, "The revealed clue makes public knowledge inconsistent",
                                 clue, support)
        return VerdictResult("ACCEPTED", coord, f"{coord} is proved {forced}",
                             clue, support)

    def hint(self) -> HintResult:
        if self._inconsistent:
            return HintResult(None, None, "INCONSISTENT")
        try:
            result = self._agent().hint()
        except ValueError as exc:
            if str(exc) == "INCONSISTENT public knowledge":
                self._inconsistent = True
                return HintResult(None, None, "INCONSISTENT")
            raise
        if result["coord"] is None:
            return HintResult(None, None, result["status"])
        visible = self.get_public_state().revealed_clues
        clue_id = next((clue.id for clue in visible if clue.id in result["support"]), None)
        return HintResult(clue_id, result["coord"], f"Examine {result['coord']} using revealed clues", result["support"])

    def auto_solve_step(self) -> StepResult | None:
        """Return the reveal even when its snapshot ends the game as INCONSISTENT."""
        if self._inconsistent:
            return None
        try:
            result = self._agent().step()
        except ValueError as exc:
            if str(exc) == "INCONSISTENT public knowledge":
                self._inconsistent = True
                return None
            raise
        if result["status"] != "PROVED":
            return None
        coord = result["coord"]
        self._record_reveal(coord, result["support"])
        clue = self._clue(result["revealed"]["clue"], coord, self._agent().vars.board_size)
        return StepResult(coord, result["verdict"].lower(), clue,
                          f"{coord} → {result['verdict']} (proved by {', '.join(result['support'])})",
                          result["support"])
