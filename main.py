"""Entrypoint for the Griductive Solver desktop application.

Run from the repository root:
    python main.py
    python main.py --real-puzzle data/puzzles/3x3/puzzle_3x3_01.json
"""
from __future__ import annotations

import sys


def main() -> int:
    try:
        from src.gui.app import main as gui_main
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.startswith("PySide6"):
            print(
                "PySide6 is required to launch the desktop GUI.\n"
                "Install dependencies first: pip install -r requirements.txt",
                file=sys.stderr,
            )
            return 1
        raise
    return gui_main()


if __name__ == "__main__":
    raise SystemExit(main())
