"""Logical entailment mock backend for CSC14003 GUI demonstrations."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from ..core.coords import all_cells, row_major_cells
from ..core.models import CellView, ClueView, HintResult, PublicState, StepResult, Verdict, VerdictResult
from ..services.puzzle_loader import load_puzzle_json
from .mock_entailment import (
    compute_entailment,
    forced_status,
)
from .puzzle_factory import MockPuzzle, generate


class MockBackend:
    """Game backend implementing the six-method seam via real public logical entailment.

    Public knowledge at step t: KB_t = {all revealed clues} + {all proved verdicts}.
    Hidden statuses and unrevealed clues are NEVER used for entailment.
    """

    def __init__(
        self,
        size: int = 3,
        seed: int = 42,
        difficulty: str = "easy",
        *,
        puzzle: MockPuzzle | None = None,
    ) -> None:
        self._puzzle = deepcopy(puzzle if puzzle is not None else generate(size, seed, difficulty))
        self._revealed = dict(self._puzzle.initially_revealed)
        self._support_map: dict[str, list[str]] = {}
        self._is_inconsistent = False
        self._unknown_types: list[str] = []
        self._notice: str | None = None
        self._recheck_consistency()

    def _public_clues(self) -> list[ClueView]:
        """Return all clues whose owners are face-up."""
        return [clue for clue in self._puzzle.clues if clue.owner in self._revealed]

    def _owner_clues(self, coord: str) -> list[ClueView]:
        return [clue for clue in self._puzzle.clues if clue.owner == coord]

    def _recheck_consistency(self) -> None:
        _, self._is_inconsistent, self._unknown_types = compute_entailment(
            self._public_clues(), self._revealed, self._puzzle.size
        )

    def load(self, path: str | Path) -> PublicState:
        """Validate completely before replacing current fixture or session."""
        candidate = load_puzzle_json(path)
        candidate_backend = MockBackend(puzzle=candidate)
        state = candidate_backend.get_public_state()
        self._puzzle = candidate_backend._puzzle
        self._revealed = candidate_backend._revealed
        self._is_inconsistent = candidate_backend._is_inconsistent
        self._unknown_types = candidate_backend._unknown_types

        # Check progressive solvability for loaded files
        if not self._is_inconsistent:
            sim_revealed = dict(self._revealed)
            sim_possible = True
            total = len(self._puzzle.characters)
            rm_cells = row_major_cells(self._puzzle.size)
            while len(sim_revealed) < total:
                clues = [c for c in self._puzzle.clues if c.owner in sim_revealed]
                f_map, inc, _ = compute_entailment(clues, sim_revealed, self._puzzle.size)
                if inc:
                    break
                h_forced = [c for c in rm_cells if c not in sim_revealed and c in f_map]
                if not h_forced:
                    sim_possible = False
                    break
                nxt = h_forced[0]
                sim_revealed[nxt] = f_map[nxt]
            if not sim_possible:
                self._notice = "This loaded puzzle may require guessing."

        return state

    def get_public_state(self) -> PublicState:
        """Return a detached snapshot of public state."""
        cells: list[CellView] = []
        for cell in self._puzzle.characters:
            status = self._revealed.get(cell.coord, "hidden")
            owned = self._owner_clues(cell.coord) if status != "hidden" else []
            canonical = deepcopy(owned[0]) if owned else None
            supp = self._support_map.get(cell.coord, [])
            cells.append(CellView(cell.coord, cell.name, cell.profession, cell.face_id, status, canonical, support=supp))

        pub_clues = deepcopy(self._public_clues())
        total = len(cells)
        count = len(self._revealed)

        terminal: str | None = None
        if self._is_inconsistent:
            terminal = "INCONSISTENT"
        elif count == total:
            terminal = "SOLVED"

        return PublicState(self._puzzle.name, self._puzzle.size, cells, pub_clues, count, total, terminal)

    def restart(self) -> PublicState:
        """Restore initial face-up cards, clearing progress."""
        self._revealed = dict(self._puzzle.initially_revealed)
        self._support_map.clear()
        self._notice = None
        self._recheck_consistency()
        return self.get_public_state()

    def _compute_support(self, coord: str, verdict: Verdict) -> list[str]:
        """Derive minimal supporting set of revealed clues by deletion."""
        pub_clues = list(self._public_clues())
        survivors = list(pub_clues)
        for clue in pub_clues:
            trial = [c for c in survivors if c.id != clue.id]
            st, inc = forced_status(coord, trial, self._revealed, self._puzzle.size)
            if st == verdict and not inc:
                survivors = trial
        return [c.id for c in survivors]

    def apply_verdict(self, coord: str, verdict: Verdict) -> VerdictResult:
        """Evaluate submitted verdict strictly against public logical entailment."""
        if not isinstance(coord, str) or coord.strip().upper() not in self._puzzle.solution:
            raise ValueError(f"Unknown cell coordinate {coord!r}.")
        coord = coord.strip().upper()
        if verdict not in ("criminal", "innocent"):
            raise ValueError("Verdict must be criminal or innocent.")

        if coord in self._revealed:
            return VerdictResult("NOT_PROVABLE", coord, "This card is already revealed.")

        if self._is_inconsistent:
            return VerdictResult("INCONSISTENT", coord, "Revealed knowledge is inconsistent.")

        forced, is_inc = forced_status(coord, self._public_clues(), self._revealed, self._puzzle.size)
        if is_inc:
            self._is_inconsistent = True
            return VerdictResult("INCONSISTENT", coord, "Revealed knowledge is inconsistent.")

        if forced == verdict:
            support = self._compute_support(coord, verdict)
            self._revealed[coord] = verdict
            self._support_map[coord] = support
            self._recheck_consistency()
            owned = self._owner_clues(coord)
            canonical = deepcopy(owned[0]) if owned else None
            return VerdictResult(
                "ACCEPTED",
                coord,
                f"{coord} is proved {verdict}; its clue is revealed.",
                canonical,
                support=support,
            )

        if forced is not None and forced != verdict:
            return VerdictResult("CONTRADICTED", coord, "The opposite verdict is forced by revealed clues.")

        return VerdictResult("NOT_PROVABLE", coord, "Neither verdict is forced by revealed clues.")

    def hint(self) -> HintResult:
        """Find the first forced hidden cell (row-major) from public knowledge only."""
        if self._is_inconsistent:
            return HintResult(None, None, "Revealed knowledge is inconsistent.")

        forced_map, is_inc, _ = compute_entailment(
            self._public_clues(), self._revealed, self._puzzle.size
        )
        if is_inc:
            self._is_inconsistent = True
            return HintResult(None, None, "Revealed knowledge is inconsistent.")

        rm_cells = row_major_cells(self._puzzle.size)
        hidden_forced = [c for c in rm_cells if c not in self._revealed and c in forced_map]
        if not hidden_forced:
            if len(self._revealed) == len(self._puzzle.characters):
                return HintResult(None, None, "Every card has been revealed.")
            return HintResult(None, None, "No move is currently provable from revealed clues.")

        target = hidden_forced[0]
        target_verdict = forced_map[target]
        support = self._compute_support(target, target_verdict)

        # Pick primary clue that mentions target if possible, else first in support
        primary = next(
            (c for c in self._public_clues() if c.id in support and target in c.region), None
        )
        if primary is None and support:
            primary = next((c for c in self._public_clues() if c.id == support[0]), None)
        clue_id = primary.id if primary else None

        return HintResult(
            clue_id,
            target,
            f"Examine {target} using revealed clues.",
            support=support,
        )

    def auto_solve_step(self) -> StepResult | None:
        """Apply the entailed verdict to the first forced hidden cell (row-major)."""
        if self._is_inconsistent or len(self._revealed) == len(self._puzzle.characters):
            return None

        hint_res = self.hint()
        if hint_res.coord is None:
            return None

        target = hint_res.coord
        forced_map, _, _ = compute_entailment(
            self._public_clues(), self._revealed, self._puzzle.size
        )
        verdict = forced_map[target]
        res = self.apply_verdict(target, verdict)

        trace_line = f"Auto step: {target} → {verdict.upper()} · {res.outcome}"
        if res.support:
            trace_line += f" (Proved by: [{', '.join(res.support)}])"

        return StepResult(
            target,
            verdict,
            res.newly_revealed,
            trace_line,
            support=res.support,
        )
