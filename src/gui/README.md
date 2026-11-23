# Griductive Solver GUI

Desktop GUI for Python 3.10+ and `PySide6>=6.6,<7`. The default
`AgentBackend` runs TV3's `GameEngine` and `LogicAgent` for every game.

## Run

From the repository root, with the project's Python environment active:

```bash
python -m pip install -r requirements.txt
python -m src.gui.app
```

The app opens to the main menu. To launch directly into a puzzle:

```bash
python -m src.gui.app --real-puzzle data/puzzles/3x3/puzzle_3x3_01.json
```

Load, New Game and direct launch all use the same serialized worker. The GUI
smoke tool uses PySide6 and requires no pytest-qt dependency.

## Structure and backend boundary

```text
src/gui/
  app.py, __main__.py   application entry points
  main_window.py       navigation, menus, dialogs, shortcuts
  core/                public models, GameBackend, worker controller, settings
  mock/                seeded puzzle generator, character roster and Phase 1 fixtures
  services/            puzzle loader, faces, resources, trace/PNG export, logs
  theme/               Light/Dark/System palette and stylesheet
  pages/               Menu, Select, Game, Help, Settings, About
  widgets/             board, cards, popovers, clues, trace, controls, dialogs
  assets/              icons and 56 transparent character portraits
  tools/               smoke, report screenshots, fixture generation, face slicing
```

Pages and widgets render public snapshots and emit Qt signals. GameController
alone calls the backend, using one serialized worker. Widgets stay on the GUI
thread; busy commands are ignored and a delayed overlay indicates pending work.
Mutations use an isolated deepcopy, committed only when their result is current.
Exceptions, cancellation and the 30-second timeout retain the previous session.
Adapters must support deepcopy of their session data.

Inject `MainWindow(backend=adapter)` or `GriductiveApp(backend=adapter)` after
creating QApplication. Preserve these signatures in `core/backend.py`:

```python
load(path: str | Path) -> PublicState
get_public_state() -> PublicState
restart() -> PublicState
apply_verdict(coord: str, verdict: Literal["criminal", "innocent"]) -> VerdictResult
hint() -> HintResult
auto_solve_step() -> StepResult | None
```

Rejections return `NOT_PROVABLE` or `CONTRADICTED` and leave the board
unchanged. Hint identifies a provable cell and its public supporting clues.
Each Auto Solve step reveals one proved card and stops when the board is solved
or no further verdict can be proved. If a newly revealed clue makes the public
knowledge inconsistent, the snapshot keeps that card and clue visible and marks
the game `INCONSISTENT`. Auto Solve stops and the GUI shows an error banner.
Restart restores the initial state. Custom games pass generated JSON to the
same adapter's `load`.

## Puzzle JSON

The engine accepts UTF-8 JSON with an optional BOM, `puzzle_id`, an integer `size` of 3, 4 or
5, and exactly N² `cells` in row-major order. Each cell contains `coord`, `name`,
`role`, `secret_role` (`CRIMINAL`/`INNOCENT`), boolean
`is_revealed_initially`, and one `clue`:

```json
{
  "coord": "A1",
  "name": "Alice",
  "role": "Doctor",
  "secret_role": "INNOCENT",
  "is_revealed_initially": true,
  "clue": {
    "id": "clue_A1",
    "type": "EXACTLY",
    "params": {"count": 1, "region_type": "ROW", "region_value": 1},
    "description": "Row 1 has exactly 1 Criminal."
  }
}
```

Clue parameters follow the [shared puzzle schema](../../docs/context/puzzle_schema.md).

| Type | Parameters |
| --- | --- |
| FACT | `target: "B2"`, `status: "INNOCENT"` |
| SAME / DIFFERENT | `targets: ["A1", "C3"]` |
| EXACTLY / AT_LEAST / AT_MOST | integer `count`, `region_type`, `region_value` |
| PARITY | `region_type`, `region_value`, `parity` |
| COMPARE_COUNT | `region_1`, `op`, `region_2` |

Regions are `ROW` (1-based row), `COL` (column letter), `NEIGHBORS` (center
coordinate, eight surrounding cells excluding the center), or `EXPLICIT`
(coordinate list). Counts must lie within 0..region size. `role` becomes
`CellView.profession`; `description` becomes `ClueView.text`.

Initially revealed cells expose their lowercase verdict and clue. A hidden
public cell has `status="hidden"` and `clue=None`. The worker replaces the
current session after the backend validates the new puzzle.
Use optional `face` to set a portrait by manifest ID. Missing IDs default to
the cell's position. The portrait repository displays initials for IDs whose
image is unavailable.

The Load dialog starts in `data/puzzles/` in a source checkout. Use the official
`3x3/`, `4x4/`, `5x5/` and `extensions/` files for desktop acceptance.

## Screens and controls

Menu, puzzle selection, Settings, Light/Dark/System themes, Avatars, Help,
About, pause and result dialogs are retained. Presets cover 3×3/4×4/5×5;
custom games use the same sizes with a seed and difficulty. QSettings persists local preferences and
best times. Reduced motion disables nonessential animation.

Click a card, or focus it with arrows and press Enter/Space, to open its
popover. C/I selects a verdict. Selecting a public clue highlights its exact
region and owner. For `COMPARE_COUNT`, a solid border marks the left region
and a dashed border marks the right region. Cards in both regions show both
borders. Clue previews sit below the name/profession. Very small cards
keep full clue details in the tooltip/popover when a preview cannot fit. Hidden, criminal and innocent cards have distinct states.
Auto Solve defaults to a 250 ms interval and serializes requests. Navigation
and dialogs pause the session; returning does not silently restart Auto Solve.

| Shortcut | Action |
| --- | --- |
| Ctrl+O / Ctrl+R / Ctrl+H | Load JSON / Restart / Hint |
| Space | Activate focused card/button or Step/Pause |
| Esc / Ctrl+M | Close popup, clear highlight or toggle pause / pause menu |
| Ctrl+Shift+D | Switch Light/Dark theme without losing progress |
| Ctrl+Shift+S | Save game page and visible popup as a 2× PNG |
| Ctrl+Shift+R | Reload avatar assets |
| F1 / F11 | Help / presentation mode |

## Verification and media

The GUI pytest suite is removed from the group repository. The only retained
GUI smoke check is `tools/smoke_gui.py`, using PySide6 without pytest-qt:

```bash
QT_QPA_PLATFORM=offscreen python -m src.gui.tools.smoke_gui
QT_QPA_PLATFORM=offscreen python -m src.gui.tools.capture_all_screenshots
```

The smoke tool exercises navigation, all 16 official core and extension puzzles,
manual verdicts, Hint, Auto Solve, Restart, failed Load, presets and custom games.
The separate media tool exports report PNGs at twice logical resolution,
including themes, boards, card states and clue highlighting. Runtime captures
use `screenshots/`; rotating logs use `logs/gui.log`. Trace export writes public
text/JSON. Run media tools from a temporary directory with the repo on
`PYTHONPATH` when generated output should stay outside the checkout.

Avatar assets and remapping instructions are in `assets/faces/README.md`.
Missing portraits fall back to initials; View → Reload Faces refreshes caches.
The slicing tool remains available:

```bash
python -m src.gui.tools.slice_faces \
  --input src/gui/assets/faces/source/faces_sheet.jpg \
  --mode auto --remove-bg --size 256 --expected 56
```
