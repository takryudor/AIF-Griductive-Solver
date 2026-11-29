"""Serializable record of proved deductions and SAT work."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any


class DeductionTraceLogger:
    def __init__(self) -> None:
        self.steps: list[dict[str, Any]] = []

    def record(self, *, coord: str, verdict: str, support: list[str],
               queries: list[dict[str, Any]], revealed_clue: dict[str, Any] | None) -> dict[str, Any]:
        metrics = {key: sum(query["metrics"][key] for query in queries)
                   for key in ("runtime_ms", "decisions", "propagations", "backtracks")}
        cumulative = {key: metrics[key] + sum(step["metrics"][key] for step in self.steps)
                      for key in metrics}
        entry = {"step": len(self.steps) + 1, "coord": coord, "verdict": verdict,
                 "support": list(support), "queries": deepcopy(queries),
                 "revealed_clue": deepcopy(revealed_clue), "metrics": metrics,
                 "cumulative_metrics": cumulative}
        self.steps.append(entry)
        return deepcopy(entry)

    def clear(self) -> None:
        self.steps.clear()

    def to_dict(self) -> dict[str, Any]:
        return {"steps": deepcopy(self.steps)}

    def to_json(self, path: str | Path | None = None) -> str:
        output = json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
        if path is not None:
            Path(path).write_text(output, encoding="utf-8")
        return output

    def to_text(self) -> str:
        return "\n".join(
            f"{step['step']}. {step['coord']} → {step['verdict']} "
            f"(clues: {', '.join(step['support']) or 'known verdicts'}; "
            f"SAT queries: {len(step['queries'])}; "
            f"revealed: {step['revealed_clue']['id'] if step['revealed_clue'] else 'none'})"
            for step in self.steps
        )
