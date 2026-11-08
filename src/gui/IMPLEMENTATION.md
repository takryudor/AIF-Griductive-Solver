# Phase 1 implementation and verification

Status: complete. The GUI runs entirely on mock data and imports no engine,
agent, SAT, DPLL or CNF implementation.

## Architecture

- MainWindow owns QStackedWidget navigation, menus, dialogs and shortcuts.
- Pages/widgets render public snapshots and emit Qt signals; GameController is
  the only object that calls the six-method GameBackend protocol.
- A single worker serializes backend requests. Mutations use isolated copies;
  public state commits on the GUI thread only when the request is still current.
- Read-only hints expose no verdict. Rejections expose no hidden clue. Exceptions,
  cancellation and timeout retain the previous state. Busy commands are ignored.
- Source/frozen assets go through resource_path. One semantic Theme drives the
  light UI; platform UI fonts, native logical geometry and 2x PNG exports are used.
- Settings use typed QSettings accessors; session statistics use a pausable
  monotonic clock. Modal surfaces and page changes pause the session/auto timer.

## Face source

The untouched JPEG is assets/faces/source/faces_sheet.jpg, 901x1200, seven rows
by eight columns. SHA256:
1d92742fa3359dd58048c39883304417f43b4a9c864f133df7188a5bda8691d9.
All 56 portraits are 256x256 RGBA and mapped to the invented roster. The contact
sheet was opened and inspected. See assets/faces/README.md for slicing/remapping.

## Verification evidence

A fresh Python 3.14 virtual environment installed requirements.txt and
requirements-dev.txt successfully, including PySide6 6.12 and pytest-qt.

- GUI suite: 113 passed (QT_QPA_PLATFORM=offscreen pytest tests/gui -q).
- Full repository suite: 117 passed.
- Both python -m src.gui.app and python main.py opened desktop windows with no
  Python exception or Qt initialization error. Host GTK/Wayland warnings occurred.
- Headless navigation smoke exported 26 PNGs covering all pages, 2/3/5/7 boards
  at 1280x800/1000x680, hidden/revealed popups, pause and large-font stress.
- 36 consecutive switches across 2..7 preserved exactly N*N live CardWidgets.
- Presentation mode entered/exited successfully.
- Python 3.10 syntax parsing and a maximum 60 lines per production function passed.
- Palette isolation, actual text-pair contrast, append-only root changes, allowed
  repository paths, unignored face assets and unchanged original-image hash checked.
- No commit, checkout, push, or history mutation was performed.

## Phase 1 checklist

- [x] 56 separated faces, verified contact sheet, manifest and mapping README.
- [x]Home, presets/custom 2..7, pause, instructions, settings, About and menu bar.
- [x]Card popovers, confirmation option, keyboard-only interaction.
- [x]Three card states, faces, adaptive density and bounded 2x2 cards.
- [x]All clue templates/regions, unknown-type rendering and exact highlighting.
- [x]Load/restart/hint/auto/step/delay and every verdict/terminal banner.
- [x]Light theme and contrast tests.
- [x]Serialized asynchronous backend requests and delayed busy overlay.
- [x]Requirements/dev, root launcher, appended README/.gitignore and tests.
- [x]GUI repository edits stayed within the permitted paths.

## Assumptions

Mock outcomes are scripts, not proofs, and generated uniqueness is not guaranteed.
A 2x2 fixture may assign several clues to one owner so all six types are represented.
Imported explicit coordinates remain authoritative. Phase 2 mutating adapters must
support Python deepcopy so late results cannot leak into future operations.
Optional Vietnamese/recent-file stretch features are deferred. Packaging is
specified as a command in README; a frozen executable was not built.
