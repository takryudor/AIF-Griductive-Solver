"""Behavioral checks for measured public inference, batch isolation and reports."""
import csv
import json
import os
from pathlib import Path

import pytest

from src.agent import LogicAgent
from src.engine import Board, GameEngine
from src.experiments.benchmark import ROOT, discover_puzzles, execute_trial, main, run_trial
from src.experiments.reporting import summarize, write_report
from src.experiments.runners import BenchmarkContext, TrialResult, _PublicEngineProxy
from src.solver import DPLLMetrics, SolveResult

DATA = ROOT / "data/puzzles"
CORE_PATHS = sorted(p for size in (3, 4, 5) for p in (DATA / f"{size}x{size}").glob("*.json"))
EXTENSION_PATHS = sorted((DATA / "extensions").glob("*.json"))


@pytest.mark.parametrize("path", CORE_PATHS, ids=lambda p: p.stem)
def test_reference_runner_solves_core_and_counts_all_reveals(path: Path) -> None:
    row = execute_trial(path, DATA, 1, "reference-core")
    assert row.status == "SOLVED", row.error
    assert row.runner == "reference-core" and row.metrics_complete
    assert row.primary_vars == row.size ** 2 and row.aux_vars == 0
    assert row.final_revealed == row.size ** 2
    assert row.deduction_steps == row.final_revealed - row.initial_revealed
    assert row.sat_calls == row.sat_calls_completed >= 2 * row.deduction_steps + 1
    assert row.clauses_peak == row.clauses_final >= row.clauses_initial
    assert row.runtime_ms >= row.solver_runtime_ms >= 0
    assert len(row.puzzle_sha256) == 64


@pytest.mark.parametrize("filename, expected", [
    ("puzzle_edge_ambiguous.json", "AMBIGUOUS"),
    ("puzzle_edge_inconsistent.json", "INCONSISTENT"),
])
def test_reference_runner_stops_without_guessing(filename: str, expected: str) -> None:
    row = execute_trial(DATA / "edge_cases" / filename, DATA, 1, "reference-core")
    assert row.status == expected
    assert row.deduction_steps == 0
    assert row.final_revealed == row.initial_revealed
    assert row.metrics_complete


def test_extensions_stay_in_results_with_unavailable_metrics() -> None:
    paths = discover_puzzles(DATA)
    extensions = [p for p in paths if p.parent.name == "extensions"]
    assert len(extensions) >= 3
    for path in extensions:
        row = execute_trial(path, DATA, 1, "reference-core")
        assert row.status == "UNSUPPORTED"
        assert row.size is not None and row.puzzle_id == path.stem
        assert row.primary_vars is row.aux_vars is row.clauses_initial is None
        assert row.decisions is row.propagations is row.backtracks is None
        assert row.sat_calls == 0 and not row.metrics_complete


def _almost_finished(path: Path, *, inconsistent_last: bool) -> Path:
    coords = [f"{col}{row}" for row in range(1, 4) for col in "ABC"]
    cells = [{"coord": c, "name": c, "role": "Teacher",
              "secret_role": "CRIMINAL" if c == "C3" else "INNOCENT",
              "is_revealed_initially": c != "C3", "clue": {
                  "id": f"clue_{c}", "type": "FACT",
                  "params": {"target": c, "status": "CRIMINAL" if c == "C3" else "INNOCENT"},
                  "description": f"Role of {c}",
              }} for c in coords]
    cells[0]["clue"]["params"] = {"target": "C3", "status": "CRIMINAL"}
    if inconsistent_last:
        cells[-1]["clue"]["params"] = {"target": "A1", "status": "CRIMINAL"}
    path.write_text(json.dumps({"puzzle_id": path.stem, "size": 3, "cells": cells}), encoding="utf-8")
    return path


def test_last_revealed_clue_is_checked_and_assumptions_not_counted_as_kb(tmp_path: Path) -> None:
    path = _almost_finished(tmp_path / "last.json", inconsistent_last=True)
    row = execute_trial(path, tmp_path, 1, "reference-core")
    assert row.status == "INCONSISTENT"
    assert row.deduction_steps == 1 and row.final_revealed == 9
    assert row.sat_calls == row.sat_calls_completed == 3
    assert row.clauses_initial == 16 and row.clauses_final == row.clauses_peak == 18


def test_every_sat_call_metrics_is_added_including_unsat() -> None:
    class Solver:
        def solve(self, formula, num_vars):
            return SolveResult("UNSAT" if formula else "SAT", {}, DPLLMetrics(2, 3, 4, 5.0))
    row = TrialResult("p.json", ".", 1, "test")
    context = BenchmarkContext(Path("p.json"), row)
    context.solver.delegate = Solver()
    context.solver.solve([], 1)
    context.solver.solve([[]], 1)
    assert (row.sat_calls, row.sat_calls_completed) == (2, 2)
    assert (row.decisions, row.propagations, row.backtracks, row.solver_runtime_ms) == (4, 6, 8, 10.0)


def test_checkpoint_io_is_not_included_in_inference_runtime(monkeypatch) -> None:
    clock = [0.0]
    snapshots = []
    def slow_checkpoint(document):
        snapshots.append(document)
        clock[0] += 5.0
    monkeypatch.setattr("src.experiments.runners.perf_counter", lambda: clock[0])
    row = TrialResult("p.json", ".", 1, "test")
    context = BenchmarkContext(Path("p.json"), row, slow_checkpoint)
    context.publish(force=True)
    clock[0] += 2.0  # Two seconds of real workload between snapshots.
    context.publish(force=True)
    assert row.runtime_ms == 2000
    assert snapshots[-1]["checkpoint_io_ms"] == 5000
    assert clock[0] == 12.0


def test_invalid_json_records_error_and_keeps_path(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{broken", encoding="utf-8")
    row = execute_trial(path, tmp_path, 2, "reference-core")
    assert row.path == "bad.json" and row.repeat == 2
    assert row.status == "ERROR" and "JSONDecodeError" in row.error
    assert row.sat_calls == 0 and not row.metrics_complete


def test_timeout_kills_worker_keeps_partial_metrics_and_next_trial_runs(tmp_path: Path, monkeypatch) -> None:
    module = tmp_path / "slow_runner.py"
    module.write_text(
        "import time\nfrom src.experiments.runners import reference_core\n"
        "def run(context):\n"
        "    class Slow:\n"
        "        def solve(self, formula, num_vars):\n"
        "            time.sleep(30)\n"
        "    context.solver.delegate = Slow()\n"
        "    return reference_core(context)\n", encoding="utf-8",
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path) + os.pathsep + str(ROOT))
    path = _almost_finished(tmp_path / "p.json", inconsistent_last=False)
    row = run_trial(path, tmp_path, 1, "slow_runner:run", timeout=2.0)
    assert row.status == "TIMEOUT" and not row.metrics_complete
    assert row.wall_time_ms < 6000
    assert row.sat_calls == 1 and row.sat_calls_completed == 0
    assert row.clauses_initial == 16 and row.deduction_steps == 0
    assert row.decisions is None  # A running call has no fabricated metrics.
    next_row = run_trial(path, tmp_path, 2, "reference-core", timeout=3.0)
    assert next_row.status == "SOLVED" and next_row.deduction_steps == 1


def test_summary_preserves_failures_and_does_not_average_them(tmp_path: Path) -> None:
    rows = [
        TrialResult("a.json", "3x3", 1, "test", size=3, status="SOLVED", runtime_ms=10, metrics_complete=True),
        TrialResult("a.json", "3x3", 2, "test", size=3, status="SOLVED", runtime_ms=20, metrics_complete=True),
        TrialResult("b.json", "3x3", 1, "test", size=3, status="TIMEOUT", runtime_ms=999),
        TrialResult("c.json", "extensions", 1, "test", size=3, status="UNSUPPORTED"),
    ]
    summary = summarize(rows)
    core = next(s for s in summary if s["dataset"] == "3x3")
    assert core["trials"] == 3 and core["solved"] == 2 and core["mean_runtime_ms"] == 15
    assert core["statuses"] == {"SOLVED": 2, "TIMEOUT": 1}
    extensions = next(s for s in summary if s["dataset"] == "extensions")
    assert extensions["mean_runtime_ms"] is None
    write_report(rows, tmp_path, plots=False)
    with (tmp_path / "benchmark_results.csv").open(newline="", encoding="utf-8") as handle:
        records = list(csv.DictReader(handle))
    assert len(records) == 4 and records[-1]["primary_vars"] == ""
    markdown = (tmp_path / "benchmark_results.md").read_text()
    assert "TIMEOUT: 1" in markdown and "UNSUPPORTED: 1" in markdown and "n/a" in markdown


def test_cli_repeats_are_fresh_and_exports_manifest(tmp_path: Path) -> None:
    dataset, output = tmp_path / "puzzles", tmp_path / "report"
    dataset.mkdir()
    _almost_finished(dataset / "p.json", inconsistent_last=False)
    assert main(["--dataset", str(dataset), "--output", str(output), "--repeats", "2", "--no-plots"]) == 0
    with (output / "benchmark_results.csv").open(newline="", encoding="utf-8") as handle:
        records = list(csv.DictReader(handle))
    assert [r["repeat"] for r in records] == ["1", "2"]
    for field in ("deduction_steps", "sat_calls", "clauses_initial", "clauses_final", "decisions", "propagations"):
        assert records[0][field] == records[1][field]
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["status"] == "COMPLETE" and manifest["trial_count"] == 2
    assert not manifest["plots_requested"]


def test_interrupted_batch_keeps_completed_rows(tmp_path: Path, monkeypatch) -> None:
    dataset, output = tmp_path / "puzzles", tmp_path / "report"
    dataset.mkdir()
    _almost_finished(dataset / "p.json", inconsistent_last=False)
    attempts = []
    def interrupted(path, root, repeat, runner, timeout):
        attempts.append(repeat)
        if repeat == 2:
            raise KeyboardInterrupt()
        return execute_trial(path, root, repeat, runner)
    monkeypatch.setattr("src.experiments.benchmark.run_trial", interrupted)
    assert main(["--dataset", str(dataset), "--output", str(output), "--no-plots"]) == 130
    assert attempts == [1, 2]
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["status"] == "INTERRUPTED" and manifest["trial_count"] == 1
    with (output / "benchmark_results.csv").open(newline="", encoding="utf-8") as handle:
        records = list(csv.DictReader(handle))
    assert len(records) == 1 and records[0]["status"] == "SOLVED"


def test_plot_failure_keeps_tables_and_removes_stale_charts(tmp_path: Path, monkeypatch) -> None:
    dataset, output = tmp_path / "puzzles", tmp_path / "report"
    dataset.mkdir()
    _almost_finished(dataset / "p.json", inconsistent_last=False)
    (output / "img").mkdir(parents=True)
    old_chart = output / "img/runtime_by_size.png"
    old_chart.write_bytes(b"outdated chart")
    def unavailable(*args):
        raise ImportError("matplotlib unavailable")
    monkeypatch.setattr("src.experiments.reporting.plot_results", unavailable)
    assert main(["--dataset", str(dataset), "--output", str(output), "--repeats", "1"]) == 2
    manifest = json.loads((output / "manifest.json").read_text())
    assert manifest["status"] == "REPORT_ERROR"
    assert (output / "benchmark_results.csv").exists()
    assert "![Runtime" not in (output / "benchmark_results.md").read_text()
    assert not old_chart.exists()


def test_empty_dataset_is_not_silently_reported(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="No puzzle"):
        discover_puzzles(tmp_path)


def test_output_cannot_pollute_dataset(tmp_path: Path) -> None:
    _almost_finished(tmp_path / "p.json", inconsistent_last=False)
    with pytest.raises(SystemExit) as error:
        main(["--dataset", str(tmp_path), "--output", str(tmp_path / "report"), "--no-plots"])
    assert error.value.code == 2
    assert not (tmp_path / "report").exists()


@pytest.mark.parametrize("has_solved", [True, False])
def test_headless_chart_exports_are_valid_pngs(tmp_path: Path, monkeypatch, has_solved: bool) -> None:
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / ".matplotlib"))
    from matplotlib.image import imread
    rows = [TrialResult("p.json", "3x3", 1, "test", size=3, status="UNSUPPORTED")]
    if has_solved:
        rows.append(TrialResult("good.json", "3x3", 1, "test", size=3, status="SOLVED",
                                runtime_ms=3.0, propagations=10, backtracks=0, metrics_complete=True))
    write_report(rows, tmp_path, plots=True)
    for name in ("runtime_by_size.png", "propagations_vs_backtracks.png"):
        image = imread(tmp_path / "img" / name)
        assert image.ndim == 3 and image.shape[2] in (3, 4)
        assert image.shape[1] >= 1000 and image.shape[0] >= 600
    assert "img/runtime_by_size.png" in (tmp_path / "benchmark_results.md").read_text()


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf")])
def test_invalid_timeout_is_rejected(timeout: float) -> None:
    with pytest.raises(ValueError, match="timeout"):
        run_trial(DATA / "3x3/puzzle_3x3_01.json", DATA, 1, "reference-core", timeout)


@pytest.mark.parametrize("path", CORE_PATHS, ids=lambda p: p.stem)
def test_logic_agent_runner_solves_core_puzzles(path: Path) -> None:
    row = execute_trial(path, DATA, 1, "logic-agent")
    assert row.status == "SOLVED", row.error
    assert row.runner == "logic-agent" and row.metrics_complete
    assert row.primary_vars == row.size ** 2 and row.aux_vars == 0
    assert row.final_revealed == row.size ** 2
    assert row.deduction_steps == row.final_revealed - row.initial_revealed
    assert row.sat_calls == row.sat_calls_completed > 0
    assert row.clauses_peak >= row.clauses_final >= row.clauses_initial
    assert row.runtime_ms >= row.solver_runtime_ms >= 0


@pytest.mark.parametrize("path", EXTENSION_PATHS, ids=lambda p: p.stem)
def test_logic_agent_runner_solves_extension_puzzles_with_aux_vars(path: Path) -> None:
    row = execute_trial(path, DATA, 1, "logic-agent")
    assert row.status == "SOLVED", row.error
    assert row.runner == "logic-agent" and row.metrics_complete
    assert row.primary_vars == row.size ** 2
    assert row.aux_vars is not None and row.aux_vars > 0
    assert row.final_revealed == row.size ** 2
    assert row.deduction_steps == row.final_revealed - row.initial_revealed
    assert row.sat_calls == row.sat_calls_completed > 0


@pytest.mark.parametrize("filename, expected, min_calls", [
    ("puzzle_edge_ambiguous.json", "AMBIGUOUS", 1),
    ("puzzle_edge_inconsistent.json", "INCONSISTENT", 1),
])
def test_logic_agent_runner_handles_edge_cases(filename: str, expected: str, min_calls: int) -> None:
    row = execute_trial(DATA / "edge_cases" / filename, DATA, 1, "logic-agent")
    assert row.status == expected, row.error
    assert row.deduction_steps == 0
    assert row.final_revealed == row.initial_revealed
    assert row.sat_calls == row.sat_calls_completed >= min_calls
    assert row.metrics_complete


def test_logic_agent_runner_checks_last_revealed_clue_and_keeps_full_kb_counts(tmp_path: Path) -> None:
    path = _almost_finished(tmp_path / "last.json", inconsistent_last=True)
    row = execute_trial(path, tmp_path, 1, "logic-agent")
    assert row.status == "INCONSISTENT", row.error
    assert row.deduction_steps == 1 and row.final_revealed == 9
    assert row.clauses_initial == 16 and row.clauses_final == row.clauses_peak == 18
    assert row.sat_calls == row.sat_calls_completed > 0


@pytest.mark.parametrize("relative_path", [
    "3x3/puzzle_3x3_01.json",
    "extensions/puzzle_ext_mixed_4x4_01.json",
])
def test_logic_agent_zero_knowledge_and_trace_matches_counters(relative_path: str) -> None:
    path = DATA / relative_path
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    row = TrialResult(
        relative_path, Path(relative_path).parent.as_posix(), 1, "logic-agent",
        puzzle_id=document["puzzle_id"], size=document["size"],
    )
    context = BenchmarkContext(path, row)
    context.document = document

    engine = GameEngine(Board(document))
    proxy = _PublicEngineProxy(engine)
    with pytest.raises(AttributeError):
        _ = proxy._board  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        _ = proxy._cells  # type: ignore[attr-defined]

    agent = LogicAgent(proxy, solver=context.solver)
    initially_hidden = len(engine.get_unrevealed_coords())
    for _ in range(initially_hidden):
        step = agent.step()
        assert step["status"] == "PROVED"

    assert len(agent.trace.steps) == initially_hidden
    trace_queries = [query for step in agent.trace.steps for query in step["queries"]]
    assert row.sat_calls == row.sat_calls_completed == len(trace_queries)
    assert row.decisions == sum(query["metrics"]["decisions"] for query in trace_queries)
    assert row.propagations == sum(query["metrics"]["propagations"] for query in trace_queries)
    assert row.backtracks == sum(query["metrics"]["backtracks"] for query in trace_queries)

    final_step = agent.step()
    assert final_step["status"] == "SOLVED"
    assert row.sat_calls == row.sat_calls_completed == len(trace_queries) + 1


def test_logic_agent_module_spec_and_cli_report(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / ".matplotlib"))
    from matplotlib.image import imread

    core_row = execute_trial(DATA / "3x3/puzzle_3x3_01.json", DATA, 1, "src.experiments.runners:logic_agent")
    assert core_row.status == "SOLVED" and core_row.runner == "src.experiments.runners:logic_agent"

    dataset, output = tmp_path / "puzzles", tmp_path / "report"
    (dataset / "core").mkdir(parents=True)
    (dataset / "extensions").mkdir(parents=True)
    (dataset / "core" / "puzzle_3x3_01.json").write_text(
        (DATA / "3x3/puzzle_3x3_01.json").read_text(encoding="utf-8"), encoding="utf-8",
    )
    (dataset / "extensions" / "puzzle_ext_parity_3x3_01.json").write_text(
        (DATA / "extensions/puzzle_ext_parity_3x3_01.json").read_text(encoding="utf-8"), encoding="utf-8",
    )

    assert main(["--dataset", str(dataset), "--output", str(output), "--runner", "logic-agent", "--repeats", "1"]) == 0
    with (output / "benchmark_results.csv").open(newline="", encoding="utf-8") as handle:
        records = list(csv.DictReader(handle))
    assert len(records) == 2 and all(record["status"] == "SOLVED" for record in records)
    assert int(records[1]["aux_vars"]) > 0

    markdown = (output / "benchmark_results.md").read_text(encoding="utf-8")
    assert "Reference-core results measure the experiment harness" not in markdown
    assert "Logic-agent results measure TV3's real LogicAgent" in markdown
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "COMPLETE" and manifest["runner"] == "logic-agent"
    for name in ("runtime_by_size.png", "propagations_vs_backtracks.png"):
        image = imread(output / "img" / name)
        assert image.ndim == 3 and image.shape[2] in (3, 4)


def test_reporting_csv_roundtrip_core_ext_plots_and_runner_comparison(tmp_path: Path, monkeypatch) -> None:
    from src.experiments.reporting import load_trials_csv, main as reporting_main, plot_comparison, plot_results

    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / ".matplotlib"))
    from matplotlib.image import imread

    rows_ref = [
        TrialResult(
            "3x3/p1.json", "3x3", 1, "reference-core", puzzle_id="p1", size=3, status="SOLVED",
            sat_calls=20, sat_calls_completed=20, decisions=0, propagations=120, backtracks=0,
            solver_runtime_ms=1.0, runtime_ms=2.0, metrics_complete=True,
        ),
        TrialResult(
            "3x3/p1.json", "3x3", 2, "reference-core", puzzle_id="p1", size=3, status="SOLVED",
            sat_calls=20, sat_calls_completed=20, decisions=0, propagations=120, backtracks=0,
            solver_runtime_ms=1.1, runtime_ms=2.2, metrics_complete=True,
        ),
        TrialResult(
            "extensions/ext1.json", "extensions", 1, "reference-core", puzzle_id="ext1", size=3, status="UNSUPPORTED",
            metrics_complete=False, error="unsupported",
        ),
    ]
    rows_agent = [
        TrialResult(
            "3x3/p1.json", "3x3", 1, "logic-agent", puzzle_id="p1", size=3, status="SOLVED",
            sat_calls=80, sat_calls_completed=80, decisions=6, propagations=400, backtracks=0,
            solver_runtime_ms=3.2, runtime_ms=5.4, metrics_complete=True,
        ),
        TrialResult(
            "5x5/p3.json", "5x5", 1, "logic-agent", puzzle_id="p3", size=5, status="SOLVED",
            sat_calls=700, sat_calls_completed=700, decisions=180, propagations=9000, backtracks=42,
            solver_runtime_ms=140.0, runtime_ms=195.0, metrics_complete=True,
        ),
        TrialResult(
            "extensions/ext1.json", "extensions", 1, "logic-agent", puzzle_id="ext1", size=3, status="SOLVED",
            sat_calls=109, sat_calls_completed=109, decisions=0, propagations=880, backtracks=0,
            solver_runtime_ms=4.0, runtime_ms=7.5, metrics_complete=True,
        ),
    ]

    ref_dir = tmp_path / "ref"
    agent_dir = tmp_path / "agent"
    write_report(rows_ref, ref_dir, plots=False)
    write_report(rows_agent, agent_dir, plots=False)

    loaded_ref = load_trials_csv(ref_dir / "benchmark_results.csv")
    loaded_agent = load_trials_csv(agent_dir / "benchmark_results.csv")
    assert loaded_ref == rows_ref
    assert loaded_agent == rows_agent

    plot_results(loaded_agent, agent_dir / "img")
    for name in ("runtime_by_size.png", "propagations_vs_backtracks.png"):
        image = imread(agent_dir / "img" / name)
        assert image.ndim == 3 and image.shape[2] in (3, 4)
        assert image.shape[1] >= 1000 and image.shape[0] >= 600

    compare_png = tmp_path / "compare.png"
    plot_comparison(loaded_ref + loaded_agent, compare_png)
    image = imread(compare_png)
    assert image.ndim == 3 and image.shape[2] in (3, 4)
    assert image.shape[1] >= 1000 and image.shape[0] >= 600

    cli_compare = tmp_path / "compare_cli.png"
    assert reporting_main([
        "--compare", str(ref_dir / "benchmark_results.csv"), str(agent_dir / "benchmark_results.csv"),
        "--output", str(cli_compare),
    ]) == 0
    assert cli_compare.exists()


def test_logic_agent_dlis_runner_solves_core_and_extension() -> None:
    core_row = execute_trial(DATA / "3x3/puzzle_3x3_01.json", DATA, 1, "logic-agent-dlis")
    assert core_row.status == "SOLVED" and core_row.runner == "logic-agent-dlis"
    assert core_row.metrics_complete and core_row.aux_vars == 0

    ext_row = execute_trial(DATA / "extensions/puzzle_ext_parity_3x3_01.json", DATA, 1, "logic-agent-dlis")
    assert ext_row.status == "SOLVED" and ext_row.runner == "logic-agent-dlis"
    assert ext_row.metrics_complete and (ext_row.aux_vars or 0) > 0
