"""CSV, Markdown and headless matplotlib exports for measured trials."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from dataclasses import asdict, fields
import os
from pathlib import Path
from statistics import mean, stdev

from .runners import TrialResult

CHART_NAMES = ("runtime_by_size.png", "propagations_vs_backtracks.png")


def _display(value: object) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def _table(headers: list[str], rows: list[list[object]]) -> str:
    return "\n".join([
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
        *("| " + " | ".join(_display(cell) for cell in row) + " |" for row in rows),
    ])


def summarize(rows: list[TrialResult]) -> list[dict]:
    groups: dict[tuple, list[TrialResult]] = defaultdict(list)
    for row in rows:
        groups[(row.runner, row.dataset, row.size)].append(row)
    result = []
    for (runner, dataset, size), trials in sorted(groups.items(), key=lambda item: str(item[0])):
        solved = [r.runtime_ms for r in trials if r.status == "SOLVED" and r.metrics_complete]
        result.append({
            "runner": runner, "dataset": dataset, "size": size,
            "trials": len(trials), "solved": len(solved),
            "statuses": dict(sorted(Counter(r.status for r in trials).items())),
            "mean_runtime_ms": mean(solved) if solved else None,
            "stdev_runtime_ms": stdev(solved) if len(solved) > 1 else (0.0 if solved else None),
        })
    return result


def write_report(rows: list[TrialResult], output: Path, *, plots: bool) -> None:
    output.mkdir(parents=True, exist_ok=True)
    temporary = output / "benchmark_results.csv.tmp"
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=[field.name for field in fields(TrialResult)])
        writer.writeheader()
        writer.writerows(asdict(row) for row in rows)
    temporary.replace(output / "benchmark_results.csv")

    summaries = summarize(rows)
    if plots:
        plot_results(rows, output / "img")
    sections = [
        "# Griductive benchmark", "",
        "Runner: " + ", ".join(sorted({row.runner for row in rows})), "",
        "Reference-core results measure the experiment harness, not TV3's LogicAgent. "
        "UNSUPPORTED trials remain in the report; no GUI mock or semantic oracle replaces missing extensions.", "",
        "Runtime averages and sample standard deviations use only SOLVED trials with complete metrics. "
        "All outcomes and denominators are shown below. Runtime includes loading, encoding, inference and "
        "in-memory instrumentation; it excludes checkpoint I/O, worker startup, report generation and plotting. "
        "wall_time_ms includes startup and checkpoint I/O. "
        "TIMEOUT values are partial last-checkpoint values, not complete measurements.", "",
        "## Summary", "",
        _table(["Runner", "Dataset", "Size", "Solved / trials", "Outcomes", "Mean ms", "SD ms"], [
            [s["runner"], s["dataset"], s["size"], f'{s["solved"]} / {s["trials"]}',
             ", ".join(f"{k}: {v}" for k, v in s["statuses"].items()),
             s["mean_runtime_ms"], s["stdev_runtime_ms"]] for s in summaries
        ]), "", "## Trials", "",
        "Clauses = initial / final / peak public KB; assumption clauses are excluded. "
        "SAT calls = attempted / completed. Aux vars is the peak across rebuilt public KBs. "
        "Steps excludes initially revealed cards. n/a means unavailable, not zero.", "",
        _table(["Puzzle path", "Repeat", "Status", "Primary / aux", "Clauses", "SAT calls",
                "Decisions", "Propagations", "Backtracks", "Steps", "Runtime ms", "Details"], [
            [r.path, r.repeat, r.status, f"{_display(r.primary_vars)} / {_display(r.aux_vars)}",
             " / ".join(_display(v) for v in (r.clauses_initial, r.clauses_final, r.clauses_peak)),
             f"{r.sat_calls} / {r.sat_calls_completed}", r.decisions, r.propagations, r.backtracks,
             r.deduction_steps, r.runtime_ms, r.error] for r in rows
        ]), "",
    ]
    if plots:
        sections += ["## Charts", "", f"![Runtime by size](img/{CHART_NAMES[0]})", "",
                     f"![Propagations and backtracks](img/{CHART_NAMES[1]})", ""]
    markdown = output / "benchmark_results.md.tmp"
    markdown.write_text("\n".join(sections), encoding="utf-8")
    markdown.replace(output / "benchmark_results.md")


def plot_results(rows: list[TrialResult], image_dir: Path) -> None:
    # Import only when requested, so CSV/Markdown need no plotting dependency.
    image_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(image_dir.parent / ".matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    solved = [r for r in rows if r.status == "SOLVED" and r.metrics_complete]
    groups: dict[tuple[str, int], list[TrialResult]] = defaultdict(list)
    for row in solved:
        groups[(row.runner, row.size)].append(row)
    keys = sorted(groups)
    note = f"Solved trials: {len(solved)}/{len(rows)}; other outcomes excluded from plots (see report)"
    figure, axis = plt.subplots(figsize=(10, 5))
    try:
        if keys:
            samples = [[r.runtime_ms for r in groups[key]] for key in keys]
            axis.bar(range(len(keys)), [mean(values) for values in samples],
                     yerr=[stdev(values) if len(values) > 1 else 0 for values in samples], capsize=5)
            axis.set_xticks(range(len(keys)),
                            [f"{runner}\n{size}x{size}\nn={len(groups[(runner, size)])}" for runner, size in keys])
        else:
            axis.text(0.5, 0.5, "No complete SOLVED trials", ha="center", transform=axis.transAxes)
        axis.set_ylabel("Runtime (ms), mean +/- sample SD")
        axis.set_title("Runtime by grid size")
        figure.text(0.5, 0.015, note, ha="center", fontsize=8)
        figure.tight_layout(rect=(0, 0.055, 1, 1))
        figure.savefig(image_dir / CHART_NAMES[0], dpi=180)
    finally:
        plt.close(figure)
    figure, axis = plt.subplots(figsize=(9, 5))
    try:
        for key in keys:
            trials = groups[key]
            axis.scatter([r.propagations for r in trials], [r.backtracks for r in trials],
                         label=f"{key[0]} {key[1]}x{key[1]} (n={len(trials)})", alpha=0.7)
        if keys:
            axis.legend(fontsize=8)
        else:
            axis.text(0.5, 0.5, "No complete SOLVED trials", ha="center", transform=axis.transAxes)
        axis.set_xlabel("Total propagations per trial")
        axis.set_ylabel("Total backtracks per trial")
        axis.set_title("Propagations vs backtracks")
        figure.text(0.5, 0.015, note, ha="center", fontsize=8)
        figure.tight_layout(rect=(0, 0.055, 1, 1))
        figure.savefig(image_dir / CHART_NAMES[1], dpi=180)
    finally:
        plt.close(figure)
