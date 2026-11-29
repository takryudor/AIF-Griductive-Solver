# Deductive agent (TV3, Phase 2)

Run the test suite with `.venv/bin/python -m pytest tests -q`.

`LogicAgent(GameEngine(Board.from_json(path)))` infers from `get_public_state()` only. `hint()` returns the first provable hidden card in row-major order, `step()` proves and reveals one card, and `solve_all()` continues until `SOLVED` or `AMBIGUOUS`. An inconsistent public knowledge base raises `ValueError`. `trace.to_json(path)` and `trace.to_text()` export completed deductions.

`check_uniqueness(full_clues)` is an explicit puzzle audit. Callers must supply all clue dictionaries; the running agent never reads hidden clues for this check.

The GUI adapter implements the six `GameBackend` methods and is used as the default backend by the desktop GUI. To launch the application from the repository root, run:

```sh
.venv/bin/python main.py
```

Or open a specific puzzle directly via the GUI module:

```sh
.venv/bin/python -m src.gui.app --real-puzzle data/puzzles/3x3/puzzle_3x3_01.json
```
