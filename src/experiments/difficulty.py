"""Phase 4 & 5 Puzzle Difficulty Scorer and Hint Sequence Analyzer (TV5).

Uses only Python stdlib and the project's own Board/GameEngine/CNFEncoder/DPLLSolver/LogicAgent
modules (no external SAT/CP solvers).
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from time import perf_counter
from typing import Any

from src.agent import LogicAgent
from src.engine import Board, GameEngine
from src.logic import CNFEncoder, VarManager
from src.logic.coords import resolve_region
from src.solver import DPLLSolver


@dataclass
class StepAnalysis:
    """Per-step deduction telemetry for a single proved reveal."""

    step: int
    wave: int
    coord: str
    verdict: str
    support: list[str]
    non_up: bool
    proof_decisions: int
    proof_backtracks: int


@dataclass
class DifficultyReport:
    """Comprehensive Phase 4 & 5 difficulty profile for a Griductive puzzle."""

    puzzle_id: str
    path: str
    size: int
    initial_revealed: int
    hidden_cells: int
    uniqueness: str
    status: str
    clue_counts: dict[str, int]
    region_counts: dict[str, int]
    simple_clue_ratio: float
    complex_clue_ratio: float
    mean_clue_complexity: float
    multi_clue_steps: int
    deep_clue_steps: int
    multi_clue_ratio: float
    avg_support: float
    max_support: int
    non_up_steps: int
    non_up_ratio: float
    wave_count: int
    non_row_major_ratio: float
    decisions_default: int
    propagations_default: int
    backtracks_default: int
    runtime_ms_default: float
    decisions_dlis: int
    propagations_dlis: int
    backtracks_dlis: int
    runtime_ms_dlis: float
    score: float
    tier: str
    hint_sequence: list[StepAnalysis]
    essential_clues: int = 0
    essential_clue_ratio: float = 0.0
    max_dep_depth: int = 0


def clue_complexity(
    clue: dict[str, Any],
    size: int,
    revealed_before_owner: set[str] | None = None,
) -> float:
    """Compute an intrinsic 0..1 complexity weight for a Griductive clue."""
    kind = str(clue.get("type", "")).strip().upper()
    params = clue.get("params") or {}
    known = revealed_before_owner or set()

    if kind == "FACT":
        return 0.05

    if kind in ("SAME", "DIFFERENT"):
        targets = params.get("targets") or []
        return 0.25 if any(t in known for t in targets) else 0.45

    if kind in ("EXACTLY", "AT_LEAST", "AT_MOST"):
        region_type = str(params.get("region_type", "")).strip().upper()
        cells = resolve_region(size, params, allow_empty=True)
        m = len(cells)
        count = int(params.get("count", 0))
        if (
            (kind == "EXACTLY" and (count == 0 or count == m))
            or (kind == "AT_MOST" and count == 0)
            or (kind == "AT_LEAST" and count == m)
        ):
            return 0.15
        bonus = 0.05 if region_type == "NEIGHBORS" else 0.0
        if m <= 2:
            return 0.35
        if m <= 4:
            return round(0.62 + bonus, 4)
        return round(0.80 + bonus, 4)

    if kind == "PARITY":
        cells = resolve_region(size, params, allow_empty=True, max_cells=8)
        m = len(cells)
        if m <= 2:
            return 0.40
        if m <= 4:
            return 0.78
        return 0.92

    if kind == "COMPARE_COUNT":
        r1 = set(resolve_region(size, params["region_1"], allow_empty=True, max_cells=8))
        r2 = set(resolve_region(size, params["region_2"], allow_empty=True, max_cells=8))
        sym_diff = len(r1 ^ r2)
        if sym_diff <= 2:
            return 0.35
        if sym_diff <= 4:
            return 0.82
        return 0.95

    if kind == "COMPOUND":
        op = str(params.get("op", "")).strip().upper()
        sub_clues = params.get("clues") or []
        sub_weights = [clue_complexity(sub, size, known) for sub in sub_clues]
        op_bonus = {
            "AND": 0.04,
            "NOT": 0.06,
            "OR": 0.10,
            "IMPLIES": 0.10,
            "XOR": 0.12,
            "IFF": 0.12,
        }.get(op, 0.08)
        base = max(sub_weights) if sub_weights else 0.5
        return round(min(0.98, base + op_bonus), 4)

    raise ValueError(f"Unsupported clue type: {kind!r}")


def _collect_region_types(clue: dict[str, Any], counts: Counter[str]) -> None:
    kind = str(clue.get("type", "")).strip().upper()
    params = clue.get("params") or {}
    if "region_type" in params:
        counts[params["region_type"]] += 1
    elif kind == "COMPARE_COUNT":
        counts[params["region_1"]["region_type"]] += 1
        counts[params["region_2"]["region_type"]] += 1
    elif kind == "COMPOUND":
        for sub in params.get("clues") or []:
            _collect_region_types(sub, counts)


def _encode_clues_with_regions(
    board: Board,
    clues: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], list[str]]]:
    pairs: list[tuple[dict[str, Any], list[str]]] = []
    for clue in clues:
        kind = clue["type"]
        params = clue["params"]
        if kind == "FACT":
            region = [params["target"]]
        elif kind in ("SAME", "DIFFERENT"):
            region = list(params["targets"])
        elif kind in ("COMPARE_COUNT", "COMPOUND"):
            region = []
        else:
            region = resolve_region(board.size, params, allow_empty=True)
        pairs.append((clue, region))
    return pairs


def compute_wave_count(document: dict[str, Any]) -> tuple[int, dict[str, int]]:
    """Simulate parallel deduction waves using public KB_t and project DPLL(dlis)."""
    board = Board(document)
    engine = GameEngine(board)
    vm = VarManager(board.size)
    encoder = CNFEncoder(vm)
    solver = DPLLSolver(heuristic="dlis")

    wave = 0
    coord_to_wave: dict[str, int] = {}
    while not engine.is_solved():
        state = engine.get_public_state()
        opened = [cell for cell in state["cells"] if cell["is_revealed"]]
        kb = encoder.build_kb(
            _encode_clues_with_regions(board, [cell["clue"] for cell in opened]),
            {cell["coord"]: cell["verdict"] == "CRIMINAL" for cell in opened},
        )
        num_vars = vm.primary_vars + vm.stats()["aux_vars"]
        if solver.solve(kb, num_vars).status == "UNSAT":
            break

        proved_this_wave: list[tuple[str, str]] = []
        for coord in engine.get_unrevealed_coords():
            var = vm.get_var(coord)
            if solver.solve(kb + [[-var]], num_vars).status == "UNSAT":
                proved_this_wave.append((coord, "CRIMINAL"))
            elif solver.solve(kb + [[var]], num_vars).status == "UNSAT":
                proved_this_wave.append((coord, "INNOCENT"))

        if not proved_this_wave:
            break
        wave += 1
        for coord, verdict in proved_this_wave:
            engine.apply_proved_verdict(coord, verdict)
            coord_to_wave[coord] = wave

    return wave, coord_to_wave


def _tier_for_score(score: float) -> str:
    if score < 40.0:
        return "Easy"
    if score < 60.0:
        return "Medium"
    if score < 75.0:
        return "Hard"
    return "Expert"


def compute_minimality(document: dict[str, Any]) -> tuple[int, float]:
    """Count essential clues whose removal breaks global uniqueness (Phase 3 check)."""
    board = Board(document)
    size = board.size
    cells = document["cells"]
    vm = VarManager(size)
    enc = CNFEncoder(vm)
    solver = DPLLSolver(heuristic="dlis")

    all_pairs = _encode_clues_with_regions(board, [c["clue"] for c in cells])
    block = [
        -vm.get_var(c["coord"]) if c["secret_role"] == "CRIMINAL" else vm.get_var(c["coord"])
        for c in cells
    ]
    essential = 0
    for idx in range(len(cells)):
        subset = all_pairs[:idx] + all_pairs[idx + 1:]
        kb = enc.build_kb(subset, {})
        num_vars = vm.primary_vars + vm.stats()["aux_vars"]
        if solver.solve(kb + [block], num_vars).status == "SAT":
            essential += 1
    return essential, round(essential / len(cells), 4)


def compute_max_dep_depth(
    document: dict[str, Any],
    hint_sequence: list[StepAnalysis],
) -> int:
    """Compute maximum deduction dependency depth across the hint sequence (Phase 5)."""
    clue_to_owner = {c["clue"]["id"]: c["coord"] for c in document["cells"]}
    depth: dict[str, int] = {
        c["coord"]: 0 for c in document["cells"] if c["is_revealed_initially"]
    }
    for step in hint_sequence:
        parent_depths = [
            depth.get(clue_to_owner[cid], 0)
            for cid in step.support
            if cid in clue_to_owner
        ]
        depth[step.coord] = 1 + max(parent_depths, default=0)
    return max(depth.values(), default=0)


def score_puzzle(
    document: dict[str, Any],
    *,
    path: str = "",
    check_dlis: bool = True,
    verify_uniqueness: bool = True,
    measure_minimality: bool = True,
) -> DifficultyReport:
    """Evaluate a puzzle's deductive difficulty, non-UP hardness, and solver metrics."""
    board = Board(document)
    size = board.size
    puzzle_id = board.puzzle_id
    cells = document["cells"]

    clue_counts: Counter[str] = Counter()
    region_counts: Counter[str] = Counter()
    for cell in cells:
        clue = cell["clue"]
        kind = clue["type"]
        clue_counts[kind] += 1
        _collect_region_types(clue, region_counts)

    wave_count, coord_to_wave = compute_wave_count(document)

    # Step-by-step trace + non-UP / pure-proof analysis using default DPLLSolver
    engine = GameEngine(board)
    agent = LogicAgent(engine, solver=DPLLSolver(heuristic="default"))
    up_probe = DPLLSolver(heuristic="default")

    initial_revealed = sum(1 for c in cells if c["is_revealed_initially"])
    hidden_cells = len(cells) - initial_revealed
    revealed_so_far: set[str] = {
        c["coord"] for c in cells if c["is_revealed_initially"]
    }
    revealed_before_owner: dict[str, set[str]] = {
        coord: set(revealed_so_far) for coord in revealed_so_far
    }

    hint_sequence: list[StepAnalysis] = []
    step_num = 0
    terminal_status = "SOLVED"
    runtime_ms_default = 0.0
    while True:
        kb_t = agent._knowledge()
        num_vars = agent.vars.primary_vars + agent.vars.stats()["aux_vars"]
        try:
            t_step = perf_counter()
            res = agent.step()
            runtime_ms_default += (perf_counter() - t_step) * 1000.0
        except ValueError as exc:
            if str(exc) == "INCONSISTENT public knowledge":
                terminal_status = "INCONSISTENT"
                break
            raise
        status = res["status"]
        if status != "PROVED":
            terminal_status = status
            break

        step_num += 1
        coord = res["coord"]
        verdict = res["verdict"]
        support = list(res["support"])
        var = agent.vars.get_var(coord)
        opp = -var if verdict == "CRIMINAL" else var

        norm_formula = up_probe._normalise_formula(kb_t + [[opp]], num_vars)
        prop, _ = up_probe.unit_propagate(norm_formula, {})
        non_up = prop is not None
        proof_res = up_probe.solve(kb_t + [[opp]], num_vars)

        revealed_before_owner[coord] = set(revealed_so_far)
        revealed_so_far.add(coord)
        hint_sequence.append(
            StepAnalysis(
                step=step_num,
                wave=coord_to_wave.get(coord, 0),
                coord=coord,
                verdict=verdict,
                support=support,
                non_up=non_up,
                proof_decisions=proof_res.metrics.decisions,
                proof_backtracks=proof_res.metrics.backtracks,
            )
        )

    queries_default = [q for s in agent.trace.steps for q in s["queries"]]
    decisions_default = sum(q["metrics"]["decisions"] for q in queries_default)
    propagations_default = sum(q["metrics"]["propagations"] for q in queries_default)
    backtracks_default = sum(q["metrics"]["backtracks"] for q in queries_default)

    decisions_dlis = 0
    propagations_dlis = 0
    backtracks_dlis = 0
    runtime_ms_dlis = 0.0
    if check_dlis:
        dlis_agent = LogicAgent(GameEngine(Board(document)), solver=DPLLSolver(heuristic="dlis"))
        t1 = perf_counter()
        dlis_res = dlis_agent.solve_all()
        runtime_ms_dlis = (perf_counter() - t1) * 1000.0
        if dlis_res["status"] != terminal_status and terminal_status == "SOLVED":
            terminal_status = dlis_res["status"]
        queries_dlis = [q for s in dlis_agent.trace.steps for q in s["queries"]]
        decisions_dlis = sum(q["metrics"]["decisions"] for q in queries_dlis)
        propagations_dlis = sum(q["metrics"]["propagations"] for q in queries_dlis)
        backtracks_dlis = sum(q["metrics"]["backtracks"] for q in queries_dlis)

    uniqueness = "SKIPPED"
    if verify_uniqueness:
        uniq_agent = LogicAgent(
            GameEngine(Board(document)),
            solver=DPLLSolver(heuristic="dlis"),
        )
        uniqueness = uniq_agent.check_uniqueness([cell["clue"] for cell in cells])

    # Clue complexity ratios across all cells
    complexities = [
        clue_complexity(cell["clue"], size, revealed_before_owner.get(cell["coord"]))
        for cell in cells
    ]
    simple_clue_ratio = sum(1 for w in complexities if w <= 0.30) / len(cells)
    complex_clue_ratio = sum(1 for w in complexities if w >= 0.65) / len(cells)
    mean_clue_complexity = sum(complexities) / len(cells)

    # Deduction chain stats
    n_steps = len(hint_sequence)
    if n_steps > 0:
        multi_clue_steps = sum(1 for s in hint_sequence if len(s.support) >= 2)
        deep_clue_steps = sum(1 for s in hint_sequence if len(s.support) >= 3)
        multi_clue_ratio = multi_clue_steps / n_steps
        avg_support = sum(len(s.support) for s in hint_sequence) / n_steps
        max_support = max(len(s.support) for s in hint_sequence)
        non_up_steps = sum(1 for s in hint_sequence if s.non_up)
        non_up_ratio = non_up_steps / n_steps

        actual_order = [s.coord for s in hint_sequence]
        row_major_hidden = [c["coord"] for c in cells if not c["is_revealed_initially"]]
        if len(actual_order) == len(row_major_hidden):
            non_row_major_ratio = (
                sum(1 for a, b in zip(actual_order, row_major_hidden) if a != b)
                / len(actual_order)
            )
        else:
            non_row_major_ratio = 0.0
    else:
        multi_clue_steps = 0
        deep_clue_steps = 0
        multi_clue_ratio = 0.0
        avg_support = 0.0
        max_support = 0
        non_up_steps = 0
        non_up_ratio = 0.0
        non_row_major_ratio = 0.0

    simple_factor = 1.0 - simple_clue_ratio
    complex_factor = complex_clue_ratio
    deduction_factor = (
        0.45 * multi_clue_ratio
        + 0.25 * min(1.0, avg_support / 2.5)
        + 0.30 * non_up_ratio
    )
    scarcity_factor = (
        0.45 * (1.0 - initial_revealed / (size * size))
        + 0.55 * min(1.0, wave_count / max(1.0, 0.55 * max(1, hidden_cells)))
    )
    scale_factor = {3: 0.35, 4: 0.70, 5: 1.00}.get(size, 1.0)
    score = round(
        100.0
        * (
            0.25 * simple_factor
            + 0.20 * complex_factor
            + 0.30 * deduction_factor
            + 0.15 * scarcity_factor
            + 0.10 * scale_factor
        ),
        1,
    )
    tier = _tier_for_score(score)
    max_dep_depth = compute_max_dep_depth(document, hint_sequence)
    if measure_minimality and uniqueness == "UNIQUE":
        essential_clues, essential_clue_ratio = compute_minimality(document)
    else:
        essential_clues, essential_clue_ratio = 0, 0.0

    return DifficultyReport(
        puzzle_id=puzzle_id,
        path=path,
        size=size,
        initial_revealed=initial_revealed,
        hidden_cells=hidden_cells,
        uniqueness=uniqueness,
        status=terminal_status,
        clue_counts=dict(sorted(clue_counts.items())),
        region_counts=dict(sorted(region_counts.items())),
        simple_clue_ratio=round(simple_clue_ratio, 4),
        complex_clue_ratio=round(complex_clue_ratio, 4),
        mean_clue_complexity=round(mean_clue_complexity, 4),
        multi_clue_steps=multi_clue_steps,
        deep_clue_steps=deep_clue_steps,
        multi_clue_ratio=round(multi_clue_ratio, 4),
        avg_support=round(avg_support, 4),
        max_support=max_support,
        non_up_steps=non_up_steps,
        non_up_ratio=round(non_up_ratio, 4),
        wave_count=wave_count,
        non_row_major_ratio=round(non_row_major_ratio, 4),
        decisions_default=decisions_default,
        propagations_default=propagations_default,
        backtracks_default=backtracks_default,
        runtime_ms_default=round(runtime_ms_default, 2),
        decisions_dlis=decisions_dlis,
        propagations_dlis=propagations_dlis,
        backtracks_dlis=backtracks_dlis,
        runtime_ms_dlis=round(runtime_ms_dlis, 2),
        score=score,
        tier=tier,
        hint_sequence=hint_sequence,
        essential_clues=essential_clues,
        essential_clue_ratio=essential_clue_ratio,
        max_dep_depth=max_dep_depth,
    )


def format_difficulty_markdown(reports: list[DifficultyReport]) -> str:
    """Format a list of DifficultyReport entries as a clean Markdown summary table."""
    lines = [
        "# Griductive Dataset Difficulty Audit",
        "",
        "| Puzzle | N | Init | Uniq | Status | Score | Tier | Multi>=2 | Deep>=3 | AvgSup | MaxSup | Non-UP | Waves | Depth | Ess. | NonRM | Def Dec/BT (ms) | DLIS Dec/BT (ms) |",
        "| --- | ---: | ---: | --- | --- | ---: | --- | --- | --- | ---: | ---: | --- | ---: | ---: | --- | ---: | --- | --- |",
    ]
    for r in reports:
        total_cells = r.initial_revealed + r.hidden_cells
        multi_str = f"{r.multi_clue_steps}/{r.hidden_cells} ({r.multi_clue_ratio*100:.0f}%)"
        deep_str = f"{r.deep_clue_steps}/{r.hidden_cells}"
        nonup_str = f"{r.non_up_steps}/{r.hidden_cells} ({r.non_up_ratio*100:.0f}%)"
        ess_str = f"{r.essential_clues}/{total_cells} ({r.essential_clue_ratio*100:.0f}%)"
        def_str = f"{r.decisions_default}/{r.backtracks_default} ({r.runtime_ms_default:.1f})"
        dlis_str = f"{r.decisions_dlis}/{r.backtracks_dlis} ({r.runtime_ms_dlis:.1f})"
        lines.append(
            f"| {r.path or r.puzzle_id} | {r.size} | {r.initial_revealed} | {r.uniqueness} | {r.status} "
            f"| {r.score:.1f} | {r.tier} | {multi_str} | {deep_str} | {r.avg_support:.2f} | {r.max_support} "
            f"| {nonup_str} | {r.wave_count} | {r.max_dep_depth} | {ess_str} | {r.non_row_major_ratio*100:.0f}% | {def_str} | {dlis_str} |"
        )
    lines.append("")
    return "\n".join(lines)


def _discover_non_edge_puzzles(dataset: Path) -> list[Path]:
    paths = sorted(dataset.rglob("*.json"))
    return [
        p for p in paths
        if "edge" not in p.name and "broken" not in p.name and p.parent.name != "edge_cases"
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/puzzles"))
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args(argv)

    dataset = args.dataset.resolve()
    paths = _discover_non_edge_puzzles(dataset)
    reports = [
        score_puzzle(
            json.loads(p.read_text(encoding="utf-8-sig")),
            path=p.relative_to(dataset).as_posix(),
            check_dlis=True,
            verify_uniqueness=True,
        )
        for p in paths
    ]
    md = format_difficulty_markdown(reports)
    print(md)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(md, encoding="utf-8")
    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps([asdict(r) for r in reports], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
