"""Adapter from the real engine/agent to the GUI's six-operation protocol."""

from __future__ import annotations

from pathlib import Path

from src.engine.board import Board, resolve_region_cells
from src.engine.game_engine import GameEngine
from src.gui.core.models import CellView, ClueView, HintResult, PublicState, StepResult, Verdict, VerdictResult

from .logic_agent import LogicAgent
from .compound import involved


class AgentBackend:
    def __init__(self, path: str | Path | None = None) -> None:
        self.agent: LogicAgent | None = None
        self._support: dict[str, list[str]] = {}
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
            regions = [resolve_region_cells(size, params[key], allow_empty=True)
                       for key in ("region_1", "region_2")]
            order = {f"{chr(65 + col)}{row}": (row, col)
                     for row in range(1, size + 1) for col in range(size)}
            region = sorted(set(regions[0]) | set(regions[1]), key=order.__getitem__)
            return ClueView(raw["id"], owner, kind, raw["description"], region,
                            dict(params), regions)
        elif kind == "COMPOUND":
            order = {f"{chr(65 + col)}{row}": (row, col)
                     for row in range(1, size + 1) for col in range(size)}
            region = sorted(involved(raw, size), key=order.__getitem__)
            return ClueView(raw["id"], owner, kind, raw["description"], region,
                            dict(params), [region])
        else:
            region = LogicAgent._region(size, params)
        return ClueView(raw["id"], owner, kind, raw["description"], region,
                        dict(params), [region])

    def load(self, path: str | Path) -> PublicState:
        candidate = LogicAgent(GameEngine(Board.from_json(path)))
        candidate.hint()  # reject inconsistent public knowledge before replacing a session
        self.agent = candidate
        self._support.clear()
        return self.get_public_state()

    def get_public_state(self) -> PublicState:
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
                                  f"face_{index + 1:02d}", status, clue,
                                  list(self._support.get(cell["coord"], []))))
        count = sum(cell.status != "hidden" for cell in cells)
        return PublicState(snapshot["puzzle_id"], snapshot["size"], cells, clues,
                           count, len(cells), "SOLVED" if count == len(cells) else None)

    def restart(self) -> PublicState:
        self._agent().restart()
        self._support.clear()
        return self.get_public_state()

    def apply_verdict(self, coord: str, verdict: Verdict) -> VerdictResult:
        agent = self._agent()
        if verdict not in ("criminal", "innocent"):
            raise ValueError("Verdict must be criminal or innocent")
        state = agent.engine.get_public_state()
        target = next((cell for cell in state["cells"] if cell["coord"] == coord), None)
        if target is None:
            raise ValueError(f"Unknown coordinate: {coord}")
        if target["is_revealed"]:
            return VerdictResult("NOT_PROVABLE", coord, "Card already revealed")
        forced = agent.check_entailment(coord)
        if forced == "INCONSISTENT":
            return VerdictResult("INCONSISTENT", coord, "Public knowledge is inconsistent")
        if forced == "UNKNOWN":
            return VerdictResult("NOT_PROVABLE", coord, "Neither verdict is proved")
        if forced != verdict.upper():
            return VerdictResult("CONTRADICTED", coord, "The opposite verdict is proved")
        result = agent.prove(coord, forced)
        support = result["support"]
        revealed = result["revealed"]
        self._support[coord] = support
        return VerdictResult("ACCEPTED", coord, f"{coord} is proved {forced}",
                             self._clue(revealed["clue"], coord, state["size"]), support)

    def hint(self) -> HintResult:
        result = self._agent().hint()
        if result["coord"] is None:
            return HintResult(None, None, result["status"])
        visible = self.get_public_state().revealed_clues
        clue_id = next((clue.id for clue in visible if clue.id in result["support"]), None)
        return HintResult(clue_id, result["coord"], f"Examine {result['coord']} using revealed clues", result["support"])

    def auto_solve_step(self) -> StepResult | None:
        result = self._agent().step()
        if result["status"] != "PROVED":
            return None
        coord = result["coord"]
        self._support[coord] = result["support"]
        clue = self._clue(result["revealed"]["clue"], coord, self._agent().vars.board_size)
        return StepResult(coord, result["verdict"].lower(), clue,
                          f"{coord} → {result['verdict']} (proved by {', '.join(result['support'])})",
                          result["support"])
