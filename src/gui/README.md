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
same adapter's `load`. New Game shuffles the opening cards and clue dependencies using the seed.
Easy, Medium and Hard assign 30%, 60% and 100% of the cards a compound clue, rounded to the nearest
card with ties rounded up. Before accepting a board, the generator checks all clues against the
solution and uses `LogicAgent.evaluate_puzzle` to verify uniqueness and a complete no-guess solve.
At least 8%, 20% and 32% of the steps on that solve must require multiple visible clues, respectively.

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
| COMPOUND | `op` (`NOT`/`AND`/`OR`/`XOR`/`IMPLIES`/`IFF`), `clues` (max nesting depth 2) |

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
best times. Reduced motion disables nonessential animation. The **Off**
speed preset enables Reduced motion while preserving the last numeric
duration. Choosing Fast, Normal or Slow resumes motion. **Retro effect**
defaults to on and controls VHS motion on Dark Home. Static Dark grain also appears with reduced motion. Set
**Auto-solve delay** (100–2000 ms) in Settings, including Settings opened
from Pause. The value is saved and applied immediately to the solver timer.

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
and mono families with system fallbacks. To change the app fonts, edit
`FONT_STACKS` in `theme/theme.py` and restart the app. List preferred system
families in order for each role. The stylesheet and custom painters use
`font_family()` or `ui_font()` from that module. `FONT_SCALES` contains the
three text-size multipliers. Text starts at 11 px and mono labels use
1.3 px tracking.

| `Theme.geometry` token | Dark · `surface_style="noir"` | Light · `surface_style="cute"` |
| --- | ---: | ---: |
| `card_depth` / `button_depth` | 0 / 0 px | 4 / 4 px |
| `panel_depth` / `dialog_depth` | 0 / 0 px | 6 / 8 px |
| `card_radius` / `panel_radius` / `input_radius` | 6 / 8 / 4 px | 6 / 8 / 5 px |
| `button_radius` / `choice_radius` | 4 / 4 px | 8 / 10 px |
| `pill_radius` | 4 px | 999 px, clamped to the shape |
| `border_width` / `border_style` | 1 px solid | 1 px solid |
| `progress_radius` | 1 px | 1.25 px |

Use `RaisedButton` for Qt push-button behavior and `RaisedPanel` for containers.
After creating the panel layout, call `set_face_margins(left, top, right, bottom)`
with the padding measured from its face. The panel adds the active base depth
when Qt restyles it. Use `level="dialog"` for a popover or dialog face and
`level="flat"` when a panel should remain flat in Light. `RaisedDialog` adds
the window scrim and adjusts its outer margin when the mode changes.
`GRIDUCTIVE_NO_TRANSLUCENT=1` selects the standard framed fallback.

Custom painters use `RaisedSurface` with a geometry role and read the current
depth from `THEME.geometry` when calculating the face rectangle. The primitive
caches its paths by dimensions and stroke width. Use semantic colors from the
theme. Keyboard focus on raised buttons uses a coral ring with a 2 px gap.
Cute buttons lift 1 px on hover and press down by `depth - 1`. Noir buttons
use tonal states through `primary_pressed` and `secondary_pressed`.

Layered workspace widgets added in Wave 2:

- `widgets/panel_header.py` (`PanelHeader`): tracked uppercase mono header bar + hairline divider for Revealed Clues, Deduction Trace and Investigation Stats; Revealed Clues renders an intentional empty/guidance box when few clues are open.
- `widgets/toolbar.py` (`ToolbarWidget`, `SegmentedProgressBar`): vertical left tool rail (Hint, Step, Auto Solve latched-coral when running, Restart) with shortcut tooltips, collapsing inline into the bottom stats panel below 1080 px width; N-segment progress bar (9/16/25 cells) and mono stat chips (`MOVES`, `REJECTED`, `HINTS`).
- `widgets/hint_overlay.py` (`HintConnectorOverlay`): non-blocking (`WA_TransparentForMouseEvents`) amber Bezier connector with endpoint dots and target spotlight ring linking a public hint clue to its target card; clears on any subsequent action or navigation.
- `widgets/segmented_control.py` (`ToggleSwitch`, `SegmentedControl`): Settings toggles and segmented selectors (Theme, Font scale, Animation speed presets, Default difficulty) bound directly to existing `SettingsStore` keys.
- `widgets/board_widget.py`: cached per-size dot backdrop and subtle axis tick marks behind the opaque cards.

Coral marks primary buttons, focus, selection and progress. A face-down Noir
card uses the focus color on hover to signal interaction.
Criminal cards use wine-pink, always carry the `CRIMINAL` label and a diamond
icon; Innocent cards carry `INNOCENT` and a check icon. Hint and
`NOT_PROVABLE` use amber. Do not add hex literals outside `theme/`.

| Token and existing Qt alias | Dark | Light |
| --- | --- | --- |
| `bg` (`window`, `background`) | `#1E1A18` | `#F5F0E8` |
| `surface` (`panel`) | `#272220` | `#FBF8F3` |
| `surface_raised` (`raised`) | `#2F2926` | `#FFFFFF` |
| `card_hidden` (`hidden`) | `#302A27` | `#FFFDF9` |
| `hidden_border` / `hidden_pressed` | `#C6B6A4` / `#241E1B` | `#8B7D70` / `#F3E9DF` |
| `primary_pressed` / `secondary_pressed` | `#DD796F` / `#292320` | `#EE857B` / `#FFFDF9` |
| `border`, `border_subtle` (`divider`) | `#A19488`, `#4B423D` | `#8B7D70`, `#D6CBBD` |
| `text`, `text_muted` (`secondary`), `text_faint` (`muted`) | `#F1EAE2`, `#B3A99F`, `#ACA39A` | `#2B2521`, `#5F564E`, `#6A6057` |
| `accent` (`primary`), `on_accent` (`primary_text`) | `#F4938B`, `#2A1512` | `#EE857B`, `#2B1512` |
| `accent_border` / `accent_edge` | `#9F645C` / `#B85A54` | `#8D3229` / `#C25A52` |
| `button` (`secondary_button`) / `button_edge` | `#3A3330` / `#100C0A` | `#FFFDF9` / `#CDBFAD` |
| `card_hidden_edge` / `panel_edge` | `#100C0A` / `#100C0A` | `#D4C7B5` / `#CDBFAD` |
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
| Lowest measured indicator and outline contrast | 3.04:1 | 3.08:1 |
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


Noir face-down cards use a brighter outline, four inset corner marks and a
darker pressed fill. The outline and corner marks also identify hidden
cards in grayscale. Cute face-down cards use a 4 px base as a progress cue.
Revealed cards sit flat in both modes. The face, outline, portrait, labels
and base share the same transformation during flip, Hint pulse and shake.
The outgoing Cute base tapers before the card switches to its revealed data
at progress 0.5. Theme switches settle any active card motion and redraw
with the new tokens. A bounded text preview elides long clues and the
popover shows the full clue.

Motion uses 120 ms for short transitions, 220 ms for normal transitions and
420 ms for a flip. Press feedback uses 80 ms. Settings scale durations relative to the stored 250 ms
reference. The flip uses InOutCubic. Shake, Hint pulse and surface fades use
OutCubic. Reduced motion settles the final state immediately. Closing a
surface cancels its active fade and releases input immediately.

## Home title menu

`pages/main_menu.py` lays out the serif title, a vertical list of actions and
the centered avatar strip. `MENU_TITLE_RANGE` sets the title's size limits
and `MENU_ITEM_TEXT` sets the base size of each action. Use ↑/↓ to cycle
through the available actions, Tab to move focus, and Enter or Space to
activate. Moving the pointer over an action transfers focus to it, so
mouse and keyboard share one selection with coral chevrons and an outline.
Continue is visible only while a game can be resumed.
File, Game, View and Help remain available, and the status bar returns when
leaving Home.

The sample board, clue and banner still live in
`widgets/home_hero.py`. To restore the illustration for a demo, import
`HomeHero` in `pages/main_menu.py`, create it in `MainMenu.__init__` and
add it alongside the centered column in a horizontal layout. Give it room
at wide widths and hide it at compact widths. The current title menu uses
`FaceRepository` for its portrait strip.

`RetroOverlay` uses four cached scanline and grain tiles at 10 fps and a
vignette painted behind the Dark menu content. The REC dot uses
`criminal_border`. `RETRO_FRINGE` defines the red and cyan offsets used in
the brief title tracking effect. The overlay accepts no mouse or keyboard
input. Its clocks pause when the window is hidden or minimized, stop on
other pages, and restart the menu counter after returning to Home.

The Light menu uses a centered 6 px frame around the title, navigation and
portrait strip. The Dark menu draws its typography directly over the background.
Puzzle selection, How to Play, Settings and About share the centered serif
header. A static grain and scanline tile is composited into each Dark page
background by size and device-pixel ratio, including the Game page. The board
uses its own opaque backdrop, and the cards paint opaque faces over it.
Clean Home captures keep static grain and omit the live VHS layer. When a
secondary page has Retro effect active, the default clean capture removes the
grain from that export. `include_retro=True` retains it.

## Verification and media

Run from the repository root:

```bash
python -m pytest tests -q
QT_QPA_PLATFORM=offscreen python -m src.gui.tools.smoke_gui
```

Run the capture tools from a temporary directory with the checkout on the
Python path. Add `--include-retro` to export a separate
`home-retro-dark.png` alongside the clean report set.

```bash
repo_dir="$PWD"
mkdir -p /tmp/griductive-menu
(
  cd /tmp/griductive-menu
  export PYTHONPATH="$repo_dir"
  export QT_QPA_PLATFORM=offscreen
  python -m src.gui.tools.capture_all_screenshots --output-dir after --include-retro
  python -m src.gui.tools.capture_card_frames --output-dir after/frames
)
```

The GUI tests exercise contrast, pixel-bounded card animation and minimum-window
layout using PySide6 offscreen. The smoke tool solves all 33 official puzzles
outside the edge-case folder (35 fixtures total), including `COMPOUND` fixtures. A compound
clue highlights the union of the cells referenced by its child clues. The
suite also covers verdicts, Hint, Auto Solve, Restart, invalid loads, custom
games and region highlighting.

The media tools write 2× PNG files for both palettes, including clean menus
at the minimum size, 1920×1080 and 2560×1440, minimum-window boards,
Dark grayscale boards, input focus, button states, modal windows and
deterministic flip frames at progress 0, .25, .5, .75 and 1.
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
