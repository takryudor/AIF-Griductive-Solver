# Griductive Solver GUI — Phase 1

Desktop GUI for Python 3.10+ and `PySide6>=6.6,<7`, running independently with
frozen mock data. Phase 2 will connect TV3's GameEngine and LogicAgent through
the existing six-method backend interface.

## Run

From the repository root, with the project's Python environment active:

```bash
python -m pip install -r requirements.txt
python -m src.gui.app
```

TV5 owns repository requirements. The local `develop` already includes
`PySide6>=6.6,<7`; GUI work preserves that file exactly. No pytest-qt dependency
is needed for the retained smoke tool.

## Structure and backend boundary

```text
src/gui/
  app.py, __main__.py   application entry points
  main_window.py       navigation, menus, dialogs, shortcuts
  core/                public models, GameBackend, worker controller, settings
  mock/                frozen backend, entailment substitute, roster, factory
    puzzles/           standard-schema 3x3, 4x4, 5x5 GUI fixtures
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
Phase 2 adapters must support deepcopy of their session data.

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

Rejections return `NOT_PROVABLE` or `CONTRADICTED` without revealing private data;
inconsistent knowledge returns `INCONSISTENT`. Hint reveals no verdict. Each
Auto Solve step reveals one proved card; terminal state is `SOLVED` or
`INCONSISTENT`. Custom games also pass standard JSON through an injected
adapter's `load`, keeping that adapter in use.

## Puzzle JSON

The loader accepts one format: `puzzle_id`, integer `size` (2–7), and exactly
N² `cells` with unique grid coordinates. Each cell contains `coord`, `name`,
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

Parameters follow the existing TV5 draft in `docs/tv5_td_qa.md`:

| Type | Parameters |
| --- | --- |
| FACT | `target: "B2"`, `status: "INNOCENT"` |
| SAME / DIFFERENT | `targets: ["A1", "C3"]` |
| EXACTLY / AT_LEAST / AT_MOST | integer `count`, `region_type`, `region_value` |

Regions are `ROW` (1-based row), `COL` (column letter), `NEIGHBORS` (center
coordinate, eight surrounding cells excluding the center), or `EXPLICIT`
(coordinate list). Counts must lie within 0..region size. `role` becomes
`CellView.profession`; `description` becomes `ClueView.text`. Internal clue
parameters are normalized for the frozen mock backend. Unknown clue types can
be displayed, but the mock ignores them for inference.

Only initially revealed cells expose their lowercase verdict and owned clue in
KB₀. Hidden public cells have `status="hidden"`, `clue=None`; secret roles and
unrevealed clues remain private. Loads validate completely before replacing the
session, support UTF-8/BOM, and never generate fallback secret answers.
Optional GUI fixture metadata is `face`, plus root `seed` and `difficulty`.
The factory serializes one clue per cell using this same format:

```bash
python -m src.gui.tools.make_mock_puzzles --seed 42
```

The shared specification is [docs/context/puzzle_schema.md](../../docs/context/puzzle_schema.md).
Official JSON samples are available in `data/puzzles/3x3/` and `4x4/`;
GUI acceptance of those samples remains a separate check from GUI fixtures.
Section 6 defines the Phase 2 `PARITY` and `COMPARE_COUNT` contracts, including
overlapping-region highlights. The Phase 1 mock loader and inference do not
implement these extensions; Phase 2 integration must add that support.

## Screens and controls

Menu, puzzle selection, Settings, Light/Dark/System themes, Avatars, Help,
About, pause and result dialogs are retained. Presets cover 3×3/4×4/5×5;
custom 2–7 boards remain available. QSettings persists local preferences and
best times. Reduced motion disables nonessential animation.

Click a card, or focus it with arrows and press Enter/Space, to open its
popover. C/I selects a verdict. Selecting a public clue highlights its exact
region and owner. Clue previews sit below the name/profession; very small cards
keep full clue details in the tooltip/popover when a preview cannot fit. Hidden, criminal and innocent cards have distinct states.
Auto Solve uses a fixed 250 ms interval without overlapping requests. Navigation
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

The smoke tool checks navigation and standard-fixture loading on 3×3/4×4/5×5.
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

`mock_backend.py`, `mock_entailment.py` and `puzzle_factory.py` are frozen for
Phase 1 after schema adaptation and removal of unused code. The existing mock
inference is a temporary demo substitute; TV3's engine/agent replaces it in
Phase 2. No inference algorithm was added during this cleanup.
