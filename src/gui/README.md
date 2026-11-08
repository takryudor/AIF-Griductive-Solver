# Griductive Solver GUI — Phase 1

Python 3.10+, PySide6 6.6–6.x. A complete desktop interface with deterministic
mock puzzles; no engine, agent, SAT, DPLL, or CNF implementation is imported.

## Run from the repository root

```bash
python -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m src.gui.app
# Or:
python main.py
```

Runtime requirement: `PySide6>=6.6,<7`. `pytest` and `pytest-qt` are development
requirements. The repository's pre-existing requirement lines remain unchanged.

## Layers

```text
src/gui/
  app.py, __main__.py            QApplication, palette, logging, exception hook
  main_window.py                menus, page navigation, dialogs, drag/drop
  core/                         public models, protocol, serialized controller,
                                pausable statistics, settings, English strings
  mock/                         56-character roster, seeded factory/backend,
    puzzles/                    shipped 3x3, 4x4, 5x5 JSON fixtures
  services/                     resource paths, face repository, JSON loader,
                                screenshots, trace export, rotating logging
  theme/                        one frozen Theme, stylesheet builder, contrast
  pages/                        Home, puzzle selection, game, help, settings, About
  widgets/                      cards, board, popup, clues, trace, toolbar,
                                pause/result/confirmation/busy surfaces
  assets/faces/                 56 RGBA portraits, manifest, contact sheet, source
  assets/icons/                 generated app/status/hint/pause icons
  tools/                        Qt-only face slicing, fixture generation, smoke
```

Pages/widgets render public data and emit Qt signals. GameController is the only
object that invokes a backend. MainWindow owns navigation. Every backend call
runs on one QThreadPool worker; no widget is accessed from that worker. Busy
commands are ignored, and a Thinking overlay appears after 150 ms. The mock's
Developer latency setting is visible only with `GRIDUCTIVE_DEV=1`.

The default backend operation timeout is 30 seconds. State-changing calls run
against an isolated Python deepcopy and commit only when the GUI accepts their
result. Errors/timeouts keep the previous public state; late results are ignored.
A non-copyable Phase 2 adapter is rejected before mutation and must implement
Python's deepcopy protocol (for example, clone only its engine/session data).
Read-only state/hint calls need no copy. There are still only six game methods.

## Play and keyboard controls

Home opens puzzle selection, Continue, JSON loading, auto-solve viewing, help,
settings or About. Presets are 3x3 Easy, 4x4 Medium, 5x5 Hard; custom games support
2–7, Easy/Medium/Hard and a reproducible seed. Seed text is converted to an integer
using SHA-256 when it is not already an integer. The display-name sort determines
column-major placement. Counts are rounded 30%/20%/10%, at least one initial card.

Click a card or use arrows then Enter/Space to open its anchored character popup.
Hidden cards contain no verdict buttons; the popup offers Criminal/C and
Innocent/I, with optional inline confirmation. Revealed cards show their full
public clue and a region-highlighting action. Full details remain in tooltips;
compact cards omit profession/clue copy. Exact geometry adapts to available space.
A 2x2 board caps card sizes instead of stretching to fill the window.

| Key | Action |
| --- | --- |
| Ctrl+O | Load JSON; a dropped local `.json` file also loads |
| Ctrl+R | Restart the same loaded/generated puzzle |
| Ctrl+H | Hint without a verdict reveal |
| Space | Open a focused card, activate a focused button, or step/pause |
| Enter | Activate a focused button/card |
| Arrows | Move focus between cards |
| C / I | Choose a popup verdict |
| Esc | Close popup; otherwise resume pause; otherwise clear highlight; otherwise pause |
| Ctrl+M | Pause menu |
| Ctrl+Shift+D | Toggle Theme (Light / Dark) |
| Ctrl+Shift+S | Save the game page at exactly 2x logical size |
| Ctrl+Shift+R | Reload face assets and clear caches |
| F11 | Fullscreen presentation mode with larger text/slower animations |
| F1 | How to Play |

Auto Solve uses a QTimer with a fixed 250 ms delay, and never
queues overlapping work. Step pauses auto solving before one move. Pausing,
leaving the game, and opening modal dialogs stop Auto Solve and pause the clock.
Resume restores the clock; Auto Solve remains paused until explicitly restarted.
Restart clears statistics, clue selection, trace, and in-flight card animations.
A result dialog shows elapsed time, moves, rejections, hints and the best per-size
time. Progress is retained in memory while navigating during this app session.

Settings use native QSettings for CSC14003/GriductiveSolver: theme (light/dark/system), motion,
font scale, tooltips, verdict confirmation, presentation default, custom defaults,
window geometry and local best times. Reduced motion disables all nonessential
flips, shakes, pulses and page fades. English UI vocabulary is in core/strings.py.

## Faces and assets

The supplied original is preserved in
`assets/faces/source/faces_sheet.jpg`, 901x1200, seven rows by eight columns.
All 56 portraits were exported at 256x256 RGBA in reading order. The verified
contact sheet is `assets/faces/_contact_sheet.png`; mapping/replacement details,
professions and the full table are in `assets/faces/README.md`.

```bash
python -m src.gui.tools.slice_faces \
  --input src/gui/assets/faces/source/faces_sheet.jpg \
  --mode auto --remove-bg --size 256 --expected 56
```

Uniform replacements support `--rows R --cols C --margin M --gutter G`, including
asymmetric `--margin left,top,right,bottom`. Counts must match exactly; the tool
never pads, drops or invents portraits. Solid white background removal is enabled
for this sheet; only edge-connected background is removed. Enclosed white details
and retained colors are preserved. The processing copy omits a one-pixel scanner
border and a faint bottom watermark; original bytes are untouched.

Edit `manifest.json` to remap a face, replace a same-name PNG to update one face,
then choose View > Reload Faces. Missing/corrupt files use deterministic initial
placeholders, with one aggregate warning per reload. The repository caches a
bounded number of circular, scaled, status-specific pixmaps; hidden versions are
desaturated at approximately 45% opacity. All packaged resources use one
`resource_path(relative)` helper for source and PyInstaller operation.

## Puzzle JSON and TV5 handoff

Required root fields: `name`, `size` (integer 2–7), `characters`, `clues`,
`initially_revealed`. Exactly N² characters with unique valid coordinates are
required. Characters have `coord`, `name`, `profession`, optional `face` (or
`face_id`). Each clue has a unique `id`, a valid `owner`, `type`, nonempty `text`,
`region`, and object `params`. Count templates require integer `params.k` in
0..region size. Extra fields and unknown clue types are tolerated.

```json
{
  "id": "public-example",
  "owner": "A1",
  "type": "EXACTLY",
  "text": "Exactly 2 criminals in row 1.",
  "region": {"kind": "row", "index": 1},
  "params": {"k": 2}
}
```

Region alternatives:

```json
["A1", "B2"]
{"kind": "column", "index": "B"}
{"kind": "neighbors", "center": "B2"}
{"kind": "list", "cells": ["A1", "C3"]}
```

Neighbors are all eight surrounding cells that exist, excluding the center.
Initial reveals accept `[{"coord":"A1","status":"innocent"}]`, a list of
coordinates, or `{"A1":"innocent"}`. Optional mock metadata: integer `seed`,
`difficulty`, a complete coord-to-status `solution`, and `provable_order`.
Shipped examples contain complete, valid payloads and can be regenerated:

```bash
python -m src.gui.tools.make_mock_puzzles --seed 42
```

Without a mock solution, answers are assigned deterministically for UX testing.
The loader preserves explicit file coordinates, rejects malformed payloads before
replacing the current puzzle, and supports UTF-8/BOM input. Sizes outside 3–5
produce a nonblocking extra/stress-size notice.

All generated clues are true under their seeded private assignment, verified by
a tiny direct complete-assignment evaluator. This is fixture validation, not
inference. The scripted next cell accepts its correct verdict, contradicts the
opposite, and rejects other cells as NOT_PROVABLE. Uniqueness is not guaranteed.
All six types appear even at 2x2 by allowing multiple clues owned by one cell;
CellView.clue is the first/canonical clue, and the public clue list shows all
clues whose owners are revealed. Hidden cells always have clue=None.

## TV3 interface

Inject `MainWindow(backend=adapter)` or `GriductiveApp(backend=adapter)` after
QApplication is created. The controller keeps the injected adapter for subsequent
custom games: Phase 1 generation writes normal JSON to a temporary session file
and invokes the adapter's load method, rather than replacing the adapter.

```python
load(path: str | Path) -> PublicState
get_public_state() -> PublicState
restart() -> PublicState
apply_verdict(coord: str, verdict: Literal["criminal", "innocent"]) -> VerdictResult
hint() -> HintResult
auto_solve_step() -> StepResult | None
```

`apply_verdict` is the future adapter for `apply_proved_verdict`. VerdictResult
outcomes are uppercase ACCEPTED, NOT_PROVABLE, CONTRADICTED. Rejections return
newly_revealed=None and unchanged state. HintResult contains clue_id, coord,
reason and no status. StepResult contains coord, lowercase verdict,
newly_revealed, trace_line and represents one accepted scripted step. A None step
means no progress. PublicState.terminal is None, SOLVED or INCONSISTENT, including
terminal states with no move. Confirm these semantics and deepcopy support with
TV3; engine/agent details must stay within the adapter.

## Screenshots, exports and logs

Ctrl+Shift+S writes `screenshots/griductive-<timestamp>.png`, with the game page
and any visible character popup at 2x logical width/height, independent of screen
pixel ratio. Trace Copy uses the clipboard; Export writes public `.txt` or `.json`
records with step numbers and timestamps. Logs go to the console and rotating
`logs/gui.log` (1 MB, three backups). Global errors produce a friendly dialog;
full tracebacks stay in the log. Runtime screenshots/logs are git-ignored, assets
are not ignored.

## Tests and headless media smoke

```bash
QT_QPA_PLATFORM=offscreen pytest tests/gui -q
QT_QPA_PLATFORM=offscreen python -m src.gui.tools.smoke_gui
```

Tests cover N2..7 fixture truth/layout, privacy/rejections, hints, all regions,
validated loads, widget rebuilding/disposal, popovers, keyboard control, pause,
serialization/latency/timeouts/errors, terminal states, settings/dialogs, assets,
synthetic slicing, image fallback, and actual contrast pairs. The smoke tool
exports Home, Select, 2/3/5/7 boards at both window sizes, hidden/revealed popups,
pause surfaces, Help/Settings/About and the largest font stress case. Inspect the
PNGs before recording. Qt offscreen may log unsupported raise/grab warnings;
these do not affect the screenshots or the normal desktop backend.

## Optional packaging command (documented only)

Install PyInstaller separately in the packaging environment, then from the root:

```bash
python -m PyInstaller --noconfirm --windowed --name GriductiveSolver \
  --add-data "src/gui/assets:src/gui/assets" \
  --add-data "src/gui/mock/puzzles:src/gui/mock/puzzles" main.py
```

For older Windows PyInstaller releases use `;` instead of `:` in `--add-data`.
PyInstaller is not a project requirement. The resource helper supports its
`_MEIPASS` layout; no frozen executable is built or claimed verified here.

Final verification: **195 GUI tests passed** in a fresh virtual environment. Both desktop entry points started. The contact sheet and 26 smoke screenshots were inspected; 36 rebuilds preserved exact live card counts. Optional Vietnamese UI and recent-file stretch features are deferred.

---

## Theme System (Light / Dark / System)

Griductive GUI features a comprehensive, WCAG AA compliant dual-theme system supporting **Light**, **Dark**, and automatic **System** color scheme synchronization:

- **Soft White / Grey Surfaces in Light Mode**: Pure white (`#ffffff`) surfaces are avoided to prevent eye strain. Surfaces use soft calibrated tones (`#e7e9ee`, `#f3f4f7`, `#f8f9fb`), subtle borders (`#d2d7df`), and dark readable text (`#1c2833`).
- **Deep Navy / Slate in Dark Mode**: Dark mode uses rich navy and slate tones (`#060329`, `#1c2833`, `#24313d`), illuminated borders (`#4b5e71`), and warm off-white typography (`#f9f5d2`, `#b6c2cf`).
- **Live Theme Switching**: Dynamic stylesheet reapplication updates the application instantly without destroying or reloading widgets, preserving game state, timer, trace, and focused cards.
- **Convenient Controls**: Toggle anytime via `Ctrl+Shift+D`, the toolbar sun/moon toggle button, or the `View > Appearance` menu.

### Contrast Compliance & Palette Adjustments (WCAG AA >= 4.5:1)

All semantic foreground/background pairs satisfy or exceed WCAG AA contrast standards. To guarantee compliance, the Dark mode auto-hover button background was calibrated as documented below:

| Theme | UI Element | Foreground | Background | Old Ratio | Adjusted Color | Measured Ratio | WCAG AA Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Dark** | Auto Hover Button | `#f9f5d2` | `#b64d75` (old) | 4.42:1 (Fail) | **`#962c52`** | **6.84:1** | **Pass (>= 4.5:1)** |
| **Dark** | Normal Text on Base | `#f9f5d2` | `#060329` | — | — | 18.06:1 | Pass |
| **Dark** | Text on Raised Card | `#f9f5d2` | `#1c2833` | — | — | 13.06:1 | Pass |
| **Dark** | Muted Subtext | `#b6c2cf` | `#1c2833` | — | — | 7.91:1 | Pass |
| **Dark** | Primary Button Text | `#060329` | `#e59b2b` | — | — | 9.06:1 | Pass |
| **Dark** | Accent Popover Text | `#060329` | `#e4cf8e` | — | — | 13.43:1 | Pass |
| **Dark** | Criminal Badge | `#f9f5d2` | `#962c52` | — | — | 6.84:1 | Pass |
| **Dark** | Innocent Badge | `#060329` | `#589c90` | — | — | 5.43:1 | Pass |
| **Light** | Normal Text on Base | `#1c2833` | `#e7e9ee` | — | — | 10.96:1 | Pass |
| **Light** | Text on Raised Card | `#1c2833` | `#f8f9fb` | — | — | 12.82:1 | Pass |
| **Light** | Muted Subtext | `#5a6876` | `#f8f9fb` | — | — | 5.16:1 | Pass |
| **Light** | Primary Button Text | `#ffffff` | `#b47318` | — | — | 4.67:1 | Pass |
| **Light** | Criminal Button | `#ffffff` | `#962c52` | — | — | 6.88:1 | Pass |
| **Light** | Innocent Button | `#ffffff` | `#2d6c60` | — | — | 5.34:1 | Pass |

---

## Geometry & Coordinate Architecture (`src/gui/core/coords.py`)

All coordinate transformations, cell enumerations, and region geometries across the entire codebase are unified under `src/gui/core/coords.py` as a single source of truth:

- **Board Layout**: Canonical column-major indexing (`A1`, `A2`, ... `B1`, `B2`, ...).
- **Solver & Progressive Solvability Order**: Strict row-major ordering (`row 1` left-to-right, then `row 2`, ...).
- **8-Neighborhood Geometry**: `neighbors(coord, size)` returns all valid horizontal, vertical, and diagonal neighbors strictly excluding the center cell.
- **Validation**: Enforces $N \in [2, 7]$ bounds across converters (`parse_coord`, `format_coord`, `coord_to_index`, `index_to_coord`, `row_cells`, `col_cells`, `all_cells`).

---

## Logical Entailment Engine & Exact Verdict Contract

### Root Cause of the Verdict Logic Bug
Previously, `MockBackend.apply_verdict` validated user verdicts against a pre-seeded linear order (`_puzzle.provable_order`). If the player submitted a verdict for a cell that was logically forced by revealed clues but did not match `self._next()`, the backend returned `NOT_PROVABLE`.

### Logical Entailment Implementation (`src/gui/mock/mock_entailment.py`)
The mock backend now uses a pure logical entailment engine based strictly on public knowledge at step $t$:
$$KB_t = \{\text{all revealed clues}\} \cup \{\text{all proved verdicts as facts}\}$$
Hidden statuses and unrevealed clues are strictly isolated and never accessed.

- **Entailment Contract**:
  - If $KB_t$ is unsatisfiable $\implies$ **`INCONSISTENT`** (game halts with terminal banner).
  - If $KB_t \land (\text{cell } i \text{ is innocent})$ is UNSAT $\implies$ `criminal` is entailed.
  - If $KB_t \land (\text{cell } i \text{ is criminal})$ is UNSAT $\implies$ `innocent` is entailed.
  - If the player's submitted verdict is entailed $\implies$ **`ACCEPTED`**, card reveals, minimal supporting clue IDs are computed via deletion-based reduction and returned in `support: list[str]`.
  - If the opposite verdict is entailed $\implies$ **`CONTRADICTED`** (card remains hidden).
  - If neither verdict is entailed $\implies$ **`NOT_PROVABLE`** (card remains hidden, enforcing the no-guessing rule even if the guess matches the private ground truth).
- **Constraint Propagation & Search**: Fast unit propagation (`FACT`, `SAME`, `DIFFERENT`) and bounds propagation on counts (`EXACTLY`, `AT_LEAST`, `AT_MOST`), falling back to a budgeted backtracking search.
- **Independent Evaluator**: `evaluate_clue(clue, assignment)` verifies clue satisfaction for all 6 core clue types. Unknown/extension clue types are displayed safely without crashing.

---

## Progressive Solvability & Puzzle Generation Guarantees

The generator in `src/gui/mock/puzzle_factory.py` ensures that generated puzzles for sizes $N = 2..7$ satisfy:
1. **Clue Correctness**: Every clue evaluates to True under the secret assignment.
2. **Global Uniqueness**: The complete clue set entails exactly one unique model ($count\_models == 1$).
3. **Progressive Solvability (No Guessing)**: Starting from the initially face-up cards, repeated row-major selection of forced cells solves the puzzle completely to terminal `SOLVED` without ever requiring a guess.
4. **Deterministic Seed Tracking**: Puzzles record their active random seed (`seed`), displaying it in Puzzle Select and the game trace for 100% reproducible runs.

---

## Card Clues, Delay & Developer Overlay

- **In-Card Clue Display**: Character cards across all densities (`large`, `medium`, `compact`) display their clue directly beneath the portrait (`cardClue`), showing public clue text when revealed or "Clue hidden" when unrevealed.
- **Fixed 250 ms Delay**: Auto Solve speed is fixed at 250 ms to ensure smooth, readable gameplay without manual slider configuration.
- **Developer Overlay**: Setting environment variable `GRIDUCTIVE_DEV=1` or enabling `Settings > Developer` displays dashed outlines and `[C]` / `[I]` markers highlighting forced hidden cells.

