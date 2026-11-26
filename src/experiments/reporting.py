"""CSV, Markdown, and headless matplotlib exports for measured trials."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from dataclasses import asdict, fields
import os
from pathlib import Path
from statistics import mean, stdev
import sys

from .runners import TrialResult

CHART_NAMES = ("runtime_by_size.png", "propagations_vs_backtracks.png")
DEFAULT_DPI = 300

_FALLBACK_COLORS = ("#2B6CB0", "#DD6B20", "#2F855A", "#805AD5", "#B83280", "#0D9488")
_RUNNER_COLORS = ("#4A5568", "#2B6CB0", "#DD6B20", "#2F855A", "#805AD5")
_GROUP_COLORS = {
    ("core", 3): "#2B6CB0",
    ("core", 4): "#DD6B20",
    ("core", 5): "#2F855A",
    ("extensions", 3): "#805AD5",
    ("extensions", 4): "#B83280",
    ("extensions", 5): "#0D9488",
}
_MARKERS = ("o", "s", "^", "D", "P", "v")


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
    runners = sorted({row.runner for row in rows})
    sections = [
        "# Griductive benchmark", "",
        "Runner: " + ", ".join(runners), "",
    ]
    if "reference-core" in runners:
        sections.extend([
            "Reference-core results measure the experiment harness, not TV3's LogicAgent. "
            "UNSUPPORTED trials remain in the report; no GUI mock or semantic oracle replaces missing extensions.", "",
        ])
    if any(runner.startswith("logic-agent") or runner.endswith(":logic_agent") for runner in runners):
        sections.extend([
            "Logic-agent results measure TV3's real LogicAgent with CNFEncoder and DPLLSolver "
            "(including support-clue minimization and pre-reveal verification queries in LogicAgent.step()). "
            "All outcomes, including failures and timeouts, remain in the report.", "",
        ])
    sections.extend([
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
    ])
    if plots:
        sections += ["## Charts", "", f"![Runtime by size](img/{CHART_NAMES[0]})", "",
                     f"![Propagations and backtracks](img/{CHART_NAMES[1]})", ""]
    markdown = output / "benchmark_results.md.tmp"
    markdown.write_text("\n".join(sections), encoding="utf-8")
    markdown.replace(output / "benchmark_results.md")


def load_trials_csv(csv_path: Path) -> list[TrialResult]:
    """Load TrialResult rows saved by write_report for re-plotting or comparisons."""
    int_fields = {
        "repeat", "size", "primary_vars", "aux_vars", "clauses_initial", "clauses_final",
        "clauses_peak", "sat_calls", "sat_calls_completed", "decisions", "propagations",
        "backtracks", "initial_revealed", "final_revealed", "deduction_steps",
    }
    float_fields = {"solver_runtime_ms", "runtime_ms", "checkpoint_io_ms", "wall_time_ms"}
    rows: list[TrialResult] = []
    with csv_path.open(newline="", encoding="utf-8") as handle:
        for raw in csv.DictReader(handle):
            kwargs: dict[str, object] = {}
            for field in fields(TrialResult):
                value = raw.get(field.name, "")
                if field.name == "metrics_complete":
                    kwargs[field.name] = value.strip().lower() == "true"
                elif field.name in int_fields:
                    kwargs[field.name] = int(value) if value != "" else (0 if field.name in {"sat_calls", "sat_calls_completed"} else None)
                elif field.name in float_fields:
                    kwargs[field.name] = float(value) if value != "" else (0.0 if field.name in {"checkpoint_io_ms", "wall_time_ms"} else None)
                else:
                    kwargs[field.name] = None if (value == "" and field.name in {"puzzle_id"}) else value
            rows.append(TrialResult(**kwargs))  # type: ignore[arg-type]
    return rows


def _import_pyplot(cache_root: Path):
    os.environ.setdefault("MPLCONFIGDIR", str(cache_root / ".matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    return plt


def _style_axis(axis) -> None:
    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    axis.grid(axis="y", linestyle="--", alpha=0.28)
    axis.set_axisbelow(True)


def _group_kind(dataset: str, size: int | None) -> str:
    if dataset == "extensions":
        return "extensions"
    if size is not None and dataset in {f"{size}x{size}", "core", "."}:
        return "core"
    return dataset


def _group_color(dataset: str, size: int | None, index: int) -> str:
    kind = _group_kind(dataset, size)
    return _GROUP_COLORS.get((kind, size or 0), _FALLBACK_COLORS[index % len(_FALLBACK_COLORS)])


def _group_sort_key(dataset: str, size: int | None) -> tuple[int, int, str]:
    return (1 if dataset == "extensions" else 0, size or 0, dataset)


def _group_label(dataset: str, size: int | None, *, multiline: bool = True) -> str:
    grid = f"{size}×{size}" if size is not None else "?"
    kind = _group_kind(dataset, size)
    tag = "ext" if kind == "extensions" else kind
    if dataset == ".":
        return grid
    return f"{grid}\n{tag}" if multiline else f"{grid} {tag}"


def _short_puzzle_label(path: str) -> str:
    stem = Path(path).stem
    if stem.startswith("puzzle_"):
        stem = stem[len("puzzle_"):]
    if stem.startswith("ext_") and stem.endswith("_01"):
        stem = stem[:-3]
    return stem


def _aggregate_puzzles(trials: list[TrialResult]) -> list[dict[str, object]]:
    by_path: dict[str, list[TrialResult]] = defaultdict(list)
    for trial in trials:
        by_path[trial.path].append(trial)
    puzzles: list[dict[str, object]] = []
    for path, group in sorted(by_path.items()):
        puzzles.append({
            "path": path,
            "label": _short_puzzle_label(path),
            "runtime_ms": mean(r.runtime_ms or 0.0 for r in group),
            "solver_runtime_ms": mean(r.solver_runtime_ms or 0.0 for r in group),
            "sat_calls": mean(r.sat_calls_completed or 0 for r in group),
            "decisions": mean(r.decisions or 0 for r in group),
            "propagations": mean(r.propagations or 0 for r in group),
            "backtracks": mean(r.backtracks or 0 for r in group),
        })
    return puzzles


def _spread_offsets(count: int, half_width: float = 0.14) -> list[float]:
    if count <= 1:
        return [0.0] * count
    step = (2 * half_width) / (count - 1)
    return [-half_width + i * step for i in range(count)]


def _configure_symlog_y(axis, values: list[float], *, linthresh: float, bottom: float) -> None:
    from matplotlib.ticker import FixedLocator, FuncFormatter

    max_val = max(values) if values else 0.0
    if max_val <= max(5.0, linthresh * 2):
        axis.set_ylim(-0.35 if max_val > 0 else -0.1, max(1.0, max_val * 1.28))
        return

    axis.set_yscale("symlog", linthresh=linthresh, linscale=0.6)
    candidates = [0, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000]
    ticks = [tick for tick in candidates if tick == 0 or tick >= linthresh and tick <= max_val]
    next_tick = next((tick for tick in candidates if tick > max_val), None)
    if next_tick is not None and (not ticks or max_val > ticks[-1] * 0.72):
        ticks.append(next_tick)
    axis.yaxis.set_major_locator(FixedLocator(ticks))
    axis.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(round(v))}"))
    axis.set_ylim(bottom=bottom, top=max(max_val * 1.45, ticks[-1] * 1.12))


def plot_results(rows: list[TrialResult], image_dir: Path, *, dpi: int = DEFAULT_DPI) -> None:
    """Render runtime/SAT-call summary and propagations-vs-decisions/backtracks charts."""
    image_dir.mkdir(parents=True, exist_ok=True)
    plt = _import_pyplot(image_dir.parent)
    from matplotlib.patches import Patch

    solved = [r for r in rows if r.status == "SOLVED" and r.metrics_complete]
    groups: dict[tuple[str, str, int | None], list[TrialResult]] = defaultdict(list)
    for row in solved:
        groups[(row.runner, row.dataset, row.size)].append(row)
    keys = sorted(groups, key=lambda item: (item[0], *_group_sort_key(item[1], item[2])))
    aggregated = {key: _aggregate_puzzles(groups[key]) for key in keys}
    unique_puzzle_count = len({(r.runner, r.path) for r in solved})
    runners = sorted({r.runner for r in solved})
    note = (
        f"Solved trials: {len(solved)}/{len(rows)} "
        f"({unique_puzzle_count} unique puzzles; 1 point = 1 puzzle across deterministic repeats)"
    )

    # Chart 1: Runtime (solver vs overhead + per-puzzle dots) and SAT calls by dataset group.
    figure, (ax_rt, ax_calls) = plt.subplots(1, 2, figsize=(11.5, 4.8))
    try:
        if keys:
            xs = list(range(len(keys)))
            colors = [_group_color(dataset, size, idx) for idx, (_, dataset, size) in enumerate(keys)]
            has_solver_breakdown = any(
                float(p["solver_runtime_ms"]) > 0 for key in keys for p in aggregated[key]
            )
            max_rt = 0.0
            max_calls = 0.0
            for idx, key in enumerate(keys):
                puzzles = sorted(aggregated[key], key=lambda item: float(item["runtime_ms"]))
                rt_vals = [float(p["runtime_ms"]) for p in puzzles]
                solver_vals = [min(float(p["solver_runtime_ms"]), float(p["runtime_ms"])) for p in puzzles]
                mean_rt = mean(rt_vals)
                mean_solver = mean(solver_vals) if has_solver_breakdown else mean_rt
                overhead = max(0.0, mean_rt - mean_solver)
                color = colors[idx]

                ax_rt.bar(idx, mean_solver, width=0.58, color=color, alpha=0.90, edgecolor=color, linewidth=0.8)
                if has_solver_breakdown and overhead > 0:
                    ax_rt.bar(
                        idx, overhead, bottom=mean_solver, width=0.58, color=color,
                        alpha=0.28, edgecolor=color, linewidth=0.8, hatch="///",
                    )
                for offset, rt in zip(_spread_offsets(len(puzzles)), rt_vals):
                    ax_rt.scatter(idx + offset, rt, s=30, color="#1A202C", edgecolors="white", linewidth=0.7, zorder=4)
                top_rt = max(mean_rt, max(rt_vals))
                max_rt = max(max_rt, top_rt)
                ax_rt.text(idx, top_rt, f" {mean_rt:.1f} ms\n", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

                puzzles_calls = sorted(aggregated[key], key=lambda item: float(item["sat_calls"]))
                call_vals = [float(p["sat_calls"]) for p in puzzles_calls]
                mean_calls = mean(call_vals)
                ax_calls.bar(idx, mean_calls, width=0.58, color=color, alpha=0.85, edgecolor=color, linewidth=0.8)
                for offset, calls in zip(_spread_offsets(len(puzzles_calls)), call_vals):
                    ax_calls.scatter(idx + offset, calls, s=30, color="#1A202C", edgecolors="white", linewidth=0.7, zorder=4)
                top_calls = max(mean_calls, max(call_vals))
                max_calls = max(max_calls, top_calls)
                ax_calls.text(idx, top_calls, f" {mean_calls:.0f}\n", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

            multi_runner = len(runners) > 1
            xticklabels = [
                (f"{runner}\n" if multi_runner else "")
                + f"{_group_label(dataset, size)}\n({len(aggregated[(runner, dataset, size)])}p)"
                for runner, dataset, size in keys
            ]
            for ax in (ax_rt, ax_calls):
                _style_axis(ax)
                ax.set_xticks(xs, xticklabels, fontsize=8.5)
            ax_rt.set_ylim(0, max(1.0, max_rt * 1.26))
            ax_calls.set_ylim(0, max(1.0, max_calls * 1.26))
            if has_solver_breakdown:
                ax_rt.legend(
                    handles=[
                        Patch(facecolor="#4A5568", alpha=0.90, label="DPLL solver"),
                        Patch(facecolor="#4A5568", alpha=0.28, edgecolor="#4A5568", hatch="///", label="Encoding / Python"),
                    ],
                    loc="upper left", fontsize=8, frameon=True,
                )
        else:
            for ax in (ax_rt, ax_calls):
                _style_axis(ax)
                ax.text(0.5, 0.5, "No complete SOLVED trials", ha="center", va="center", transform=ax.transAxes)

        ax_rt.set_ylabel("Mean runtime per puzzle (ms)")
        ax_rt.set_title("Runtime breakdown & puzzle spread")
        ax_calls.set_ylabel("Mean completed SAT calls per puzzle")
        ax_calls.set_title("SAT calls by dataset group")
        if len(runners) == 1:
            figure.suptitle(f"Runtime and SAT cost — {runners[0]}", fontsize=12, fontweight="bold")
        figure.text(0.5, 0.015, note, ha="center", fontsize=8, color="#4A5568")
        figure.tight_layout(rect=(0, 0.05, 1, 0.94 if len(runners) == 1 else 1.0))
        figure.savefig(image_dir / CHART_NAMES[0], dpi=dpi)
    finally:
        plt.close(figure)

    # Chart 2: Two-panel scatter (Propagations vs Decisions | Propagations vs Backtracks), 1 point = 1 puzzle.
    figure, (ax_dec, ax_bt) = plt.subplots(1, 2, figsize=(11.5, 4.8))
    try:
        if keys:
            all_puzzles = [p for key in keys for p in aggregated[key]]
            all_props = [float(p["propagations"]) for p in all_puzzles]
            all_decs = [float(p["decisions"]) for p in all_puzzles]
            all_bts = [float(p["backtracks"]) for p in all_puzzles]
            xmax = max(all_props) if all_props else 1.0

            legend_handles = []
            for idx, key in enumerate(keys):
                runner, dataset, size = key
                color = _group_color(dataset, size, idx)
                marker = _MARKERS[idx % len(_MARKERS)]
                puzzles = aggregated[key]
                props = [float(p["propagations"]) for p in puzzles]
                decs = [float(p["decisions"]) for p in puzzles]
                bts = [float(p["backtracks"]) for p in puzzles]
                label = (f"{runner} " if len(runners) > 1 else "") + f"{_group_label(dataset, size, multiline=False)} ({len(puzzles)})"
                h = ax_dec.scatter(props, decs, c=color, marker=marker, s=55, alpha=0.88, edgecolors="white", linewidth=0.7, label=label, zorder=3)
                ax_bt.scatter(props, bts, c=color, marker=marker, s=55, alpha=0.88, edgecolors="white", linewidth=0.7, zorder=3)
                legend_handles.append(h)

            for ax in (ax_dec, ax_bt):
                _style_axis(ax)
                ax.grid(axis="x", linestyle="--", alpha=0.18)
                ax.set_xlim(-xmax * 0.06, xmax * 1.12)
                ax.set_xlabel("Total propagations per puzzle")

            _configure_symlog_y(ax_dec, all_decs, linthresh=2.0, bottom=-0.35)
            _configure_symlog_y(ax_bt, all_bts, linthresh=1.0, bottom=-0.25)

            # Annotate top puzzles with decisions > 0 without crowding nearby points.
            nonzero_dec = sorted(
                [p for p in all_puzzles if float(p["decisions"]) > 0],
                key=lambda item: (float(item["decisions"]), float(item["propagations"])),
                reverse=True,
            )[:4]
            for rank, p in enumerate(nonzero_dec):
                px, py = float(p["propagations"]), float(p["decisions"])
                on_right = px > xmax * 0.70
                dx = -8 if on_right else 8
                ha = "right" if on_right else "left"
                dy = 6 if rank % 2 == 0 else -11
                ax_dec.annotate(
                    f"{p['label']} ({int(round(py))})",
                    xy=(px, py), xytext=(dx, dy), textcoords="offset points",
                    ha=ha, va="center", fontsize=7.5, color="#2D3748",
                )

            nonzero_bt = [p for p in all_puzzles if float(p["backtracks"]) > 0]
            for p in nonzero_bt:
                px, py = float(p["propagations"]), float(p["backtracks"])
                on_right = px > xmax * 0.70
                ax_bt.annotate(
                    f"{p['label']} ({int(round(py))})",
                    xy=(px, py), xytext=(-8 if on_right else 8, 4), textcoords="offset points",
                    ha="right" if on_right else "left", va="center", fontsize=7.5, color="#2D3748",
                )

            zero_bt_count = sum(1 for p in all_puzzles if float(p["backtracks"]) == 0)
            ax_bt.text(
                0.03, 0.94,
                f"{zero_bt_count}/{len(all_puzzles)} puzzles solved with 0 backtracks",
                transform=ax_bt.transAxes, va="top", fontsize=8, color="#2D3748",
                bbox={"boxstyle": "round,pad=0.3", "facecolor": "#F7FAFC", "edgecolor": "#CBD5E0", "alpha": 0.92},
            )
            figure.legend(
                handles=legend_handles, loc="upper center",
                bbox_to_anchor=(0.5, 0.935 if len(runners) == 1 else 0.99),
                ncol=min(len(legend_handles), 5), fontsize=8, frameon=True,
            )
        else:
            for ax in (ax_dec, ax_bt):
                _style_axis(ax)
                ax.set_xlabel("Total propagations per puzzle")
                ax.text(0.5, 0.5, "No complete SOLVED trials", ha="center", va="center", transform=ax.transAxes)

        ax_dec.set_ylabel("Total decisions per puzzle")
        ax_dec.set_title("Propagations vs decisions")
        ax_bt.set_ylabel("Total backtracks per puzzle")
        ax_bt.set_title("Propagations vs backtracks")
        if len(runners) == 1:
            figure.suptitle(f"DPLL search activity per puzzle — {runners[0]}", fontsize=12, fontweight="bold")
        figure.text(0.5, 0.015, note, ha="center", fontsize=8, color="#4A5568")
        top_rect = 0.84 if keys and len(runners) == 1 else (0.89 if keys else (0.94 if len(runners) == 1 else 1.0))
        figure.tight_layout(rect=(0, 0.05, 1, top_rect))
        figure.savefig(image_dir / CHART_NAMES[1], dpi=dpi)
    finally:
        plt.close(figure)


def plot_comparison(rows: list[TrialResult], output_path: Path, *, dpi: int = DEFAULT_DPI) -> None:
    """Compare runtime and SAT calls across multiple runners on the same dataset groups."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt = _import_pyplot(output_path.parent)

    filtered = [r for r in rows if r.dataset != "edge_cases" and r.size is not None]
    _order = {"reference-core": 0, "logic-agent": 1, "logic-agent-dlis": 2}
    runners = sorted({r.runner for r in filtered}, key=lambda name: (_order.get(name, 3), name))
    dataset_groups = sorted({(r.dataset, r.size) for r in filtered}, key=lambda item: _group_sort_key(item[0], item[1]))

    figsize = (12.2, 4.9) if len(runners) >= 3 else (11.8, 4.8)
    label_fs = 6.5 if len(runners) >= 3 else 7.0
    figure, (ax_rt, ax_calls) = plt.subplots(1, 2, figsize=figsize)
    try:
        has_unsup = False
        if runners and dataset_groups:
            bar_width = min(0.38, 0.80 / max(1, len(runners)))
            offsets = [(i - (len(runners) - 1) / 2) * bar_width for i in range(len(runners))]
            max_rt = 0.0
            max_calls = 0.0

            stats: dict[tuple[str, str, int | None], tuple[float, float] | None] = {}
            for runner in runners:
                for dataset, size in dataset_groups:
                    solved = [
                        r for r in filtered
                        if r.runner == runner and r.dataset == dataset and r.size == size
                        and r.status == "SOLVED" and r.metrics_complete
                    ]
                    if solved:
                        puzzles = _aggregate_puzzles(solved)
                        rt = mean(float(p["runtime_ms"]) for p in puzzles)
                        calls = mean(float(p["sat_calls"]) for p in puzzles)
                        stats[(runner, dataset, size)] = (rt, calls)
                        max_rt = max(max_rt, rt)
                        max_calls = max(max_calls, calls)
                    else:
                        stats[(runner, dataset, size)] = None

            has_unsup = any(entry is None for entry in stats.values())
            for r_idx, runner in enumerate(runners):
                color = _RUNNER_COLORS[r_idx % len(_RUNNER_COLORS)]
                xs = [g_idx + offsets[r_idx] for g_idx in range(len(dataset_groups))]
                rt_heights = [stats[(runner, ds, sz)][0] if stats[(runner, ds, sz)] else 0.0 for ds, sz in dataset_groups]
                call_heights = [stats[(runner, ds, sz)][1] if stats[(runner, ds, sz)] else 0.0 for ds, sz in dataset_groups]

                ax_rt.bar(xs, rt_heights, width=bar_width * 0.88, color=color, alpha=0.88, label=runner)
                ax_calls.bar(xs, call_heights, width=bar_width * 0.88, color=color, alpha=0.88)

                dx = (-0.04 if r_idx == 0 else 0.04) if len(runners) == 2 else 0.0
                for x, (ds, sz) in zip(xs, dataset_groups):
                    entry = stats[(runner, ds, sz)]
                    if entry is None:
                        ax_rt.text(x, max(0.3, max_rt * 0.02), "UNSUP.", ha="center", va="bottom", rotation=90, fontsize=7, color="#718096")
                        ax_calls.text(x, max(1.0, max_calls * 0.02), "UNSUP.", ha="center", va="bottom", rotation=90, fontsize=7, color="#718096")
                    else:
                        rt, calls = entry
                        ax_rt.text(x + dx, rt + max_rt * 0.015, f"{rt:.1f}", ha="center", va="bottom", fontsize=label_fs, fontweight="bold")
                        ax_calls.text(x + dx, calls + max_calls * 0.015, f"{calls:.0f}", ha="center", va="bottom", fontsize=label_fs, fontweight="bold")

            xticks = list(range(len(dataset_groups)))
            xticklabels = [_group_label(ds, sz) for ds, sz in dataset_groups]
            for ax in (ax_rt, ax_calls):
                _style_axis(ax)
                ax.set_xticks(xticks, xticklabels, fontsize=8.5)
            ax_rt.set_ylim(0, max(1.0, max_rt * 1.24))
            ax_calls.set_ylim(0, max(1.0, max_calls * 1.24))
            ax_rt.legend(loc="upper left", fontsize=8.5, frameon=True)
        else:
            for ax in (ax_rt, ax_calls):
                _style_axis(ax)
                ax.text(0.5, 0.5, "No benchmark rows to compare", ha="center", va="center", transform=ax.transAxes)

        ax_rt.set_ylabel("Mean runtime per puzzle (ms)")
        ax_rt.set_title("Mean runtime comparison")
        ax_calls.set_ylabel("Mean completed SAT calls per puzzle")
        ax_calls.set_title("Mean SAT calls comparison")
        figure.suptitle("Benchmark comparison across runners (core & extensions)", fontsize=12, fontweight="bold")
        repeat_counts = set(Counter((r.runner, r.path) for r in filtered).values())
        repeat_suffix = ""
        if len(repeat_counts) == 1:
            n_rep = next(iter(repeat_counts))
            repeat_suffix = f" ({n_rep} sequential repeat{'s' if n_rep != 1 else ''} per puzzle)"
        footer = (
            "Averages computed over unique solved puzzles per group; UNSUP. marks unsupported puzzle classes."
            if has_unsup
            else f"Averages computed over unique solved puzzles per group{repeat_suffix}."
        )
        figure.text(0.5, 0.015, footer, ha="center", fontsize=8, color="#4A5568")
        figure.tight_layout(rect=(0, 0.05, 1, 0.94))
        figure.savefig(output_path, dpi=dpi)
    finally:
        plt.close(figure)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--replot", type=Path, help="Re-generate standard charts from one benchmark_results.csv")
    mode.add_argument("--compare", nargs="+", type=Path, help="One or more benchmark_results.csv files to compare")
    parser.add_argument("--output", type=Path, required=True, help="Output image directory (--replot) or PNG path (--compare)")
    parser.add_argument("--dpi", type=int, default=DEFAULT_DPI, help="PNG output resolution in DPI")
    args = parser.parse_args(argv)

    if args.replot is not None:
        rows = load_trials_csv(args.replot)
        plot_results(rows, args.output, dpi=args.dpi)
        return 0

    rows = [row for csv_path in args.compare for row in load_trials_csv(csv_path)]
    plot_comparison(rows, args.output, dpi=args.dpi)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
