"""No-guess deductions using revealed clues and the project's CNF/DPLL modules."""

from __future__ import annotations

from dataclasses import asdict
from collections import Counter
from copy import deepcopy
from random import Random
from typing import Any

from src.engine.game_engine import GameEngine
from src.logic.cnf_encoder import CNFEncoder
from src.logic.coords import resolve_region
from src.logic.var_manager import VarManager
from src.solver.dpll import DPLLSolver, SolveResult

from .trace_logger import DeductionTraceLogger
from .compound import encode as encode_compound


class LogicAgent:
    """The engine is used only through its public snapshot during inference."""

    def __init__(self, engine: GameEngine, solver: DPLLSolver | None = None,
                 *, move_seed: int | None = None) -> None:
        self.engine = engine
        self.vars = VarManager(engine.get_public_state()["size"])
        self.move_seed = move_seed
        self.move_rank = {}
        if move_seed is not None:
            coords = [cell["coord"] for cell in engine.get_public_state()["cells"]]
            Random(move_seed).shuffle(coords)
            self.move_rank = {coord: rank for rank, coord in enumerate(coords)}
        self.encoder = CNFEncoder(self.vars)
        self.solver = solver if solver is not None else DPLLSolver()
        self.trace = DeductionTraceLogger()
        self._query_log: list[dict[str, Any]] | None = None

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
            elif kind in ("COMPARE_COUNT", "COMPOUND"):
                region = []
            else:
                region = resolve_region(state["size"], params, allow_empty=True)
            encoded.append((clue, region))
        verdicts = ({cell["coord"]: cell["verdict"] == "CRIMINAL" for cell in visible}
                    if include_verdicts else {})
        ordinary = [(clue, region) for clue, region in encoded if clue["type"] != "COMPOUND"]
        kb = self.encoder.build_kb(ordinary, verdicts)
        for clue, _ in encoded:
            if clue["type"] == "COMPOUND":
                kb.extend(encode_compound(clue, self.vars))
        return kb

    def _solve(
        self,
        kb: list[list[int]],
        assumption: int | None = None,
        label: str = "KB",
    ) -> SolveResult:
        formula = kb if assumption is None else kb + [[assumption]]
        num_vars = self.vars.primary_vars + self.vars.stats()["aux_vars"]
        result = self.solver.solve(formula, num_vars)
        if self._query_log is not None:
            self._query_log.append({
                "assumption": label,
                "status": result.status,
                "metrics": asdict(result.metrics),
            })
        return result

    def is_public_knowledge_consistent(self) -> bool:
        """Check the current public KB without searching for a provable move."""
        return self._solve(self._knowledge(), label="KB consistency").status == "SAT"

    def check_entailment(self, coord: str) -> str:
        """Return CRIMINAL, INNOCENT, UNKNOWN, or INCONSISTENT."""
        variable = self.vars.get_var(coord)
        kb = self._knowledge()
        if self._solve(kb, label="KB consistency").status == "UNSAT":
            return "INCONSISTENT"
        if self._solve(kb, -variable, f"{coord}=CRIMINAL").status == "UNSAT":
            return "CRIMINAL"
        if self._solve(kb, variable, f"{coord}=INNOCENT").status == "UNSAT":
            return "INNOCENT"
        return "UNKNOWN"

    def _find(self) -> tuple[str, str] | None:
        state = self.engine.get_public_state()
        kb = self._knowledge(state)
        if self._solve(kb, label="KB consistency").status == "UNSAT":
            raise ValueError("INCONSISTENT public knowledge")
        cells = state["cells"]
        if self.move_rank:
            cells = sorted(cells, key=lambda cell: self.move_rank[cell["coord"]])
        for cell in cells:
            if cell["is_revealed"]:
                continue
            variable = self.vars.get_var(cell["coord"])
            if self._solve(kb, -variable, f"{cell['coord']}=CRIMINAL").status == "UNSAT":
                return cell["coord"], "CRIMINAL"
            if self._solve(kb, variable, f"{cell['coord']}=INNOCENT").status == "UNSAT":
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
            if (self._solve(kb, label=f"Support without {clue['id']}").status == "SAT"
                    and self._solve(kb, variable, f"{coord} opposite verdict").status == "UNSAT"):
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
        owns_log = self._query_log is None
        if owns_log:
            self._query_log = []
        try:
            return self._prove(coord, verdict)
        finally:
            if owns_log:
                self._query_log = None

    def _prove(
        self,
        coord: str,
        verdict: str,
        *,
        support: list[str] | None = None,
        skip_entailment_check: bool = False,
    ) -> dict[str, Any]:
        state = self.engine.get_public_state()
        target = next((cell for cell in state["cells"] if cell["coord"] == coord), None)
        if target is None or target["is_revealed"]:
            raise ValueError(f"Unknown or already revealed coordinate: {coord}")
        if verdict not in ("CRIMINAL", "INNOCENT"):
            raise ValueError(f"Invalid verdict: {verdict}")
        if not skip_entailment_check and self.check_entailment(coord) != verdict:
            raise ValueError(f"Verdict is not entailed: {coord}={verdict}")
        if support is None:
            support = self._support(coord, verdict)
        kb = self._knowledge()
        variable = self.vars.get_var(coord)
        self._solve(kb, label="KB before reveal")
        opposite = -variable if verdict == "CRIMINAL" else variable
        self._solve(kb, opposite,
                    f"{coord}={'INNOCENT' if verdict == 'CRIMINAL' else 'CRIMINAL'}")
        revealed = self.engine.apply_proved_verdict(coord, verdict)
        entry = self.trace.record(coord=coord, verdict=verdict, support=support,
                                  queries=self._query_log or [], revealed_clue=revealed["clue"])
        return {"status": "PROVED", "coord": coord, "verdict": verdict,
                "support": support, "revealed": revealed, "trace": entry}

    def step(self) -> dict[str, Any]:
        self._query_log = []
        try:
            hint = self.hint()
            if hint["status"] != "PROVABLE":
                return hint
            return self._prove(
                hint["coord"],
                hint["verdict"],
                support=hint["support"],
                skip_entailment_check=True,
            )
        finally:
            self._query_log = None

    def solve_all(self) -> dict[str, Any]:
        steps = []
        while True:
            result = self.step()
            if result["status"] != "PROVED":
                return {"status": result["status"], "steps": steps}
            steps.append(result)

    def evaluate_puzzle(self, clues: list[dict[str, Any]]) -> dict[str, Any]:
        """Audit a fresh puzzle without changing this agent's gameplay session.

        Full clues are supplied explicitly for uniqueness and type statistics;
        each deduction uses only clues revealed at that step.
        """
        state = self.engine.get_public_state()
        if len(clues) != len(state["cells"]):
            raise ValueError("Supply one full clue per board cell")
        counts = dict(sorted(Counter(clue["type"] for clue in clues).items()))
        simple_ratio = (counts.get("FACT", 0) + counts.get("EXACTLY", 0)) / len(clues)
        uniqueness = self.check_uniqueness(clues)
        audit_engine = deepcopy(self.engine)
        audit_engine.restart()
        audit = LogicAgent(audit_engine, move_seed=self.move_seed)
        steps = []
        while True:
            hint = audit.hint()
            if hint["status"] != "PROVABLE":
                status = hint["status"]
                break
            snapshot = audit.engine.get_public_state()
            visible = [cell["clue"] for cell in snapshot["cells"] if cell["is_revealed"]]
            coord, verdict = hint["coord"], hint["verdict"]
            single = []
            for clue in visible:
                kb = audit._knowledge(snapshot, [clue])
                opposite = audit.vars.get_var(coord) * (-1 if verdict == "CRIMINAL" else 1)
                if audit._solve(kb).status == "SAT" and audit._solve(kb, opposite).status == "UNSAT":
                    single.append(clue["id"])
            steps.append({"coord": coord, "verdict": verdict, "support": hint["support"],
                          "single_clue_proofs": single, "requires_multiple_clues": not single and len(hint["support"]) >= 2})
            audit.prove(coord, verdict)
        multi = sum(step["requires_multiple_clues"] for step in steps)
        return {"status": status, "uniqueness": uniqueness, "clue_counts": counts,
                "fact_exactly_ratio": simple_ratio, "below_15_percent": simple_ratio < 0.15,
                "multi_clue_steps": multi, "multi_clue_ratio": multi / len(steps) if steps else 0.0,
                "steps": steps}

    def check_uniqueness(self, clues: list[dict[str, Any]] | None = None) -> str:
        """Audit a fully disclosed puzzle; explicit clues avoid reading private engine state."""
        if clues is None:
            raise ValueError("Full clue list must be supplied explicitly for uniqueness audit")
        state = self.engine.get_public_state()
        kb = self._knowledge(state, clues, include_verdicts=False)
        num_vars = self.vars.primary_vars + self.vars.stats()["aux_vars"]
        first = self.solver.solve(kb, num_vars)
        if first.status == "UNSAT":
            return "INCONSISTENT"
        block = [-var if first.model[var] else var for var in range(1, self.vars.primary_vars + 1)]
        return "UNIQUE" if self.solver.solve(kb + [block], num_vars).status == "UNSAT" else "AMBIGUOUS"

    def restart(self) -> None:
        self.engine.restart()
        self.trace.clear()
