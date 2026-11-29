"""Reproducible, process-isolated dataset benchmarks. See experiments/README.md."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import importlib
from importlib.metadata import PackageNotFoundError, version
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from time import perf_counter
from typing import Callable

from .runners import BenchmarkContext, STATUSES, TrialResult, UnsupportedPuzzleError, logic_agent, logic_agent_dlis, reference_core

ROOT = Path(__file__).resolve().parents[2]


def resolve_runner(spec: str) -> Callable[[BenchmarkContext], str]:
    if spec == "reference-core":
        return reference_core
    if spec == "logic-agent":
        return logic_agent
    if spec == "logic-agent-dlis":
        return logic_agent_dlis
    module, separator, name = spec.partition(":")
    if not separator or not module or not name:
        raise ValueError("Runner must be reference-core, logic-agent, logic-agent-dlis, or module:function")
    runner = getattr(importlib.import_module(module), name)
    if not callable(runner):
        raise ValueError(f"Runner is not callable: {spec}")
    return runner


def discover_puzzles(dataset: Path) -> list[Path]:
    if not dataset.is_dir():
        raise ValueError(f"Dataset directory does not exist: {dataset}")
    paths = sorted(dataset.rglob("*.json"))
    if not paths:
        raise ValueError(f"No puzzle JSON files found under {dataset}")
    return paths


def _row_for(path: Path, dataset: Path, repeat: int, runner: str) -> TrialResult:
    relative = path.relative_to(dataset)
    return TrialResult(path=relative.as_posix(), dataset=relative.parent.as_posix(),
                       repeat=repeat, runner=runner)


def _atomic_json(path: Path, document: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def execute_trial(
    path: Path, dataset: Path, repeat: int, runner_spec: str,
    checkpoint: Callable[[dict], None] | None = None,
) -> TrialResult:
    """Run one trial in the current process (isolated by run_trial in the CLI)."""
    row = _row_for(path, dataset, repeat, runner_spec)
    context = BenchmarkContext(path, row, checkpoint)
    context.publish(force=True)
    try:
        raw = path.read_bytes()
        row.puzzle_sha256 = hashlib.sha256(raw).hexdigest()
        document = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(document, dict):
            raise ValueError("Puzzle JSON must be an object")
        row.puzzle_id = document.get("puzzle_id") if isinstance(document.get("puzzle_id"), str) else None
        size = document.get("size")
        row.size = size if type(size) is int and size in (3, 4, 5) else None
        if row.size is None:
            raise ValueError("Puzzle size must be 3, 4, or 5")
        context.document = document
        context.publish(force=True)
        status = resolve_runner(runner_spec)(context)
        if status not in STATUSES - {"ERROR", "TIMEOUT", "UNSUPPORTED"}:
            raise ValueError(f"Runner returned an invalid terminal status: {status}")
        if row.primary_vars is None or row.clauses_initial is None or row.initial_revealed is None:
            raise ValueError("Runner did not report KB variable/clause counts and public state")
        if row.sat_calls == 0 or row.sat_calls != row.sat_calls_completed:
            raise ValueError("Runner must route completed SAT calls through context.solver")
        if status == "SOLVED" and row.final_revealed != row.size ** 2:
            raise ValueError("Runner reported SOLVED before all cards were revealed")
        row.status, row.metrics_complete = status, True
    except UnsupportedPuzzleError as exc:
        row.status, row.error = "UNSUPPORTED", str(exc)
    except Exception as exc:
        row.status, row.error = "ERROR", f"{type(exc).__name__}: {exc}"
    context.publish(force=True)
    return row


def run_trial(path: Path, dataset: Path, repeat: int, runner: str, timeout: float) -> TrialResult:
    """A hard wall-time limit per process, with the last atomic metrics snapshot."""
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be positive and finite")
    path, dataset = path.resolve(), dataset.resolve()
    row = _row_for(path, dataset, repeat, runner)
    started = perf_counter()
    with tempfile.TemporaryDirectory(prefix="griductive-benchmark-") as folder:
        progress = Path(folder) / "progress.json"
        command = [sys.executable, "-m", "src.experiments.benchmark", "--worker", str(path),
                   "--dataset", str(dataset), "--progress", str(progress),
                   "--runner", runner, "--repeat-index", str(repeat)]
        process = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        timed_out = False
        try:
            _, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            _, stderr = process.communicate()
        except BaseException:
            # Ctrl+C must not leave a worker running after its temp directory
            # and parent session have gone away.
            if process.poll() is None:
                process.kill()
            process.communicate()
            raise
        if progress.exists():
            row = TrialResult(**json.loads(progress.read_text(encoding="utf-8")))
        row.wall_time_ms = (perf_counter() - started) * 1000
        if timed_out:
            row.status, row.metrics_complete = "TIMEOUT", False
            row.error = f"Exceeded wall-time limit of {timeout:g}s; metrics are last-checkpoint partial values"
        elif process.returncode != 0:
            row.status, row.metrics_complete = "ERROR", False
            row.error = f"Worker exited with code {process.returncode}: {stderr[-2000:].strip()}"
        elif not progress.exists():
            row.status, row.error = "ERROR", "Worker exited without a result snapshot"
    return row


def _revision() -> dict:
    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=ROOT, stderr=subprocess.DEVNULL, text=True).strip()
    try:
        return {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain"))}
    except (OSError, subprocess.CalledProcessError):
        return {"commit": None, "dirty": None}


def _source_hashes() -> dict[str, str]:
    paths = [path for folder in ("experiments", "engine", "logic", "solver", "agent")
             for path in (ROOT / "src" / folder).rglob("*.py")]
    return {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(paths)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "data/puzzles")
    parser.add_argument("--output", type=Path, default=ROOT / "reports/benchmark")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=10.0, help="Hard seconds per trial, including worker startup")
    parser.add_argument("--runner", default="reference-core", help="reference-core, logic-agent, logic-agent-dlis, or module:function adapter")
    parser.add_argument("--no-plots", action="store_true")
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--progress", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--repeat-index", type=int, default=1, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.worker is not None:
        if args.progress is None:
            parser.error("worker requires a progress path")
        execute_trial(args.worker, args.dataset, args.repeat_index, args.runner,
                      lambda document: _atomic_json(args.progress, document))
        return 0
    if args.repeats < 1 or not math.isfinite(args.timeout) or args.timeout <= 0:
        parser.error("repeats must be >= 1 and timeout must be positive and finite")
    try:
        resolve_runner(args.runner)
        paths = discover_puzzles(args.dataset.resolve())
    except (ValueError, ImportError, AttributeError) as exc:
        parser.error(str(exc))
    from .reporting import write_report
    if args.output.resolve().is_relative_to(args.dataset.resolve()):
        parser.error("Output must be outside the dataset directory to avoid benchmarking generated JSON")
    args.output.mkdir(parents=True, exist_ok=True)
    # Remove only this report's generated charts, so --no-plots or a failed
    # plotting run cannot leave images from an earlier measurement set.
    from .reporting import CHART_NAMES
    for name in CHART_NAMES:
        (args.output / "img" / name).unlink(missing_ok=True)
    try:
        matplotlib_version = version("matplotlib")
    except PackageNotFoundError:
        matplotlib_version = None
    manifest = {
        "schema_version": 1,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "python": sys.version, "platform": platform.platform(), "revision": _revision(),
        "source_sha256": _source_hashes(), "matplotlib_version": matplotlib_version,
        "dataset": str(args.dataset.resolve()), "runner": args.runner,
        "repeats": args.repeats, "timeout_seconds": args.timeout,
        "puzzle_count": len(paths), "plots_requested": not args.no_plots,
        "status": "RUNNING",
    }
    _atomic_json(args.output / "manifest.json", manifest)
    rows = []
    try:
        for path in paths:
            for repeat in range(1, args.repeats + 1):
                row = run_trial(path, args.dataset.resolve(), repeat, args.runner, args.timeout)
                rows.append(row)
                print(f"{row.path} [{repeat}/{args.repeats}] {row.status}", flush=True)
                # Keep completed trials on disk even if a later trial is interrupted.
                write_report(rows, args.output, plots=False)
    except KeyboardInterrupt:
        manifest.update(status="INTERRUPTED", trial_count=len(rows))
        _atomic_json(args.output / "manifest.json", manifest)
        return 130
    try:
        write_report(rows, args.output, plots=not args.no_plots)
    except Exception as exc:
        manifest.update(status="REPORT_ERROR", error=f"{type(exc).__name__}: {exc}")
        _atomic_json(args.output / "manifest.json", manifest)
        print(f"Tables saved; chart generation failed: {exc}", file=sys.stderr)
        return 2
    manifest.update(status="COMPLETE", trial_count=len(rows))
    _atomic_json(args.output / "manifest.json", manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
