"""Backend-independent view snapshots. Hidden cells never carry private clues."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Literal

Status = Literal["hidden", "criminal", "innocent"]
Verdict = Literal["criminal", "innocent"]
Outcome = Literal["ACCEPTED", "NOT_PROVABLE", "CONTRADICTED", "INCONSISTENT"]

@dataclass(frozen=True)
class ClueView:
    id: str
    owner: str
    type: str
    text: str
    region: list[str] = field(default_factory=list)
    params: dict[str, Any] = field(default_factory=dict)
    regions: list[list[str]] = field(default_factory=list)

@dataclass(frozen=True)
class CellView:
    coord: str
    name: str
    profession: str
    face_id: str
    status: Status = "hidden"
    clue: ClueView | None = None
    support: list[str] = field(default_factory=list)

@dataclass(frozen=True)
class PublicState:
    puzzle_name: str
    size: int
    cells: list[CellView]
    revealed_clues: list[ClueView]
    solved_count: int
    total: int
    terminal: str | None = None

@dataclass(frozen=True)
class VerdictResult:
    outcome: Outcome
    coord: str
    message: str
    newly_revealed: ClueView | None = None
    support: list[str] = field(default_factory=list)
    verdict: Verdict | None = None

@dataclass(frozen=True)
class HintResult:
    clue_id: str | None
    coord: str | None
    reason: str
    support: list[str] = field(default_factory=list)

@dataclass(frozen=True)
class StepResult:
    coord: str
    verdict: Verdict
    newly_revealed: ClueView | None
    trace_line: str
    support: list[str] = field(default_factory=list)
