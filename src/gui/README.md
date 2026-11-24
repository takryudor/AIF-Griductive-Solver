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

## Tactile editorial theme

`theme/theme.py` contains both palettes, fonts, size tokens and motion.
`theme/stylesheet.py` maps them to Qt controls. Dark, Light and System
can change during a game. The three font stacks use installed serif, sans
and mono families with system fallbacks. Text starts at 11 px and mono
labels use 1.3 px tracking. The board uses depth as a progress cue.
Face-down cards and buttons have a 4 px solid base, panels have 6 px,
and application popovers and dialogs have 8 px. Revealed cards are flat.
The raised face and its base use the same cached Qt drawing primitive.

`widgets/raised_surface.py` is the single implementation of the effect:

| Class | Use | Depth |
| --- | --- | --- |
| `RaisedSurface` | Paints a solid, unblurred base shifted down, then the face. It caches the rounded paths and takes the face rectangle, `depth`, `fill`, `edge` and `border`. | caller sets it |
| `RaisedButton` | All push buttons. Hover lifts the face 1 px, pressed (or active Auto Solve) moves it down `depth - 1`, disabled is flat, keyboard focus draws a coral ring 2 px outside the face. | 4 px |
| `RaisedPanel` | Panels, popovers and dialogs. Dialogs use a brighter border. | 6 px / 8 px |
| `RaisedDialog` | Frameless translucent modal dialog (`ConfirmDialog`, `ResultDialog`, pause Settings) with an 8 px raised panel and a parent-window scrim; falls back cleanly to standard dialog framing when translucency is unavailable (`GRIDUCTIVE_NO_TRANSLUCENT=1`). | 8 px |
| `CardWidget` | Draws the base inside the same transform as the face, so flip, shake and Hint pulse move both. Focus ring wraps both face and base. Depth eases to 0 on flip. | 4 px, then 0 |

Layered workspace widgets added in Wave 2:

- `widgets/panel_header.py` (`PanelHeader`): tracked uppercase mono header bar + hairline divider for Revealed Clues, Deduction Trace and Investigation Stats; Revealed Clues renders an intentional empty/guidance box when few clues are open.
- `widgets/toolbar.py` (`ToolbarWidget`, `SegmentedProgressBar`): vertical left tool rail (Hint, Step, Auto Solve latched-coral when running, Restart) with shortcut tooltips, collapsing inline into the bottom stats panel below 1080 px width; N-segment progress bar (9/16/25 cells) and mono stat chips (`MOVES`, `REJECTED`, `HINTS`).
- `widgets/home_hero.py` (`HomeHero`): three staggered decorative raised panels on Home using sample-only copy, non-focusable, hidden below 1120 px width.
- `widgets/hint_overlay.py` (`HintConnectorOverlay`): non-blocking (`WA_TransparentForMouseEvents`) amber Bezier connector with endpoint dots and target spotlight ring linking a public hint clue to its target card; clears on any subsequent action or navigation.
- `widgets/segmented_control.py` (`ToggleSwitch`, `SegmentedControl`): Settings toggles and segmented selectors (Theme, Font scale, Animation speed presets, Default difficulty) bound directly to existing `SettingsStore` keys.
- `widgets/board_widget.py`: cached per-size dot backdrop and subtle axis tick marks behind the opaque cards.

Coral is limited to primary buttons, focus rings, selected items, progress and
small accents. It is never a card, banner or region-highlight fill or border.
Criminal cards use wine-pink, always carry the `CRIMINAL` label and a diamond
icon; Innocent cards carry `INNOCENT` and a check icon. Hint and
`NOT_PROVABLE` use amber. Do not add hex literals outside `theme/`.

| Token and existing Qt alias | Dark | Light |
| --- | --- | --- |
| `bg` (`window`, `background`) | `#1E1A18` | `#F5F0E8` |
| `surface` (`panel`) | `#272220` | `#FBF8F3` |
| `surface_raised` (`raised`) | `#2F2926` | `#FFFFFF` |
| `card_hidden` (`hidden`) | `#302A27` | `#FFFDF9` |
| `border`, `border_subtle` (`divider`) | `#8D8077`, `#4B423D` | `#8B7D70`, `#D6CBBD` |
| `text`, `text_muted` (`secondary`), `text_faint` (`muted`) | `#F1EAE2`, `#B3A99F`, `#ACA39A` | `#2B2521`, `#5F564E`, `#6A6057` |
| `accent` (`primary`), `on_accent` (`primary_text`) | `#F4938B`, `#2A1512` | `#EE857B`, `#2B1512` |
| `accent_border` / `accent_edge` | `#9F645C` / `#B85A54` | `#8D3229` / `#C25A52` |
| `button` (`secondary_button`) / `button_edge` | `#3A3330` / `#1A1513` | `#FFFDF9` / `#CDBFAD` |
| `card_hidden_edge` / `panel_edge` | `#1A1513` / `#181311` | `#D4C7B5` / `#CDBFAD` |
| `disabled` / `focus` | `#3F3733` / `#F4938B` | `#EAE1D6` / `#B94B47` |
| Innocent fill / border / text | `#1F3B2E` / `#5CBF8E` / `#D4EEE0` | `#DDEFE4` / `#3A8C63` / `#1B4632` |
| Criminal fill / border / text | `#3E1721` / `#CB466E` / `#F8D5DC` | `#F8DDE1` / `#B83250` / `#6B1427` |
| Warning fill / border, Hint spotlight | `#3D311A` / `#E3B04B` | `#F7E8C8` / `#AA7116` |
| Left solid / right dashed | `#6DB4E0` / `#B79CF0` | `#2C70A0` / `#7550C4` |

`primary` and `focus` switch from amber to coral. Amber remains the warning
and Hint indicator. Blue replaces amber on single-region highlights. For
`COMPARE_COUNT`, the left stroke is solid blue and the right is dashed violet.
Cards in the intersection display both. Revealed verdicts pair a text label
with a distinct symbol.

| Measured color pair | Dark | Light |
| --- | ---: | ---: |
| Lowest text contrast | 4.69:1 | 4.74:1 |
| Lowest active indicator and outline contrast | 3.01:1 | 3.08:1 |
| Dark coral outer border (`#9F645C`) on `bg` / `surface` / `surface_raised` | 3.66 / 3.33 / 3.01:1 | 7.06 / 7.57 / 7.89:1 |
| Primary button text | 7.73:1 | 6.79:1 |
| Secondary button text | 10.38:1 | 14.88:1 |
| Disabled button text | 4.69:1 | 4.74:1 |
| Hint on card fills, lowest | 6.14:1 | 3.23:1 |

CIE76 ΔE compares coral with the Criminal verdict border in D65 Lab.
The two color-vision simulations use the Machado 2009 matrices at severity 1.0.

| Palette | Normal vision | Protanopia | Deuteranopia |
| --- | ---: | ---: | ---: |
| Dark | 32.13 | 29.98 | 23.06 |
| Light | 30.06 | 29.54 | 23.97 |


Card, panel and input radii are 12, 16 and 10 px. Pill controls use the
999 px token clamped to their rendered size for Qt. The spacing scale is
4, 8, 12, 16, 24 and 32 px. A card's frame, labels, portrait and clue are
painted together with the solid base. The outgoing face loses depth during
the first half of the flip. The snapshot switches when horizontal scale
reaches zero, and the revealed face opens flat. A bounded text preview elides long clues and the
popover shows the full clue.

Motion uses 120 ms for short transitions, 220 ms for normal transitions and
420 ms for a flip. Press feedback uses 80 ms. Settings scale durations relative to the stored 250 ms
reference. The flip uses InOutCubic. Shake, Hint pulse and surface fades use
OutCubic. Reduced motion settles the final state immediately. Closing a
surface cancels its active fade and releases input immediately.

## Verification and media

Run from the repository root:

```bash
python -m pytest tests -q
QT_QPA_PLATFORM=offscreen python -m src.gui.tools.smoke_gui
QT_QPA_PLATFORM=offscreen python -m src.gui.tools.capture_all_screenshots --output-dir /tmp/griductive-raised/after
QT_QPA_PLATFORM=offscreen python -m src.gui.tools.capture_card_frames --output-dir /tmp/griductive-raised/frames
```

The GUI tests exercise contrast, pixel-bounded card animation and minimum-window
layout using PySide6 offscreen. The smoke tool runs the 16 original official
puzzles and their 7 supported additions. The 4 `COMPOUND` fixtures exercise
the existing load rejection and session preservation. The suite also covers
verdicts, Hint, Auto Solve, Restart, invalid loads, custom games and region
highlighting.

The media tools write 2× PNG files for both palettes, including minimum-window
boards and deterministic flip frames at progress 0, .25, .5, .75 and 1.
The `--output-dir` option keeps these captures out of the checkout. Runtime
captures use `screenshots/` and rotating logs use `logs/gui.log`. Trace export
writes public text and JSON.

Avatar assets and remapping instructions are in `assets/faces/README.md`.
Missing portraits fall back to initials; View → Reload Faces refreshes caches.
The slicing tool remains available:

```bash
python -m src.gui.tools.slice_faces \
  --input src/gui/assets/faces/source/faces_sheet.jpg \
  --mode auto --remove-bg --size 256 --expected 56
```
