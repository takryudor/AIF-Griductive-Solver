"""No-guess deductions using revealed clues and the project's CNF/DPLL modules."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from src.engine.game_engine import GameEngine
from src.logic.cnf_encoder import CNFEncoder
from src.logic.var_manager import VarManager
from src.solver.dpll import DPLLSolver, SolveResult

from .trace_logger import DeductionTraceLogger


class LogicAgent:
    """The engine is used only through its public snapshot during inference."""

    def __init__(self, engine: GameEngine) -> None:
        self.engine = engine
        self.vars = VarManager(engine.get_public_state()["size"])
        self.encoder = CNFEncoder(self.vars)
        self.solver = DPLLSolver()
        self.trace = DeductionTraceLogger()

    def _knowledge(self, state: dict[str, Any] | None = None,
                   clues: list[dict[str, Any]] | None = None,
                   include_verdicts: bool = True) -> list[list[int]]:
        state = state if state is not None else self.engine.get_public_state()
        visible = [cell for cell in state["cells"] if cell["is_revealed"]]
        clue_items = clues if clues is not None else [cell["clue"] for cell in visible]
        encoded = []
        for clue in clue_items:
            params = clue["params"]
            kind = clue["type"]
            if kind == "FACT":
                region = [params["target"]]
            elif kind in ("SAME", "DIFFERENT"):
                region = params["targets"]
            else:
                region = self._region(state["size"], params)
            encoded.append((clue, region))
        verdicts = ({cell["coord"]: cell["verdict"] == "CRIMINAL" for cell in visible}
                    if include_verdicts else {})
        return self.encoder.build_kb(encoded, verdicts)

    @staticmethod
    def _region(size: int, params: dict[str, Any]) -> list[str]:
        kind, value = params.get("region_type"), params.get("region_value")
        if kind == "ROW":
            return [f"{chr(65 + col)}{value}" for col in range(size)]
        if kind == "COL":
            return [f"{value}{row}" for row in range(1, size + 1)]
        if kind == "EXPLICIT":
            return list(value)
        if kind == "NEIGHBORS":
            col, row = ord(value[0]) - 65, int(value[1:])
            return [f"{chr(65 + c)}{r}" for r in range(max(1, row - 1), min(size, row + 1) + 1)
                    for c in range(max(0, col - 1), min(size - 1, col + 1) + 1)
                    if (c, r) != (col, row)]
        raise ValueError(f"Unsupported region: {kind}")

    def _solve(self, kb: list[list[int]], assumption: int | None = None) -> SolveResult:
        formula = kb if assumption is None else kb + [[assumption]]
        return self.solver.solve(formula, self.vars.primary_vars)

    @staticmethod
    def _query(label: str, result: SolveResult) -> dict[str, Any]:
        return {"assumption": label, "status": result.status, "metrics": asdict(result.metrics)}

    def check_entailment(self, coord: str) -> str:
        """Return CRIMINAL, INNOCENT, UNKNOWN, or INCONSISTENT."""
        variable = self.vars.get_var(coord)
        kb = self._knowledge()
        if self._solve(kb).status == "UNSAT":
            return "INCONSISTENT"
        if self._solve(kb, -variable).status == "UNSAT":
            return "CRIMINAL"
        if self._solve(kb, variable).status == "UNSAT":
            return "INNOCENT"
        return "UNKNOWN"

    def _find(self) -> tuple[str, str] | None:
        state = self.engine.get_public_state()
        kb = self._knowledge(state)
        if self._solve(kb).status == "UNSAT":
            raise ValueError("INCONSISTENT public knowledge")
        for cell in state["cells"]:
            if cell["is_revealed"]:
                continue
            variable = self.vars.get_var(cell["coord"])
            if self._solve(kb, -variable).status == "UNSAT":
                return cell["coord"], "CRIMINAL"
            if self._solve(kb, variable).status == "UNSAT":
                return cell["coord"], "INNOCENT"
        return None

    def find_provable_cell(self) -> tuple[str, str] | None:
        return self._find()

    def _support(self, coord: str, verdict: str) -> list[str]:
        state = self.engine.get_public_state()
        clues = [cell["clue"] for cell in state["cells"] if cell["is_revealed"]]
        survivors = list(clues)
        variable = self.vars.get_var(coord) * (-1 if verdict == "CRIMINAL" else 1)
        for clue in clues:
            trial = [item for item in survivors if item["id"] != clue["id"]]
            kb = self._knowledge(state, trial)
            if self._solve(kb).status == "SAT" and self._solve(kb, variable).status == "UNSAT":
                survivors = trial
        return [clue["id"] for clue in survivors]

    def hint(self) -> dict[str, Any]:
        found = self._find()
        if found is None:
            return {"status": "SOLVED" if self.engine.is_solved() else "AMBIGUOUS",
                    "coord": None, "verdict": None, "support": []}
        coord, verdict = found
        return {"status": "PROVABLE", "coord": coord, "verdict": verdict,
                "support": self._support(coord, verdict)}

    def prove(self, coord: str, verdict: str) -> dict[str, Any]:
        """Verify an asserted verdict against public knowledge before revealing it."""
        state = self.engine.get_public_state()
        target = next((cell for cell in state["cells"] if cell["coord"] == coord), None)
        if target is None or target["is_revealed"]:
            raise ValueError(f"Unknown or already revealed coordinate: {coord}")
        if verdict not in ("CRIMINAL", "INNOCENT"):
            raise ValueError(f"Invalid verdict: {verdict}")
        if self.check_entailment(coord) != verdict:
            raise ValueError(f"Verdict is not entailed: {coord}={verdict}")
        support = self._support(coord, verdict)
        kb = self._knowledge()
        variable = self.vars.get_var(coord)
        queries = [self._query("KB", self._solve(kb)),
                   self._query(f"{coord}={'INNOCENT' if verdict == 'CRIMINAL' else 'CRIMINAL'}",
                               self._solve(kb, -variable if verdict == "CRIMINAL" else variable))]
        revealed = self.engine.apply_proved_verdict(coord, verdict)
        entry = self.trace.record(coord=coord, verdict=verdict, support=support,
                                  queries=queries, revealed_clue=revealed["clue"])
        return {"status": "PROVED", "coord": coord, "verdict": verdict,
                "support": support, "revealed": revealed, "trace": entry}

    def step(self) -> dict[str, Any]:
        hint = self.hint()
        if hint["status"] != "PROVABLE":
            return hint
        return self.prove(hint["coord"], hint["verdict"])

    def solve_all(self) -> dict[str, Any]:
        steps = []
        while True:
            result = self.step()
            if result["status"] != "PROVED":
                return {"status": result["status"], "steps": steps}
            steps.append(result)

    def check_uniqueness(self, clues: list[dict[str, Any]] | None = None) -> str:
        """Audit a fully disclosed puzzle; explicit clues avoid reading private engine state."""
        if clues is None:
            raise ValueError("Full clue list must be supplied explicitly for uniqueness audit")
        state = self.engine.get_public_state()
        kb = self._knowledge(state, clues, include_verdicts=False)
        first = self._solve(kb)
        if first.status == "UNSAT":
            return "INCONSISTENT"
        block = [-var if first.model[var] else var for var in range(1, self.vars.primary_vars + 1)]
        return "UNIQUE" if self.solver.solve(kb + [block], self.vars.primary_vars).status == "UNSAT" else "AMBIGUOUS"

    def restart(self) -> None:
        self.engine.restart()
        self.trace.clear()
